"""Task 9: AI hourly/global quotas, concurrency races, audit reservations, and outage isolation."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app import models
from app.evidence.storage import InMemoryEvidenceStore
from app.investigation.provider import ProviderError
from app.investigation.schemas import ModelTurn, ToolCallRequest
from tests.ai_support import (
    ScriptedModel,
    ai_audit_events,
    make_ai_app,
    post_analysis,
)
from tests.money_support import assert_sanitized, error_code, money, open_sandbox, writes


def _ok_turn() -> ModelTurn:
    return ModelTurn(
        stop_reason="end_turn",
        tool_calls=[],
        text="",
        structured_output={
            "evidence": {
                "transcription": "",
                "requested_action": "OTHER",
                "additional_actions": [],
                "claimed_transfer_direction": "UNKNOWN",
                "claimed_purpose": "General note",
                "quotes": [],
                "extracted_references": [],
                "missing_information": [],
            },
            "findings": [],
            "recommended_checks": [],
            "limitations": [],
        },
        input_tokens=80,
        output_tokens=40,
        provider="fake-provider",
        model="fake-vision-v1",
    )


def _global_reservation_count(pg_engine: Engine) -> int:
    with Session(pg_engine) as session:
        return int(
            session.scalar(
                select(func.count(models.AuditEvent.id)).where(
                    models.AuditEvent.event_type == "AI_MODEL_REQUEST_RESERVED"
                )
            )
            or 0
        )


def test_quota_race_and_model_outage_do_not_block_cancel(pg_engine: Engine):
    # Hourly sandbox limit = 2 logical runs; global daily limit = +3 outbound model requests.
    baseline = _global_reservation_count(pg_engine)
    model = ScriptedModel(turns=[_ok_turn()])
    app = make_ai_app(
        reasoning_model=model,
        evidence_store=InMemoryEvidenceStore(),
        ai_sandbox_hourly_limit=2,
        ai_daily_global_limit=baseline + 3,
    )
    with TestClient(app) as client1, TestClient(app) as client2:
        linh = open_sandbox(client1)
        held = linh.held("RISK_RECIPIENT", 20_000)

        # Fire 4 concurrent distinct analyses in the same sandbox -> 2 admitted, 2 get 429.
        keys = [str(uuid.uuid4()) for _ in range(4)]

        def fire(k: str):
            c = TestClient(app)
            c.cookies.set("guardian_session", client1.cookies.get("guardian_session"))
            try:
                return c.post(
                    "/api/v1/analyses",
                    data={"client_request_id": k, "text": f"Check {k}"},
                    headers=writes(linh.csrf),
                )
            finally:
                c.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(fire, keys))

        statuses = sorted(r.status_code for r in responses)
        assert statuses == [201, 201, 429, 429], [r.text for r in responses]
        for rejected in [r for r in responses if r.status_code == 429]:
            assert error_code(rejected) == "QUOTA_EXCEEDED"

        # Replaying an admitted key succeeds (200) and consumes no quota or model call.
        admitted_key = next(k for k, r in zip(keys, responses, strict=True) if r.status_code == 201)
        before_calls = len(model.calls)
        replay = post_analysis(linh, client_request_id=admitted_key, text=f"Check {admitted_key}")
        assert replay.status_code == 200 and replay.json()["replayed"] is True
        assert len(model.calls) == before_calls

        # Each outbound model request appended a sanitized AI_MODEL_REQUEST_RESERVED audit row.
        reservations = ai_audit_events(pg_engine, linh.sandbox_id, "AI_MODEL_REQUEST_RESERVED")
        assert len(reservations) == 2
        for event in reservations:
            assert_sanitized(event, linh.csrf)

        # Another sandbox consumes the 3rd (last) global slot -> next call gets 429 globally.
        other = open_sandbox(client2)
        third = post_analysis(other, text="Third global call")
        assert third.status_code == 201, third.text
        fourth = post_analysis(other, text="Fourth global call blocked")
        assert (fourth.status_code, error_code(fourth)) == (429, "QUOTA_EXCEEDED")

        # Money operations (cancelTransfer) stay available while AI quota is exhausted.
        canceled = linh.cancel(held["id"])
        assert canceled.status_code == 200 and canceled.json()["status"] == "CANCELED"
        assert money(linh.wallet()) == (10_000_000, 0, 10_000_000)

    # Also prove provider outage never blocks transfer cancel/confirm.
    outage_app = make_ai_app(
        reasoning_model=ScriptedModel(
            turns=[ProviderError("MODEL_UNAVAILABLE", "Upstream 503 outage")]
        ),
        evidence_store=InMemoryEvidenceStore(),
    )
    with TestClient(outage_app) as client:
        linh = open_sandbox(client)
        held = linh.held("RISK_RECIPIENT", 20_000)
        failed = post_analysis(linh, transfer_id=held["id"], text="Check during outage")
        assert failed.status_code == 201
        assert failed.json()["status"] == "FAILED"
        assert failed.json()["error_code"] == "MODEL_UNAVAILABLE"
        assert linh.cancel(held["id"]).json()["status"] == "CANCELED"


def test_global_quota_exhaustion_mid_run_finalizes_failed_without_extra_dispatch(
    pg_engine: Engine,
):
    # Global limit = +1 outbound request, but model tries 2 turns (tool call + final).
    # Turn 1 reserves the 1st slot; Turn 2 hits exhaustion -> FAILED/QUOTA_EXCEEDED, 1 call.
    baseline = _global_reservation_count(pg_engine)
    model = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="tool_use",
                tool_calls=[
                    ToolCallRequest(call_id="tc1", name="get_customer_context", arguments={})
                ],
                text="",
                structured_output=None,
                input_tokens=100,
                output_tokens=20,
                provider="fake-provider",
                model="fake-vision-v1",
            ),
            _ok_turn(),
        ]
    )
    app = make_ai_app(
        reasoning_model=model,
        evidence_store=InMemoryEvidenceStore(),
        ai_daily_global_limit=baseline + 1,
    )
    with TestClient(app) as client:
        linh = open_sandbox(client)
        res = post_analysis(linh, text="Needs two turns")
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["status"] == "FAILED"
        assert body["finding"] == "UNCERTAIN"
        assert body["error_code"] == "QUOTA_EXCEEDED"
        assert len(model.calls) == 1


def test_unconfigured_provider_fails_explicitly_without_fabricated_verdict(pg_engine: Engine):
    # No reasoning_model injected and no ai_provider configured -> explicit MODEL_UNAVAILABLE,
    # and MUST consume zero global daily quota / write zero AI_MODEL_REQUEST_RESERVED rows!
    baseline = _global_reservation_count(pg_engine)
    app = make_ai_app(evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client)
        res = post_analysis(linh, text="Chị ứng giúp em 20k phí hoàn tiền đơn SHOP-4502")
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["status"] == "FAILED"
        assert body["finding"] == "UNCERTAIN"
        assert body["error_code"] == "MODEL_UNAVAILABLE"
        assert body["evidence"] is None
    assert _global_reservation_count(pg_engine) == baseline


def test_advisory_gate_duplicate_key_admission_race(pg_engine: Engine):
    # Force two requests with the EXACT same client_request_id to overlap on the idempotency
    # advisory lock BEFORE either inserts PENDING -> 1 created (201), 1 replayed (200), 1 call.
    from app.investigation.quotas import AI_IDEMPOTENCY_NAMESPACE, _advisory_key
    from tests.race_support import advisory_gate, race

    model = ScriptedModel(turns=[_ok_turn()])
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as c1, TestClient(app) as c2:
        linh = open_sandbox(c1)
        c2.cookies.set("guardian_session", c1.cookies.get("guardian_session"))
        req_uuid = uuid.uuid4()
        req_id = str(req_uuid)
        lock_key = _advisory_key(
            AI_IDEMPOTENCY_NAMESPACE,
            linh.sandbox_id.bytes,
            uuid.UUID(linh.actor_id("Linh")).bytes,
            req_uuid.bytes,
        )

        def send_with(client: TestClient):
            return client.post(
                "/api/v1/analyses",
                data={"client_request_id": req_id, "text": "Contended idempotency"},
                headers=writes(linh.csrf),
            )

        responses = race(
            pg_engine,
            advisory_gate(pg_engine, lock_key),
            [lambda: send_with(c1), lambda: send_with(c2)],
        )
        assert sorted(r.status_code for r in responses) == [200, 201], [r.text for r in responses]
        assert len({r.json()["id"] for r in responses}) == 1
        assert len(model.calls) == 1
