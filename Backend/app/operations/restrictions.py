"""Immutable reviewed recipient policy, serialized with transfer confirmation."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import models
from app.api import schemas as dto
from app.api.pagination import PageParams
from app.auth.principal import Principal
from app.demo.queries import recipient_scope
from app.errors import ApplicationError
from app.operations.audit import append_audit
from app.operations.holds import project_restrictions
from app.transfers.locking import database_clock, lock_recipient_policy
from app.transfers.ownership import not_found


def restriction_view(
    session: Session, row: models.RecipientRestriction, *, now: datetime | None = None
) -> dto.Restriction:
    clock = database_clock(session) if now is None else now
    return project_restrictions(session, row.sandbox_id, [row], clock)[0]


def list_restrictions(
    session: Session,
    principal: Principal,
    page: PageParams,
    recipient_account_id: UUID | None = None,
) -> dto.RestrictionList:
    scope = [models.RecipientRestriction.sandbox_id == principal.sandbox_id]
    if recipient_account_id is not None:
        scope.append(models.RecipientRestriction.recipient_account_id == recipient_account_id)
    total = session.scalar(
        select(func.count()).select_from(models.RecipientRestriction).where(*scope)
    )
    rows = session.scalars(
        select(models.RecipientRestriction)
        .where(*scope)
        .order_by(
            models.RecipientRestriction.created_at.desc(), models.RecipientRestriction.id.desc()
        )
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    now = database_clock(session)
    return dto.RestrictionList(
        items=project_restrictions(session, principal.sandbox_id, rows, now),
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def create_restriction(
    session: Session, principal: Principal, command: dto.CreateRestriction
) -> dto.Restriction:
    recipient_id = command.recipient_account_id
    if (
        session.scalar(
            select(models.Account.id).where(
                *recipient_scope(principal), models.Account.id == recipient_id
            )
        )
        is None
    ):
        raise not_found()
    lock_recipient_policy(session, principal.sandbox_id, recipient_id)
    now = database_clock(session)
    sandbox_expiry = session.scalar(
        select(models.Sandbox.expires_at).where(models.Sandbox.id == principal.sandbox_id)
    )
    if sandbox_expiry is None:
        raise not_found()
    if not now < command.expires_at <= sandbox_expiry:
        raise ApplicationError(
            422, "VALIDATION_ERROR", "Expiry must be future and within sandbox lifetime."
        )
    reports = session.scalars(
        select(models.Report).where(
            models.Report.sandbox_id == principal.sandbox_id,
            models.Report.id.in_(command.evidence_report_ids),
        )
    ).all()
    if len(reports) != len(command.evidence_report_ids):
        raise not_found()
    if any(r.recipient_account_id != recipient_id or r.status != "RESOLVED" for r in reports):
        raise ApplicationError(
            422, "VALIDATION_ERROR", "Evidence must be resolved for this recipient."
        )
    scope = (
        models.RecipientRestriction.sandbox_id == principal.sandbox_id,
        models.RecipientRestriction.recipient_account_id == recipient_id,
        models.RecipientRestriction.status == "ACTIVE",
    )
    session.execute(
        update(models.RecipientRestriction)
        .where(*scope, models.RecipientRestriction.expires_at <= now)
        .values(status="EXPIRED")
    )
    if session.scalar(select(models.RecipientRestriction.id).where(*scope)) is not None:
        raise ApplicationError(409, "STATE_CONFLICT", "An active restriction already exists.")
    row = models.RecipientRestriction(
        sandbox_id=principal.sandbox_id,
        recipient_account_id=recipient_id,
        action=command.action,
        reason=command.reason,
        created_by=principal.actor_id,
        created_at=now,
        expires_at=command.expires_at,
    )
    session.add(row)
    session.flush()
    session.add_all(
        [
            models.RestrictionReport(
                sandbox_id=principal.sandbox_id, restriction_id=row.id, report_id=rid
            )
            for rid in command.evidence_report_ids
        ]
    )
    append_audit(
        session,
        principal,
        "RESTRICTION_CREATED",
        "RESTRICTION",
        row.id,
        {
            "recipient_account_id": recipient_id,
            "action": command.action,
            "reason": command.reason,
            "evidence_report_ids": command.evidence_report_ids,
            "expires_at": command.expires_at,
        },
    )
    session.flush()
    view = restriction_view(session, row, now=now)
    session.commit()
    return view


def revoke_restriction(
    session: Session, principal: Principal, restriction_id: UUID, reason: str
) -> dto.Restriction:
    scope = (
        models.RecipientRestriction.sandbox_id == principal.sandbox_id,
        models.RecipientRestriction.id == restriction_id,
    )
    row = session.scalar(select(models.RecipientRestriction).where(*scope))
    if row is None:
        raise not_found()
    lock_recipient_policy(session, principal.sandbox_id, row.recipient_account_id)
    row = session.scalar(
        select(models.RecipientRestriction).where(*scope).execution_options(populate_existing=True)
    )
    if row is None:
        raise not_found()
    now = database_clock(session)
    if row.status == "REVOKED":
        view = restriction_view(session, row, now=now)
        session.commit()
        return view
    if row.status == "EXPIRED" or row.expires_at <= now:
        row.status = "EXPIRED"
        session.commit()
        raise ApplicationError(409, "STATE_CONFLICT", "An expired restriction cannot be revoked.")
    row.status = "REVOKED"
    row.revoked_at = now
    row.revoked_by = principal.actor_id
    row.revocation_reason = reason
    append_audit(
        session,
        principal,
        "RESTRICTION_REVOKED",
        "RESTRICTION",
        row.id,
        {
            "reason": reason,
            "recipient_account_id": row.recipient_account_id,
        },
    )
    session.flush()
    view = restriction_view(session, row, now=now)
    session.commit()
    return view
