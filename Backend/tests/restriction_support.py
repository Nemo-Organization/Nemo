from datetime import timedelta

from tests.conftest import API
from tests.money_support import db_clock, writes
from tests.report_support import review, submit

RESTRICTIONS = f"{API}/ops/recipient-restrictions"


def restriction_body(customer, ops, engine, symbol="NEW_RECIPIENT", **changes):
    report = submit(customer, symbol=symbol)
    assert report.status_code == 201, report.text
    assert review(ops, report.json()["id"]).status_code == 200
    return {
        "recipient_account_id": customer.recipient_id(symbol),
        "action": "HOLD",
        "reason": "Reviewed evidence supports a temporary synthetic restriction.",
        "evidence_report_ids": [report.json()["id"]],
        "expires_at": (db_clock(engine) + timedelta(hours=1)).isoformat(),
        **changes,
    }


def create_restriction(ops, body):
    return ops.client.post(RESTRICTIONS, json=body, headers=writes(ops.csrf))


def revoke(ops, restriction_id, reason="Correcting a synthetic decision."):
    return ops.client.post(
        f"{RESTRICTIONS}/{restriction_id}/revoke",
        json={"reason": reason},
        headers=writes(ops.csrf),
    )
