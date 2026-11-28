"""Task 9: Dossier quote/fact validation, Contract 1.2 signal gates, and receipt integrity."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.evidence.storage import InMemoryEvidenceStore
from app.investigation.schemas import ModelTurn, ToolCallRequest
from tests.ai_support import (
    ScriptedModel,
    ai_run_row,
    first_order,
    make_ai_app,
    post_analysis,
)
from tests.money_support import open_sandbox


def test_dossier_drops_unsupported_sources_and_quotes(pg_engine: Engine):
    text = "Chị ứng trước 20k phí hoàn tiền đơn SHOP-4502 vào tài khoản cá nhân này nha."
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
            ModelTurn(
                stop_reason="end_turn",
                tool_calls=[],
                text="",
                structured_output={
                    "evidence": {
                        "transcription": "",
                        "requested_action": "PAY_FEE",
                        "additional_actions": [],
                        "claimed_transfer_direction": "OUTGOING",
                        "claimed_purpose": "Receive refund",
                        "quotes": [
                            {
                                "source": "CUSTOMER_TEXT",
                                "text": "FABRICATED QUOTE NOT IN MESSAGE",
                                "report_id": None,
                            }
                        ],
                        # SHOP-4502 is in text; B-999 is hallucinated and must be stripped!
                        "extracted_references": ["SHOP-4502", "B-999"],
                        "missing_information": [],
                    },
                    "findings": [
                        # 1) Invented foreign source_id -> must be dropped
                        {
                            "id": "f_invented_src",
                            "statement": "Cites foreign source",
                            "relation": "SUPPORTS_CONCERN",
                            "signal": None,
                            "supports": [
                                {
                                    "kind": "quote",
                                    "source_id": "src_foreign_999",
                                    "exact_quote": "Chị ứng trước 20k",
                                }
                            ],
                        },
                        # 2) Mismatched FactSupport (claims 50000 when official is 0) -> dropped
                        {
                            "id": "f_wrong_fact",
                            "statement": "Wrong official fee",
                            "relation": "COUNTERS_CONCERN",
                            "signal": None,
                            "supports": [
                                {
                                    "kind": "fact",
                                    "source_id": "src_order",
                                    "field": "return_fee_vnd",
                                    "value": 50_000,
                                }
                            ],
                        },
                        # 3) PAYEE_DIFFERS_FROM_SENDER missing recipient_display_name -> dropped
                        {
                            "id": "f_missing_payee_fact",
                            "statement": "Payee differs from sender",
                            "relation": "SUPPORTS_CONCERN",
                            "signal": "PAYEE_DIFFERS_FROM_SENDER",
                            "supports": [
                                {
                                    "kind": "quote",
                                    "source_id": "src_customer_text",
                                    "exact_quote": "vào tài khoản cá nhân này",
                                }
                            ],
                        },
                        # 4) Valid signal with literal quote -> RETAINED
                        {
                            "id": "f_valid_order_ref",
                            "statement": "Message cites order number SHOP-4502.",
                            "relation": "UNRESOLVED",
                            "signal": "USES_ORDER_DETAILS",
                            "supports": [
                                {
                                    "kind": "quote",
                                    "source_id": "src_customer_text",
                                    "exact_quote": "đơn SHOP-4502",
                                }
                            ],
                        },
                    ],
                    "recommended_checks": ["Check in official app."],
                    "limitations": [],
                },
                input_tokens=200,
                output_tokens=180,
                provider="fake-provider",
                model="fake-vision-v1",
            ),
        ]
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client, "MAIN_REFUND")
        draft = linh.draft("RISK_RECIPIENT", 20_000)
        order = first_order(linh)

        res = post_analysis(linh, transfer_id=draft["id"], order_id=order["id"], text=text)
        assert res.status_code == 201, res.text
        body = res.json()

        # Because the only evidence quote was fabricated and dropped, finding MUST stay UNCERTAIN!
        assert body["status"] == "SUCCEEDED"
        assert body["finding"] == "UNCERTAIN"
        assert body["evidence"]["quotes"] == []
        assert body["evidence"]["extracted_references"] == ["SHOP-4502"]

        dossier = body["dossier"]
        assert [f["id"] for f in dossier["findings"]] == ["f_valid_order_ref"]
        assert dossier["findings"][0]["signal"] == "USES_ORDER_DETAILS"
        assert dossier["findings"][0]["source_ids"] == ["src_customer_text"]
        assert len(dossier["citation_warnings"]) >= 3


def test_activity_is_server_receipts_not_model_claims(pg_engine: Engine):
    text = "Chị chuyển 20k mua cà phê nhé."
    # Model does NOT call any tool, yet tries to sneak fake activity / _execution fields into JSON.
    model = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="end_turn",
                tool_calls=[],
                text="",
                structured_output={
                    "evidence": {
                        "transcription": "",
                        "requested_action": "PAY_PURCHASE",
                        "additional_actions": [],
                        "claimed_transfer_direction": "OUTGOING",
                        "claimed_purpose": "Buy coffee",
                        "quotes": [
                            {
                                "source": "CUSTOMER_TEXT",
                                "text": "Chị chuyển 20k mua cà phê",
                            }
                        ],
                        "extracted_references": [],
                        "missing_information": [],
                    },
                    "findings": [],
                    "activity": [
                        {
                            "step": 1,
                            "tool": "lookup_reference",
                            "status": "SUCCEEDED",
                            "summary": "Fabricated tool claim",
                        }
                    ],
                    "_execution": {"model_requests": 99, "raw_cot": "secret"},
                    "recommended_checks": [],
                    "limitations": [],
                },
                input_tokens=90,
                output_tokens=60,
                provider="fake-provider",
                model="fake-vision-v1",
            )
        ]
    )
    app = make_ai_app(reasoning_model=model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app) as client:
        linh = open_sandbox(client)
        res = post_analysis(linh, text=text)
        assert res.status_code == 201, res.text
        body = res.json()

        # No tool was executed by server -> activity MUST be empty despite model's fake claim.
        assert body["dossier"]["activity"] == []
        # Omitted report_id in model quote projects strictly as null publicly.
        assert body["evidence"]["quotes"][0]["report_id"] is None
        # Internal execution metadata stays in DB _execution and is never projected publicly.
        assert "_execution" not in body
        assert "_execution" not in body["dossier"]
        row = ai_run_row(pg_engine, body["id"])
        assert row.output["_execution"]["model_requests"] == 1
        assert row.output["_execution"]["tool_calls"] == 0


def test_contract_1_2_signal_independence_action_precedence_and_payee_signal(pg_engine: Engine):
    # 1) PAY_PURCHASE + message-level signal (URGENCY_PRESSURE with SUPPORTS_CONCERN) MUST stay
    #    CONSISTENT (signals never change the composed finding).
    # 2) PAYEE_DIFFERS_FROM_SENDER WITH literal quote + recipient_display_name FactSupport IS kept.
    text_legit = "Gấp nha chị! Chuyển 20k mua ly trà sữa vào tài khoản của em trước 5h."
    model_sig = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="tool_use",
                tool_calls=[
                    ToolCallRequest(call_id="tc1", name="get_customer_context", arguments={})
                ],
                text="",
                structured_output=None,
                input_tokens=80,
                output_tokens=20,
                provider="fake-provider",
                model="fake-vision-v1",
            ),
            lambda call, idx: ModelTurn(
                stop_reason="end_turn",
                tool_calls=[],
                text="",
                structured_output={
                    "evidence": {
                        "transcription": "",
                        "requested_action": "PAY_PURCHASE",
                        "additional_actions": [],
                        "claimed_transfer_direction": "OUTGOING",
                        "claimed_purpose": "Buy milk tea",
                        "quotes": [{"source": "CUSTOMER_TEXT", "text": "mua ly trà sữa"}],
                        "extracted_references": [],
                        "missing_information": [],
                    },
                    "findings": [
                        {
                            "id": "f_urgency",
                            "statement": "Message uses urgency wording.",
                            "relation": "SUPPORTS_CONCERN",
                            "signal": "URGENCY_PRESSURE",
                            "supports": [
                                {
                                    "kind": "quote",
                                    "source_id": "src_customer_text",
                                    "exact_quote": "Gấp nha chị!",
                                }
                            ],
                        },
                        {
                            "id": "f_payee",
                            "statement": "Recipient name differs from shop label.",
                            "relation": "SUPPORTS_CONCERN",
                            "signal": "PAYEE_DIFFERS_FROM_SENDER",
                            "supports": [
                                {
                                    "kind": "quote",
                                    "source_id": "src_customer_text",
                                    "exact_quote": "tài khoản của em",
                                },
                                {
                                    "kind": "fact",
                                    "source_id": "src_transfer",
                                    "field": "recipient_display_name",
                                    "value": call.messages[-1]["content"][0]["payload"]["transfer"][
                                        "recipient_display_name"
                                    ],
                                },
                            ],
                        },
                    ],
                    "recommended_checks": [],
                    "limitations": [],
                },
                input_tokens=120,
                output_tokens=110,
                provider="fake-provider",
                model="fake-vision-v1",
            ),
        ]
    )
    app_sig = make_ai_app(reasoning_model=model_sig, evidence_store=InMemoryEvidenceStore())
    with TestClient(app_sig) as client:
        linh = open_sandbox(client)
        draft = linh.draft("CAFE", 20_000)
        res = post_analysis(linh, transfer_id=draft["id"], text=text_legit)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["finding"] == "CONSISTENT"
        signals = [f["signal"] for f in body["dossier"]["findings"]]
        assert signals == ["URGENCY_PRESSURE", "PAYEE_DIFFERS_FROM_SENDER"]

    # 3) Misordered 5 distinct actions MUST normalize to SHARE_SECRET and cap additional_actions
    #    at 3 in Contract 1.2 precedence order without crashing ModelEvidence validation!
    model_phish = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="end_turn",
                tool_calls=[],
                text="",
                structured_output={
                    "evidence": {
                        "transcription": "",
                        "requested_action": "PAY_PURCHASE",
                        "additional_actions": [
                            "CONFIRM_TRANSFER",
                            "SHARE_SECRET",
                            "PAY_FEE",
                            "CONFIRM_LOGIN",
                        ],
                        "claimed_transfer_direction": "OUTGOING",
                        "claimed_purpose": "Purchase plus OTP and fee",
                        "quotes": [{"source": "CUSTOMER_TEXT", "text": "đọc mã OTP 6 số"}],
                        "extracted_references": [],
                        "missing_information": [],
                    },
                    "findings": [],
                    "recommended_checks": [],
                    "limitations": [],
                },
                input_tokens=80,
                output_tokens=60,
                provider="fake-provider",
                model="fake-vision-v1",
            )
        ]
    )
    app_phish = make_ai_app(reasoning_model=model_phish, evidence_store=InMemoryEvidenceStore())
    with TestClient(app_phish) as client:
        linh = open_sandbox(client)
        res = post_analysis(linh, text="Chị mua đơn 20k và đọc mã OTP 6 số giúp em.")
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["evidence"]["requested_action"] == "SHARE_SECRET"
        assert body["evidence"]["additional_actions"] == [
            "CONFIRM_LOGIN",
            "PAY_FEE",
            "CONFIRM_TRANSFER",
        ]
        assert body["finding"] == "UNCERTAIN"
