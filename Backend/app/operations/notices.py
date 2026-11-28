"""Human-approved notices derived only from deterministic batch trace membership."""

import hashlib
from uuid import UUID

from sqlalchemy import and_, func, select, update
from sqlalchemy.orm import Session

from app import models
from app.api import schemas as dto
from app.api.pagination import PageParams
from app.auth.principal import Principal
from app.errors import ApplicationError
from app.investigation.trace import report_row, trace_report
from app.operations.audit import append_audit
from app.transfers.ownership import not_found

SUGGESTED_TITLE = "Lưu ý an toàn / Safety precaution"
SUGGESTED_BODY = (
    "Hãy kiểm tra yêu cầu hoàn tiền qua kênh hỗ trợ chính thức. Không chia sẻ OTP hay mật khẩu. "
    "Verify refund requests through official support. Never share passwords or verification codes. "
    "This precaution does not establish who sent or disclosed the message."
)


def publication_key(sandbox_id: UUID, report_id: UUID, batch_id: UUID) -> int:
    raw = b"guardian/notice-publication/v1\0" + sandbox_id.bytes + report_id.bytes + batch_id.bytes
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big", signed=True)


def _matched_batch(session, principal, report_id, batch_id):
    trace = trace_report(session, principal, report_id)
    reference = next((r for r in trace.references if r.batch_id == batch_id), None)
    if reference is None:
        raise ApplicationError(
            409, "STATE_CONFLICT", "Batch is not supported by this report's trace."
        )
    return reference


def _audience(session, sandbox_id, batch_id):
    return session.execute(
        select(models.Actor, models.Order.order_reference)
        .select_from(models.TraceReference)
        .join(
            models.Order,
            and_(
                models.Order.sandbox_id == models.TraceReference.sandbox_id,
                models.Order.id == models.TraceReference.order_id,
            ),
        )
        .join(
            models.Actor,
            and_(
                models.Actor.sandbox_id == models.Order.sandbox_id,
                models.Actor.id == models.Order.customer_actor_id,
            ),
        )
        .where(
            models.TraceReference.sandbox_id == sandbox_id,
            models.TraceReference.batch_id == batch_id,
            models.Actor.role == "CUSTOMER",
        )
        .distinct()
        .order_by(models.Actor.display_name, models.Actor.id, models.Order.order_reference)
    ).all()


def _publication_scope(principal, report_id, batch_id):
    return (
        models.Notification.sandbox_id == principal.sandbox_id,
        models.Notification.source_report_id == report_id,
        models.Notification.batch_id == batch_id,
    )


def preview_notices(
    session: Session, principal: Principal, report_id: UUID, batch_id: UUID
) -> dto.NoticePreview:
    reference = _matched_batch(session, principal, report_id, batch_id)
    audience = _audience(session, principal.sandbox_id, batch_id)
    recipients = {
        a.id: dto.Actor(id=a.id, role=a.role, display_name=a.display_name) for a, _ in audience
    }
    return dto.NoticePreview(
        batch_id=batch_id,
        source_report_id=report_id,
        recipients=list(recipients.values()),
        count=len(recipients),
        batch_label=reference.batch_label,
        suggested_title=SUGGESTED_TITLE,
        suggested_body=SUGGESTED_BODY,
        already_published=session.scalar(
            select(models.Notification.id)
            .where(*_publication_scope(principal, report_id, batch_id))
            .limit(1)
        )
        is not None,
        recipient_orders=[
            dto.NoticeRecipientOrder(actor_id=a.id, order_reference=o) for a, o in audience
        ],
    )


def publish_notices(
    session: Session, principal: Principal, report_id: UUID, command: dto.PublishNotice
) -> dto.PublishResult:
    row = report_row(session, principal, report_id)
    if row.status != "RESOLVED":
        raise ApplicationError(409, "STATE_CONFLICT", "Publication requires a resolved report.")
    session.execute(
        select(
            func.pg_advisory_xact_lock(
                publication_key(principal.sandbox_id, report_id, command.batch_id)
            )
        )
    )
    _matched_batch(session, principal, report_id, command.batch_id)
    existing = session.scalars(
        select(models.Notification).where(
            *_publication_scope(principal, report_id, command.batch_id)
        )
    ).all()
    if existing:
        if any(n.title != command.title or n.body != command.body for n in existing):
            raise ApplicationError(409, "IDEMPOTENCY_CONFLICT", "Published copy cannot be changed.")
        result = dto.PublishResult(
            batch_id=command.batch_id,
            source_report_id=report_id,
            recipient_count=len(existing),
            created_count=0,
        )
    else:
        recipients = {a.id for a, _ in _audience(session, principal.sandbox_id, command.batch_id)}
        session.add_all(
            [
                models.Notification(
                    sandbox_id=principal.sandbox_id,
                    recipient_actor_id=actor_id,
                    batch_id=command.batch_id,
                    source_report_id=report_id,
                    title=command.title,
                    body=command.body,
                    created_by=principal.actor_id,
                )
                for actor_id in sorted(recipients)
            ]
        )
        append_audit(
            session,
            principal,
            "NOTICES_PUBLISHED",
            "REPORT",
            report_id,
            {
                "batch_id": command.batch_id,
                "recipient_count": len(recipients),
                "reason": "Operator approved precautionary publication for traced scope.",
            },
        )
        session.flush()
        result = dto.PublishResult(
            batch_id=command.batch_id,
            source_report_id=report_id,
            recipient_count=len(recipients),
            created_count=len(recipients),
        )
    session.commit()
    return result


def notice_view(row: models.Notification) -> dto.Notice:
    return dto.Notice(
        id=row.id, title=row.title, body=row.body, created_at=row.created_at, read_at=row.read_at
    )


def _own_scope(principal):
    return (
        models.Notification.sandbox_id == principal.sandbox_id,
        models.Notification.recipient_actor_id == principal.actor_id,
    )


def list_notifications(session: Session, principal: Principal, page: PageParams) -> dto.NoticeList:
    scope = _own_scope(principal)
    total = session.scalar(select(func.count()).select_from(models.Notification).where(*scope))
    rows = session.scalars(
        select(models.Notification)
        .where(*scope)
        .order_by(models.Notification.created_at.desc(), models.Notification.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return dto.NoticeList(
        items=[notice_view(r) for r in rows], total=total, limit=page.limit, offset=page.offset
    )


def mark_notice_read(session: Session, principal: Principal, notice_id: UUID) -> dto.Notice:
    scope = (*_own_scope(principal), models.Notification.id == notice_id)
    row = session.scalar(
        update(models.Notification)
        .where(*scope, models.Notification.read_at.is_(None))
        .values(read_at=func.clock_timestamp())
        .returning(models.Notification)
    )
    if row is not None:
        append_audit(session, principal, "NOTICE_READ", "NOTICE", notice_id, {})
    else:
        row = session.scalar(select(models.Notification).where(*scope))
        if row is None:
            raise not_found()
    view = notice_view(row)
    session.commit()
    return view
