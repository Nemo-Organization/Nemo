from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from tests.conftest import API
from tests.money_support import actor_in, audit_of, error_code, open_sandbox, operator_in, writes
from tests.notice_support import notice_case, preview, publish
from tests.report_support import report_body, review, submit

NOTICES = f"{API}/notifications"


def test_preview_matches_linh_an_binh_not_mai(browser):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    report_id, batch_id = notice_case(customer, ops, resolve=False)
    response = preview(ops, report_id, batch_id)
    assert response.status_code == 200, response.text
    data = response.json()
    assert {a["display_name"] for a in data["recipients"]} == {"Linh", "An", "Binh"}
    assert data["count"] == 3
    assert {r["actor_id"] for r in data["recipient_orders"]} == {
        a["id"] for a in data["recipients"]
    }
    assert data["batch_label"] == "Refund-support batch A (synthetic)"
    assert data["suggested_title"] and data["suggested_body"]
    assert data["already_published"] is False
    assert "Partner A" not in data["suggested_body"]
    assert review(ops, report_id).status_code == 200
    assert publish(ops, report_id, batch_id).status_code == 200
    assert preview(ops, report_id, batch_id).json()["already_published"] is True


def test_publish_requires_resolved_report_and_traced_batch(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    report_id, batch_id = notice_case(customer, ops, resolve=False)
    with Session(pg_engine) as db:
        other_batch_id = str(
            db.scalar(
                select(models.DataBatch.id).where(
                    models.DataBatch.sandbox_id == customer.sandbox_id,
                    models.DataBatch.id != UUID(batch_id),
                )
            )
        )
    assert publish(ops, report_id, batch_id).status_code == 409
    assert preview(ops, report_id, str(uuid4())).status_code == 409
    assert preview(ops, report_id, other_batch_id).status_code == 409
    assert review(ops, report_id).status_code == 200
    assert publish(ops, report_id, str(uuid4())).status_code == 409
    assert publish(ops, report_id, other_batch_id).status_code == 409
    foreign = open_sandbox(browser())
    foreign_ops = operator_in(browser(), foreign)
    assert preview(foreign_ops, report_id, batch_id).status_code == 404
    no_reference = submit(customer, report_body(customer, narrative="No reference supplied")).json()
    assert review(ops, no_reference["id"]).status_code == 200
    assert publish(ops, no_reference["id"], batch_id).status_code == 409
    dismissed = submit(customer).json()
    assert review(ops, dismissed["id"], status="DISMISSED").status_code == 200
    assert publish(ops, dismissed["id"], batch_id).status_code == 409


def test_publication_retry_and_parallel_retry_create_no_duplicates(bounded_app, pg_engine):
    from app.operations.notices import publication_key
    from tests.race_support import advisory_gate, race, same_actor

    c1, c2 = TestClient(bounded_app), TestClient(bounded_app)
    customer = open_sandbox(c1)
    ops = operator_in(c2, customer)
    second = same_actor(bounded_app, ops)
    try:
        report_id, batch_id = notice_case(customer, ops)
        key = publication_key(customer.sandbox_id, UUID(report_id), UUID(batch_id))
        results = race(
            pg_engine,
            advisory_gate(pg_engine, key),
            [
                lambda: publish(ops, report_id, batch_id),
                lambda: publish(second, report_id, batch_id),
            ],
        )
        assert [r.status_code for r in results] == [200, 200]
        assert sorted(r.json()["created_count"] for r in results) == [0, 3]
        assert {r.json()["recipient_count"] for r in results} == {3}
        assert publish(ops, report_id, batch_id).json()["created_count"] == 0
    finally:
        second.client.close()
        c1.close()
        c2.close()
    with Session(pg_engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(models.Notification)
                .where(models.Notification.source_report_id == UUID(report_id))
            )
            == 3
        )
    assert len(audit_of(pg_engine, report_id, "NOTICES_PUBLISHED")) == 1


def test_changed_copy_cannot_silently_overwrite_publication(browser):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    report_id, batch_id = notice_case(customer, ops)
    assert publish(ops, report_id, batch_id).status_code == 200
    for changed in ({"title": "Different title"}, {"body": "Different body"}):
        response = publish(ops, report_id, batch_id, **changed)
        assert response.status_code == 409, response.text
        assert error_code(response) == "IDEMPOTENCY_CONFLICT"
    assert customer.client.get(NOTICES).json()["items"][0]["title"] == "Synthetic safety precaution"


def test_customer_notices_are_private(browser):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    report_id, batch_id = notice_case(customer, ops)
    assert publish(ops, report_id, batch_id).status_code == 200
    assert ops.client.get(NOTICES).status_code == 403
    for name, count in (("Linh", 1), ("An", 1), ("Binh", 1), ("Mai", 0)):
        actor = actor_in(browser(), customer, name)
        response = actor.client.get(NOTICES, params={"limit": 1, "offset": 0})
        assert response.status_code == 200, response.text
        assert response.json()["total"] == count
        assert len(response.json()["items"]) == count
    assert open_sandbox(browser()).client.get(NOTICES).json()["total"] == 0


def test_mark_notice_read_idempotent_and_owner_scoped(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    report_id, batch_id = notice_case(customer, ops)
    assert publish(ops, report_id, batch_id).status_code == 200
    notice = customer.client.get(NOTICES).json()["items"][0]
    assert notice["read_at"] is None
    path = f"{NOTICES}/{notice['id']}/read"
    assert customer.client.post(path).status_code == 403
    first = customer.client.post(path, headers=writes(customer.csrf))
    assert first.status_code == 200, first.text
    assert first.json()["read_at"]
    assert customer.client.post(path, headers=writes(customer.csrf)).json() == first.json()
    for other in (actor_in(browser(), customer, "An"), open_sandbox(browser())):
        assert other.client.post(path, headers=writes(other.csrf)).status_code == 404
    assert len(audit_of(pg_engine, notice["id"], "NOTICE_READ")) == 1
