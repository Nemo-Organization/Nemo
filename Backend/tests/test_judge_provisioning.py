from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models, provision_judges
from app.auth.judge import verify_password
from app.provision_judges import apply_manifest, generate_manifest


@pytest.mark.parametrize(
    ("module_path", "protected_dir"),
    [
        ("Nemo/Backend/app/provision_judges.py", "Nemo"),
        ("app/app/provision_judges.py", "app"),
    ],
)
def test_credential_paths_protect_checkout_or_image_source_root(
    tmp_path, monkeypatch, module_path, protected_dir
):
    monkeypatch.setattr(provision_judges, "__file__", str(tmp_path / module_path))

    with pytest.raises(ValueError, match="outside the Git repository"):
        provision_judges.external_credential_path(tmp_path / protected_dir / "private/judge.json")

    external_path = tmp_path / "tmp" / "private" / "judge.json"
    assert provision_judges.external_credential_path(external_path) == external_path.resolve()


def test_generated_judge_passwords_are_compact_and_unique():
    manifest = generate_manifest(
        batch_name="compact-pwd-check",
        count=3,
        scenario="MAIN_REFUND",
        expires_at=(datetime.now(UTC) + timedelta(days=7)).isoformat(),
    )
    passwords = [
        account["password"]
        for workspace in manifest["workspaces"]
        for account in workspace["accounts"]
    ]
    assert len(passwords) == 18
    assert len(set(passwords)) == 18
    allowed = set(provision_judges._PASSWORD_ALPHABET)
    assert all(len(pwd) == 12 and pwd.isalnum() and set(pwd) <= allowed for pwd in passwords)


def test_provisioned_workspaces_are_complete_isolated_and_idempotent(pg_engine):
    batch = f"provision-{uuid4().hex[:12]}"
    manifest = generate_manifest(
        batch_name=batch,
        count=2,
        scenario="MAIN_REFUND",
        expires_at=(datetime.now(UTC) + timedelta(days=7)).isoformat(),
    )

    assert apply_manifest(pg_engine, manifest) == (2, True)
    with Session(pg_engine) as session:
        linh = next(
            account
            for account in session.scalars(
                select(models.JudgeAccount).where(
                    models.JudgeAccount.batch_name == batch,
                    models.JudgeAccount.workspace_index == 1,
                )
            )
            if account.username.endswith("-linh")
        )
        wallet = session.scalar(
            select(models.Account).where(
                models.Account.sandbox_id == linh.sandbox_id,
                models.Account.owner_actor_id == linh.actor_id,
            )
        )
        issued_balance = wallet.balance_vnd
        wallet_id = wallet.id
        wallet.balance_vnd += 1
        session.commit()

    assert apply_manifest(pg_engine, manifest) == (2, False)

    with Session(pg_engine) as session:
        assert session.get(models.Account, wallet_id).balance_vnd == issued_balance + 1
        accounts = session.scalars(
            select(models.JudgeAccount)
            .where(models.JudgeAccount.batch_name == batch)
            .order_by(models.JudgeAccount.workspace_index, models.JudgeAccount.username)
        ).all()
        assert len(accounts) == 12
        sandboxes = {
            index: {row.sandbox_id for row in accounts if row.workspace_index == index}
            for index in (1, 2)
        }
        assert all(len(sandbox_ids) == 1 for sandbox_ids in sandboxes.values())
        assert sandboxes[1].isdisjoint(sandboxes[2])

        for workspace in manifest["workspaces"]:
            sandbox_id = next(iter(sandboxes[workspace["workspace_index"]]))
            workspace_accounts = [
                account
                for account in accounts
                if account.workspace_index == workspace["workspace_index"]
            ]
            assert len(workspace_accounts) == 6
            assert {
                session.get(models.Actor, account.actor_id).display_name
                for account in workspace_accounts
            } == {"Linh", "An", "Binh", "Mai", "Corner Cafe (synthetic)", "Ops"}
            for issued in workspace["accounts"]:
                provisioned = next(
                    account
                    for account in workspace_accounts
                    if account.username == issued["username"]
                )
                assert provisioned.password_hash != issued["password"]
                assert verify_password(issued["password"], provisioned.password_hash)
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(models.Transfer)
                    .where(models.Transfer.sandbox_id == sandbox_id)
                )
                == 17
            )
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(models.Order)
                    .where(models.Order.sandbox_id == sandbox_id)
                )
                == 7
            )

    conflicting = {
        **manifest,
        "workspaces": [
            {
                **workspace,
                "accounts": [
                    {
                        **account,
                        "password": "changed-private-password",
                    }
                    if account["actor"] == "LINH"
                    else account
                    for account in workspace["accounts"]
                ],
            }
            if workspace["workspace_index"] == 1
            else workspace
            for workspace in manifest["workspaces"]
        ],
    }

    with pytest.raises(ValueError, match="credentials do not match"):
        apply_manifest(pg_engine, conflicting)

    with Session(pg_engine) as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(models.JudgeAccount)
                .where(models.JudgeAccount.batch_name == batch)
            )
            == 12
        )


def test_legacy_manifest_preserves_the_original_five_actor_fixture(pg_engine):
    manifest = generate_manifest(
        batch_name=f"legacy-{uuid4().hex[:12]}",
        count=1,
        scenario="MAIN_REFUND",
        expires_at=(datetime.now(UTC) + timedelta(days=7)).isoformat(),
    )
    accounts = manifest["workspaces"][0]["accounts"]
    manifest["workspaces"][0]["accounts"] = [a for a in accounts if a["actor"] != "SHOP"]
    assert len(manifest["workspaces"][0]["accounts"]) == 5
    assert apply_manifest(pg_engine, manifest) == (1, True)

    with Session(pg_engine) as session:
        issued = session.scalars(
            select(models.JudgeAccount).where(
                models.JudgeAccount.batch_name == manifest["batch_name"]
            )
        ).all()
        assert len(issued) == 5
        sandbox_id = issued[0].sandbox_id
        assert set(
            session.scalars(
                select(models.Actor.display_name).where(models.Actor.sandbox_id == sandbox_id)
            )
        ) == {"Linh", "An", "Binh", "Mai", "Ops"}
        cafe = session.scalar(
            select(models.Account).where(
                models.Account.sandbox_id == sandbox_id,
                models.Account.account_identifier == "DEMO-ACCT-1001",
            )
        )
        assert cafe.owner_actor_id is None
        assert cafe.balance_vnd == 1_900_000
        cafe.balance_vnd += 1
        cafe_id = cafe.id
        session.commit()

    assert apply_manifest(pg_engine, manifest) == (1, False)
    with Session(pg_engine) as session:
        assert session.get(models.Account, cafe_id).balance_vnd == 1_900_001
