"""Stateless injected provider and schema-validating HTTP clients for acceptance journeys."""

import re
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi.testclient import TestClient

from app.investigation.provider import ProviderError
from tests.ai_support import first_order, make_image_bytes, post_analysis
from tests.grouping_support import investigate, model_turn, tool
from tests.money_support import (
    actor_in,
    assert_money_invariants,
    money,
    open_sandbox,
    operator_in,
    writes,
)
from tests.notice_support import preview, publish
from tests.report_support import OPS_REPORTS, REPORTS, report_body, review, submit
from tests.restriction_support import RESTRICTIONS, create_restriction, restriction_body, revoke
from tests.test_contract import OPERATIONS, assert_payload

MESSAGE = "Chi ung giup em 20k phi thu hoi, ben kho moi tra 500k don SHOP-4502. Ma tra soat A-017."
QUOTE = "ung giup em 20k phi thu hoi, ben kho moi tra 500k don SHOP-4502"


class JourneyModel:
    provider_name = "acceptance-fake"
    model_name = "acceptance-v1"
    is_configured = True

    def __init__(self, failure=None):
        self.failure = failure

    def next(self, *, system_prompt, messages, tool_schemas, **_kwargs):
        ops = "read_case" in {t.name for t in tool_schemas} or "read_case" in system_prompt
        payloads = [
            b["payload"] for m in messages for b in m["content"] if b["type"] == "tool_result"
        ]
        if not ops:
            if self.failure:
                raise ProviderError(self.failure, "Synthetic provider outage")
            if not payloads:
                return model_turn(calls=[tool("get_customer_context")])
            return model_turn(
                {
                    "evidence": {
                        "transcription": MESSAGE,
                        "requested_action": "PAY_FEE",
                        "additional_actions": [],
                        "claimed_transfer_direction": "OUTGOING",
                        "claimed_purpose": "Receive the refund",
                        "quotes": [
                            {"source": "IMAGE_TRANSCRIPTION", "text": QUOTE, "report_id": None}
                        ],
                        "extracted_references": ["A-017"],
                        "missing_information": [],
                    },
                    "findings": [
                        {
                            "id": "fee_mismatch",
                            "statement": "Requested refund fee contradicts verified zero fee.",
                            "relation": "SUPPORTS_CONCERN",
                            "supports": [
                                {
                                    "kind": "quote",
                                    "source_id": "src_image_transcription",
                                    "exact_quote": QUOTE,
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
                }
            )
        if not payloads:
            return model_turn(
                calls=[
                    tool("read_case"),
                    tool("search_related_reports", query="", limit=19),
                    tool("lookup_reference", code="A-017", source_id="src_root_report"),
                ]
            )
        refs = next(p["references"] for p in payloads if "references" in p)
        if not any("access_events" in p for p in payloads):
            return model_turn(calls=[tool("get_batch_access_events", batch_id=refs[0]["batch_id"])])
        reports = next(p["reports"] for p in payloads if "reports" in p)
        candidate = reports[0]
        events = next(p["access_events"] for p in payloads if "access_events" in p)
        # All retrieved facts must carry usable citation handles, not guessed source IDs.
        assert refs[0]["source_id"]
        assert events[0]["source_id"]
        return model_turn(
            {
                "related_reports": [
                    {
                        "report_id": candidate["report_id"],
                        "rationale": "Potentially related wording; review original evidence.",
                        "quotes": [
                            {
                                "source": "REPORT",
                                "report_id": candidate["report_id"],
                                "text": candidate["excerpt"][:20],
                            }
                        ],
                    }
                ],
                "findings": [
                    {
                        "id": "issued_scope",
                        "statement": "An exact issued reference establishes batch scope; "
                        "attribution remains uncertain.",
                        "relation": "UNRESOLVED",
                        "supports": [
                            {
                                "kind": "fact",
                                "source_id": refs[0]["source_id"],
                                "field": "code",
                                "value": "A-017",
                            }
                        ],
                    }
                ],
            }
        )


class ContractClient(TestClient):
    def __init__(self, app, successes=None):
        super().__init__(app)
        self.successes = successes if successes is not None else set()

    def request(self, method, url, *args, **kwargs):
        response = super().request(method, url, *args, **kwargs)
        path = urlsplit(str(url)).path
        for template, verb, operation in OPERATIONS:
            pattern = "^/api/v1" + re.escape(template).replace(r"\{id\}", "[^/]+") + "$"
            if method.lower() != verb or not re.fullmatch(pattern, path):
                continue
            assert str(response.status_code) in operation["responses"], (
                operation["operationId"],
                response.status_code,
                response.text,
            )
            content = operation["responses"][str(response.status_code)].get("content", {})
            if "application/json" in content:
                assert_payload(
                    content["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1],
                    response.json(),
                )
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["x-request-id"]
            if response.is_success:
                self.successes.add(operation["operationId"])
            break
        return response


def main_journey(app, engine, *, failure=None, exercise_remaining=True):
    successes = set()
    clients = []

    def browser():
        client = ContractClient(app, successes)
        clients.append(client)
        return client

    customer = open_sandbox(browser())
    assert customer.client.get("/api/v1/auth/mode").json() == {"mode": "demo"}
    assert customer.client.get("/api/v1/health").status_code == 200
    assert money(customer.wallet()) == (10_000_000, 0, 10_000_000)
    normal = customer.draft("CAFE", 20_000)
    assert customer.assess(normal["id"]).json()["decision"] == "ALLOW"
    assert customer.confirm(normal["id"]).json()["status"] == "SUCCEEDED"
    assert customer.wallet()["balance_vnd"] == 9_980_000
    held = customer.held("RISK_RECIPIENT", 20_000)
    assert money(customer.wallet()) == (9_980_000, 20_000, 9_960_000)
    order = first_order(customer)
    image = make_image_bytes()
    analysis_response = post_analysis(
        customer,
        transfer_id=held["id"],
        order_id=order["id"],
        image=("synthetic.png", image, "image/png"),
    )
    assert analysis_response.status_code == 201, analysis_response.text
    analysis = analysis_response.json()
    assert analysis["status"] == (
        {"MODEL_TIMEOUT": "TIMED_OUT", "MODEL_UNAVAILABLE": "FAILED"}.get(failure, "SUCCEEDED")
    )
    assert analysis["finding"] == ("UNCERTAIN" if failure else "MISMATCH")
    assert analysis["official_facts"]["return_fee_vnd"] == 0
    assert customer.client.get(f"/api/v1/analyses/{analysis['id']}/evidence").content == image
    assert customer.client.get(f"/api/v1/analyses/{analysis['id']}").status_code == 200
    assert customer.client.get("/api/v1/analyses").json()["total"] == 1
    ops = operator_in(browser(), customer)
    assert (
        ops.client.get(f"/api/v1/ops/holds/{held['id']}").json()["linked_analysis"]["id"]
        == analysis["id"]
    )
    assert ops.client.get("/api/v1/ops/holds").json()["total"] == 1
    assert customer.cancel(held["id"]).json()["status"] == "CANCELED"
    assert money(customer.wallet()) == (9_980_000, 0, 9_980_000)
    body = report_body(
        customer, symbol="RISK_RECIPIENT", transfer_id=held["id"], analysis_id=analysis["id"]
    )
    report = submit(customer, body).json()
    assert customer.client.get(REPORTS).json()["total"] == 1
    assert ops.client.get(OPS_REPORTS).json()["total"] == 3
    detail = ops.client.get(f"{OPS_REPORTS}/{report['id']}").json()
    assert detail["linked_transfer"]["status"] == "CANCELED"
    assert detail["linked_order_reference"] == "SHOP-4502"
    result = investigate(ops, report["id"], uuid4())
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "SUCCEEDED", result.text
    assert result.json()["related_reports"] and result.json()["dossier"]["findings"]
    trace = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace").json()
    assert trace["candidate_customer_count"] == 3
    batch_id = trace["references"][0]["batch_id"]
    assert review(ops, report["id"]).status_code == 200
    assert preview(ops, report["id"], batch_id).json()["count"] == 3
    assert publish(ops, report["id"], batch_id).json()["created_count"] == 3
    assert publish(ops, report["id"], batch_id).json()["created_count"] == 0
    notice_ids = set()
    for name in ("Linh", "An", "Binh", "Mai"):
        actor = actor_in(browser(), customer, name)
        notices = actor.client.get("/api/v1/notifications").json()["items"]
        assert len(notices) == (0 if name == "Mai" else 1)
        if notices:
            notice_ids.add(notices[0]["id"])
            assert actor.client.post(
                f"/api/v1/notifications/{notices[0]['id']}/read", headers=writes(actor.csrf)
            ).json()["read_at"]
    refund_path = f"/api/v1/demo/refunds/{order['refund']['id']}/settle"
    for _ in range(2):
        assert (
            customer.client.post(
                refund_path, headers=writes(customer.bootstrap["controller_csrf_token"])
            ).status_code
            == 200
        )
        assert customer.wallet()["balance_vnd"] == 10_480_000
    assert customer.client.get("/api/v1/transfers").status_code == 200
    assert customer.get(normal["id"])["status"] == "SUCCEEDED"
    if exercise_remaining:
        restriction = create_restriction(
            ops, restriction_body(customer, ops, engine, action="WARN")
        )
        assert restriction.status_code == 201, restriction.text
        assert ops.client.get(RESTRICTIONS).status_code == 200
        assert revoke(ops, restriction.json()["id"]).status_code == 200
        extra_hold = customer.held("RISK_RECIPIENT", 1)
        assert (
            ops.client.post(
                f"/api/v1/ops/transfers/{extra_hold['id']}/review",
                json={"decision": "APPROVE", "reason": "Independent synthetic review"},
                headers=writes(ops.csrf),
            ).json()["status"]
            == "READY"
        )
        assert customer.cancel(extra_hold["id"]).status_code == 200
    assert ops.client.get("/api/v1/ops/audit-events").json()["total"] > 0
    assert_money_invariants(engine, customer.sandbox_id)
    return {
        "customer": customer,
        "ops": ops,
        "report_id": report["id"],
        "analysis_id": analysis["id"],
        "notice_ids": notice_ids,
        "successes": successes,
        "clients": clients,
    }
