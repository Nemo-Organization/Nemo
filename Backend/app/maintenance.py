"""One-shot expiry, abandoned-run recovery and retryable private evidence cleanup.

Run with the separate cleanup database owner: ``python -m app.maintenance``.
Only redacted counts are printed; there is no public HTTP maintenance route.
"""

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app import models
from app.auth.principal import SystemPrincipal
from app.db import create_database_engine
from app.evidence.storage import EvidenceStorageError, EvidenceStore, build_evidence_store
from app.operations.audit import append_audit
from app.settings import Settings
from app.transfers.expiry import expire_due_transfers, maintenance_request_id
from app.transfers.locking import database_clock

SessionFactory = Callable[[], Session]


@dataclass(frozen=True, slots=True)
class CleanupResult:
    purged_sandboxes: int = 0
    deleted_objects: int = 0
    failed_sandboxes: int = 0


def sweep_transfers(session_factory: SessionFactory) -> int:
    with session_factory() as session:
        return expire_due_transfers(session)


def reconcile_stale_runs(session: Session, cutoff: datetime) -> int:
    """Conditionally time out abandoned PENDING runs; completed runs remain immutable."""
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise ValueError("Stale cutoff must be timezone-aware.")
    rows = (
        session.execute(
            update(models.AiRun)
            .where(
                models.AiRun.status == "PENDING",
                models.AiRun.created_at <= cutoff,
            )
            .values(
                status="TIMED_OUT", error_code="MODEL_TIMEOUT", finished_at=func.clock_timestamp()
            )
            .returning(models.AiRun.sandbox_id)
        )
        .scalars()
        .all()
    )
    for sandbox_id, count in Counter(rows).items():
        append_audit(
            session,
            SystemPrincipal(sandbox_id, maintenance_request_id()),
            "AI_RUNS_TIMED_OUT",
            "AI_RUN",
            None,
            {"count": count, "reason": "ABANDONED_PENDING_RUN", "cutoff": cutoff},
        )
    session.commit()
    return len(rows)


def purge_expired_sandboxes(
    session_factory: SessionFactory, evidence_store: EvidenceStore, *, grace_seconds: int = 86400
) -> CleanupResult:
    """Delete private objects first, with no open DB connection during storage I/O.

    Expired sandboxes are immutable. Concurrent jobs may delete the same object idempotently;
    the conditional final DELETE returns a sandbox at most once. Any failed object retains
    its sandbox and key rows as the durable retry anchor, even after partial storage success.
    """
    if grace_seconds < 0:
        raise ValueError("Cleanup grace cannot be negative.")
    grace = timedelta(seconds=grace_seconds)
    with session_factory() as session:
        cutoff = database_clock(session) - grace
        sandbox_ids = session.scalars(
            select(models.Sandbox.id)
            .where(models.Sandbox.expires_at <= cutoff)
            .order_by(models.Sandbox.id)
        ).all()
    purged = deleted_objects = failures = 0
    for sandbox_id in sandbox_ids:
        with session_factory() as session:
            keys = session.scalars(
                select(models.AiRun.evidence_object_key)
                .where(
                    models.AiRun.sandbox_id == sandbox_id,
                    models.AiRun.evidence_object_key.is_not(None),
                )
                .distinct()
                .order_by(models.AiRun.evidence_object_key)
            ).all()
        failed = False
        for key in keys:
            if not key.startswith(f"sandboxes/{sandbox_id}/analyses/"):
                failed = True
                continue
            try:
                evidence_store.delete(key)
                deleted_objects += 1
            except EvidenceStorageError:
                failed = True
        if failed:
            failures += 1
            with session_factory() as session:
                if session.get(models.Sandbox, sandbox_id) is not None:
                    append_audit(
                        session,
                        SystemPrincipal(sandbox_id, maintenance_request_id()),
                        "SANDBOX_CLEANUP_FAILED",
                        "SANDBOX",
                        sandbox_id,
                        {"reason": "EVIDENCE_DELETE_INCOMPLETE"},
                    )
                    session.commit()
            continue
        with session_factory() as session:
            removed = session.scalar(
                delete(models.Sandbox)
                .where(
                    models.Sandbox.id == sandbox_id,
                    models.Sandbox.expires_at <= database_clock(session) - grace,
                )
                .returning(models.Sandbox.id)
            )
            session.commit()
            purged += int(removed is not None)
    return CleanupResult(
        purged_sandboxes=purged, deleted_objects=deleted_objects, failed_sandboxes=failures
    )


def main(
    *,
    session_factory: SessionFactory | None = None,
    evidence_store: EvidenceStore | None = None,
    settings: Settings | None = None,
) -> int:
    engine = None
    try:
        if session_factory is None:
            configuration = settings if settings is not None else Settings()
            if configuration.database_url is None:
                print(json.dumps({"error": "DATABASE_NOT_CONFIGURED"}))
                return 2
            engine = create_database_engine(configuration)
            session_factory = sessionmaker(engine)
            evidence_store = evidence_store or build_evidence_store(configuration)
        if evidence_store is None:
            raise ValueError(
                "An explicit evidence store is required for an injected session factory."
            )
        expired = sweep_transfers(session_factory)
        with session_factory() as session:
            cutoff = database_clock(session) - timedelta(seconds=120)
            recovered = reconcile_stale_runs(session, cutoff)
        cleanup = purge_expired_sandboxes(session_factory, evidence_store)
        print(
            json.dumps(
                {"expired_transfers": expired, "timed_out_runs": recovered, **asdict(cleanup)},
                sort_keys=True,
            )
        )
        return 1 if cleanup.failed_sandboxes else 0
    except Exception:
        # The CLI boundary also covers SDK/adapter configuration errors, whose raw
        # exception text can contain an endpoint, connection string or credentials.
        print(json.dumps({"error": "MAINTENANCE_UNAVAILABLE"}))
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
