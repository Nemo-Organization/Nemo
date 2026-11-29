"""Append-only audit events for state changes. The helper only adds rows and never commits.

`append_audit` derives the actor from the server-resolved principal: a customer or operator
Principal records its role and actor ID, the demo controller records DEMO_CONTROL, and server-side
reconciliation records SYSTEM; the latter two have no actor ID. The request ID always comes from
the principal, so every event correlates with the request that caused it.

Details are sanitized before persistence: keys that look like credentials are dropped, UUIDs and
timestamps become strings, text is truncated, and any other value type is a programming error.
"""

import math
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.api import schemas as dto
from app.api.pagination import PageParams
from app.auth.principal import DemoPrincipal, Principal, SystemPrincipal

AuditPrincipal = Principal | DemoPrincipal | SystemPrincipal

MAX_TEXT_LENGTH = 500
_SECRET_MARKERS = (
    "token",
    "csrf",
    "secret",
    "password",
    "cookie",
    "authorization",
    "api_key",
    "access_key",
    "credential",
)


def _is_secret_key(key: str) -> bool:
    lowered = key.lower()
    return any(marker in lowered for marker in _SECRET_MARKERS)


def sanitize_details(value: Any) -> Any:
    """A JSON-safe copy of `value` without credential-like keys."""
    if value is None or isinstance(value, bool | int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Audit details cannot contain non-finite numbers.")
        return value
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else str(value)
    if isinstance(value, str):
        return value[:MAX_TEXT_LENGTH]
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("Audit timestamps must be timezone-aware.")
        return value.astimezone(UTC).isoformat()
    if isinstance(value, Mapping):
        return {
            str(key): sanitize_details(item)
            for key, item in value.items()
            if not _is_secret_key(str(key))
        }
    if isinstance(value, list | tuple):
        return [sanitize_details(item) for item in value]
    raise TypeError(f"Unsupported audit detail type: {type(value).__name__}")


def append_audit(
    session: Session,
    principal: AuditPrincipal,
    event_type: str,
    target_type: str,
    target_id: UUID | None,
    details: Mapping[str, Any],
) -> None:
    if isinstance(principal, Principal):
        actor_kind, actor_id = principal.role, principal.actor_id
    elif isinstance(principal, DemoPrincipal):
        actor_kind, actor_id = "DEMO_CONTROL", None
    else:
        actor_kind, actor_id = "SYSTEM", None
    session.add(
        models.AuditEvent(
            sandbox_id=principal.sandbox_id,
            actor_id=actor_id,
            actor_kind=actor_kind,
            event_type=event_type,
            target_type=target_type,
            target_id=target_id,
            request_id=principal.request_id,
            details=sanitize_details(dict(details)),
        )
    )


_SUMMARIES = {
    "REPORT_CREATED": "Customer report submitted for review.",
    "REPORT_REVIEWED": "Operator recorded a report review.",
    "RESTRICTION_CREATED": "Operator created a reviewed recipient restriction.",
    "RESTRICTION_REVOKED": "Operator revoked a recipient restriction.",
    "NOTICES_PUBLISHED": "Operator published precautionary batch notices.",
    "NOTICE_READ": "Customer read a safety notice.",
    "TRANSFER_SUCCEEDED": "Transfer posted to the synthetic ledger.",
    "TRANSFER_HELD": "Transfer held for recipient review.",
    "TRANSFER_CANCELED": "Customer canceled a transfer.",
    "TRANSFER_APPROVED": "Operator cleared a hold for customer reconfirmation.",
    "TRANSFER_REJECTED": "Operator rejected a held transfer.",
    "TRANSFER_EXPIRED": "Transfer expired and its reservation was released.",
    "REFUND_SETTLED": "Demo controller settled an approved refund.",
    "JUDGE_REFUND_SETTLED": "Operator settled an approved synthetic refund.",
    "AI_MODEL_REQUEST_RESERVED": "A bounded AI provider request was reserved.",
    "AI_RUNS_TIMED_OUT": "Maintenance timed out abandoned pending AI runs.",
    "SANDBOX_CLEANUP_FAILED": (
        "Maintenance retained an expired sandbox after a storage delete failure."
    ),
}


def list_audit(session: Session, principal: Principal, page: PageParams) -> dto.AuditEventList:
    scope = models.AuditEvent.sandbox_id == principal.sandbox_id
    total = session.scalar(select(func.count()).select_from(models.AuditEvent).where(scope))
    rows = session.scalars(
        select(models.AuditEvent)
        .where(scope)
        .order_by(models.AuditEvent.created_at.desc(), models.AuditEvent.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    # Free-form reasons and arbitrary JSON never enter the public audit summary.
    items = [
        dto.AuditEvent(
            id=r.id,
            actor_id=r.actor_id,
            actor_kind=r.actor_kind,
            event_type=r.event_type,
            target_type=r.target_type,
            target_id=r.target_id,
            created_at=r.created_at,
            summary=_SUMMARIES.get(r.event_type, "Recorded sandbox operation."),
        )
        for r in rows
    ]
    return dto.AuditEventList(items=items, total=total, limit=page.limit, offset=page.offset)
