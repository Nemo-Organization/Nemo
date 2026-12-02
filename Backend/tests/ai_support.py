"""Shared deterministic test doubles and image builders for Task 9 AI/evidence tests."""

from __future__ import annotations

import io
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app import models
from app.main import create_app
from tests.conftest import API, guardian_test_settings
from tests.money_support import Customer, writes

ANALYSES = f"{API}/analyses"


def make_image_bytes(
    fmt: str = "PNG",
    *,
    size: tuple[int, int] = (32, 32),
    color: tuple[int, int, int] = (20, 40, 80),
) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format=fmt)
    return buf.getvalue()


@dataclass
class RecordedCall:
    system_prompt: str
    messages: list[dict[str, Any]]
    tool_names: list[str]
    remaining_seconds: float
    max_output_tokens: int


@dataclass
class ScriptedModel:
    """Deterministic ReasoningModel double for tests; never ships in production."""

    turns: list[Any]
    provider_name: str = "fake-provider"
    model_name: str = "fake-vision-v1"
    calls: list[RecordedCall] = field(default_factory=list)

    def next(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tool_schemas: list[Any],
        remaining_seconds: float,
        max_output_tokens: int,
    ) -> Any:
        self.calls.append(
            RecordedCall(
                system_prompt=system_prompt,
                messages=list(messages),
                tool_names=[schema.name for schema in tool_schemas],
                remaining_seconds=remaining_seconds,
                max_output_tokens=max_output_tokens,
            )
        )
        index = len(self.calls) - 1
        step = self.turns[index] if index < len(self.turns) else self.turns[-1]
        if callable(step):
            return step(self.calls[-1], index)
        if isinstance(step, Exception):
            raise step
        return step


def make_ai_app(
    *,
    reasoning_model: Any = None,
    ops_reasoning_model: Any = None,
    evidence_store: Any = None,
    ocr_extractor: Any = None,
    **setting_overrides: Any,
) -> FastAPI:
    """Create an isolated Guardian app with explicit test doubles injected via app.state."""
    settings = guardian_test_settings(**setting_overrides)
    app = create_app(settings)
    if reasoning_model is not None:
        app.state.reasoning_model = reasoning_model
        if ops_reasoning_model is None:
            app.state.ops_reasoning_model = None
    if ops_reasoning_model is not None:
        app.state.ops_reasoning_model = ops_reasoning_model
    if evidence_store is not None:
        app.state.evidence_store = evidence_store
    if ocr_extractor is not None:
        app.state.ocr_extractor = ocr_extractor
    return app


def post_analysis(
    customer: Customer,
    *,
    client_request_id: str | None = None,
    transfer_id: str | None = None,
    order_id: str | None = None,
    text: str | None = None,
    image: tuple[str, bytes, str] | None = None,
    headers: dict[str, str] | None = None,
):
    data: dict[str, str] = {"client_request_id": client_request_id or str(uuid.uuid4())}
    if transfer_id is not None:
        data["transfer_id"] = transfer_id
    if order_id is not None:
        data["order_id"] = order_id
    if text is not None:
        data["text"] = text
    files = {"image": image} if image is not None else None
    return customer.client.post(
        ANALYSES,
        data=data,
        files=files,
        headers=writes(customer.csrf) if headers is None else headers,
    )


def first_order(customer: Customer) -> dict[str, Any]:
    response = customer.client.get(f"{API}/orders")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert items, "expected at least one seeded order"
    return items[0]


def ai_run_row(pg_engine: Engine, run_id: str) -> models.AiRun:
    with Session(pg_engine) as db:
        row = db.get(models.AiRun, uuid.UUID(run_id))
        assert row is not None
        return row


def ai_audit_events(pg_engine: Engine, sandbox_id: uuid.UUID, event_type: str) -> list[Any]:
    with Session(pg_engine) as db:
        return list(
            db.scalars(
                select(models.AuditEvent)
                .where(
                    models.AuditEvent.sandbox_id == sandbox_id,
                    models.AuditEvent.event_type == event_type,
                )
                .order_by(models.AuditEvent.created_at)
            )
        )


def open_clients(app: FastAPI) -> Callable[[], TestClient]:
    """Simple TestClient factory for tests that construct their own app."""

    def factory() -> TestClient:
        return TestClient(app)

    return factory
