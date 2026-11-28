"""HTTP helpers for reviewed reports; all IDs come from authorized APIs."""

from uuid import uuid4

from tests.conftest import API
from tests.money_support import writes

REPORTS = f"{API}/reports"
OPS_REPORTS = f"{API}/ops/reports"


def report_body(customer, symbol="NEW_RECIPIENT", **changes):
    return {
        "client_request_id": str(uuid4()),
        "recipient_account_id": customer.recipient_id(symbol),
        "narrative": "Synthetic suspicious request A-017; forwarded evidence remains possible.",
        **changes,
    }


def submit(customer, body=None, **changes):
    return customer.client.post(
        REPORTS, json=body or report_body(customer, **changes), headers=writes(customer.csrf)
    )


def review(operator, report_id, status="RESOLVED", reason="Reviewed synthetic evidence."):
    return operator.client.patch(
        f"{OPS_REPORTS}/{report_id}",
        json={"status": status, "reason": reason},
        headers=writes(operator.csrf),
    )
