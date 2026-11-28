"""Ops-only tools: immutable admitted report snapshots and grounded exact trace reads."""

import copy
import time
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.schemas import InvestigationSource
from app.investigation.schemas import SourceRecord, ToolReceipt, ToolSchema
from app.investigation.tools import (
    MAX_TOOL_RESULT_BYTES,
    MAX_TOTAL_TOOL_BYTES,
    _record_activity,
    _utf8_size,
)
from app.investigation.trace import CODE_PATTERN, batch_access_events, lookup_references, report_row


class NoArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SearchArgs(NoArgs):
    query: Annotated[str, Field(max_length=240)] = ""
    limit: Annotated[int, Field(ge=1, le=19)] = 19


class LookupArgs(NoArgs):
    code: Annotated[str, Field(min_length=1, max_length=128)]
    source_id: Annotated[str, Field(min_length=1, max_length=80)]


class AccessArgs(NoArgs):
    batch_id: Annotated[str, Field(min_length=36, max_length=36)]


ARG_TYPES = {
    "read_case": NoArgs,
    "search_related_reports": SearchArgs,
    "lookup_reference": LookupArgs,
    "get_batch_access_events": AccessArgs,
}
OPS_TOOL_SCHEMAS = [
    ToolSchema(name=name, description=description, input_schema=ARG_TYPES[name].model_json_schema())
    for name, description in (
        ("read_case", "Read this case's admitted evidence and linked official facts."),
        ("search_related_reports", "Search admitted same-sandbox reports; at most 19 other cases."),
        (
            "lookup_reference",
            "Look up an exact issued code literally present in an observed source.",
        ),
        (
            "get_batch_access_events",
            "Read events for a batch established by this run's exact lookup.",
        ),
    )
]


def _truncate_utf8(value: str, max_bytes: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) <= max_bytes:
        return value
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


def _budget_case_payload(root: dict) -> tuple[dict, dict]:
    """Fit read_case payload under MAX_TOOL_RESULT_BYTES while keeping sources aligned."""
    case = copy.deepcopy(root)
    case.pop("summary", None)
    payload: dict = {"case": case, "source_id": "src_root_report"}
    for kind in ("transfer", "order", "refund"):
        if case.get(kind) is not None:
            payload[f"{kind}_source_id"] = f"src_{kind}"
    if case.get("analysis_excerpt"):
        payload["analysis_source_id"] = "src_root_analysis"
    if case.get("customer_text_excerpt"):
        payload["customer_text_source_id"] = "src_root_customer_text"

    if _utf8_size(payload) <= MAX_TOOL_RESULT_BYTES:
        return case, payload

    for text_budget in (800, 500, 300, 180, 100):
        for field in ("excerpt", "analysis_excerpt", "customer_text_excerpt"):
            if isinstance(case.get(field), str):
                case[field] = _truncate_utf8(case[field], text_budget)
        analysis = case.get("analysis")
        if isinstance(analysis, dict):
            ev = (analysis.get("public_result") or {}).get("evidence")
            if isinstance(ev, dict):
                ev["transcription"] = _truncate_utf8(
                    str(ev.get("transcription") or ""), min(120, text_budget)
                )
                ev["claimed_purpose"] = _truncate_utf8(
                    str(ev.get("claimed_purpose") or ""), min(160, text_budget)
                )
                if text_budget <= 300:
                    ev["quotes"] = [
                        {**q, "text": _truncate_utf8(str(q.get("text") or ""), 100)}
                        for q in (ev.get("quotes") or [])[:1]
                    ]
                    ev["missing_information"] = [
                        _truncate_utf8(str(m), 100)
                        for m in (ev.get("missing_information") or [])[:1]
                    ]
        if _utf8_size(payload) <= MAX_TOOL_RESULT_BYTES:
            return case, payload
    return case, payload


def report_source(row, *, root=False):
    return SourceRecord(
        source=InvestigationSource(
            id="src_root_report" if root else "src_report_" + UUID(row["report_id"]).hex,
            kind="REPORT",
            resource_id=UUID(row["report_id"]),
            label="Submitted report evidence",
            excerpt=row["excerpt"],
            observed_at=datetime.fromisoformat(row["created_at"]),
        ),
        raw_text=row["excerpt"],
    )


def execute_ops_tool(session_factory, context, call):
    def receipt(status, payload=None, sources=()):
        summary = {
            "DENIED": "Tool arguments or source scope were denied.",
            "UNAVAILABLE": "Tool result was unavailable within the run bounds.",
            "NOT_FOUND": "No matching permitted records were found.",
            "SUCCEEDED": "Retrieved scoped evidence for operator review.",
        }[status]
        step = _record_activity(context, tool=call.name, status=status, summary=summary)
        return ToolReceipt(
            call_id=call.call_id,
            step=step,
            tool=call.name,
            status=status,
            summary=summary,
            payload=payload or {"status": status},
            sources=list(sources),
        )

    try:
        args = ARG_TYPES[call.name].model_validate(call.arguments)
        if context.root_report_id is None:
            return receipt("DENIED")
        if call.name == "lookup_reference":
            source = context.source_catalog.get(args.source_id)
            if (
                source is None
                or not source.raw_text
                or args.code not in CODE_PATTERN.findall(source.raw_text)
            ):
                return receipt("DENIED")
        if call.name == "get_batch_access_events":
            batch_id = UUID(args.batch_id)
            if batch_id not in context.established_batch_ids:
                return receipt("DENIED")
    except (ValidationError, ValueError, KeyError):
        return receipt("DENIED")
    remaining = context.deadline_monotonic - time.monotonic()
    if remaining <= 0:
        return receipt("UNAVAILABLE")
    sources, established = [], set()
    try:
        with session_factory() as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            db.execute(
                text(f"SET LOCAL statement_timeout = {min(5000, max(1, int(remaining * 1000)))}")
            )
            root_row = report_row(db, context.principal, context.root_report_id)
            root = context.report_snapshot[str(context.root_report_id)]
            if call.name == "read_case":
                case_copy, payload = _budget_case_payload(root)
                sources = [report_source(case_copy, root=True)]
                for kind in ("transfer", "order", "refund"):
                    if case_copy.get(kind) is not None:
                        fact_snapshot = case_copy[kind]
                        sid = f"src_{kind}"
                        sources.append(
                            SourceRecord(
                                source=InvestigationSource(
                                    id=sid,
                                    kind=kind.upper(),
                                    resource_id=UUID(fact_snapshot["id"]),
                                    label=f"Linked {kind} facts at admission",
                                    excerpt=str(fact_snapshot["facts"])[:1000],
                                    observed_at=None,
                                ),
                                allowed_facts=dict(fact_snapshot["facts"]),
                            )
                        )
                if case_copy.get("analysis_excerpt"):
                    src = SourceRecord(
                        source=InvestigationSource(
                            id="src_root_analysis",
                            kind="IMAGE_TRANSCRIPTION",
                            resource_id=UUID(case_copy["analysis_id"]),
                            label="Linked analysis transcription (model-derived)",
                            excerpt=case_copy["analysis_excerpt"],
                            observed_at=None,
                        ),
                        raw_text=case_copy["analysis_excerpt"],
                    )
                    sources.append(src)
                if case_copy.get("customer_text_excerpt"):
                    source = SourceRecord(
                        source=InvestigationSource(
                            id="src_root_customer_text",
                            kind="CUSTOMER_TEXT",
                            resource_id=UUID(case_copy["analysis_id"]),
                            label="Original linked customer message",
                            excerpt=case_copy["customer_text_excerpt"],
                            observed_at=None,
                        ),
                        raw_text=case_copy["customer_text_excerpt"],
                    )
                    sources.append(source)
            elif call.name == "search_related_reports":
                candidates = [
                    r
                    for rid, r in context.report_snapshot.items()
                    if rid != str(context.root_report_id)
                    and args.query.casefold() in r["excerpt"].casefold()
                ][: args.limit]

                def pack(rows):
                    return {
                        "reports": [
                            {
                                "report_id": r["report_id"],
                                "status": r["status"],
                                "source_id": "src_report_" + UUID(r["report_id"]).hex,
                                "excerpt": r["excerpt"][:140],
                            }
                            for r in rows
                        ]
                    }

                payload = pack(candidates)
                while candidates and _utf8_size(payload) > MAX_TOOL_RESULT_BYTES:
                    candidates.pop()
                    payload = pack(candidates)
                sources = [report_source({**r, "excerpt": r["excerpt"][:140]}) for r in candidates]
            elif call.name == "lookup_reference":
                refs = lookup_references(db, context.principal.sandbox_id, [args.code])
                payload = {"references": [r.model_dump(mode="json") for r in refs]}
                for r in refs:
                    sid = "src_reference_" + r.batch_id.hex + "_" + r.code.replace("-", "_")
                    for item in payload["references"]:
                        if item["code"] == r.code:
                            item["source_id"] = sid
                    facts = {
                        "code": r.code,
                        "batch_id": str(r.batch_id),
                        "batch_label": r.batch_label,
                        "partner_name": r.partner_name,
                    }
                    sources.append(
                        SourceRecord(
                            source=InvestigationSource(
                                id=sid,
                                kind="TRACE_REFERENCE",
                                resource_id=r.batch_id,
                                label="Exact issued reference",
                                excerpt=f"Issued {r.code} in {r.batch_label}.",
                                observed_at=r.issued_at,
                            ),
                            allowed_facts=facts,
                        )
                    )
                    established.add(r.batch_id)
            else:
                events = batch_access_events(
                    db, context.principal.sandbox_id, [batch_id], root_row.created_at, limit=10
                )
                payload = {"access_events": [e.model_dump(mode="json") for e in events]}
                for e in events:
                    for item in payload["access_events"]:
                        if item["id"] == str(e.id):
                            item["source_id"] = "src_access_" + e.id.hex
                    facts = {
                        "action": e.action,
                        "batch_id": str(e.batch_id),
                        "partner_name": e.partner_name,
                        "before_report": e.before_report,
                    }
                    sources.append(
                        SourceRecord(
                            source=InvestigationSource(
                                id="src_access_" + e.id.hex,
                                kind="ACCESS_EVENT",
                                resource_id=e.id,
                                label="Recorded partner access (not proof of leakage)",
                                excerpt=f"Recorded {e.action}; partner={e.partner_name}.",
                                observed_at=e.occurred_at,
                            ),
                            allowed_facts=facts,
                        )
                    )
    except SQLAlchemyError:
        return receipt("UNAVAILABLE")
    size = _utf8_size(payload)
    if size > MAX_TOOL_RESULT_BYTES or context.total_tool_bytes + size > MAX_TOTAL_TOOL_BYTES:
        return receipt("UNAVAILABLE")
    context.total_tool_bytes += size
    for source in sources:
        context.source_catalog[source.source.id] = source
    context.established_batch_ids.update(established)
    has_result = bool(sources)
    return receipt("SUCCEEDED" if has_result else "NOT_FOUND", payload, sources)
