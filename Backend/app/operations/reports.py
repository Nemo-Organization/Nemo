"""Customer evidence reports and audited operator decisions; services own commits."""

import hashlib
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.api import schemas as dto
from app.api.pagination import PageParams
from app.auth.principal import Principal
from app.demo.queries import recipient_scope, recipient_view
from app.errors import ApplicationError
from app.investigation.service import analysis_view
from app.operations.audit import append_audit
from app.operations.holds import _recipient_restrictions
from app.transfers.expiry import reconcile_actor_accounts
from app.transfers.locking import database_clock
from app.transfers.ownership import not_found, owned_transfer
from app.transfers.serialization import load_transfer_view


def report_key(sandbox_id: UUID, actor_id: UUID, request_id: UUID) -> int:
    raw = b"guardian/report-idempotency/v1\0" + sandbox_id.bytes + actor_id.bytes + request_id.bytes
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big", signed=True)


def scoped_report(session: Session, principal: Principal, report_id: UUID, *, lock=False):
    query = select(models.Report).where(
        models.Report.sandbox_id == principal.sandbox_id, models.Report.id == report_id
    )
    if principal.role == "CUSTOMER":
        query = query.where(models.Report.reporter_actor_id == principal.actor_id)
    if lock:
        query = query.with_for_update(key_share=True).execution_options(populate_existing=True)
    row = session.scalar(query)
    if row is None:
        raise not_found()
    return row


def report_views(
    session: Session, sandbox_id: UUID, rows: Sequence[models.Report]
) -> list[dto.Report]:
    """Batch-project reports using 2 IN queries (actors + recipients) instead of N+1."""
    if not rows:
        return []
    actor_ids = {row.reporter_actor_id for row in rows}
    recipient_ids = {row.recipient_account_id for row in rows}
    actors = {
        actor.id: actor
        for actor in session.scalars(
            select(models.Actor).where(
                models.Actor.sandbox_id == sandbox_id,
                models.Actor.id.in_(actor_ids),
            )
        )
    }
    recipients = {
        account.id: account
        for account in session.scalars(
            select(models.Account).where(
                models.Account.sandbox_id == sandbox_id,
                models.Account.id.in_(recipient_ids),
            )
        )
    }
    projected: list[dto.Report] = []
    for row in rows:
        actor = actors[row.reporter_actor_id]
        recipient = recipients[row.recipient_account_id]
        projected.append(
            dto.Report(
                id=row.id,
                recipient_account_id=row.recipient_account_id,
                transfer_id=row.transfer_id,
                analysis_id=row.analysis_id,
                narrative=row.narrative,
                status=row.status,
                created_at=row.created_at,
                resolution_reason=row.resolution_reason,
                recipient=recipient_view(recipient),
                reporter=dto.Actor(id=actor.id, role=actor.role, display_name=actor.display_name),
            )
        )
    return projected


def report_view(session: Session, row: models.Report) -> dto.Report:
    return report_views(session, row.sandbox_id, [row])[0]


def create_report(session: Session, principal: Principal, command: dto.CreateReport):
    session.execute(
        select(
            func.pg_advisory_xact_lock(
                report_key(principal.sandbox_id, principal.actor_id, command.client_request_id)
            )
        )
    )
    existing = session.scalar(
        select(models.Report).where(
            models.Report.sandbox_id == principal.sandbox_id,
            models.Report.reporter_actor_id == principal.actor_id,
            models.Report.client_request_id == command.client_request_id,
        )
    )
    submitted = command.model_dump(exclude={"client_request_id"})
    if existing is not None:
        if any(getattr(existing, name) != value for name, value in submitted.items()):
            raise ApplicationError(409, "IDEMPOTENCY_CONFLICT", "Client key has different input.")
        view = report_view(session, existing)
        session.commit()
        return view, True
    if (
        session.scalar(
            select(models.Account.id).where(
                *recipient_scope(principal), models.Account.id == command.recipient_account_id
            )
        )
        is None
    ):
        raise not_found()
    if command.transfer_id is not None:
        transfer = owned_transfer(session, principal, command.transfer_id)
        if transfer.recipient_account_id != command.recipient_account_id:
            raise ApplicationError(422, "VALIDATION_ERROR", "Report recipient must match evidence.")
    if command.analysis_id is not None:
        analysis = session.scalar(
            select(models.AiRun).where(
                models.AiRun.sandbox_id == principal.sandbox_id,
                models.AiRun.owner_actor_id == principal.actor_id,
                models.AiRun.id == command.analysis_id,
                models.AiRun.kind.in_(("IMAGE_ANALYSIS", "TEXT_ANALYSIS")),
            )
        )
        if analysis is None:
            raise not_found()
        if analysis.transfer_id is not None:
            linked = owned_transfer(session, principal, analysis.transfer_id)
            if linked.recipient_account_id != command.recipient_account_id or (
                command.transfer_id is not None and command.transfer_id != linked.id
            ):
                raise ApplicationError(422, "VALIDATION_ERROR", "Report evidence must agree.")
    row = models.Report(
        sandbox_id=principal.sandbox_id,
        reporter_actor_id=principal.actor_id,
        client_request_id=command.client_request_id,
        **submitted,
    )
    session.add(row)
    session.flush()
    append_audit(
        session,
        principal,
        "REPORT_CREATED",
        "REPORT",
        row.id,
        {
            "recipient_account_id": row.recipient_account_id,
            "transfer_id": row.transfer_id,
            "analysis_id": row.analysis_id,
        },
    )
    view = report_view(session, row)
    session.commit()
    return view, False


def list_reports(session: Session, principal: Principal, page: PageParams) -> dto.ReportList:
    scope = [models.Report.sandbox_id == principal.sandbox_id]
    if principal.role == "CUSTOMER":
        scope.append(models.Report.reporter_actor_id == principal.actor_id)
    total = session.scalar(select(func.count()).select_from(models.Report).where(*scope))
    rows = session.scalars(
        select(models.Report)
        .where(*scope)
        .order_by(models.Report.created_at.desc(), models.Report.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return dto.ReportList(
        items=report_views(session, principal.sandbox_id, rows),
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def review_report(
    session: Session, principal: Principal, report_id: UUID, command: dto.ReviewReport
) -> dto.Report:
    row = scoped_report(session, principal, report_id, lock=True)
    if row.status != command.status:
        if row.status in ("RESOLVED", "DISMISSED"):
            raise ApplicationError(409, "STATE_CONFLICT", "Report review is terminal.")
        previous = row.status
        row.status = command.status
        row.reviewed_by = principal.actor_id
        row.resolution_reason = command.reason
        append_audit(
            session,
            principal,
            "REPORT_REVIEWED",
            "REPORT",
            row.id,
            {
                "from_status": previous,
                "status": row.status,
                "reason": command.reason,
                "reviewed_at": database_clock(session),
            },
        )
        session.flush()
    view = report_view(session, row)
    session.commit()
    return view


def trace_report(session: Session, principal: Principal, report_id: UUID) -> dto.Trace:
    from app.investigation.trace import trace_report as exact_trace

    return exact_trace(session, principal, report_id)


def get_report_detail(session: Session, principal: Principal, report_id: UUID) -> dto.ReportDetail:
    from app.investigation.grouping import latest_investigation

    row = scoped_report(session, principal, report_id)
    report = report_view(session, row)
    analysis = (
        None
        if row.analysis_id is None
        else session.scalar(
            select(models.AiRun).where(
                models.AiRun.sandbox_id == principal.sandbox_id,
                models.AiRun.id == row.analysis_id,
                models.AiRun.owner_actor_id == row.reporter_actor_id,
                models.AiRun.kind.in_(("IMAGE_ANALYSIS", "TEXT_ANALYSIS")),
            )
        )
    )
    linked_transfer_id = row.transfer_id or (None if analysis is None else analysis.transfer_id)
    if linked_transfer_id is not None and reconcile_actor_accounts(
        session, principal.sandbox_id, row.reporter_actor_id, request_id=principal.request_id
    ):
        session.commit()
    transfer = (
        None
        if linked_transfer_id is None
        else session.scalar(
            select(models.Transfer).where(
                models.Transfer.sandbox_id == principal.sandbox_id,
                models.Transfer.id == linked_transfer_id,
            )
        )
    )
    order_reference = None
    if analysis is not None and analysis.order_id is not None:
        order_reference = session.scalar(
            select(models.Order.order_reference).where(
                models.Order.sandbox_id == principal.sandbox_id,
                models.Order.id == analysis.order_id,
                models.Order.customer_actor_id == row.reporter_actor_id,
            )
        )
    active, history = _recipient_restrictions(
        session, principal.sandbox_id, row.recipient_account_id, database_clock(session)
    )
    return dto.ReportDetail(
        report=report,
        analysis=None if analysis is None else analysis_view(analysis),
        trace=trace_report(session, principal, row.id),
        reporter=report.reporter,
        recipient=report.recipient,
        linked_transfer=None if transfer is None else load_transfer_view(session, transfer),
        linked_order_reference=order_reference,
        active_restriction=active,
        restriction_history=history,
        latest_investigation=latest_investigation(session, principal, report_id),
    )
