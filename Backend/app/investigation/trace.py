"""Exact issued-reference lookup. A match establishes scope, never culpability."""

import re
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app import models
from app.api.schemas import AccessEvent, Trace, TraceReference
from app.auth.principal import Principal
from app.investigation.references import literal_reference_present
from app.transfers.ownership import not_found

CODE_PATTERN = re.compile(r"(?<![\w-])[A-Z]-[0-9]{3}(?![\w-])")
TRACE_LIMITATIONS = [
    "Access records corroborate legitimate reads; they never prove fault or guilt.",
    "A forwarded or copied screenshot can contain an issued code; it cannot prove who leaked it.",
]


def report_row(session: Session, principal: Principal, report_id: UUID) -> models.Report:
    row = session.scalar(
        select(models.Report).where(
            models.Report.sandbox_id == principal.sandbox_id, models.Report.id == report_id
        )
    )
    if row is None:
        raise not_found()
    return row


def candidate_codes(session: Session, row: models.Report) -> list[str]:
    codes = set(CODE_PATTERN.findall(row.narrative))
    if row.analysis_id is not None:
        analysis = session.scalar(
            select(models.AiRun).where(
                models.AiRun.sandbox_id == row.sandbox_id,
                models.AiRun.id == row.analysis_id,
                models.AiRun.owner_actor_id == row.reporter_actor_id,
                models.AiRun.kind.in_(("IMAGE_ANALYSIS", "TEXT_ANALYSIS")),
                models.AiRun.status == "SUCCEEDED",
            )
        )
        if analysis is not None:
            evidence = (analysis.output or {}).get("public_result", {}).get("evidence") or {}
            # Old successful runs may predate strict token validation. Recheck original
            # permitted evidence before allowing any stored candidate to establish scope.
            texts = (analysis.input_text, evidence.get("transcription"))
            for raw_ref in evidence.get("extracted_references", []):
                if not isinstance(raw_ref, str):
                    continue
                token = raw_ref.strip()
                if CODE_PATTERN.fullmatch(token) and any(
                    literal_reference_present(token, text)
                    for text in texts
                    if isinstance(text, str)
                ):
                    codes.add(token)
    return sorted(codes)


def lookup_references(session: Session, sandbox_id: UUID, codes: list[str]) -> list[TraceReference]:
    pairs = session.execute(
        select(models.TraceReference, models.DataBatch, models.Partner)
        .join(
            models.DataBatch,
            and_(
                models.DataBatch.sandbox_id == models.TraceReference.sandbox_id,
                models.DataBatch.id == models.TraceReference.batch_id,
            ),
        )
        .join(
            models.Partner,
            and_(
                models.Partner.sandbox_id == models.DataBatch.sandbox_id,
                models.Partner.id == models.DataBatch.partner_id,
            ),
        )
        .where(
            models.TraceReference.sandbox_id == sandbox_id, models.TraceReference.code.in_(codes)
        )
        .order_by(models.TraceReference.code, models.TraceReference.id)
    ).all()
    return [
        TraceReference(
            code=r.code,
            batch_id=b.id,
            batch_label=b.label,
            order_id=r.order_id,
            partner_id=p.id,
            partner_name=p.name,
            issued_at=b.issued_at,
        )
        for r, b, p in pairs
    ]


def batch_access_events(
    session: Session,
    sandbox_id: UUID,
    batches: list[UUID],
    report_created_at,
    *,
    limit: int | None = None,
) -> list[AccessEvent]:
    query = (
        select(models.PartnerAccessEvent, models.Partner)
        .join(
            models.Partner,
            and_(
                models.Partner.sandbox_id == models.PartnerAccessEvent.sandbox_id,
                models.Partner.id == models.PartnerAccessEvent.partner_id,
            ),
        )
        .where(
            models.PartnerAccessEvent.sandbox_id == sandbox_id,
            models.PartnerAccessEvent.batch_id.in_(batches),
        )
        .order_by(models.PartnerAccessEvent.occurred_at, models.PartnerAccessEvent.id)
    )
    if limit is not None:
        query = query.limit(limit)
    return [
        AccessEvent(
            id=e.id,
            batch_id=e.batch_id,
            partner_id=e.partner_id,
            partner_name=p.name,
            action=e.action,
            occurred_at=e.occurred_at,
            before_report=e.occurred_at <= report_created_at,
        )
        for e, p in session.execute(query)
    ]


def trace_report(session: Session, principal: Principal, report_id: UUID) -> Trace:
    row = report_row(session, principal, report_id)
    codes = candidate_codes(session, row)
    references = lookup_references(session, principal.sandbox_id, codes) if codes else []
    batches = sorted({r.batch_id for r in references})
    count = (
        session.scalar(
            select(func.count(func.distinct(models.Order.customer_actor_id)))
            .select_from(models.TraceReference)
            .join(
                models.Order,
                and_(
                    models.Order.sandbox_id == models.TraceReference.sandbox_id,
                    models.Order.id == models.TraceReference.order_id,
                ),
            )
            .where(
                models.TraceReference.sandbox_id == principal.sandbox_id,
                models.TraceReference.batch_id.in_(batches),
            )
        )
        if batches
        else 0
    )
    return Trace(
        status="MATCHED_SCOPE" if references else "NO_MATCH" if codes else "NO_REFERENCE",
        references=references,
        access_events=batch_access_events(session, principal.sandbox_id, batches, row.created_at)
        if batches
        else [],
        candidate_customer_count=count,
        limitations=list(TRACE_LIMITATIONS),
    )
