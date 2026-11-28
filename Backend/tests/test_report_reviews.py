import pytest

from tests.money_support import audit_of, error_code, open_sandbox, operator_in
from tests.report_support import OPS_REPORTS, review, submit


@pytest.mark.parametrize("first", ["IN_REVIEW", "RESOLVED", "DISMISSED"])
def test_review_transition_matrix_and_terminal_conflict(browser, pg_engine, first):
    customer = open_sandbox(browser())
    report = submit(customer)
    assert report.status_code == 201, report.text
    report_id = report.json()["id"]
    ops = operator_in(browser(), customer)
    changed = review(ops, report_id, first, "First reason")
    assert changed.status_code == 200, changed.text
    assert changed.json()["status"] == first
    assert review(ops, report_id, first, "Retry reason").json() == changed.json()
    assert len(audit_of(pg_engine, report_id, "REPORT_REVIEWED")) == 1
    if first == "IN_REVIEW":
        assert review(ops, report_id, "RESOLVED").status_code == 200
    else:
        for next_status in {"IN_REVIEW", "RESOLVED", "DISMISSED"} - {first}:
            response = review(ops, report_id, next_status)
            assert response.status_code == 409, response.text
            assert error_code(response) == "STATE_CONFLICT"
    event = audit_of(pg_engine, report_id, "REPORT_REVIEWED")[0]
    assert event.actor_kind == "OPERATOR"
    assert str(event.actor_id) == ops.actor_id("Ops")
    assert event.details["reason"] == "First reason"
    assert event.details["reviewed_at"]


def test_customer_cannot_list_ops_cases(browser):
    customer = open_sandbox(browser())
    response = customer.client.get(OPS_REPORTS, headers={"X-Actor-Role": "OPERATOR"})
    assert response.status_code == 403, response.text
    assert error_code(response) == "FORBIDDEN"
