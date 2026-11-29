from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.auth.judge import verify_password
from app.provision_judges import apply_manifest, generate_manifest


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
        assert len(accounts) == 10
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
            assert len(workspace_accounts) == 5
            assert {
                session.get(models.Actor, account.actor_id).display_name
                for account in workspace_accounts
            } == {"Linh", "An", "Binh", "Mai", "Ops"}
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
                == 12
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
            == 10
        )
