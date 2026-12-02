"""Admit, execute and replay bounded operator investigations outside auth transactions."""

import hashlib
import json
import time

from sqlalchemy import select

from app import models
from app.api.schemas import Investigation, InvestigationDossier, OfficialFacts, RelatedReport
from app.auth.principal import Principal
from app.investigation.citations import build_partial_dossier, validate_ops_output
from app.investigation.language import OutputLanguage
from app.investigation.ops_tools import report_source
from app.investigation.prompts import OPS_PROMPT_VERSION
from app.investigation.quotas import admit_ai_run, lock_ai_idempotency
from app.investigation.runner import InvestigationRunner
from app.investigation.schemas import InvestigationContext, OpsModelOutput
from app.investigation.service import (
    OUTPUT_VERSION,
    _conditional_finalize,
    _load_owned_official_facts,
)
from app.investigation.tools import ToolGateway
from app.investigation.trace import TRACE_LIMITATIONS, report_row


def _analysis_snapshot(analysis):
    """Bounded public result only; never copy private execution JSON into a tool."""
    public = (analysis.output or {}).get("public_result") or {}
    raw = public.get("evidence")
    evidence = None
    if isinstance(raw, dict):
        evidence = {
            "requested_action": raw.get("requested_action", "UNKNOWN"),
            "additional_actions": raw.get("additional_actions", [])[:3],
            "claimed_transfer_direction": raw.get("claimed_transfer_direction", "UNKNOWN"),
            "claimed_purpose": str(raw.get("claimed_purpose") or "")[:240],
            "transcription": str(raw.get("transcription") or "")[:160],
            "extracted_references": raw.get("extracted_references", [])[:20],
            "missing_information": [str(s)[:160] for s in raw.get("missing_information", [])[:3]],
            "quotes": [
                {
                    "source": q.get("source"),
                    "text": str(q.get("text") or "")[:160],
                    "report_id": q.get("report_id"),
                }
                for q in raw.get("quotes", [])[:2]
            ],
        }
    return {
        "id": str(analysis.id),
        "status": analysis.status,
        "public_result": {
            "finding": public.get("finding", "UNCERTAIN")
            if analysis.status == "SUCCEEDED"
            else "UNCERTAIN",
            "evidence": evidence,
            "official_facts": {
                key: value
                for key, value in (public.get("official_facts") or {}).items()
                if key in OfficialFacts.model_fields
            },
        },
    }


def snapshot_reports(session, principal, report_id):
    root = report_row(session, principal, report_id)
    others = session.scalars(
        select(models.Report)
        .where(models.Report.sandbox_id == principal.sandbox_id, models.Report.id != report_id)
        .order_by(models.Report.created_at.desc(), models.Report.id.desc())
        .limit(19)
    ).all()
    rows = []
    for row in [root, *others]:
        rows.append(
            {
                "report_id": str(row.id),
                "excerpt": row.narrative[:1000],
                "summary": row.narrative[:160],
                "status": row.status,
                "created_at": row.created_at.isoformat(),
            }
        )
    analysis = (
        None
        if root.analysis_id is None
        else session.scalar(
            select(models.AiRun).where(
                models.AiRun.sandbox_id == principal.sandbox_id,
                models.AiRun.id == root.analysis_id,
                models.AiRun.owner_actor_id == root.reporter_actor_id,
                models.AiRun.kind.in_(("IMAGE_ANALYSIS", "TEXT_ANALYSIS")),
            )
        )
    )
    customer = Principal(
        principal.sandbox_id, root.reporter_actor_id, "CUSTOMER", principal.request_id
    )
    transfer_id = root.transfer_id or (None if analysis is None else analysis.transfer_id)
    rows[0]["official_facts"] = _load_owned_official_facts(
        session,
        customer,
        transfer_id=transfer_id,
        order_id=None if analysis is None else analysis.order_id,
    ).model_dump(mode="json")
    facts = rows[0]["official_facts"]
    if transfer_id is not None:
        transfer = session.scalar(
            select(models.Transfer).where(
                models.Transfer.sandbox_id == principal.sandbox_id,
                models.Transfer.id == transfer_id,
            )
        )
        recipient = session.scalar(
            select(models.Account).where(
                models.Account.sandbox_id == principal.sandbox_id,
                models.Account.id == transfer.recipient_account_id,
            )
        )
        rows[0]["transfer"] = {
            "id": str(transfer.id),
            "facts": {
                "transfer_amount_vnd": facts["transfer_amount_vnd"],
                "direction": facts["direction"],
                "status": transfer.status,
                "recipient_display_name": recipient.display_name,
            },
        }
    if analysis is not None and analysis.order_id is not None:
        order_row = session.scalar(
            select(models.Order).where(
                models.Order.sandbox_id == principal.sandbox_id,
                models.Order.id == analysis.order_id,
                models.Order.customer_actor_id == root.reporter_actor_id,
            )
        )
        rows[0]["order"] = {
            "id": str(analysis.order_id),
            "facts": {
                "order_reference": facts["order_reference"],
                "merchant_name": None if order_row is None else order_row.merchant_name,
                "return_fee_vnd": facts["return_fee_vnd"],
                "fee_source": facts["fee_source"],
                "original_amount_vnd": facts["order_amount_vnd"],
            },
        }
        refund_row = session.scalar(
            select(models.Refund).where(
                models.Refund.sandbox_id == principal.sandbox_id,
                models.Refund.order_id == analysis.order_id,
            )
        )
        if refund_row is not None:
            rows[0]["refund"] = {
                "id": str(refund_row.id),
                "facts": {
                    "refund_amount_vnd": refund_row.amount_vnd,
                    "refund_status": refund_row.status,
                },
            }
    if analysis is not None:
        public = (analysis.output or {}).get("public_result", {})
        evidence = public.get("evidence") or {}
        rows[0]["analysis_id"] = str(analysis.id)
        rows[0]["analysis_status"] = analysis.status
        rows[0]["analysis_excerpt"] = (evidence.get("transcription") or "")[:1000]
        rows[0]["customer_text_excerpt"] = (analysis.input_text or "")[:1000]
        rows[0]["analysis"] = _analysis_snapshot(analysis)
    return {"report_id": str(report_id), "reports": rows}


def investigation_view(row) -> Investigation:
    output = row.output or {}
    public = output.get("public_result") or {}
    dossier = output.get("dossier")
    missing = public.get("missing_information", [])
    if row.status in ("FAILED", "TIMED_OUT") and not missing:
        missing = [
            "Investigation timed out before completion; review original evidence and exact trace."
            if row.status == "TIMED_OUT"
            else "Investigation could not complete; review original evidence and exact trace."
        ]
        if dossier is None:
            dossier = InvestigationDossier(
                version="guardian-dossier-v1",
                sources=[],
                findings=[],
                activity=[],
                recommended_checks=[],
                limitations=[*TRACE_LIMITATIONS, *missing],
                citation_warnings=[],
            ).model_dump(mode="json")
    return Investigation(
        run_id=row.id,
        status=row.status,
        related_reports=[
            RelatedReport.model_validate(r) for r in public.get("related_reports", [])
        ],
        missing_information=missing,
        citation_warnings=public.get("citation_warnings", []),
        dossier=None if dossier is None else InvestigationDossier.model_validate(dossier),
        ran_at=row.finished_at or row.created_at,
    )


def latest_investigation(session, principal, report_id):
    row = session.scalar(
        select(models.AiRun)
        .where(
            models.AiRun.sandbox_id == principal.sandbox_id,
            models.AiRun.kind == "REPORT_GROUPING",
            models.AiRun.output["public_result"]["report_id"].astext == str(report_id),
        )
        .order_by(models.AiRun.created_at.desc(), models.AiRun.id.desc())
        .limit(1)
    )
    return None if row is None else investigation_view(row)


def investigate_report(
    session_factory,
    principal,
    report_id,
    client_request_id,
    *,
    settings,
    reasoning_model,
    output_language: OutputLanguage | None = None,
) -> Investigation:
    digest = hashlib.sha256(f"REPORT_GROUPING:{report_id}".encode()).hexdigest()
    with session_factory() as db:
        report_row(db, principal, report_id)
        # Serialize admission before capturing input so a replay never queries new candidates.
        lock_ai_idempotency(db, principal.sandbox_id, principal.actor_id, client_request_id)
        existing = db.scalar(
            select(models.AiRun).where(
                models.AiRun.sandbox_id == principal.sandbox_id,
                models.AiRun.owner_actor_id == principal.actor_id,
                models.AiRun.client_request_id == client_request_id,
            )
        )
        if existing is not None:
            from app.errors import ApplicationError

            if existing.input_digest != digest:
                raise ApplicationError(
                    409, "IDEMPOTENCY_CONFLICT", "Client key has different input."
                )
            return investigation_view(existing)
        snapshot = snapshot_reports(db, principal, report_id)
        admitted = admit_ai_run(
            db,
            principal=principal,
            client_request_id=client_request_id,
            kind="REPORT_GROUPING",
            input_digest=digest,
            input_text=json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
            transfer_id=None,
            order_id=None,
            prompt_version=OPS_PROMPT_VERSION,
            initial_output={
                "output_version": OUTPUT_VERSION,
                "public_result": {
                    "report_id": str(report_id),
                    "related_reports": [],
                    "missing_information": [],
                    "citation_warnings": [],
                },
                "dossier": None,
                "_execution": {},
            },
            sandbox_hourly_limit=settings.group_sandbox_hourly_limit,
            global_daily_limit=settings.ai_daily_global_limit,
        )
        run_id = admitted.run.id
    context = InvestigationContext(
        principal=principal,
        run_id=run_id,
        kind="REPORT_GROUPING",
        linked_transfer_id=None,
        output_language=output_language,
        linked_order_id=None,
        customer_text=None,
        image_bytes=None,
        image_mime=None,
        deadline_monotonic=time.monotonic() + min(20, settings.ai_timeout_seconds),
        max_model_requests=min(5, settings.ai_ops_max_model_requests),
        max_tool_calls=min(4, settings.ai_max_tool_calls),
        max_output_tokens=settings.ai_max_output_tokens,
        root_report_id=report_id,
        report_snapshot={r["report_id"]: r for r in snapshot["reports"]},
    )
    source = report_source(snapshot["reports"][0], root=True)
    context.source_catalog[source.source.id] = source
    result = InvestigationRunner(
        model=reasoning_model,
        tool_gateway=ToolGateway(session_factory),
        session_factory=session_factory,
        global_daily_limit=settings.ai_daily_global_limit,
    ).run_ops(context)
    supports = []
    if result.status == "SUCCEEDED" and isinstance(result.parsed_output, OpsModelOutput):
        if result.validated_result is not None:
            validated_ops = result.validated_result
            related = validated_ops.related_reports
            warnings = validated_ops.warnings
            dossier = validated_ops.dossier
            supports = validated_ops.validated_supports
        else:
            related, warnings, dossier, supports = validate_ops_output(
                result.parsed_output, context
            )
        missing = [s.strip()[:500] for s in result.parsed_output.missing_information if s.strip()][
            :10
        ]
    else:
        related = []
        missing = [
            "Investigation timed out before completion; review original evidence and exact trace."
            if result.status == "TIMED_OUT"
            else "Investigation could not complete; review original evidence and exact trace."
        ]
        dossier = build_partial_dossier(context, limitation=missing[0])
        dossier.limitations = list(TRACE_LIMITATIONS) + dossier.limitations[:6]
        warnings = list(dossier.citation_warnings)
    exec_payload = {
        "model_requests": result.model_requests,
        "tool_calls": result.tool_calls,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "validated_supports": supports,
        "error_code": result.error_code,
    }
    if result.global_quota_remaining is not None:
        exec_payload["global_quota_remaining"] = result.global_quota_remaining
    envelope = {
        "output_version": OUTPUT_VERSION,
        "public_result": {
            "report_id": str(report_id),
            "related_reports": [r.model_dump(mode="json") for r in related],
            "missing_information": missing,
            "citation_warnings": warnings,
        },
        "dossier": dossier.model_dump(mode="json"),
        "_execution": exec_payload,
    }
    with session_factory() as db:
        row = _conditional_finalize(
            db,
            sandbox_id=principal.sandbox_id,
            run_id=run_id,
            status=result.status,
            output=envelope,
            provider=result.provider,
            model=result.model,
            error_code=result.error_code,
        )
        return investigation_view(row)
