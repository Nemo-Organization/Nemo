from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import models
from tests.money_support import (
    audit_of,
    db_clock,
    error_code,
    open_sandbox,
    operator_in,
)
from tests.report_support import submit
from tests.restriction_support import (
    RESTRICTIONS,
    create_restriction,
    restriction_body,
    revoke,
)


def test_only_resolved_same_recipient_reports_support_restriction(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    valid = restriction_body(customer, ops, pg_engine)
    unresolved = submit(customer).json()["id"]
    foreign = submit(open_sandbox(browser())).json()["id"]
    for ids, expected in (
        ([unresolved], 422),
        ([str(uuid4())], 404),
        ([foreign], 404),
        ([valid["evidence_report_ids"][0]] * 2, 422),
        ([], 422),
    ):
        response = create_restriction(ops, {**valid, "evidence_report_ids": ids})
        assert response.status_code == expected, response.text
    response = create_restriction(
        ops, {**valid, "recipient_account_id": customer.recipient_id("CAFE")}
    )
    assert response.status_code == 422, response.text
    # Customer wallets are valid recipients. The supplied evidence is for another account.
    mismatch = create_restriction(ops, {**valid, "recipient_account_id": customer.wallet_id})
    assert (mismatch.status_code, error_code(mismatch)) == (422, "VALIDATION_ERROR")
    foreign = open_sandbox(browser())
    for recipient_id in (foreign.wallet_id, str(uuid4())):
        assert (
            create_restriction(ops, {**valid, "recipient_account_id": recipient_id}).status_code
            == 404
        )
    response = create_restriction(ops, valid)
    assert response.status_code == 201, response.text
    assert response.json()["created_by_name"] == "Ops"
    assert response.json()["revoked_at"] is None
    cafe = create_restriction(ops, restriction_body(customer, ops, pg_engine, "CAFE"))
    assert cafe.status_code == 201, cafe.text
    assert cafe.json()["recipient_account_id"] == customer.recipient_id("CAFE")


def test_active_duplicate_conflict(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    body = restriction_body(customer, ops, pg_engine)
    assert create_restriction(ops, body).status_code == 201
    response = create_restriction(ops, body)
    assert response.status_code == 409, response.text
    assert error_code(response) == "STATE_CONFLICT"


def expire_row(engine, row_id):
    now = db_clock(engine)
    with engine.begin() as conn:
        conn.execute(
            update(models.RecipientRestriction)
            .where(models.RecipientRestriction.id == UUID(row_id))
            .values(created_at=now - timedelta(hours=2), expires_at=now - timedelta(seconds=1))
        )


def test_expired_active_row_allows_replacement(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    body = restriction_body(customer, ops, pg_engine)
    first = create_restriction(ops, body)
    assert first.status_code == 201, first.text
    expire_row(pg_engine, first.json()["id"])
    second = create_restriction(ops, body)
    assert second.status_code == 201, second.text
    listed = ops.client.get(
        RESTRICTIONS, params={"recipient_account_id": body["recipient_account_id"], "limit": 1}
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 2
    assert listed.json()["items"][0]["id"] == second.json()["id"]
    with Session(pg_engine) as db:
        assert db.get(models.RecipientRestriction, UUID(first.json()["id"])).status == "EXPIRED"


def test_revocation_is_audited_idempotent_and_retains_evidence(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    body = restriction_body(customer, ops, pg_engine)
    created = create_restriction(ops, body)
    assert created.status_code == 201, created.text
    row_id = created.json()["id"]
    first = revoke(ops, row_id)
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "REVOKED"
    assert first.json()["revoked_by_name"] == "Ops"
    assert first.json()["revoked_by"] == ops.actor_id("Ops")
    assert first.json()["revoked_at"] is not None
    assert first.json()["evidence_report_ids"] == body["evidence_report_ids"]
    assert revoke(ops, row_id, "Different retry reason").json() == first.json()
    assert len(audit_of(pg_engine, row_id, "RESTRICTION_CREATED")) == 1
    assert len(audit_of(pg_engine, row_id, "RESTRICTION_REVOKED")) == 1
    assert (
        customer.assess(customer.draft("NEW_RECIPIENT", 20_000)["id"]).json()["decision"] == "ALLOW"
    )
    foreign_ops = operator_in(browser(), open_sandbox(browser()))
    assert revoke(foreign_ops, row_id).status_code == 404


@pytest.mark.parametrize("expiry", ["past", "now", "naive", "beyond_sandbox"])
def test_future_expiry_required(browser, pg_engine, expiry):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    body = restriction_body(customer, ops, pg_engine)
    now = db_clock(pg_engine)
    value = now - timedelta(seconds=1) if expiry == "past" else now
    if expiry == "naive":
        value = (now + timedelta(hours=1)).replace(tzinfo=None)
    if expiry == "beyond_sandbox":
        value = now + timedelta(days=2)
    response = create_restriction(ops, {**body, "expires_at": value.isoformat()})
    assert response.status_code == 422, response.text


def test_expired_revoke_reconciles_before_conflict(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    response = create_restriction(ops, restriction_body(customer, ops, pg_engine))
    assert response.status_code == 201, response.text
    row_id = response.json()["id"]
    expire_row(pg_engine, row_id)
    assert revoke(ops, row_id).status_code == 409
    with Session(pg_engine) as db:
        row = db.get(models.RecipientRestriction, UUID(row_id))
        assert row.status == "EXPIRED"
        assert row.revoked_at is None


def test_parallel_create_restrictions_have_one_active(bounded_app, pg_engine):
    from fastapi.testclient import TestClient

    from app.transfers.locking import recipient_policy_key
    from tests.race_support import advisory_gate, race, same_actor

    c1, c2 = TestClient(bounded_app), TestClient(bounded_app)
    customer = open_sandbox(c1)
    ops = operator_in(c2, customer)
    second = same_actor(bounded_app, ops)
    try:
        body = restriction_body(customer, ops, pg_engine)
        key = recipient_policy_key(customer.sandbox_id, UUID(body["recipient_account_id"]))
        responses = race(
            pg_engine,
            advisory_gate(pg_engine, key),
            [lambda: create_restriction(ops, body), lambda: create_restriction(second, body)],
        )
        assert sorted(r.status_code for r in responses) == [201, 409]
    finally:
        second.client.close()
        c1.close()
        c2.close()
    with Session(pg_engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(models.RecipientRestriction)
                .where(
                    models.RecipientRestriction.sandbox_id == customer.sandbox_id,
                    models.RecipientRestriction.recipient_account_id
                    == UUID(body["recipient_account_id"]),
                    models.RecipientRestriction.status == "ACTIVE",
                )
            )
            == 1
        )


def test_list_restrictions_batches_queries_and_projects_read_only_expired(
    browser, guardian_app, pg_engine
):
    from sqlalchemy import event

    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    body = restriction_body(customer, ops, pg_engine)
    created = []
    for _ in range(5):
        res = create_restriction(ops, body)
        assert res.status_code == 201, res.text
        created.append(res.json()["id"])
        expire_row(pg_engine, res.json()["id"])

    # Leave the last row with DB status='ACTIVE' but expires_at < now -> GET must project EXPIRED.
    statements: list[str] = []

    def count_sql(_c, _cu, statement, _p, _ct, _em):
        statements.append(statement)

    event.listen(guardian_app.state.db_engine, "before_cursor_execute", count_sql)
    try:
        listed = ops.client.get(RESTRICTIONS, params={"limit": 50})
    finally:
        event.remove(guardian_app.state.db_engine, "before_cursor_execute", count_sql)
    assert listed.status_code == 200, listed.text
    items = listed.json()["items"]
    assert len(items) >= 6
    by_id = {item["id"]: item for item in items}
    assert by_id[created[-1]]["status"] == "EXPIRED"
    # Auth + count + page + clock + 2 batched IN queries <= 9 statements (N+1 was >25).
    assert len(statements) <= 9, f"Expected batched queries, saw {len(statements)}"
