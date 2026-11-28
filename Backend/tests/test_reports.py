from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from tests.ai_support import post_analysis
from tests.money_support import (
    actor_in,
    assert_money_invariants,
    audit_of,
    error_code,
    open_sandbox,
    operator_in,
    writes,
)
from tests.race_support import advisory_gate, race, same_actor
from tests.report_support import OPS_REPORTS, REPORTS, report_body, submit


def test_report_replay_and_payload_conflict(browser, pg_engine):
    customer = open_sandbox(browser())
    body = report_body(customer)
    first = submit(customer, body)
    assert first.status_code == 201, first.text
    assert submit(customer, body).json() == first.json()
    assert submit(customer, body).status_code == 200
    for field, value in (
        ("narrative", "Different evidence"),
        ("recipient_account_id", customer.recipient_id("CAFE")),
        ("transfer_id", str(uuid4())),
        ("analysis_id", str(uuid4())),
    ):
        response = submit(customer, {**body, field: value})
        assert response.status_code == 409, response.text
        assert error_code(response) == "IDEMPOTENCY_CONFLICT"
    assert len(audit_of(pg_engine, first.json()["id"], "REPORT_CREATED")) == 1


def test_report_ownership_and_recipient_consistency(browser):
    customer = open_sandbox(browser())
    other = actor_in(browser(), customer, "An")
    foreign = open_sandbox(browser())
    draft = customer.draft("NEW_RECIPIENT", 20_000)
    analysis = post_analysis(customer, text="A-017", transfer_id=draft["id"])
    assert analysis.status_code == 201, analysis.text
    for changes in (
        {"recipient_account_id": other.wallet_id},
        {"recipient_account_id": foreign.recipient_id("CAFE")},
        {"transfer_id": other.draft("NEW_RECIPIENT", 20_000)["id"]},
        {"analysis_id": post_analysis(other, text="A-017").json()["id"]},
        {"transfer_id": str(uuid4())},
        {"analysis_id": str(uuid4())},
    ):
        response = submit(customer, report_body(customer, **changes))
        assert response.status_code == 404, response.text
        assert response.json()["error"]["message"] == "Resource not found."
    for changes in (
        {"transfer_id": draft["id"], "recipient_account_id": customer.recipient_id("CAFE")},
        {
            "analysis_id": analysis.json()["id"],
            "recipient_account_id": customer.recipient_id("CAFE"),
        },
        {
            "analysis_id": analysis.json()["id"],
            "transfer_id": customer.draft("NEW_RECIPIENT", 1)["id"],
        },
    ):
        response = submit(customer, report_body(customer, **changes))
        assert response.status_code == 422, response.text
        assert error_code(response) == "VALIDATION_ERROR"


@pytest.mark.parametrize("terminal", [False, True])
def test_canceled_transfer_remains_reportable(browser, terminal):
    customer = open_sandbox(browser())
    draft = customer.draft("NEW_RECIPIENT", 20_000)
    if terminal:
        assert customer.cancel(draft["id"]).status_code == 200
    response = submit(customer, report_body(customer, transfer_id=draft["id"]))
    assert response.status_code == 201, response.text
    assert response.json()["transfer_id"] == draft["id"]


def test_new_report_does_not_restrict_recipient(browser, pg_engine):
    customer = open_sandbox(browser())
    before = customer.wallet()
    with Session(pg_engine) as db:
        count = db.scalar(select(func.count()).select_from(models.RecipientRestriction))
    response = submit(customer)
    assert response.status_code == 201, response.text
    assert customer.wallet() == before
    with Session(pg_engine) as db:
        assert db.scalar(select(func.count()).select_from(models.RecipientRestriction)) == count
    assert_money_invariants(pg_engine, customer.sandbox_id)


def test_report_lists_and_detail_are_scoped_and_paginated(browser):
    customer = open_sandbox(browser())
    other = actor_in(browser(), customer, "An")
    ops = operator_in(browser(), customer)
    foreign_ops = operator_in(browser(), open_sandbox(browser()))
    created = [submit(customer).json() for _ in range(3)]
    own = customer.client.get(REPORTS, params={"limit": 2, "offset": 1})
    assert own.status_code == 200, own.text
    assert own.json()["total"] == 3
    assert [x["id"] for x in own.json()["items"]] == [x["id"] for x in created[::-1][1:]]
    assert not {x["id"] for x in created} & {
        x["id"] for x in other.client.get(REPORTS).json()["items"]
    }
    all_reports = ops.client.get(OPS_REPORTS).json()
    assert all_reports["total"] == 5  # two reviewed fixture reports
    detail = ops.client.get(f"{OPS_REPORTS}/{created[0]['id']}")
    assert detail.status_code == 200, detail.text
    data = detail.json()
    assert data["analysis"] is None
    assert data["linked_transfer"] is None
    assert data["reporter"]["display_name"] == "Linh"
    assert data["report"]["recipient"] == data["recipient"]
    assert data["report"]["reporter"] == data["reporter"]
    assert data["latest_investigation"] is None
    assert foreign_ops.client.get(f"{OPS_REPORTS}/{created[0]['id']}").status_code == 404
    assert customer.client.get(REPORTS, params={"limit": 101}).status_code == 422


def test_report_mutations_require_actor_origin_csrf(browser):
    customer = open_sandbox(browser())
    for headers, code in (
        ({}, "ORIGIN_DENIED"),
        ({"Origin": "http://localhost:3000"}, "CSRF_FAILED"),
    ):
        response = customer.client.post(REPORTS, json=report_body(customer), headers=headers)
        assert response.status_code == 403
        assert error_code(response) == code
    ops = operator_in(browser(), customer)
    response = ops.client.post(REPORTS, json=report_body(customer), headers=writes(ops.csrf))
    assert response.status_code == 403


def test_parallel_report_replay(bounded_app, pg_engine):
    from fastapi.testclient import TestClient

    from app.operations.reports import report_key

    customer = open_sandbox(TestClient(bounded_app))
    second = same_actor(bounded_app, customer)
    body = report_body(customer)
    key = report_key(
        customer.sandbox_id, UUID(customer.actor_id("Linh")), UUID(body["client_request_id"])
    )
    responses = race(
        pg_engine,
        advisory_gate(pg_engine, key),
        [lambda: submit(customer, body), lambda: submit(second, body)],
    )
    assert sorted(r.status_code for r in responses) == [200, 201]
    assert responses[0].json()["id"] == responses[1].json()["id"]
