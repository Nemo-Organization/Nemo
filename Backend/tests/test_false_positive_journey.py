from fastapi.testclient import TestClient

from tests.ai_support import make_ai_app
from tests.journey_support import ContractClient
from tests.money_support import assert_money_invariants, money, open_sandbox, operator_in, writes
from tests.restriction_support import create_restriction, restriction_body, revoke


def test_false_positive_requires_reconfirmation(pg_engine):
    app = make_ai_app()
    with TestClient(app):
        customer = open_sandbox(ContractClient(app), "FALSE_POSITIVE")
        ops = operator_in(ContractClient(app), customer)
        try:
            opening = money(customer.wallet())
            canceled = customer.held("SHOP_REAL", 20_000)
            held = customer.held("SHOP_REAL", 20_000)
            detail = ops.client.get(f"/api/v1/ops/holds/{held['id']}").json()
            original_restriction = detail["active_restriction"]["id"]

            def approve():
                response = ops.client.post(
                    f"/api/v1/ops/transfers/{held['id']}/review",
                    json={
                        "decision": "APPROVE",
                        "reason": "Buyer independently verified legitimate recipient.",
                    },
                    headers=writes(ops.csrf),
                )
                assert response.status_code == 200, response.text
                assert response.json()["status"] == "READY"
                return response.json()

            assert revoke(ops, original_restriction).status_code == 200
            ready = approve()
            assert money(customer.wallet()) == (opening[0], 40_000, opening[0] - 40_000)
            assert ready["expires_at"] == held["expires_at"]
            replacement = create_restriction(
                ops, restriction_body(customer, ops, pg_engine, symbol="SHOP_REAL")
            )
            assert replacement.status_code == 201, replacement.text
            reheld = customer.confirm(held["id"]).json()
            assert reheld["status"] == "RISK_HELD"
            assert reheld["expires_at"] == held["expires_at"]
            assert reheld["reserved_amount_vnd"] == 20_000
            assert money(customer.wallet()) == (opening[0], 40_000, opening[0] - 40_000)
            assert revoke(ops, replacement.json()["id"]).status_code == 200
            approve()
            assert customer.cancel(canceled["id"]).status_code == 200
            first = customer.confirm(held["id"])
            assert first.status_code == 200, first.text
            assert first.json()["status"] == "SUCCEEDED"
            assert customer.confirm(held["id"]).status_code == 200
            assert money(customer.wallet()) == (opening[0] - 20_000, 0, opening[0] - 20_000)
            assert_money_invariants(pg_engine, customer.sandbox_id)
        finally:
            customer.client.close()
            ops.client.close()
