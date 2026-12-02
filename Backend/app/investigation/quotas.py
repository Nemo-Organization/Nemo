"""Atomic AI admission, idempotency, and quota locks using dedicated PostgreSQL advisory namespaces.

Lock ordering (never interleaved with money/account locks, never held across network calls):
1. `AI_IDEMPOTENCY_NAMESPACE` keyed by (sandbox_id, owner_actor_id, client_request_id)
2. `AI_SANDBOX_QUOTA_NAMESPACE` keyed by (sandbox_id, kind_group)
3. `AI_GLOBAL_QUOTA_NAMESPACE` (deployment-wide daily provider request budget)

Replays resolve at step 1 without consuming hourly or daily quota. Each outbound provider request
reserves one global slot in a short transaction and appends a sanitized `AI_MODEL_REQUEST_RESERVED`
audit event before dispatch.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models
from app.auth.principal import Principal
from app.errors import ApplicationError
from app.operations.audit import append_audit
from app.transfers.locking import database_clock

AI_IDEMPOTENCY_NAMESPACE = b"guardian/ai-idempotency/v1\x00"
AI_SANDBOX_QUOTA_NAMESPACE = b"guardian/ai-sandbox-quota/v1\x00"
AI_GLOBAL_QUOTA_NAMESPACE = b"guardian/ai-global-quota/v1\x00"

ANALYSIS_KINDS = ("IMAGE_ANALYSIS", "TEXT_ANALYSIS")
GROUPING_KINDS = ("REPORT_GROUPING",)


def _advisory_key(namespace: bytes, *parts: bytes) -> int:
    digest = hashlib.sha256(namespace + b"".join(parts)).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def lock_ai_idempotency(
    session: Session, sandbox_id: UUID, actor_id: UUID, client_request_id: UUID
) -> None:
    key = _advisory_key(
        AI_IDEMPOTENCY_NAMESPACE, sandbox_id.bytes, actor_id.bytes, client_request_id.bytes
    )
    session.execute(select(func.pg_advisory_xact_lock(key)))


def lock_sandbox_ai_quota(session: Session, sandbox_id: UUID, kind_group: str) -> None:
    key = _advisory_key(AI_SANDBOX_QUOTA_NAMESPACE, sandbox_id.bytes, kind_group.encode("utf-8"))
    session.execute(select(func.pg_advisory_xact_lock(key)))


def lock_global_ai_quota(session: Session) -> None:
    key = _advisory_key(AI_GLOBAL_QUOTA_NAMESPACE, b"global")
    session.execute(select(func.pg_advisory_xact_lock(key)))


@dataclass(frozen=True, slots=True)
class AdmittedRun:
    run: models.AiRun
    replayed: bool


def admit_ai_run(
    session: Session,
    *,
    principal: Principal,
    client_request_id: UUID,
    kind: Literal["IMAGE_ANALYSIS", "TEXT_ANALYSIS", "REPORT_GROUPING"],
    input_digest: str,
    input_text: str | None,
    transfer_id: UUID | None,
    order_id: UUID | None,
    prompt_version: str,
    initial_output: dict[str, Any],
    sandbox_hourly_limit: int,
    global_daily_limit: int,
) -> AdmittedRun:
    """Admit a new PENDING run or replay an identical existing one atomically, then commit."""
    lock_ai_idempotency(session, principal.sandbox_id, principal.actor_id, client_request_id)

    existing = session.scalar(
        select(models.AiRun).where(
            models.AiRun.sandbox_id == principal.sandbox_id,
            models.AiRun.owner_actor_id == principal.actor_id,
            models.AiRun.client_request_id == client_request_id,
        )
    )
    if existing is not None:
        if existing.input_digest != input_digest:
            raise ApplicationError(
                409,
                "IDEMPOTENCY_CONFLICT",
                "This client_request_id was already used with different input.",
            )
        return AdmittedRun(run=existing, replayed=True)

    kind_group = "GROUPING" if kind == "REPORT_GROUPING" else "ANALYSIS"
    group_kinds = GROUPING_KINDS if kind == "REPORT_GROUPING" else ANALYSIS_KINDS
    lock_sandbox_ai_quota(session, principal.sandbox_id, kind_group)
    lock_global_ai_quota(session)
    now = database_clock(session)

    hourly_count = session.execute(
        select(func.count())
        .select_from(models.AiRun)
        .where(
            models.AiRun.sandbox_id == principal.sandbox_id,
            models.AiRun.kind.in_(group_kinds),
            models.AiRun.created_at >= now - timedelta(hours=1),
        )
    ).scalar_one()
    if hourly_count >= sandbox_hourly_limit:
        raise ApplicationError(
            429,
            "QUOTA_EXCEEDED",
            "Hourly AI analysis quota for this sandbox has been reached.",
        )

    global_count = session.execute(
        select(func.count())
        .select_from(models.AuditEvent)
        .where(
            models.AuditEvent.event_type == "AI_MODEL_REQUEST_RESERVED",
            models.AuditEvent.created_at >= now - timedelta(hours=24),
        )
    ).scalar_one()
    if global_count >= global_daily_limit:
        raise ApplicationError(
            429,
            "QUOTA_EXCEEDED",
            "Daily AI provider request quota has been reached.",
        )

    run = models.AiRun(
        sandbox_id=principal.sandbox_id,
        owner_actor_id=principal.actor_id,
        client_request_id=client_request_id,
        kind=kind,
        transfer_id=transfer_id,
        order_id=order_id,
        input_text=input_text,
        input_digest=input_digest,
        status="PENDING",
        output=initial_output,
        prompt_version=prompt_version,
    )
    session.add(run)
    session.flush()
    session.commit()
    session.refresh(run)
    return AdmittedRun(run=run, replayed=False)


@dataclass(frozen=True, slots=True)
class QuotaReservation:
    reserved: bool
    global_used: int
    global_remaining: int

    def __bool__(self) -> bool:
        return self.reserved


def reserve_model_request(
    session: Session,
    *,
    principal: Principal,
    run_id: UUID,
    kind: str,
    attempt: int,
    provider: str,
    model: str,
    global_daily_limit: int,
    statement_timeout_ms: int | None = None,
) -> QuotaReservation:
    """Reserve one deployment-wide provider request slot before outbound dispatch."""
    if statement_timeout_ms is not None:
        capped_ms = max(1, min(5_000, int(statement_timeout_ms)))
        session.execute(text(f"SET LOCAL lock_timeout = {capped_ms}"))
    lock_global_ai_quota(session)
    now = database_clock(session)
    global_count = session.execute(
        select(func.count())
        .select_from(models.AuditEvent)
        .where(
            models.AuditEvent.event_type == "AI_MODEL_REQUEST_RESERVED",
            models.AuditEvent.created_at >= now - timedelta(hours=24),
        )
    ).scalar_one()
    if global_count >= global_daily_limit:
        session.rollback()
        return QuotaReservation(reserved=False, global_used=global_count, global_remaining=0)

    next_used = global_count + 1
    global_remaining = max(0, global_daily_limit - next_used)
    append_audit(
        session,
        principal,
        "AI_MODEL_REQUEST_RESERVED",
        "AI_RUN",
        run_id,
        {
            "attempt": attempt,
            "kind": kind,
            "provider": provider,
            "model": model,
            "global_remaining": global_remaining,
        },
    )
    session.commit()
    return QuotaReservation(reserved=True, global_used=next_used, global_remaining=global_remaining)
