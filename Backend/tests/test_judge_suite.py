import json
import os
import stat
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from tests.conftest import BACKEND_ROOT

SCENARIO_COUNTS = {
    "MAIN_REFUND": (2, 1, 0),
    "FALSE_POSITIVE": (5, 2, 0),
    "INSUFFICIENT_EVIDENCE": (4, 1, None),
}
ACTORS = {"LINH", "AN", "BINH", "MAI", "SHOP", "OPS"}


def generate_suite(directory, *, expires_at, batch=None):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "app.provision_judge_suite",
            "generate",
            "--batch",
            batch or f"suite-{uuid4().hex[:12]}",
            "--expires-at",
            expires_at,
            "--out",
            str(directory),
        ],
        cwd=BACKEND_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_suite_cli_generates_ten_private_three_scenario_handouts(tmp_path):
    directory = tmp_path / "judge-suite"
    expires_at = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    result = generate_suite(directory, expires_at=expires_at, batch="techday-uat")

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout.strip() == "Generated 10 judge bundles, 30 workspaces, 180 credentials."
    index = read_json(directory / "suite.json")
    assert index["expires_at"] == expires_at
    assert set(index["scenarios"]) == set(SCENARIO_COUNTS)
    assert [bundle["bundle_index"] for bundle in index["bundles"]] == list(range(1, 11))
    assert len({scenario["batch_name"] for scenario in index["scenarios"].values()}) == 3
    usernames = set()
    passwords = set()
    for bundle in index["bundles"]:
        bundle_index = bundle["bundle_index"]
        handout = read_json(directory / bundle["handout"])
        assert handout["bundle_index"] == bundle_index
        assert handout["expires_at"] == expires_at
        assert set(handout["scenarios"]) == set(SCENARIO_COUNTS)
        for scenario, workspace in handout["scenarios"].items():
            scenario_info = index["scenarios"][scenario]
            manifest = read_json(directory / scenario_info["manifest"])
            assert manifest["scenario"] == scenario
            assert manifest["batch_name"] == scenario_info["batch_name"]
            assert len(manifest["workspaces"]) == 10
            assert bundle["workspaces"][scenario] == workspace["workspace_index"] == bundle_index
            assert manifest["workspaces"][bundle_index - 1] == workspace
            assert {account["actor"] for account in workspace["accounts"]} == ACTORS
            usernames.update(account["username"] for account in workspace["accounts"])
            passwords.update(account["password"] for account in workspace["accounts"])
    assert len(usernames) == len(passwords) == 180
    assert not any(secret in result.stdout for secret in usernames | passwords)
    if os.name != "nt":
        assert stat.S_IMODE(directory.stat().st_mode) == 0o700
        assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in directory.iterdir())

    repeated = generate_suite(directory, expires_at=expires_at, batch="techday-uat")
    assert repeated.returncode == 1 and repeated.stdout == ""
    assert read_json(directory / "suite.json") == index


def test_suite_cli_rejects_expired_or_in_repository_outputs(tmp_path):
    directory = tmp_path / "expired-suite"
    expired_at = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    expired = generate_suite(directory, expires_at=expired_at)
    assert expired.returncode == 1 and "Expiry must be in the future" in expired.stderr
    assert not directory.exists()

    inside_repository = BACKEND_ROOT / f"never-write-{uuid4().hex}"
    future = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    inside = generate_suite(inside_repository, expires_at=future)
    assert inside.returncode == 1 and "outside the Git repository" in inside.stderr
    assert not inside_repository.exists()


@pytest.mark.parametrize(
    "damage",
    [
        "missing",
        "swapped",
        "invalid-json",
        "wrong-expiry",
        "wrong-workspace",
        "wrong-password",
        "floating-index",
        "duplicate-key",
    ],
)
def test_read_suite_rejects_inconsistent_private_handouts(tmp_path, damage):
    from app.provision_judge_suite import generate_suite, read_suite

    directory = tmp_path / "judge-suite"
    expires_at = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    generate_suite(directory, batch_name="test-handout", expires_at=expires_at)
    path = directory / "judge-10.json"
    handout = read_json(path)

    if damage == "missing":
        path.unlink()
    elif damage == "swapped":
        other_path = directory / "judge-09.json"
        other_handout = other_path.read_bytes()
        other_path.write_bytes(path.read_bytes())
        path.write_bytes(other_handout)
    elif damage == "invalid-json":
        path.write_text('{"password":"synthetic-secret"', encoding="utf-8")
    elif damage == "duplicate-key":
        path.write_text('{"bundle_index":9,' + json.dumps(handout)[1:], encoding="utf-8")
    else:
        workspace = handout["scenarios"]["INSUFFICIENT_EVIDENCE"]
        if damage == "wrong-expiry":
            handout["expires_at"] = (datetime.now(UTC) + timedelta(days=8)).isoformat()
        elif damage == "wrong-workspace":
            workspace["workspace_index"] = 9
        elif damage == "wrong-password":
            workspace["accounts"][0]["password"] = "synthetic-secret"
        elif damage == "floating-index":
            handout["bundle_index"] = 10.0
        path.write_text(json.dumps(handout), encoding="utf-8")

    with pytest.raises(ValueError, match=r"^Invalid judge handout for bundle (9|10)\.$"):
        read_suite(directory)


def test_apply_suite_rejects_a_missing_last_handout_before_writing(tmp_path, pg_engine):
    from app.provision_judge_suite import apply_suite, generate_suite

    directory = tmp_path / "judge-suite"
    batch_name = f"suite-{uuid4().hex[:12]}"
    expires_at = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    generate_suite(directory, batch_name=batch_name, expires_at=expires_at)
    (directory / "judge-10.json").unlink()

    with pytest.raises(ValueError, match=r"^Invalid judge handout for bundle 10\.$"):
        apply_suite(pg_engine, directory)

    with Session(pg_engine) as session:
        assert (
            session.scalar(
                select(models.JudgeAccount.id).where(
                    models.JudgeAccount.batch_name.startswith(f"{batch_name}-")
                )
            )
            is None
        )


def normalized_rows(session, sandbox_id):
    accounts = session.scalars(
        select(models.Account).where(models.Account.sandbox_id == sandbox_id)
    )
    account_by_id = {account.id: account for account in accounts}
    orders = session.scalars(select(models.Order).where(models.Order.sandbox_id == sandbox_id))
    order_by_id = {order.id: order for order in orders}
    transfers = session.scalars(
        select(models.Transfer).where(models.Transfer.sandbox_id == sandbox_id)
    )
    reports = session.scalars(select(models.Report).where(models.Report.sandbox_id == sandbox_id))
    restrictions = session.scalars(
        select(models.RecipientRestriction).where(
            models.RecipientRestriction.sandbox_id == sandbox_id
        )
    )
    references = session.scalars(
        select(models.TraceReference).where(models.TraceReference.sandbox_id == sandbox_id)
    )
    return (
        {a.account_identifier: a.balance_vnd for a in account_by_id.values()},
        {o.order_reference: o.return_fee_vnd for o in order_by_id.values()},
        sorted(
            (account_by_id[t.recipient_account_id].account_identifier, t.amount_vnd, t.status)
            for t in transfers
        ),
        sorted((r.status, r.narrative) for r in reports),
        sorted((r.action, r.reason) for r in restrictions),
        {r.code: order_by_id[r.order_id].order_reference for r in references},
    )


def test_suite_apply_isolates_thirty_workspaces_and_preserves_issued_state(tmp_path, pg_engine):
    from app.provision_judge_suite import apply_suite

    directory = tmp_path / "judge-suite"
    expires_at = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    result = generate_suite(directory, expires_at=expires_at)
    assert result.returncode == 0, result.stderr
    index = read_json(directory / "suite.json")

    assert apply_suite(pg_engine, directory) == (30, 0)
    with Session(pg_engine) as session:
        all_sandboxes = set()
        for scenario, info in index["scenarios"].items():
            accounts = session.scalars(
                select(models.JudgeAccount).where(
                    models.JudgeAccount.batch_name == info["batch_name"]
                )
            ).all()
            assert len(accounts) == 60
            expected = None
            for bundle_index in range(1, 11):
                workspace = [
                    account for account in accounts if account.workspace_index == bundle_index
                ]
                assert len(workspace) == len({account.actor_id for account in workspace}) == 6
                (sandbox_id,) = {account.sandbox_id for account in workspace}
                assert sandbox_id not in all_sandboxes
                all_sandboxes.add(sandbox_id)
                sandbox = session.get(models.Sandbox, sandbox_id)
                assert sandbox.scenario == scenario
                assert sandbox.expires_at == datetime.fromisoformat(expires_at)
                normalized = normalized_rows(session, sandbox_id)
                expected = normalized if expected is None else expected
                assert expected == normalized
                balances, fees, transfers, reports, restrictions, references = normalized
                assert balances["DEMO-WALLET-0001"] == 10_000_000
                assert balances["DEMO-ACCT-1001"] == 1_900_000
                assert len(transfers) == 12 and len(fees) == 7
                assert (len(reports), len(restrictions), fees["SHOP-4502"]) == SCENARIO_COUNTS[
                    scenario
                ]
                assert references["A-017"] == "SHOP-4502"
        assert len(all_sandboxes) == 30

        changed = session.scalar(
            select(models.Account)
            .where(
                models.Account.sandbox_id.in_(all_sandboxes),
                models.Account.account_identifier == "DEMO-WALLET-0001",
            )
            .limit(1)
        )
        changed_id = changed.id
        changed.balance_vnd -= 20_000
        session.commit()

    assert apply_suite(pg_engine, directory) == (0, 30)
    with Session(pg_engine) as session:
        assert session.get(models.Account, changed_id).balance_vnd == 9_980_000
