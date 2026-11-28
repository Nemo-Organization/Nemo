import json
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.auth.principal import Principal
from app.operations.audit import append_audit
from tests.conftest import API
from tests.money_support import open_sandbox, operator_in
from tests.report_support import review, submit

AUDIT = f"{API}/ops/audit-events"


def test_audit_records_actor_reason_target_without_secrets(browser, pg_engine):
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    report_id = submit(customer).json()["id"]
    assert (
        review(
            ops, report_id, reason="Verified synthetic source, forwarding remains possible."
        ).status_code
        == 200
    )
    with Session(pg_engine) as db:
        principal = Principal(
            customer.sandbox_id, UUID(ops.actor_id("Ops")), "OPERATOR", "audit-test"
        )
        append_audit(
            db,
            principal,
            "REDACTION_TEST",
            "REPORT",
            UUID(report_id),
            {
                "reason": "Bearer do-not-project-this-value",
                "nested": {"csrf_token": "never"},
                "authorization": "never",
                "password": "never",
                "secret": "never",
                "api_key": "never",
                "access_key_id": "never",
                "credential_blob": "never",
            },
        )
        append_audit(db, principal, "AI_RUNS_TIMED_OUT", "AI_RUN", None, {"count": 1})
        append_audit(db, principal, "SANDBOX_CLEANUP_FAILED", "SANDBOX", None, {"count": 1})
        db.commit()
        events = db.scalars(
            select(models.AuditEvent).where(models.AuditEvent.target_id == UUID(report_id))
        ).all()
        assert any(e.details.get("reason", "").startswith("Verified synthetic") for e in events)
        raw = json.dumps([e.details for e in events])
        assert "never" not in raw
    response = ops.client.get(AUDIT, params={"limit": 10, "offset": 0})
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert response.json()["total"] == 5
    by_type = {e["event_type"]: e for e in items}
    assert by_type["AI_RUNS_TIMED_OUT"]["summary"] != "Recorded sandbox operation."
    assert by_type["SANDBOX_CLEANUP_FAILED"]["summary"] != "Recorded sandbox operation."
    assert by_type["REPORT_REVIEWED"]["actor_kind"] == "OPERATOR"
    assert by_type["REPORT_REVIEWED"]["target_type"] == "REPORT"
    assert by_type["REPORT_REVIEWED"]["target_id"] == report_id
    assert "do-not-project" not in response.text
    assert "details" not in response.text
    assert customer.client.get(AUDIT).status_code == 403
    foreign_ops = operator_in(browser(), open_sandbox(browser()))
    assert not {e["id"] for e in items} & {
        e["id"] for e in foreign_ops.client.get(AUDIT).json()["items"]
    }
