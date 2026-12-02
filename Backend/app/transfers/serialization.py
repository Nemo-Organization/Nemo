"""Transfer and assessment DTO projection. Read-only: nothing here writes, flushes or commits.

`Transfer.assessment` is the latest persisted assessment of that transfer (assessed_at, then id,
descending), whether or not it is still within its five-minute lifetime, or null when none exists.
Sender and recipient use the masked account projection. Incoming receipts exclude private
assessment and review data.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app import models
from app.api import schemas
from app.demo.queries import recipient_view


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


def assessment_view(
    row: models.RiskAssessment, *, include_behavior_baseline: bool = False
) -> schemas.RiskAssessment:
    baseline = None
    fields = schemas.BehaviorBaseline.model_fields
    if (
        include_behavior_baseline
        and isinstance(row.facts, dict)
        and all(k in row.facts for k in fields)
    ):
        from pydantic import ValidationError

        try:
            baseline = schemas.BehaviorBaseline.model_validate({k: row.facts[k] for k in fields})
        except ValidationError:
            pass  # Historical facts may predate the baseline metadata.
    return schemas.RiskAssessment(
        id=row.id,
        transfer_id=row.transfer_id,
        decision=row.decision,
        behavior_signal=row.behavior_signal,
        recipient_signal=row.recipient_signal,
        reasons=[schemas.RiskReason.model_validate(reason) for reason in row.reasons],
        policy_version=row.policy_version,
        assessed_at=_utc(row.assessed_at),
        expires_at=_utc(row.expires_at),
        behavior_baseline=baseline,
    )


def transfer_view(
    transfer: models.Transfer,
    sender: models.Account,
    recipient: models.Account,
    assessment: models.RiskAssessment | None = None,
    *,
    direction: schemas.TransferDirection = "OUTGOING",
    include_behavior_baseline: bool = False,
    customer_name: str | None = None,
    reviewed_by_name: str | None = None,
) -> schemas.Transfer:
    incoming = direction == "INCOMING"
    return schemas.Transfer(
        id=transfer.id,
        sender_account_id=transfer.sender_account_id,
        sender=recipient_view(sender),
        recipient=recipient_view(recipient),
        direction=direction,
        amount_vnd=transfer.amount_vnd,
        status=transfer.status,
        reserved_amount_vnd=0 if incoming else transfer.reserved_amount_vnd,
        expires_at=_utc(transfer.expires_at),
        created_at=_utc(transfer.created_at),
        completed_at=None if transfer.completed_at is None else _utc(transfer.completed_at),
        assessment=None
        if incoming or assessment is None
        else assessment_view(assessment, include_behavior_baseline=include_behavior_baseline),
        review_reason=None if incoming else transfer.review_reason,
        replayed=False,
        customer_name=None if incoming else customer_name,
        held_at=None if incoming or transfer.held_at is None else _utc(transfer.held_at),
        reviewed_by_name=None if incoming else reviewed_by_name,
    )


def latest_assessments(
    session: Session, sandbox_id: UUID, transfer_ids: Sequence[UUID]
) -> dict[UUID, models.RiskAssessment]:
    """Newest assessment per transfer, in one query (DISTINCT ON transfer_id)."""
    if not transfer_ids:
        return {}
    rows = session.scalars(
        select(models.RiskAssessment)
        .where(
            models.RiskAssessment.sandbox_id == sandbox_id,
            models.RiskAssessment.transfer_id.in_(transfer_ids),
        )
        .order_by(
            models.RiskAssessment.transfer_id,
            models.RiskAssessment.assessed_at.desc(),
            models.RiskAssessment.id.desc(),
        )
        .ext(distinct_on(models.RiskAssessment.transfer_id))
    ).all()
    return {row.transfer_id: row for row in rows}


def transfer_views(
    session: Session,
    sandbox_id: UUID,
    transfers: Sequence[models.Transfer],
    *,
    direction: schemas.TransferDirection = "OUTGOING",
    include_behavior_baseline: bool = False,
) -> list[schemas.Transfer]:
    """Project authorized transfers, loading private context only for outgoing views."""
    if not transfers:
        return []
    account_ids = {t.recipient_account_id for t in transfers} | {
        t.sender_account_id for t in transfers
    }
    accounts = {
        account.id: account
        for account in session.scalars(
            select(models.Account).where(
                and_(
                    models.Account.sandbox_id == sandbox_id,
                    models.Account.id.in_(account_ids),
                )
            )
        )
    }
    if direction == "INCOMING":
        return [
            transfer_view(
                t,
                accounts[t.sender_account_id],
                accounts[t.recipient_account_id],
                direction=direction,
            )
            for t in transfers
        ]

    actor_ids = {
        accounts[t.sender_account_id].owner_actor_id
        for t in transfers
        if accounts[t.sender_account_id].owner_actor_id is not None
    } | {t.reviewed_by for t in transfers if t.reviewed_by is not None}
    actor_names: dict[UUID, str] = {}
    if actor_ids:
        actor_names = {
            actor.id: actor.display_name
            for actor in session.scalars(
                select(models.Actor).where(
                    and_(
                        models.Actor.sandbox_id == sandbox_id,
                        models.Actor.id.in_(actor_ids),
                    )
                )
            )
        }
    assessments = latest_assessments(session, sandbox_id, [t.id for t in transfers])
    return [
        transfer_view(
            t,
            accounts[t.sender_account_id],
            accounts[t.recipient_account_id],
            assessments.get(t.id),
            include_behavior_baseline=include_behavior_baseline,
            customer_name=(
                None
                if (owner := accounts[t.sender_account_id].owner_actor_id) is None
                else actor_names.get(owner)
            ),
            reviewed_by_name=(None if t.reviewed_by is None else actor_names.get(t.reviewed_by)),
        )
        for t in transfers
    ]


def load_transfer_view(
    session: Session,
    transfer: models.Transfer,
    *,
    replayed: bool = False,
    include_behavior_baseline: bool = False,
) -> schemas.Transfer:
    (view,) = transfer_views(
        session,
        transfer.sandbox_id,
        [transfer],
        include_behavior_baseline=include_behavior_baseline,
    )
    return view.model_copy(update={"replayed": replayed}) if replayed else view
