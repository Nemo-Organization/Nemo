"""Judge credential login, bounded password verification and revocable actor sessions."""

import base64
import hashlib
import hmac
import re
import secrets
import threading
from dataclasses import dataclass
from datetime import timedelta
from typing import cast
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app import models
from app.api import schemas
from app.auth import service
from app.auth.principal import Principal, Role
from app.errors import ApplicationError
from app.settings import Settings

_SCRYPT_N = 1 << 14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_SALT_BYTES = 16
_SCRYPT_KEY_BYTES = 32
_SCRYPT_MAX_MEMORY = 64 * 1024 * 1024
_KDF_SLOTS = threading.BoundedSemaphore(4)
_USERNAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_UNKNOWN_BUCKET = "unknown"
_GLOBAL_BUCKET = "global"
_ACCOUNT_ATTEMPT_LIMIT = 8
_GLOBAL_ATTEMPT_LIMIT = 120


@dataclass(frozen=True, slots=True)
class LoginResult:
    me: schemas.Me
    issued: service.IssuedSession


def normalize_username(username: str) -> str | None:
    if not username.isascii():
        return None
    normalized = username.lower()
    return normalized if _USERNAME_PATTERN.fullmatch(normalized) else None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(_SCRYPT_SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_KEY_BYTES,
        maxmem=_SCRYPT_MAX_MEMORY,
    )
    return "$".join(
        (
            "scrypt",
            "1",
            str(_SCRYPT_N),
            str(_SCRYPT_R),
            str(_SCRYPT_P),
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(derived).decode("ascii"),
        )
    )


def _verify_hash(password: str, encoded: str) -> bool:
    kind, version, n_value, r_value, p_value, salt_value, expected_value = encoded.split("$")
    if (kind, version) != ("scrypt", "1"):
        raise ValueError("Unsupported judge password hash version.")
    n, r, p = int(n_value), int(r_value), int(p_value)
    if (n, r, p) != (_SCRYPT_N, _SCRYPT_R, _SCRYPT_P):
        raise ValueError("Unsupported judge password hash parameters.")
    salt = base64.urlsafe_b64decode(salt_value.encode("ascii"))
    expected = base64.urlsafe_b64decode(expected_value.encode("ascii"))
    actual = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=len(expected),
        maxmem=_SCRYPT_MAX_MEMORY,
    )
    return hmac.compare_digest(actual, expected)


def verify_password(password: str, encoded: str) -> bool:
    return _verify_hash(password, encoded)


_DUMMY_PASSWORD_HASH = hash_password("guardian/dummy-judge-account/v1")


def _credentials_error() -> ApplicationError:
    return ApplicationError(401, "INVALID_CREDENTIALS", "Invalid username or password.")


def _rate_limit_error(retry_after: int) -> ApplicationError:
    return ApplicationError(
        429,
        "LOGIN_RATE_LIMITED",
        "Too many sign-in attempts. Try again shortly.",
        headers={"Retry-After": str(retry_after)},
    )


def _increment_bucket(
    session: Session, bucket_key: str, judge_account_id: UUID | None = None
) -> tuple[int, int]:
    result = session.execute(
        text(
            """
            INSERT INTO login_rate_limits
                (bucket_key, judge_account_id, window_started_at, attempt_count)
            VALUES (:bucket_key, :judge_account_id, statement_timestamp(), 1)
            ON CONFLICT (bucket_key) DO UPDATE SET
                attempt_count = CASE
                    WHEN login_rate_limits.window_started_at <=
                        statement_timestamp() - interval '1 minute' THEN 1
                    ELSE login_rate_limits.attempt_count + 1
                END,
                window_started_at = CASE
                    WHEN login_rate_limits.window_started_at <=
                        statement_timestamp() - interval '1 minute' THEN statement_timestamp()
                    ELSE login_rate_limits.window_started_at
                END
            RETURNING attempt_count,
                greatest(
                    1,
                    ceil(extract(epoch FROM (
                        login_rate_limits.window_started_at + interval '1 minute'
                        - statement_timestamp()
                    )))::integer
                )
            """
        ),
        {"bucket_key": bucket_key, "judge_account_id": judge_account_id},
    ).one()
    return result[0], result[1]


def _charge_attempts(session: Session, account_id: UUID | None) -> None:
    global_count, global_retry = _increment_bucket(session, _GLOBAL_BUCKET)
    bucket = f"account:{account_id}" if account_id is not None else _UNKNOWN_BUCKET
    bucket_count, bucket_retry = _increment_bucket(session, bucket, account_id)
    session.commit()
    retry_after = 0
    if global_count > _GLOBAL_ATTEMPT_LIMIT:
        retry_after = max(retry_after, global_retry)
    if bucket_count > (_ACCOUNT_ATTEMPT_LIMIT if account_id is not None else _GLOBAL_ATTEMPT_LIMIT):
        retry_after = max(retry_after, bucket_retry)
    if retry_after:
        raise _rate_limit_error(retry_after)


def _verify_limited(password: str, encoded: str) -> bool:
    if not _KDF_SLOTS.acquire(blocking=False):
        raise _rate_limit_error(1)
    try:
        return _verify_hash(password, encoded)
    finally:
        _KDF_SLOTS.release()


def login(
    session: Session,
    *,
    username: str,
    password: SecretStr,
    previous_actor_token: str | None,
    settings: Settings,
    request_id: str,
) -> LoginResult:
    normalized = normalize_username(username)
    account = (
        session.scalar(
            select(models.JudgeAccount).where(models.JudgeAccount.username == normalized)
        )
        if normalized is not None
        else None
    )
    password_hash = account.password_hash if account is not None else _DUMMY_PASSWORD_HASH
    account_id = account.id if account is not None else None
    _charge_attempts(session, account_id)

    password_value = password.get_secret_value()
    if not _verify_limited(password_value, password_hash) or account is None:
        raise _credentials_error()

    active = session.execute(
        select(models.JudgeAccount, models.Actor, models.Sandbox)
        .join(
            models.Actor,
            (models.Actor.sandbox_id == models.JudgeAccount.sandbox_id)
            & (models.Actor.id == models.JudgeAccount.actor_id),
        )
        .join(models.Sandbox, models.Sandbox.id == models.JudgeAccount.sandbox_id)
        .where(
            models.JudgeAccount.id == account_id,
            models.Sandbox.expires_at > text("now()"),
        )
    ).one_or_none()
    if active is None:
        raise _credentials_error()
    account, actor, sandbox = active
    now = session.execute(text("SELECT now()")).scalar_one()
    issued = service.issue_session(
        session,
        sandbox_id=sandbox.id,
        kind="ACTOR",
        actor_id=actor.id,
        judge_account_id=account.id,
        expires_at=min(now + timedelta(seconds=settings.session_ttl_seconds), sandbox.expires_at),
        now=now,
    )
    service.revoke_presented_actor_session(session, previous_actor_token)
    session.commit()
    principal = Principal(
        sandbox_id=sandbox.id,
        actor_id=actor.id,
        role=cast(Role, actor.role),
        request_id=request_id,
    )
    return LoginResult(
        me=service.get_me(session, principal, issued.token),
        issued=issued,
    )


def logout(session: Session, principal: Principal, token: str) -> None:
    session.execute(
        update(models.AuthSession)
        .where(
            models.AuthSession.token_hash == service.hash_secret(token),
            models.AuthSession.sandbox_id == principal.sandbox_id,
            models.AuthSession.actor_id == principal.actor_id,
            models.AuthSession.kind == "ACTOR",
            models.AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=text("now()"))
    )
    session.commit()
