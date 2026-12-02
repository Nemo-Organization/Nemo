from uuid import UUID

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app import models
from tests.ai_support import post_analysis
from tests.money_support import open_sandbox, operator_in
from tests.report_support import OPS_REPORTS, report_body, submit


def traced(browser, narrative="Synthetic forwarded reference A-017."):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    report = submit(customer, report_body(customer, narrative=narrative))
    assert report.status_code == 201, report.text
    return customer, ops, report.json()


def test_a017_matches_batch_and_real_read(browser, pg_engine):
    customer, ops, report = traced(browser)
    response = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace")
    assert response.status_code == 200, response.text
    trace = response.json()
    assert trace["status"] == "MATCHED_SCOPE"
    assert trace["candidate_customer_count"] == 3
    assert [r["code"] for r in trace["references"]] == ["A-017"]
    batch_id = trace["references"][0]["batch_id"]
    assert trace["references"][0]["batch_label"] == "Refund-support batch A (synthetic)"
    assert len(trace["access_events"]) == 1
    event = trace["access_events"][0]
    assert event["action"] == "READ"
    assert event["batch_id"] == batch_id
    assert event["before_report"] is True
    assert event["partner_name"] == trace["references"][0]["partner_name"]
    detail = ops.client.get(f"{OPS_REPORTS}/{report['id']}").json()
    assert detail["trace"] == trace
    with Session(pg_engine) as db:
        row = db.get(models.PartnerAccessEvent, UUID(event["id"]))
        assert row.sandbox_id == customer.sandbox_id
        row.occurred_at = db.get(models.Sandbox, customer.sandbox_id).expires_at
        db.commit()
    later = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace").json()
    assert later["access_events"][0]["before_report"] is False


@pytest.mark.parametrize(
    "text,expected",
    [
        ("No code supplied", "NO_REFERENCE"),
        ("Unknown Z-999", "NO_MATCH"),
        ("Do not match XA-017Y or A-0170", "NO_REFERENCE"),
    ],
)
def test_missing_and_unknown_reference_results(browser, text, expected):
    _, ops, report = traced(browser, text)
    response = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace")
    assert response.status_code == 200, response.text
    trace = response.json()
    assert trace["status"] == expected
    assert trace["candidate_customer_count"] == 0
    assert trace["references"] == trace["access_events"] == []
    assert trace["limitations"]


def test_forwarded_reference_keeps_limitations(browser):
    _, ops, report = traced(browser, "Forwarded screenshot copied A-017; sender uncertain.")
    response = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace")
    assert response.status_code == 200, response.text
    text = " ".join(response.json()["limitations"]).lower()
    assert "forward" in text and "prove" in text


def test_no_cross_sandbox_trace(browser, pg_engine):
    customer, ops, report = traced(browser)
    foreign_ops = operator_in(browser(), open_sandbox(browser()))
    assert foreign_ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace").status_code == 404
    assert customer.client.get(f"{OPS_REPORTS}/{report['id']}/trace").status_code == 403
    # Same code in another sandbox cannot supply this sandbox's missing issuance.
    with pg_engine.begin() as conn:
        conn.execute(
            update(models.TraceReference)
            .where(
                models.TraceReference.sandbox_id == customer.sandbox_id,
                models.TraceReference.code == "A-017",
            )
            .values(code="A-999")
        )
    response = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "NO_MATCH"


def test_trace_uses_only_successful_linked_analysis_references(browser, pg_engine):
    customer = open_sandbox(browser())
    analysis = post_analysis(customer, text="Synthetic source A-017").json()
    report = submit(
        customer, report_body(customer, narrative="No narrative code", analysis_id=analysis["id"])
    ).json()
    ops = operator_in(browser(), customer)
    with Session(pg_engine) as db:
        row = db.get(models.AiRun, UUID(analysis["id"]))
        row.status = "SUCCEEDED"
        row.output = {"public_result": {"evidence": {"extracted_references": ["A-017"]}}}
        db.commit()
    response = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "MATCHED_SCOPE"
    with pg_engine.begin() as conn:
        conn.execute(
            update(models.AiRun)
            .where(models.AiRun.id == UUID(analysis["id"]))
            .values(status="FAILED")
        )
    assert ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace").json()["status"] == "NO_REFERENCE"


def test_trace_ignores_non_code_extracted_references_and_distinguishes_no_match(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)

    def _run_case(
        *,
        input_text: str | None,
        transcription: str,
        extracted_references: list[str],
    ) -> tuple[dict, str]:
        analysis = post_analysis(customer, text=input_text or "Synthetic fallback text").json()
        with Session(pg_engine) as db:
            row = db.get(models.AiRun, UUID(analysis["id"]))
            row.status = "SUCCEEDED"
            row.input_text = input_text
            row.output = {
                "public_result": {
                    "id": analysis["id"],
                    "status": "SUCCEEDED",
                    "finding": "UNCERTAIN",
                    "official_facts": {
                        "transfer_amount_vnd": None,
                        "direction": "UNKNOWN",
                        "refund_amount_vnd": None,
                        "refund_status": "UNKNOWN",
                        "return_fee_vnd": None,
                        "fee_source": None,
                    },
                    "evidence": {
                        "transcription": transcription,
                        "requested_action": "OTHER",
                        "additional_actions": [],
                        "claimed_transfer_direction": "UNKNOWN",
                        "claimed_purpose": "Synthetic case",
                        "quotes": [],
                        "extracted_references": extracted_references,
                        "missing_information": [],
                    },
                }
            }
            db.commit()
        report = submit(
            customer,
            report_body(customer, narrative="See attached analysis.", analysis_id=analysis["id"]),
        ).json()
        resp = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace")
        assert resp.status_code == 200, resp.text
        return resp.json(), analysis["id"]

    # 1) Order ID only in extracted_references -> NO_REFERENCE, while analysis keeps SHOP-4502.
    tr_order, aid_order = _run_case(
        input_text="Đơn SHOP-4502 không có mã tra soát.",
        transcription="",
        extracted_references=["SHOP-4502"],
    )
    assert tr_order["status"] == "NO_REFERENCE"
    assert tr_order["references"] == []
    analysis_view = customer.client.get(f"/api/v1/analyses/{aid_order}").json()
    assert analysis_view["evidence"]["extracted_references"] == ["SHOP-4502"]

    # 2) Order ID + partial covered/blurred fragments -> NO_REFERENCE (not NO_MATCH).
    tr_partial, _ = _run_case(
        input_text=None,
        transcription="Đơn SHOP-4502. Mã đối soát: B- và A-0 7ï 7",
        extracted_references=["SHOP-4502", "B-", "A-0 7ï 7"],
    )
    assert tr_partial["status"] == "NO_REFERENCE"
    assert tr_partial["references"] == []

    # 3) Valid [A-Z]-NNN format but unissued code -> NO_MATCH.
    tr_unissued, _ = _run_case(
        input_text="Mã tra cứu hóa đơn: Z-552",
        transcription="",
        extracted_references=["Z-552"],
    )
    assert tr_unissued["status"] == "NO_MATCH"
    assert tr_unissued["references"] == []

    # 4) Mixed order ID + valid issued code -> MATCHED_SCOPE on A-018 / BATCH_A only.
    tr_mixed, _ = _run_case(
        input_text=None,
        transcription="Đơn SHOP-4502 mã tra soát A-018.",
        extracted_references=["SHOP-4502", "A-018"],
    )
    assert tr_mixed["status"] == "MATCHED_SCOPE"
    assert [r["code"] for r in tr_mixed["references"]] == ["A-018"]
    assert tr_mixed["references"][0]["batch_label"] == "Refund-support batch A (synthetic)"
    assert tr_mixed["candidate_customer_count"] == 3
