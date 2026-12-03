"""Generate private judge credential manifests and apply them to isolated fixture sandboxes."""

import argparse
import json
import os
import re
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models
from app.auth.judge import hash_password, normalize_username, verify_password
from app.db import create_database_engine
from app.demo import fixtures
from app.settings import Settings

LEGACY_ACTOR_KEYS = frozenset(("LINH", "AN", "BINH", "MAI", "OPS"))
ACTOR_ORDER = ("LINH", "AN", "BINH", "MAI", "SHOP", "OPS")
_BATCH_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{0,47}$")


def _batch_name(value: str) -> str:
    if not _BATCH_PATTERN.fullmatch(value):
        raise ValueError("Batch name must be 1-48 lowercase ASCII letters, digits, dot, _ or -.")
    return value


def _parse_expiry(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Expiry must be an ISO 8601 date-time with a UTC offset.") from None
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Expiry must be an ISO 8601 date-time with a UTC offset.")
    return result.astimezone(UTC)


def _expires_at(value: str) -> datetime:
    result = _parse_expiry(value)
    if result <= datetime.now(UTC):
        raise ValueError("Expiry must be in the future.")
    return result


def external_credential_path(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    source_root = Path(__file__).resolve().parents[1]
    # The checkout nests the backend under Nemo; Docker copies it directly into /app.
    if source_root.name == "Backend":
        source_root = source_root.parent
    try:
        resolved.relative_to(source_root)
    except ValueError:
        return resolved
    raise ValueError("Credential manifests must be stored outside the Git repository.")


def generate_manifest(
    *, batch_name: str, count: int, scenario: str, expires_at: str
) -> dict[str, Any]:
    batch = _batch_name(batch_name)
    if count < 1 or count > 32:
        raise ValueError("Count must be between 1 and 32 workspaces.")
    if scenario not in ("MAIN_REFUND", "FALSE_POSITIVE", "INSUFFICIENT_EVIDENCE"):
        raise ValueError("Unsupported fixture scenario.")
    expiry = _expires_at(expires_at)
    workspaces = []
    for workspace_index in range(1, count + 1):
        accounts = []
        for actor_key in ACTOR_ORDER:
            username = normalize_username(f"{batch}-w{workspace_index}-{actor_key.lower()}")
            if username is None:
                raise ValueError("Generated username exceeds the supported format.")
            accounts.append(
                {
                    "actor": actor_key,
                    "username": username,
                    "password": secrets_token(),
                }
            )
        workspaces.append({"workspace_index": workspace_index, "accounts": accounts})
    return {
        "version": 1,
        "batch_name": batch,
        "scenario": scenario,
        "expires_at": expiry.isoformat(),
        "workspaces": workspaces,
    }


_PASSWORD_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"
_PASSWORD_LENGTH = 12


def secrets_token() -> str:
    return "".join(secrets.choice(_PASSWORD_ALPHABET) for _ in range(_PASSWORD_LENGTH))


def write_manifest(path: Path, manifest: dict[str, Any]) -> Path:
    output = external_credential_path(path)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    descriptor = os.open(output, flags, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(manifest, file, ensure_ascii=True, indent=2)
            file.write("\n")
        if os.name != "nt":
            os.chmod(output, 0o600)
    except OSError:
        output.unlink(missing_ok=True)
        raise
    return output


def read_manifest(path: Path) -> dict[str, Any]:
    source = external_credential_path(path)
    with source.open(encoding="utf-8") as file:
        return validate_manifest(json.load(file))


def validate_manifest(manifest: Any) -> dict[str, Any]:
    if not isinstance(manifest, dict) or manifest.get("version") != 1:
        raise ValueError("Unsupported credential manifest.")
    batch_value = manifest.get("batch_name")
    if not isinstance(batch_value, str):
        raise ValueError("Batch name is missing or invalid.")
    batch = _batch_name(batch_value)
    scenario = manifest.get("scenario")
    if scenario not in ("MAIN_REFUND", "FALSE_POSITIVE", "INSUFFICIENT_EVIDENCE"):
        raise ValueError("Unsupported fixture scenario.")
    expires_text = manifest.get("expires_at")
    if not isinstance(expires_text, str):
        raise ValueError("Expiry must be an ISO 8601 date-time with a UTC offset.")
    expiry = _parse_expiry(expires_text)
    workspaces = manifest.get("workspaces")
    if not isinstance(workspaces, list) or not workspaces:
        raise ValueError("Manifest must contain at least one workspace.")
    if len(workspaces) > 32:
        raise ValueError("Manifest cannot contain more than 32 workspaces.")
    indexes: set[int] = set()
    usernames: set[str] = set()
    batch_actors: set[str] | None = None
    for workspace in workspaces:
        if not isinstance(workspace, dict):
            raise ValueError("Malformed workspace entry.")
        index = workspace.get("workspace_index")
        accounts = workspace.get("accounts")
        if not isinstance(index, int) or isinstance(index, bool) or index < 1 or index in indexes:
            raise ValueError("Workspace indexes must be unique positive integers.")
        indexes.add(index)
        if not isinstance(accounts, list):
            raise ValueError("Malformed workspace accounts.")
        actors: set[str] = set()
        for entry in accounts:
            if not isinstance(entry, dict):
                raise ValueError("Malformed account entry.")
            actor = entry.get("actor")
            if not isinstance(actor, str) or actor in actors:
                raise ValueError("Manifest has an invalid or duplicate actor.")
            actors.add(actor)
            username = entry.get("username")
            password = entry.get("password")
            if (
                not isinstance(username, str)
                or normalize_username(username) != username
                or not isinstance(password, str)
                or not 1 <= len(password) <= 128
                or username in usernames
            ):
                raise ValueError("Manifest has an invalid or duplicate credential.")
            usernames.add(username)
        if actors not in (LEGACY_ACTOR_KEYS, set(ACTOR_ORDER)):
            raise ValueError(
                "Each workspace must contain all current or all legacy actor accounts."
            )
        if batch_actors is None:
            batch_actors = actors
        elif batch_actors != actors:
            raise ValueError("Every workspace in a batch must contain the same actors.")
    manifest["batch_name"] = batch
    manifest["expires_at"] = expiry.isoformat()
    return manifest


def _existing_batch(session: Session, manifest: dict[str, Any]) -> bool:
    batch = manifest["batch_name"]
    rows = session.scalars(
        select(models.JudgeAccount).where(models.JudgeAccount.batch_name == batch)
    ).all()
    if not rows:
        return False
    expected: dict[tuple[int, str], tuple[str, str]] = {
        (workspace["workspace_index"], account["actor"]): (
            account["username"],
            account["password"],
        )
        for workspace in manifest["workspaces"]
        for account in workspace["accounts"]
    }
    if len(rows) != len(expected):
        raise ValueError("An incomplete batch already exists; refusing to alter issued data.")
    seen: set[tuple[int, str]] = set()
    sandbox_by_index: dict[int, Any] = {}
    actor_by_username = {username: actor for (_, actor), (username, _) in expected.items()}
    actor_ids = {row.actor_id for row in rows}
    actors = {
        actor.id: actor
        for actor in session.scalars(select(models.Actor).where(models.Actor.id.in_(actor_ids)))
    }
    for row in rows:
        actor_key = actor_by_username.get(row.username, "")
        key = (row.workspace_index, actor_key)
        if key not in expected or key in seen:
            raise ValueError("Existing batch conflicts with the credential manifest.")
        username, password = expected[key]
        if row.username != username or not verify_password(password, row.password_hash):
            raise ValueError("Existing batch credentials do not match this manifest.")
        expected_actor = fixtures.ACTORS.get(actor_key)
        actor = actors.get(row.actor_id)
        if (
            expected_actor is None
            or actor is None
            or actor.sandbox_id != row.sandbox_id
            or actor.role != expected_actor.role
            or actor.display_name != expected_actor.display_name
        ):
            raise ValueError("Existing batch actor bindings conflict with the credential manifest.")
        seen.add(key)
        previous_sandbox = sandbox_by_index.setdefault(row.workspace_index, row.sandbox_id)
        if previous_sandbox != row.sandbox_id:
            raise ValueError("Existing batch workspace actors do not share one sandbox.")
    if seen != set(expected):
        raise ValueError("Existing batch conflicts with the credential manifest.")
    for workspace in manifest["workspaces"]:
        sandbox_id = sandbox_by_index.get(workspace["workspace_index"])
        sandbox = session.get(models.Sandbox, sandbox_id) if sandbox_id else None
        expiry = datetime.fromisoformat(manifest["expires_at"])
        if (
            sandbox is None
            or sandbox.scenario != manifest["scenario"]
            or sandbox.expires_at.astimezone(UTC) != expiry
        ):
            raise ValueError("Existing batch scenario or expiry differs from this manifest.")
    return True


def apply_manifest(engine, manifest: dict[str, Any]) -> tuple[int, bool]:
    manifest = validate_manifest(manifest)
    usernames = [
        account["username"]
        for workspace in manifest["workspaces"]
        for account in workspace["accounts"]
    ]
    with Session(engine) as session, session.begin():
        session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:batch, 0))"),
            {"batch": manifest["batch_name"]},
        )
        if _existing_batch(session, manifest):
            return len(manifest["workspaces"]), False
        expiry = datetime.fromisoformat(manifest["expires_at"])
        if expiry <= session.scalar(select(func.now())):
            raise ValueError("Expiry must be in the future for a new batch.")
        collision = session.scalar(
            select(models.JudgeAccount.username)
            .where(models.JudgeAccount.username.in_(usernames))
            .limit(1)
        )
        if collision is not None:
            raise ValueError("A manifest username is already issued in a different batch.")
        now = session.scalar(select(func.now()))
        for workspace in manifest["workspaces"]:
            seeded = fixtures.seed_sandbox(
                session,
                manifest["scenario"],
                created_at=now,
                expires_at=expiry,
                include_shop=len(workspace["accounts"]) == len(ACTOR_ORDER),
            )
            accounts = [
                models.JudgeAccount(
                    username=account["username"],
                    password_hash=hash_password(account["password"]),
                    batch_name=manifest["batch_name"],
                    workspace_index=workspace["workspace_index"],
                    sandbox_id=seeded.id,
                    actor_id=seeded.actors[account["actor"]].id,
                )
                for account in workspace["accounts"]
            ]
            session.add_all(accounts)
            session.flush()
    return len(manifest["workspaces"]), True


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="create a private credential manifest")
    generate.add_argument("--batch", required=True)
    generate.add_argument("--count", type=int, default=4)
    generate.add_argument(
        "--scenario",
        choices=("MAIN_REFUND", "FALSE_POSITIVE", "INSUFFICIENT_EVIDENCE"),
        default="MAIN_REFUND",
    )
    generate.add_argument("--expires-at", required=True)
    generate.add_argument("--out", required=True, type=Path)
    apply = commands.add_parser("apply", help="seed isolated sandboxes from a manifest")
    apply.add_argument("--manifest", required=True, type=Path)
    return parser.parse_args()


def main() -> int:
    arguments = _parse_args()
    try:
        if arguments.command == "generate":
            manifest = generate_manifest(
                batch_name=arguments.batch,
                count=arguments.count,
                scenario=arguments.scenario,
                expires_at=arguments.expires_at,
            )
            write_manifest(arguments.out, manifest)
            print(f"Generated credentials for {len(manifest['workspaces'])} workspaces.")
            return 0
        manifest = read_manifest(arguments.manifest)
        settings = Settings()
        engine = create_database_engine(settings)
        try:
            count, created = apply_manifest(engine, manifest)
        finally:
            engine.dispose()
        result = "created" if created else "already applied"
        print(f"Judge provisioning {result}: {count} workspaces.")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Judge provisioning failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
