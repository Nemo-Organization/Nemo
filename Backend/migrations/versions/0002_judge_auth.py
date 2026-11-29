"""Judge credentials and revocable actor sessions.

Revision ID: 0002_judge_auth
Revises: 0001_guardian
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_judge_auth"
down_revision: str | Sequence[str] | None = "0001_guardian"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE_STATEMENTS: tuple[str, ...] = (
    """
CREATE TABLE judge_accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    username text NOT NULL UNIQUE
        CHECK (username ~ '^[a-z0-9][a-z0-9._-]{0,63}$'),
    password_hash text NOT NULL,
    batch_name text NOT NULL CHECK (batch_name ~ '^[a-z0-9][a-z0-9._-]{0,47}$'),
    workspace_index bigint NOT NULL CHECK (workspace_index >= 0),
    sandbox_id uuid NOT NULL REFERENCES sandboxes(id) ON DELETE CASCADE,
    actor_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (sandbox_id, actor_id),
    UNIQUE (id, sandbox_id, actor_id),
    UNIQUE (batch_name, workspace_index, actor_id),
    FOREIGN KEY (sandbox_id, actor_id) REFERENCES actors(sandbox_id, id) ON DELETE CASCADE
)
    """,
    """
ALTER TABLE auth_sessions ADD COLUMN judge_account_id uuid
    """,
    """
ALTER TABLE auth_sessions ADD CONSTRAINT auth_sessions_judge_binding_fk
    FOREIGN KEY (judge_account_id, sandbox_id, actor_id)
    REFERENCES judge_accounts(id, sandbox_id, actor_id) ON DELETE CASCADE
    """,
    """
ALTER TABLE auth_sessions ADD CONSTRAINT auth_sessions_judge_binding_check
    CHECK (judge_account_id IS NULL OR (kind = 'ACTOR' AND actor_id IS NOT NULL))
    """,
    """
CREATE TABLE login_rate_limits (
    bucket_key text PRIMARY KEY,
    judge_account_id uuid UNIQUE REFERENCES judge_accounts(id) ON DELETE CASCADE,
    window_started_at timestamptz NOT NULL,
    attempt_count bigint NOT NULL CHECK (attempt_count > 0)
)
    """,
)

DOWNGRADE_STATEMENTS: tuple[str, ...] = (
    "DROP TABLE login_rate_limits",
    "ALTER TABLE auth_sessions DROP CONSTRAINT auth_sessions_judge_binding_check",
    "ALTER TABLE auth_sessions DROP CONSTRAINT auth_sessions_judge_binding_fk",
    "ALTER TABLE auth_sessions DROP COLUMN judge_account_id",
    "DROP TABLE judge_accounts",
)


def upgrade() -> None:
    for statement in UPGRADE_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_STATEMENTS:
        op.execute(statement)
