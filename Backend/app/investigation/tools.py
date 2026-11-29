"""Role-scoped read-only ToolGateway for bounded AI investigation.

The CUSTOMER registry exposes ONLY `get_customer_context` and never advertises operator tools.
Every tool query executes in a short-lived read-only DB session with server-resolved principal
scope and strict serialized-size bounds (6,000 UTF-8 bytes per call, 16,000 bytes total).
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import models
from app.api.schemas import InvestigationActivity, InvestigationSource
from app.investigation.schemas import (
    FactScalar,
    InvestigationContext,
    SourceRecord,
    ToolCallRequest,
    ToolReceipt,
    ToolSchema,
)

MAX_TOOL_RESULT_BYTES = 6_000
MAX_TOTAL_TOOL_BYTES = 16_000

KNOWN_ACTIVITY_TOOLS = frozenset(
    {
        "get_customer_context",
        "read_case",
        "search_related_reports",
        "lookup_reference",
        "get_batch_access_events",
    }
)

CUSTOMER_TOOL_SCHEMAS: list[ToolSchema] = [
    ToolSchema(
        name="get_customer_context",
        description=(
            "Read official verified facts for the customer's explicitly linked owned transfer, "
            "order, and approved refund (no arguments accepted)."
        ),
        input_schema={
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    )
]


def _utc(value: datetime | None) -> datetime | None:
    return None if value is None else value.astimezone(UTC)


def _utf8_size(payload: dict[str, Any]) -> int:
    return len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _record_activity(
    context: InvestigationContext,
    *,
    tool: str,
    status: str,
    summary: str,
) -> int:
    step = len(context.activity) + 1
    if tool in KNOWN_ACTIVITY_TOOLS and step <= 4:
        context.activity.append(
            InvestigationActivity(step=step, tool=tool, status=status, summary=summary[:240])
        )
    return step


class ToolGateway:
    """Executes allowlisted read-only tools for one investigation run."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def schemas_for(self, context: InvestigationContext) -> list[ToolSchema]:
        if context.principal.role == "CUSTOMER":
            return list(CUSTOMER_TOOL_SCHEMAS)
        if context.principal.role == "OPERATOR" and context.kind == "REPORT_GROUPING":
            from app.investigation.ops_tools import OPS_TOOL_SCHEMAS

            return list(OPS_TOOL_SCHEMAS)
        return []

    def execute(self, context: InvestigationContext, call: ToolCallRequest) -> ToolReceipt:
        allowed_names = {schema.name for schema in self.schemas_for(context)}
        if call.name not in allowed_names:
            summary = "Requested tool is not permitted for this role."
            step = _record_activity(context, tool=call.name, status="DENIED", summary=summary)
            if call.name not in KNOWN_ACTIVITY_TOOLS:
                context.citation_warnings.append("Ignored an unknown tool proposal.")
            return ToolReceipt(
                call_id=call.call_id,
                step=step,
                tool=call.name,
                status="DENIED",
                summary=summary,
                payload={"status": "DENIED", "message": summary},
            )

        if call.name == "get_customer_context":
            return self._get_customer_context(context, call)
        if context.principal.role == "OPERATOR" and context.kind == "REPORT_GROUPING":
            from app.investigation.ops_tools import execute_ops_tool

            return execute_ops_tool(self._session_factory, context, call)

        summary = "Requested tool is unavailable."
        step = _record_activity(context, tool=call.name, status="UNAVAILABLE", summary=summary)
        return ToolReceipt(
            call_id=call.call_id,
            step=step,
            tool=call.name,
            status="UNAVAILABLE",
            summary=summary,
            payload={"status": "UNAVAILABLE"},
        )

    def _get_customer_context(
        self, context: InvestigationContext, call: ToolCallRequest
    ) -> ToolReceipt:
        """Read ONLY the explicitly linked owned transfer/order/refund; ignore any model args."""
        remaining = context.deadline_monotonic - time.monotonic()
        if remaining <= 0:
            summary = "Tool query skipped because investigation deadline expired."
            step = _record_activity(context, tool=call.name, status="UNAVAILABLE", summary=summary)
            return ToolReceipt(
                call_id=call.call_id,
                step=step,
                tool=call.name,
                status="UNAVAILABLE",
                summary=summary,
                payload={"status": "UNAVAILABLE"},
            )
        sources: list[SourceRecord] = []
        payload: dict[str, Any] = {"transfer": None, "order": None, "refund": None}
        timeout_ms = min(5_000, max(1, int(remaining * 1000)))

        try:
            with self._session_factory() as db:
                db.execute(text("SET TRANSACTION READ ONLY"))
                db.execute(text(f"SET LOCAL statement_timeout = {timeout_ms}"))
                if context.linked_transfer_id is not None:
                    transfer_pair = db.execute(
                        select(models.Transfer, models.Account)
                        .join(
                            models.Account,
                            and_(
                                models.Account.sandbox_id == models.Transfer.sandbox_id,
                                models.Account.id == models.Transfer.sender_account_id,
                            ),
                        )
                        .where(
                            models.Transfer.sandbox_id == context.principal.sandbox_id,
                            models.Transfer.id == context.linked_transfer_id,
                            models.Account.owner_actor_id == context.principal.actor_id,
                        )
                    ).one_or_none()
                    if transfer_pair is not None:
                        transfer, _sender = transfer_pair
                        recipient = db.scalar(
                            select(models.Account).where(
                                models.Account.sandbox_id == context.principal.sandbox_id,
                                models.Account.id == transfer.recipient_account_id,
                            )
                        )
                        recipient_name = (
                            recipient.display_name if recipient is not None else "Unknown"
                        )
                        transfer_facts: dict[str, FactScalar] = {
                            "transfer_amount_vnd": transfer.amount_vnd,
                            "direction": "OUTGOING",
                            "recipient_display_name": recipient_name,
                            "status": transfer.status,
                        }
                        excerpt = (
                            f"transfer_amount_vnd={transfer.amount_vnd}; direction=OUTGOING; "
                            f"recipient_display_name={recipient_name}; status={transfer.status}"
                        )
                        src = SourceRecord(
                            source=InvestigationSource(
                                id="src_transfer",
                                kind="TRANSFER",
                                resource_id=transfer.id,
                                label="Linked outgoing transfer",
                                excerpt=excerpt[:1000],
                                observed_at=_utc(transfer.created_at),
                            ),
                            allowed_facts=transfer_facts,
                        )
                        sources.append(src)
                        payload["transfer"] = {"source_id": "src_transfer", **transfer_facts}

                if context.linked_order_id is not None:
                    order_pair = db.execute(
                        select(models.Order, models.Refund)
                        .outerjoin(
                            models.Refund,
                            and_(
                                models.Refund.sandbox_id == models.Order.sandbox_id,
                                models.Refund.order_id == models.Order.id,
                            ),
                        )
                        .where(
                            models.Order.sandbox_id == context.principal.sandbox_id,
                            models.Order.id == context.linked_order_id,
                            models.Order.customer_actor_id == context.principal.actor_id,
                        )
                    ).one_or_none()
                    if order_pair is not None:
                        order, refund = order_pair
                        order_facts: dict[str, FactScalar] = {
                            "order_reference": order.order_reference,
                            "merchant_name": order.merchant_name,
                            "original_amount_vnd": order.original_amount_vnd,
                            "return_fee_vnd": order.return_fee_vnd,
                            "fee_source": order.fee_source,
                        }
                        fee_text = (
                            "UNKNOWN" if order.return_fee_vnd is None else str(order.return_fee_vnd)
                        )
                        order_excerpt = (
                            f"order_reference={order.order_reference}; "
                            f"merchant_name={order.merchant_name}; "
                            f"original_amount_vnd={order.original_amount_vnd}; "
                            f"return_fee_vnd={fee_text}; "
                            f"fee_source={order.fee_source or 'UNKNOWN'}"
                        )
                        sources.append(
                            SourceRecord(
                                source=InvestigationSource(
                                    id="src_order",
                                    kind="ORDER",
                                    resource_id=order.id,
                                    label="Verified order record",
                                    excerpt=order_excerpt[:1000],
                                    observed_at=_utc(order.fee_verified_at),
                                ),
                                allowed_facts=order_facts,
                            )
                        )
                        payload["order"] = {"source_id": "src_order", **order_facts}

                        if refund is not None:
                            refund_facts: dict[str, FactScalar] = {
                                "refund_amount_vnd": refund.amount_vnd,
                                "refund_status": refund.status,
                            }
                            refund_excerpt = (
                                f"refund_amount_vnd={refund.amount_vnd}; "
                                f"refund_status={refund.status}"
                            )
                            sources.append(
                                SourceRecord(
                                    source=InvestigationSource(
                                        id="src_refund",
                                        kind="REFUND",
                                        resource_id=refund.id,
                                        label="Linked order refund",
                                        excerpt=refund_excerpt[:1000],
                                        observed_at=_utc(
                                            refund.settled_at or order.fee_verified_at
                                        ),
                                    ),
                                    allowed_facts=refund_facts,
                                )
                            )
                            payload["refund"] = {"source_id": "src_refund", **refund_facts}
        except SQLAlchemyError:
            summary = "Tool query was temporarily unavailable."
            step = _record_activity(context, tool=call.name, status="UNAVAILABLE", summary=summary)
            return ToolReceipt(
                call_id=call.call_id,
                step=step,
                tool=call.name,
                status="UNAVAILABLE",
                summary=summary,
                payload={"status": "UNAVAILABLE"},
            )

        result_bytes = _utf8_size(payload)
        if (
            result_bytes > MAX_TOOL_RESULT_BYTES
            or (context.total_tool_bytes + result_bytes) > MAX_TOTAL_TOOL_BYTES
        ):
            summary = "Tool output exceeded the permitted size bound."
            step = _record_activity(context, tool=call.name, status="UNAVAILABLE", summary=summary)
            return ToolReceipt(
                call_id=call.call_id,
                step=step,
                tool=call.name,
                status="UNAVAILABLE",
                summary=summary,
                payload={"status": "UNAVAILABLE", "message": summary},
            )

        context.total_tool_bytes += result_bytes
        for record in sources:
            context.source_catalog[record.source.id] = record

        if sources:
            labels = ", ".join(r.source.kind.lower() for r in sources)
            summary = f"Retrieved linked owned context ({labels})."
            status = "SUCCEEDED"
        else:
            summary = "No linked owned transfer or order was attached to this run."
            status = "NOT_FOUND"

        step = _record_activity(context, tool=call.name, status=status, summary=summary)
        return ToolReceipt(
            call_id=call.call_id,
            step=step,
            tool=call.name,
            status=status,
            summary=summary,
            payload=payload,
            sources=sources,
        )
