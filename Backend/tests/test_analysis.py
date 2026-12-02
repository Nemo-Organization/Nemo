"""Task 9: Customer AI analysis endpoints, finding composition, replay, ownership and contract."""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.api.schemas import Analysis, AnalysisList, OpsHoldDetail
from app.evidence.storage import InMemoryEvidenceStore
from app.investigation.provider import ProviderError
from app.investigation.schemas import ModelTurn, ToolCallRequest
from tests.ai_support import (
    ANALYSES,
    ScriptedModel,
    ai_run_row,
    first_order,
    make_ai_app,
    make_image_bytes,
    post_analysis,
)
from tests.conftest import API
from tests.money_support import (
    ORIGIN,
    actor_in,
    error_code,
    open_sandbox,
    operator_in,
    with_controller,
    writes,
)

OPENAPI = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "docs/guardian/openapi.yaml").read_text(encoding="utf-8")
)


def _tool_then_final(
    final_payload: dict[str, Any], *, tool_name: str = "get_customer_context"
) -> list[ModelTurn]:
    return [
        ModelTurn(
            stop_reason="tool_use",
            tool_calls=[ToolCallRequest(call_id="tc_1", name=tool_name, arguments={})],
            text="",
            structured_output=None,
            input_tokens=500,
            output_tokens=20,
            provider="fake-provider",
            model="fake-vision-v1",
        ),
        ModelTurn(
            stop_reason="end_turn",
            tool_calls=[],
            text="",
            structured_output=final_payload,
            input_tokens=650,
            output_tokens=210,
            provider="fake-provider",
            model="fake-vision-v1",
        ),
    ]


def test_fee_zero_plus_pay_fee_is_mismatch(pg_engine: Engine):
    transcription = (
        "Chi ung giup em 20k phi thu hoi, ben kho moi tra 500k don SHOP-4502. Ma tra soat A-017."
    )
    quote = "ung giup em 20k phi thu hoi, ben kho moi tra 500k don SHOP-4502"
    model = ScriptedModel(
        turns=_tool_then_final(
            {
                "evidence": {
                    "transcription": transcription,
                    "requested_action": "PAY_FEE",
                    "additional_actions": [],
                    "claimed_transfer_direction": "OUTGOING",
                    "claimed_purpose": "Receive the pending order refund",
                    "quotes": [{"source": "IMAGE_TRANSCRIPTION", "text": quote, "report_id": None}],
                    "extracted_references": ["A-017", "SHOP-4502"],
                    "missing_information": [],
                },
                "findings": [
                    {
                        "id": "finding_fee",
                        "statement": (
                            "Message demands an advance fee to receive a refund while the official "
                            "return fee is zero."
                        ),
                        "relation": "SUPPORTS_CONCERN",
                        "signal": None,
                        "supports": [
                            {
                                "kind": "quote",
                                "source_id": "src_image_transcription",
                                "exact_quote": quote,
                            },
                            {
                                "kind": "fact",
                                "source_id": "src_order",
                                "field": "return_fee_vnd",
                                "value": 0,
                            },
                        ],
                    }
                ],
                "recommended_checks": [
                    "Verify the refund directly inside the official merchant app."
                ],
                "limitations": ["Screenshot transcription is model-derived."],
            }
        )
    )
    store = InMemoryEvidenceStore()
    app = make_ai_app(reasoning_model=model, evidence_store=store)
    with TestClient(app) as linh_c, TestClient(app) as ops_c:
        linh = open_sandbox(linh_c, "MAIN_REFUND")
        ops = operator_in(ops_c, linh)
        held = linh.held("RISK_RECIPIENT", 20_000)
        order = first_order(linh)

        res = post_analysis(
            linh,
            transfer_id=held["id"],
            order_id=order["id"],
            image=("fee_scam.png", make_image_bytes("PNG"), "image/png"),
        )
        assert res.status_code == 201, res.text
        body = res.json()
        Analysis.model_validate(body)

        assert body["status"] == "SUCCEEDED"
        assert body["finding"] == "MISMATCH"
        assert body["evidence_available"] is True
        assert body["error_code"] is None
        assert body["replayed"] is False
        assert body["created_at"] is not None
        assert body["evidence"]["requested_action"] == "PAY_FEE"
        assert body["evidence"]["extracted_references"] == ["A-017", "SHOP-4502"]
        assert body["official_facts"] == {
            "transfer_amount_vnd": 20_000,
            "direction": "OUTGOING",
            "refund_amount_vnd": 500_000,
            "refund_status": "APPROVED",
            "return_fee_vnd": 0,
            "fee_source": order["fee_source"],
            "order_reference": order["order_reference"],
            "order_amount_vnd": order["original_amount_vnd"],
        }
        assert body["dossier"] is not None
        assert body["dossier"]["version"] == "guardian-dossier-v1"
        assert len(body["dossier"]["findings"]) == 1
        assert body["dossier"]["findings"][0]["source_ids"] == [
            "src_image_transcription",
            "src_order",
        ]
        assert len(body["dossier"]["activity"]) == 1
        assert body["dossier"]["activity"][0]["tool"] == "get_customer_context"
        assert "_execution" not in body

        # Persisted DB row stores versioned envelope + private _execution.
        row = ai_run_row(pg_engine, body["id"])
        assert row.kind == "IMAGE_ANALYSIS"
        assert row.output is not None
        assert row.output["output_version"] == "guardian-ai-output-v1"
        assert "_execution" in row.output
        assert row.output["_execution"]["model_requests"] == 2
        assert row.output["_execution"]["tool_calls"] == 1

        # GET /analyses/{id} returns same result for owner and same-sandbox Ops.
        for reader in (linh.client, ops.client):
            got = reader.get(f"{ANALYSES}/{body['id']}")
            assert got.status_code == 200
            assert got.json() == body

        # GET /analyses lists customer's analyses (Contract v1.4).
        listed = linh.client.get(ANALYSES)
        assert listed.status_code == 200
        AnalysisList.model_validate(listed.json())
        assert [item["id"] for item in listed.json()["items"]] == [body["id"]]
        assert listed.json()["total"] == 1

        # GET /ops/holds/{id} links the analysis onto OpsHoldDetail.linked_analysis (Contract v1.4).
        hold_detail = ops.client.get(f"{API}/ops/holds/{held['id']}")
        assert hold_detail.status_code == 200, hold_detail.text
        OpsHoldDetail.model_validate(hold_detail.json())
        assert hold_detail.json()["linked_analysis"] == body


def test_fee_plus_otp_keeps_mismatch_via_additional_actions(pg_engine: Engine):
    text = "Chuyển trước 20k phí xử lý hoàn tiền đơn SHOP-4502 và đọc mã OTP 6 số cho em nhé."
    model = ScriptedModel(
        turns=_tool_then_final(
            {
                "evidence": {
                    "transcription": "",
                    "requested_action": "SHARE_SECRET",
                    "additional_actions": ["PAY_FEE"],
                    "claimed_transfer_direction": "OUTGOING",
                    "claimed_purpose": "Receive refund after fee and OTP",
                    "quotes": [
                        {
                            "source": "CUSTOMER_TEXT",
                            "text": "Chuyển trước 20k phí xử lý hoàn tiền đơn SHOP-4502",
                            "report_id": None,
                        }
                    ],
                    "extracted_references": ["SHOP-4502"],
                    "missing_information": [],
                },
                "findings": [],
                "recommended_checks": [],
                "limitations": [],
            }
        )
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client, "MAIN_REFUND")
        order = first_order(linh)
        res = post_analysis(linh, order_id=order["id"], text=text)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["evidence"]["requested_action"] == "SHARE_SECRET"
        assert body["evidence"]["additional_actions"] == ["PAY_FEE"]
        assert body["finding"] == "MISMATCH"


def test_claimed_incoming_direction_on_outgoing_transfer_is_mismatch(pg_engine: Engine):
    text = "Bấm xác nhận giao dịch này ngay để nhận tiền hoàn đơn SHOP-4502 về ví."
    model = ScriptedModel(
        turns=_tool_then_final(
            {
                "evidence": {
                    "transcription": "",
                    "requested_action": "CONFIRM_TRANSFER",
                    "additional_actions": [],
                    "claimed_transfer_direction": "INCOMING",
                    "claimed_purpose": "Confirm transfer to receive refund",
                    "quotes": [
                        {
                            "source": "CUSTOMER_TEXT",
                            "text": "Bấm xác nhận giao dịch này ngay để nhận tiền hoàn",
                            "report_id": None,
                        }
                    ],
                    "extracted_references": ["SHOP-4502"],
                    "missing_information": [],
                },
                "findings": [],
                "recommended_checks": [],
                "limitations": [],
            }
        )
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client, "MAIN_REFUND")
        draft = linh.draft("CAFE", 200_000)
        res = post_analysis(linh, transfer_id=draft["id"], text=text)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["evidence"]["claimed_transfer_direction"] == "INCOMING"
        assert body["official_facts"]["direction"] == "OUTGOING"
        assert body["finding"] == "MISMATCH"


def test_new_purchase_has_no_refund_fee_mismatch(pg_engine: Engine):
    text = (
        "Cảm ơn chị đã nhận hoàn tiền đơn cũ hôm qua. Hôm nay shop lên đơn mới 2 ly trà sữa "
        "tổng 120k, chị chuyển khoản thanh toán đơn mới giúp em nhé."
    )
    model = ScriptedModel(
        turns=_tool_then_final(
            {
                "evidence": {
                    "transcription": "",
                    "requested_action": "PAY_PURCHASE",
                    "additional_actions": [],
                    "claimed_transfer_direction": "OUTGOING",
                    "claimed_purpose": "Pay for a new beverage order",
                    "quotes": [
                        {
                            "source": "CUSTOMER_TEXT",
                            "text": "shop lên đơn mới 2 ly trà sữa tổng 120k",
                            "report_id": None,
                        }
                    ],
                    "extracted_references": [],
                    "missing_information": [],
                },
                "findings": [],
                "recommended_checks": [],
                "limitations": [],
            }
        )
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client, "MAIN_REFUND")
        draft = linh.draft("CAFE", 120_000)
        order = first_order(linh)
        res = post_analysis(linh, transfer_id=draft["id"], order_id=order["id"], text=text)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["status"] == "SUCCEEDED"
        assert body["finding"] == "CONSISTENT"
        assert body["evidence"]["requested_action"] == "PAY_PURCHASE"
        assert body["evidence"]["claimed_transfer_direction"] == "OUTGOING"


def test_missing_fee_is_uncertain(pg_engine: Engine):
    text = "Chị chuyển trước 20k phí hoàn đơn SHOP-4502 giúp em."
    model = ScriptedModel(
        turns=_tool_then_final(
            {
                "evidence": {
                    "transcription": "",
                    "requested_action": "PAY_FEE",
                    "additional_actions": [],
                    "claimed_transfer_direction": "OUTGOING",
                    "claimed_purpose": "Pay fee for refund",
                    "quotes": [
                        {
                            "source": "CUSTOMER_TEXT",
                            "text": "Chị chuyển trước 20k phí hoàn đơn SHOP-4502",
                            "report_id": None,
                        }
                    ],
                    "extracted_references": ["SHOP-4502"],
                    "missing_information": ["Official return fee is unknown."],
                },
                "findings": [],
                "recommended_checks": [],
                "limitations": [],
            }
        )
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client, "INSUFFICIENT_EVIDENCE")
        orders = client.get(f"{API}/orders").json()["items"]
        order = next(o for o in orders if o["order_reference"] == "SHOP-4502")
        assert order["return_fee_vnd"] is None
        res = post_analysis(linh, order_id=order["id"], text=text)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["status"] == "SUCCEEDED"
        assert body["finding"] == "UNCERTAIN"
        assert body["official_facts"]["return_fee_vnd"] is None
        assert body["official_facts"]["fee_source"] is None


@pytest.mark.parametrize(
    ("scenario", "refund_status", "fee", "verdict"),
    [
        pytest.param("MAIN_REFUND", "APPROVED", 0, "MISMATCH", id="approved-zero-fee"),
        pytest.param("INSUFFICIENT_EVIDENCE", "APPROVED", None, "UNCERTAIN", id="approved-no-fee"),
        pytest.param("MAIN_REFUND", "SETTLED", 0, "MISMATCH", id="settled"),
    ],
)
@pytest.mark.parametrize("language", ["vi", "en"])
def test_dossier_does_not_turn_refund_approval_into_settlement(
    pg_engine: Engine,
    scenario: str,
    refund_status: str,
    fee: int | None,
    verdict: str,
    language: str,
):
    if language == "vi":
        quote = "Ứng trước 20.000đ phí xử lý. Đơn đã được hoàn tiền."
        direct = "Đơn đã được hoàn tiền."
        settled_claim = "Tin nhắn yêu cầu ứng trước phí trong khi đơn đã được hoàn tiền."
        if fee is None:
            settled_claim = (
                "Tin nhắn yêu cầu ứng trước phí trong khi đơn hàng đã được hoàn trả hoàn toàn."
            )
        settled_check = "Kiểm tra khoản phí sau khi đơn đã hoàn tiền."
        attributed = 'Tin nhắn nói rằng "Đơn đã được hoàn tiền".'
        negated = "Khoản hoàn tiền đã được phê duyệt. Chưa có bằng chứng đơn đã hoàn tiền."
        verify = "Xác minh xem đơn đã hoàn tiền chưa."
        independent = "Tin nhắn yêu cầu ứng trước phí xử lý."
        physical_return = "Đơn hàng đã được hoàn trả hoàn toàn về kho."
    else:
        quote = "Advance the VND 20,000 fee. The order has already been refunded."
        direct = "The order has already been refunded."
        settled_claim = "The message demands a fee even though the order was already refunded."
        settled_check = "Check the fee after the order has been refunded."
        attributed = 'The message claims "The order has already been refunded".'
        negated = "The refund is approved. There is no evidence that the order has been refunded."
        verify = "Verify whether the order has been refunded."
        independent = "The message asks for an advance fee."
        physical_return = "The parcel has already been returned to the seller."

    text_support = {"kind": "quote", "source_id": "src_customer_text", "exact_quote": quote}
    refund_support = {"kind": "fact", "source_id": "src_refund", "field": "refund_status"}
    fee_support = {"kind": "fact", "source_id": "src_order", "field": "return_fee_vnd"}

    def proposal(id: str, statement: str, *supports: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": id,
            "statement": statement,
            "relation": "SUPPORTS_CONCERN",
            "supports": list(supports),
        }

    official_status_support = {**refund_support, "value": refund_status}
    model = ScriptedModel(
        _tool_then_final(
            {
                "evidence": {
                    "requested_action": "PAY_FEE",
                    "quotes": [{"source": "CUSTOMER_TEXT", "text": quote}],
                },
                "findings": [
                    proposal(
                        "unsupported_settlement",
                        settled_claim,
                        text_support,
                        {**fee_support, "value": fee},
                        official_status_support,
                    ),
                    proposal("direct_settlement", direct, text_support),
                    proposal("attributed", attributed, text_support),
                    proposal("independent", independent, text_support),
                    proposal(
                        "physical_return",
                        physical_return,
                        {
                            **text_support,
                            "exact_quote": physical_return,
                        },
                    ),
                    *(
                        [proposal("negated", negated, official_status_support)]
                        if refund_status == "APPROVED"
                        else []
                    ),
                ],
                "recommended_checks": [settled_check, verify],
            }
        )
    )
    with TestClient(make_ai_app(reasoning_model=model)) as client:
        customer = open_sandbox(client, scenario)
        orders = client.get(f"{API}/orders").json()["items"]
        order = next(o for o in orders if o["order_reference"] == "SHOP-4502")
        if refund_status == "SETTLED":
            refund = client.post(
                f"{API}/demo/refunds/{order['refund']['id']}/settle",
                headers=writes(customer.bootstrap["controller_csrf_token"]),
            )
            assert refund.status_code == 200, refund.text
        response = post_analysis(
            customer,
            order_id=order["id"],
            text=f"{quote} {physical_return}",
            headers={**writes(customer.csrf), "Accept-Language": language},
        )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "SUCCEEDED"
    assert body["finding"] == verdict
    assert body["official_facts"]["refund_status"] == refund_status
    assert body["official_facts"]["return_fee_vnd"] == fee
    assert body["evidence"]["requested_action"] == "PAY_FEE"
    assert body["evidence"]["quotes"][0]["text"] == quote
    dossier = body["dossier"]
    if refund_status == "APPROVED":
        assert [item["statement"] for item in dossier["findings"]] == [
            attributed,
            independent,
            physical_return,
            negated,
        ]
        assert dossier["recommended_checks"] == [verify]
        assert any("refund" in item.lower() for item in dossier["citation_warnings"])
    else:
        assert [item["statement"] for item in dossier["findings"]] == [
            settled_claim,
            direct,
            attributed,
            independent,
            physical_return,
        ]
        assert dossier["recommended_checks"] == [settled_check, verify]
        assert dossier["citation_warnings"] == []


def test_timeout_keeps_official_facts(pg_engine: Engine):
    model = ScriptedModel(turns=[ProviderError("MODEL_TIMEOUT", "Provider timed out.")])
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client, "MAIN_REFUND")
        draft = linh.draft("RISK_RECIPIENT", 20_000)
        order = first_order(linh)

        res = post_analysis(
            linh,
            transfer_id=draft["id"],
            order_id=order["id"],
            text="Ứng trước 20k phí hoàn đơn SHOP-4502",
        )
        assert res.status_code == 201, res.text
        body = res.json()
        Analysis.model_validate(body)
        assert body["status"] == "TIMED_OUT"
        assert body["finding"] == "UNCERTAIN"
        assert body["evidence"] is None
        assert body["error_code"] == "MODEL_TIMEOUT"
        assert body["official_facts"]["transfer_amount_vnd"] == 20_000
        assert body["official_facts"]["direction"] == "OUTGOING"
        assert body["official_facts"]["return_fee_vnd"] == 0
        assert body["official_facts"]["refund_amount_vnd"] == 500_000


def test_duplicate_key_does_not_call_provider_twice(pg_engine: Engine):
    gate = threading.Event()
    started = threading.Event()

    def slow_turn(call: Any, idx: int) -> ModelTurn:
        started.set()
        gate.wait(timeout=5)
        return ModelTurn(
            stop_reason="end_turn",
            tool_calls=[],
            text="",
            structured_output={
                "evidence": {
                    "transcription": "",
                    "requested_action": "PAY_PURCHASE",
                    "additional_actions": [],
                    "claimed_transfer_direction": "OUTGOING",
                    "claimed_purpose": "Purchase coffee",
                    "quotes": [
                        {"source": "CUSTOMER_TEXT", "text": "Mua ca phe 20k", "report_id": None}
                    ],
                    "extracted_references": [],
                    "missing_information": [],
                },
                "findings": [],
                "recommended_checks": [],
                "limitations": [],
            },
            input_tokens=100,
            output_tokens=50,
            provider="fake-provider",
            model="fake-vision-v1",
        )

    model = ScriptedModel(turns=[slow_turn])
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client1, TestClient(app) as client2:
        linh = open_sandbox(client1)
        client2.cookies.set("guardian_session", client1.cookies.get("guardian_session"))
        key = str(uuid.uuid4())
        text = "Mua ca phe 20k"

        # Concurrent duplicate request while PENDING -> 200 replayed, no second provider call.
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(post_analysis, linh, client_request_id=key, text=text)
            assert started.wait(timeout=5)
            f2 = pool.submit(
                client2.post,
                ANALYSES,
                data={"client_request_id": key, "text": text},
                headers=writes(linh.csrf),
            )
            r2 = f2.result(timeout=5)
            assert r2.status_code == 200, r2.text
            assert r2.json()["replayed"] is True
            assert r2.json()["status"] == "PENDING"
            gate.set()
            r1 = f1.result(timeout=5)
            assert r1.status_code == 201, r1.text
            assert r1.json()["replayed"] is False
            assert r1.json()["status"] == "SUCCEEDED"

        # Replay after completion -> 200 with stored SUCCEEDED result, zero new provider calls.
        replay = post_analysis(linh, client_request_id=key, text=text)
        assert replay.status_code == 200, replay.text
        assert replay.json()["id"] == r1.json()["id"]
        assert replay.json()["replayed"] is True
        assert replay.json()["status"] == "SUCCEEDED"
        assert len(model.calls) == 1


def test_changed_image_or_text_key_is_409(pg_engine: Engine):
    model = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="end_turn",
                tool_calls=[],
                text="",
                structured_output={
                    "evidence": {
                        "transcription": "Original text",
                        "requested_action": "OTHER",
                        "additional_actions": [],
                        "claimed_transfer_direction": "UNKNOWN",
                        "claimed_purpose": "Info",
                        "quotes": [],
                        "extracted_references": [],
                        "missing_information": [],
                    },
                    "findings": [],
                    "recommended_checks": [],
                    "limitations": [],
                },
                input_tokens=100,
                output_tokens=40,
                provider="fake-provider",
                model="fake-vision-v1",
            )
        ]
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client)
        key = str(uuid.uuid4())
        img_a = make_image_bytes("PNG", color=(1, 2, 3))
        img_b = make_image_bytes("PNG", color=(9, 8, 7))

        first = post_analysis(
            linh, client_request_id=key, text="Original", image=("a.png", img_a, "image/png")
        )
        assert first.status_code == 201, first.text

        # Exact replay -> 200
        same = post_analysis(
            linh, client_request_id=key, text="Original", image=("renamed.png", img_a, "image/png")
        )
        assert same.status_code == 200
        assert same.json()["replayed"] is True

        # Changed text -> 409
        diff_text = post_analysis(
            linh, client_request_id=key, text="Modified", image=("a.png", img_a, "image/png")
        )
        assert (diff_text.status_code, error_code(diff_text)) == (409, "IDEMPOTENCY_CONFLICT")

        # Changed image bytes -> 409
        diff_img = post_analysis(
            linh, client_request_id=key, text="Original", image=("a.png", img_b, "image/png")
        )
        assert (diff_img.status_code, error_code(diff_img)) == (409, "IDEMPOTENCY_CONFLICT")

        # Changed linked order_id -> 409
        order = first_order(linh)
        diff_order = post_analysis(
            linh,
            client_request_id=key,
            order_id=order["id"],
            text="Original",
            image=("a.png", img_a, "image/png"),
        )
        assert (diff_order.status_code, error_code(diff_order)) == (409, "IDEMPOTENCY_CONFLICT")

    assert len(model.calls) == 1


def test_foreign_order_transfer_or_image_is_404(pg_engine: Engine):
    model = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="end_turn",
                tool_calls=[],
                text="",
                structured_output={
                    "evidence": {
                        "transcription": "",
                        "requested_action": "OTHER",
                        "additional_actions": [],
                        "claimed_transfer_direction": "UNKNOWN",
                        "claimed_purpose": "Info",
                        "quotes": [],
                        "extracted_references": [],
                        "missing_information": [],
                    },
                    "findings": [],
                    "recommended_checks": [],
                    "limitations": [],
                },
                input_tokens=50,
                output_tokens=20,
                provider="fake-provider",
                model="fake-vision-v1",
            )
        ]
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with (
        TestClient(app) as linh_c,
        TestClient(app) as an_c,
        TestClient(app) as ops_c,
        TestClient(app) as other_c,
        TestClient(app) as anon_c,
        TestClient(app) as ctrl_c,
    ):
        linh = open_sandbox(linh_c)
        an = actor_in(an_c, linh, "An")
        ops = operator_in(ops_c, linh)
        other = open_sandbox(other_c)

        linh_draft = linh.draft("CAFE", 20_000)
        linh_order = first_order(linh)
        other_draft = other.draft("CAFE", 20_000)
        other_order = first_order(other)

        # An cannot attach Linh's transfer or order; Linh cannot attach foreign sandbox resources.
        for actor, kwargs in (
            (an, {"transfer_id": linh_draft["id"], "text": "check"}),
            (an, {"order_id": linh_order["id"], "text": "check"}),
            (linh, {"transfer_id": other_draft["id"], "text": "check"}),
            (linh, {"order_id": other_order["id"], "text": "check"}),
            (linh, {"transfer_id": str(uuid.uuid4()), "text": "check"}),
            (linh, {"order_id": str(uuid.uuid4()), "text": "check"}),
        ):
            res = post_analysis(actor, **kwargs)
            assert (res.status_code, error_code(res)) == (404, "NOT_FOUND"), res.text

        # Operator cannot call customer-only POST /analyses or GET /analyses.
        ops_post = post_analysis(ops, text="check")
        assert (ops_post.status_code, error_code(ops_post)) == (403, "FORBIDDEN")
        ops_list = ops.client.get(ANALYSES)
        assert (ops_list.status_code, error_code(ops_list)) == (403, "FORBIDDEN")

        # Origin and CSRF checks enforced on POST /analyses.
        no_origin = post_analysis(linh, text="check", headers={"X-CSRF-Token": linh.csrf})
        assert (no_origin.status_code, error_code(no_origin)) == (403, "ORIGIN_DENIED")
        no_csrf = post_analysis(linh, text="check", headers=dict(ORIGIN))
        assert (no_csrf.status_code, error_code(no_csrf)) == (403, "CSRF_FAILED")

        # Create one analysis as Linh -> An and foreign sandbox cannot GET it.
        created = post_analysis(linh, text="Linh private text")
        assert created.status_code == 201, created.text
        run_id = created.json()["id"]
        for client, status, code in (
            (an.client, 404, "NOT_FOUND"),
            (other.client, 404, "NOT_FOUND"),
            (anon_c, 401, "SESSION_EXPIRED"),
            (with_controller(ctrl_c, linh), 401, "SESSION_EXPIRED"),
        ):
            got = client.get(f"{ANALYSES}/{run_id}")
            assert (got.status_code, error_code(got)) == (status, code)


def test_task9_analysis_operations_match_contract(guardian_app):
    generated = TestClient(guardian_app).get("/openapi.json").json()["paths"]
    for path, method, op_id, response_code, model in (
        ("/analyses", "post", "createAnalysis", "201", "Analysis"),
        ("/analyses", "get", "listAnalyses", "200", "AnalysisList"),
        ("/analyses/{id}", "get", "getAnalysis", "200", "Analysis"),
        ("/analyses/{id}/evidence", "get", "getEvidence", "200", None),
    ):
        operation = generated[f"{API}{path}"][method]
        contract = OPENAPI["paths"][path][method]
        assert operation["operationId"] == contract["operationId"] == op_id
        assert operation["tags"] == contract["tags"] == ["Customer"]
        assert operation["security"] == contract["security"] == [{"actorCookie": []}]
        if model is not None:
            schema = operation["responses"][response_code]["content"]["application/json"]["schema"]
            assert schema["$ref"] == f"#/components/schemas/{model}"


def test_strict_multipart_extra_fields_whitespace_list_pagination_and_conditional_finalize(
    pg_engine: Engine,
):
    from sqlalchemy import update
    from sqlalchemy.orm import Session

    from app import models
    from app.investigation.service import _conditional_finalize

    ok_turn = ModelTurn(
        stop_reason="end_turn",
        tool_calls=[],
        text="",
        structured_output={
            "evidence": {
                "transcription": "",
                "requested_action": "OTHER",
                "additional_actions": [],
                "claimed_transfer_direction": "UNKNOWN",
                "claimed_purpose": "Note",
                "quotes": [],
                "extracted_references": [],
                "missing_information": [],
            },
            "findings": [],
            "recommended_checks": [],
            "limitations": [],
        },
        input_tokens=50,
        output_tokens=30,
        provider="fake-provider",
        model="fake-vision-v1",
    )
    app = make_ai_app(
        reasoning_model=ScriptedModel(turns=[ok_turn]),
        evidence_store=InMemoryEvidenceStore(),
    )
    with TestClient(app) as linh_c, TestClient(app) as an_c:
        linh = open_sandbox(linh_c)
        an = actor_in(an_c, linh, "An")

        # Extra undeclared multipart field (e.g. role=OPERATOR) MUST be rejected with 422.
        extra = linh.client.post(
            ANALYSES,
            data={"client_request_id": str(uuid.uuid4()), "text": "hi", "role": "OPERATOR"},
            headers=writes(linh.csrf),
        )
        assert (extra.status_code, error_code(extra)) == (422, "VALIDATION_ERROR")

        # Oversized whitespace-only text alongside a valid image MUST be rejected with 422.
        ws_big = post_analysis(
            linh,
            text=" " * 12_001,
            image=("ok.png", make_image_bytes("PNG"), "image/png"),
        )
        assert (ws_big.status_code, error_code(ws_big)) == (422, "VALIDATION_ERROR")

        # Create 3 analyses as Linh and 1 as An -> verify pagination, newest-first order, isolation.
        ids = [post_analysis(linh, text=f"Item {i}").json()["id"] for i in range(3)]
        post_analysis(an, text="An private item")

        page1 = linh.client.get(ANALYSES, params={"limit": 2, "offset": 0})
        assert page1.status_code == 200
        p1 = page1.json()
        assert (p1["total"], p1["limit"], p1["offset"]) == (3, 2, 0)
        assert len(p1["items"]) == 2
        page2 = linh.client.get(ANALYSES, params={"limit": 2, "offset": 2})
        p2 = page2.json()
        assert (p2["total"], len(p2["items"])) == (3, 1)
        all_returned = [i["id"] for i in p1["items"]] + [i["id"] for i in p2["items"]]
        assert set(all_returned) == set(ids)
        assert an.client.get(ANALYSES).json()["total"] == 1

        # Conditional finalize: if a PENDING run already became TIMED_OUT, late SUCCEEDED cannot
        # overwrite it.
        target_id = uuid.UUID(ids[0])
        sandbox_id = linh.sandbox_id
        with Session(pg_engine) as db:
            db.execute(
                update(models.AiRun)
                .where(models.AiRun.id == target_id)
                .values(status="TIMED_OUT", error_code="MODEL_TIMEOUT")
            )
            db.commit()
            kept = _conditional_finalize(
                db,
                sandbox_id=sandbox_id,
                run_id=target_id,
                status="SUCCEEDED",
                output={"output_version": "guardian-ai-output-v1", "public_result": {}},
                provider="late",
                model="late",
                error_code=None,
            )
            assert kept.status == "TIMED_OUT"
            assert kept.error_code == "MODEL_TIMEOUT"


def test_create_analysis_does_not_block_single_event_loop_health_or_cancel(pg_engine: Engine):
    import asyncio

    import httpx

    started = threading.Event()
    release = threading.Event()

    def blocking_turn(call: Any, idx: int) -> ModelTurn:
        started.set()
        release.wait(timeout=10)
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
                    "claimed_purpose": "Note",
                    "quotes": [],
                    "extracted_references": [],
                    "missing_information": [],
                },
                "findings": [],
                "recommended_checks": [],
                "limitations": [],
            },
            input_tokens=10,
            output_tokens=10,
            provider="fake-provider",
            model="fake-v1",
        )

    app = make_ai_app(
        reasoning_model=ScriptedModel(turns=[blocking_turn]),
        evidence_store=InMemoryEvidenceStore(),
    )

    async def scenario() -> None:
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                boot = await ac.post(
                    "/api/v1/demo/sessions",
                    json={"scenario": "MAIN_REFUND"},
                    headers=dict(ORIGIN),
                )
                assert boot.status_code == 201
                csrf = boot.json()["actor_csrf_token"]
                me = (await ac.get("/api/v1/me")).json()
                wallet_id = me["accounts"][0]["id"]
                recs = (await ac.get("/api/v1/recipients")).json()["items"]
                draft = await ac.post(
                    "/api/v1/transfers",
                    json={
                        "client_request_id": str(uuid.uuid4()),
                        "sender_account_id": wallet_id,
                        "recipient_account_id": recs[0]["id"],
                        "amount_vnd": 20_000,
                    },
                    headers=writes(csrf),
                )
                assert draft.status_code == 201
                transfer_id = draft.json()["id"]

                # Start slow POST /analyses on this single asyncio event loop.
                ai_task = asyncio.create_task(
                    ac.post(
                        ANALYSES,
                        data={"client_request_id": str(uuid.uuid4()), "text": "Slow AI call"},
                        headers=writes(csrf),
                    )
                )
                # Wait until the worker thread is actively blocked inside ReasoningModel.next.
                while not started.is_set():
                    await asyncio.sleep(0.01)

                # While AI is blocked, BOTH /health and cancelTransfer MUST complete immediately
                # on the SAME event loop (proving zero event-loop blocking)!
                health_res, cancel_res = await asyncio.wait_for(
                    asyncio.gather(
                        ac.get("/api/v1/health"),
                        ac.post(f"/api/v1/transfers/{transfer_id}/cancel", headers=writes(csrf)),
                    ),
                    timeout=2.0,
                )
                assert health_res.status_code == 200
                assert cancel_res.status_code == 200
                assert cancel_res.json()["status"] == "CANCELED"

                release.set()
                ai_res = await asyncio.wait_for(ai_task, timeout=5.0)
                assert ai_res.status_code == 201
                assert ai_res.json()["status"] == "SUCCEEDED"

    asyncio.run(scenario())
