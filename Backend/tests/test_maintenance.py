import json
from datetime import UTC, timedelta
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import models
from app.evidence.storage import EvidenceStorageError, InMemoryEvidenceStore, make_evidence_key
from tests.ai_support import make_ai_app, post_analysis
from tests.money_support import (
    account_row,
    assert_money_invariants,
    db_clock,
    open_sandbox,
    pass_deadline,
)
from tests.race_support import race, row_gate


def expire_sandbox(engine, sandbox_id, *, age_hours=25):
    with engine.begin() as conn:
        conn.execute(
            update(models.Sandbox)
            .where(models.Sandbox.id == sandbox_id)
            .values(expires_at=func.clock_timestamp() - timedelta(hours=age_hours))
        )


def test_overlapping_sweeps_release_once(bounded_app, pg_engine):
    from app.maintenance import sweep_transfers

    c1 = TestClient(bounded_app)
    try:
        customer = open_sandbox(c1)
        held = customer.held("RISK_RECIPIENT", 20_000)
        pass_deadline(pg_engine, held["id"])
        results = race(
            pg_engine,
            row_gate(pg_engine, "accounts", customer.wallet_id),
            [
                lambda: sweep_transfers(lambda: Session(bounded_app.state.db_engine)),
                lambda: sweep_transfers(lambda: Session(bounded_app.state.db_engine)),
            ],
        )
        assert sum(results) == 1
        assert account_row(pg_engine, customer.wallet_id).reserved_vnd == 0
        assert_money_invariants(pg_engine, customer.sandbox_id)
    finally:
        c1.close()


def test_abandoned_pending_run_becomes_timed_out(browser, pg_engine, db_session):
    from app.investigation.service import _conditional_finalize
    from app.maintenance import reconcile_stale_runs

    customer = open_sandbox(browser())
    unrelated = open_sandbox(browser())
    cutoff = db_clock(pg_engine) - timedelta(seconds=120)
    stale_id, fresh_id, finished_id, unrelated_id = uuid4(), uuid4(), uuid4(), uuid4()
    # The maintenance job is global. Account for earlier fixtures while rolling back its writes.
    previously_stale = db_session.scalar(
        select(func.count())
        .select_from(models.AiRun)
        .where(models.AiRun.status == "PENDING", models.AiRun.created_at <= cutoff)
    )
    older = cutoff - timedelta(seconds=1)
    for owner, rid, status, created_at in (
        (unrelated, unrelated_id, "PENDING", older),
        (customer, stale_id, "PENDING", cutoff),
        (customer, fresh_id, "PENDING", cutoff + timedelta(seconds=1)),
        (customer, finished_id, "SUCCEEDED", older),
    ):
        db_session.add(
            models.AiRun(
                id=rid,
                sandbox_id=owner.sandbox_id,
                owner_actor_id=UUID(owner.actor_id("Linh")),
                client_request_id=uuid4(),
                kind="TEXT_ANALYSIS",
                input_digest="synthetic",
                prompt_version="test",
                status=status,
                created_at=created_at,
                finished_at=created_at if status == "SUCCEEDED" else None,
                output={"public_result": {}},
            )
        )
    db_session.commit()
    assert reconcile_stale_runs(db_session, cutoff) == previously_stale + 2
    assert reconcile_stale_runs(db_session, cutoff) == 0

    for run_id in (stale_id, unrelated_id):
        run = db_session.get(models.AiRun, run_id)
        assert run.status == "TIMED_OUT" and run.error_code == "MODEL_TIMEOUT"
        assert run.finished_at is not None
    fresh = db_session.get(models.AiRun, fresh_id)
    assert fresh.status == "PENDING" and fresh.finished_at is None
    finished = db_session.get(models.AiRun, finished_id)
    assert finished.status == "SUCCEEDED" and finished.finished_at == older

    stale_finished_at = db_session.get(models.AiRun, stale_id).finished_at
    late = _conditional_finalize(
        db_session,
        sandbox_id=customer.sandbox_id,
        run_id=stale_id,
        status="SUCCEEDED",
        output={"public_result": {"invented": True}},
        provider="fake",
        model="fake",
        error_code=None,
    )
    assert late.status == "TIMED_OUT" and late.error_code == "MODEL_TIMEOUT"
    assert late.finished_at == stale_finished_at and late.output == {"public_result": {}}

    sandbox_ids = {customer.sandbox_id, unrelated.sandbox_id}
    events = db_session.scalars(
        select(models.AuditEvent).where(
            models.AuditEvent.sandbox_id.in_(sandbox_ids),
            models.AuditEvent.event_type == "AI_RUNS_TIMED_OUT",
        )
    ).all()
    assert len(events) == 2 and {event.sandbox_id for event in events} == sandbox_ids
    for event in events:
        assert event.actor_kind == "SYSTEM"
        assert event.details == {
            "count": 1,
            "reason": "ABANDONED_PENDING_RUN",
            "cutoff": cutoff.astimezone(UTC).isoformat(),
        }


def test_grace_period_preserves_live_sandbox(browser, pg_engine):
    from app.maintenance import purge_expired_sandboxes

    live = open_sandbox(browser())
    recent = open_sandbox(browser())
    expire_sandbox(pg_engine, recent.sandbox_id, age_hours=23)
    result = purge_expired_sandboxes(lambda: Session(pg_engine), InMemoryEvidenceStore())
    assert result.purged_sandboxes == 0
    with Session(pg_engine) as db:
        assert db.get(models.Sandbox, live.sandbox_id) is not None
        assert db.get(models.Sandbox, recent.sandbox_id) is not None


def stored_case(pg_engine, store):
    app = make_ai_app(evidence_store=store)
    with TestClient(app):
        customer = open_sandbox(TestClient(app))
        run = post_analysis(customer, text="Synthetic evidence").json()
        run_id = UUID(run["id"])
        key = make_evidence_key(customer.sandbox_id, run_id, "image/png")
        store.put(key, b"synthetic", "image/png")
        with pg_engine.begin() as conn:
            conn.execute(
                update(models.AiRun)
                .where(models.AiRun.id == run_id)
                .values(evidence_object_key=key, evidence_mime="image/png")
            )
        expire_sandbox(pg_engine, customer.sandbox_id)
    return customer, key


def test_failed_object_delete_preserves_retryable_sandbox(pg_engine):
    from app.maintenance import purge_expired_sandboxes

    class FailingDelete(InMemoryEvidenceStore):
        def delete(self, key):
            assert pg_engine.pool.checkedout() == 0
            raise EvidenceStorageError("secret-db-url-never-log")

    store = FailingDelete()
    customer, key = stored_case(pg_engine, store)
    result = purge_expired_sandboxes(lambda: Session(pg_engine), store)
    assert result.failed_sandboxes == 1 and result.purged_sandboxes == 0
    with Session(pg_engine) as db:
        assert db.get(models.Sandbox, customer.sandbox_id) is not None
        assert (
            db.scalar(
                select(models.AiRun.evidence_object_key).where(
                    models.AiRun.sandbox_id == customer.sandbox_id
                )
            )
            == key
        )
    store.delete = InMemoryEvidenceStore.delete.__get__(store)
    retry = purge_expired_sandboxes(lambda: Session(pg_engine), store)
    assert retry.purged_sandboxes == 1 and retry.failed_sandboxes == 0


def test_second_cleanup_is_safe(pg_engine):
    from app.maintenance import purge_expired_sandboxes

    class CheckingDelete(InMemoryEvidenceStore):
        def delete(self, key):
            assert pg_engine.pool.checkedout() == 0
            with Session(pg_engine) as db:
                assert (
                    db.scalar(
                        select(models.AiRun.id).where(models.AiRun.evidence_object_key == key)
                    )
                    is not None
                )
            super().delete(key)

    store = CheckingDelete()
    customer, key = stored_case(pg_engine, store)
    first = purge_expired_sandboxes(lambda: Session(pg_engine), store)
    assert first.purged_sandboxes == 1 and first.deleted_objects == 1
    with Session(pg_engine) as db:
        assert db.get(models.Sandbox, customer.sandbox_id) is None
        assert (
            db.scalar(
                select(func.count())
                .select_from(models.Actor)
                .where(models.Actor.sandbox_id == customer.sandbox_id)
            )
            == 0
        )
    assert key not in store.objects
    second = purge_expired_sandboxes(lambda: Session(pg_engine), store)
    assert second.purged_sandboxes == second.deleted_objects == second.failed_sandboxes == 0


def test_cli_redacts_failure_and_exits_nonzero(pg_engine, capsys):
    from app.maintenance import main

    class FailingDelete(InMemoryEvidenceStore):
        def delete(self, _key):
            raise EvidenceStorageError("secret-db-url-never-log")

    store = FailingDelete()
    stored_case(pg_engine, store)
    result = main(session_factory=lambda: Session(pg_engine), evidence_store=store)
    assert result == 1
    output = capsys.readouterr().out
    assert "secret-db-url" not in output and "postgresql" not in output
    assert json.loads(output)["failed_sandboxes"] == 1
    from app.maintenance import purge_expired_sandboxes

    store.delete = InMemoryEvidenceStore.delete.__get__(store)
    assert purge_expired_sandboxes(lambda: Session(pg_engine), store).failed_sandboxes == 0


def test_crash_after_upload_retains_cleanup_anchor(pg_engine):
    import pytest

    from app.auth.principal import Principal
    from app.investigation.service import AnalysisInput, analysis_view, create_analysis
    from app.maintenance import purge_expired_sandboxes
    from tests.ai_support import ScriptedModel, make_image_bytes
    from tests.conftest import guardian_test_settings

    class CrashAfterPut(InMemoryEvidenceStore):
        def put(self, key, content, mime):
            super().put(key, content, mime)
            raise SystemExit("Synthetic process death after storing evidence")

    app = make_ai_app()
    with TestClient(app):
        customer = open_sandbox(TestClient(app))
    store = CrashAfterPut()
    principal = Principal(
        customer.sandbox_id, UUID(customer.actor_id("Linh")), "CUSTOMER", "crash-test"
    )
    with pytest.raises(SystemExit):
        create_analysis(
            lambda: Session(pg_engine),
            principal,
            AnalysisInput(
                client_request_id=uuid4(), image_bytes=make_image_bytes(), image_mime="image/png"
            ),
            settings=guardian_test_settings(),
            evidence_store=store,
            reasoning_model=ScriptedModel([]),
        )
    with Session(pg_engine) as db:
        run = db.scalar(select(models.AiRun).where(models.AiRun.sandbox_id == customer.sandbox_id))
        assert run.evidence_object_key in store.objects
        assert run.evidence_mime is None
        assert analysis_view(run).evidence_available is False
        run_id = run.id
    with TestClient(app) as client:
        client.cookies.set("guardian_session", customer.client.cookies.get("guardian_session"))
        assert client.get(f"/api/v1/analyses/{run_id}/evidence").status_code == 404
    expire_sandbox(pg_engine, customer.sandbox_id)
    result = purge_expired_sandboxes(lambda: Session(pg_engine), store)
    assert result.purged_sandboxes == 1 and result.deleted_objects == 1
    assert not store.objects


def test_concurrent_purge_expired_sandboxes_converges_safely(pg_engine):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from app.maintenance import purge_expired_sandboxes

    store = InMemoryEvidenceStore()
    customer, key = stored_case(pg_engine, store)
    barrier = threading.Barrier(2, timeout=10)

    def worker():
        barrier.wait()
        return purge_expired_sandboxes(lambda: Session(pg_engine), store)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(worker)
        f2 = pool.submit(worker)
        r1, r2 = f1.result(timeout=15), f2.result(timeout=15)

    assert r1.failed_sandboxes == 0 and r2.failed_sandboxes == 0
    assert r1.purged_sandboxes + r2.purged_sandboxes == 1
    assert key not in store.objects
    with Session(pg_engine) as db:
        assert db.get(models.Sandbox, customer.sandbox_id) is None
