"""Private object storage protocol and Neon-compatible S3 implementation.

Object keys are always server-generated and scoped to (sandbox_id, run_id); user filenames or
paths never reach storage. Bucket, endpoint, region and credentials come exclusively from
explicit `evidence_s3_*` settings so they never collide with Bedrock AWS credentials.
"""

from __future__ import annotations

import secrets
import threading
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.evidence.validation import MIME_TO_EXT
from app.settings import Settings


class EvidenceStorageError(Exception):
    """Raised when private evidence storage is unavailable or fails."""


class EvidenceNotFoundError(EvidenceStorageError):
    """Raised when an expected evidence object does not exist in storage."""


@dataclass(frozen=True, slots=True)
class StoredEvidence:
    content: bytes
    mime: str


class EvidenceStore(Protocol):
    def put(self, key: str, content: bytes, mime: str) -> None: ...
    def get(self, key: str) -> StoredEvidence: ...
    def delete(self, key: str) -> None: ...


def make_evidence_key(sandbox_id: UUID, run_id: UUID, mime: str) -> str:
    ext = MIME_TO_EXT.get(mime, "bin")
    return f"sandboxes/{sandbox_id}/analyses/{run_id}/{secrets.token_hex(16)}.{ext}"


class S3EvidenceStore:
    """Private S3-compatible object store configured for Neon Object Storage."""

    def __init__(
        self,
        *,
        bucket: str,
        endpoint_url: str,
        region: str,
        access_key_id: str,
        secret_access_key: str,
    ) -> None:
        self.bucket = bucket
        self.endpoint_url = endpoint_url
        self.region = region
        session = boto3.session.Session(
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name=region,
        )
        self._client: Any = session.client(
            "s3",
            endpoint_url=endpoint_url,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=5,
                read_timeout=10,
                retries={"max_attempts": 1},
            ),
        )

    def put(self, key: str, content: bytes, mime: str) -> None:
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=content,
                ContentType=mime,
            )
        except (ClientError, BotoCoreError) as exc:
            raise EvidenceStorageError("Failed to store private evidence.") from exc

    def get(self, key: str) -> StoredEvidence:
        try:
            response = self._client.get_object(Bucket=self.bucket, Key=key)
            stream = response["Body"]
            try:
                body = stream.read()
            finally:
                close = getattr(stream, "close", None)
                if callable(close):
                    close()
            mime = response.get("ContentType") or "application/octet-stream"
            return StoredEvidence(content=body, mime=mime)
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise EvidenceNotFoundError("Evidence object not found.") from exc
            raise EvidenceStorageError("Failed to retrieve private evidence.") from exc
        except BotoCoreError as exc:
            raise EvidenceStorageError("Failed to retrieve private evidence.") from exc

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self.bucket, Key=key)
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                return
            raise EvidenceStorageError("Failed to delete private evidence.") from exc
        except BotoCoreError as exc:
            raise EvidenceStorageError("Failed to delete private evidence.") from exc


class UnconfiguredEvidenceStore:
    """Explicit failure store when private object storage credentials are absent."""

    def put(self, key: str, content: bytes, mime: str) -> None:
        raise EvidenceStorageError("Evidence storage is not configured.")

    def get(self, key: str) -> StoredEvidence:
        raise EvidenceStorageError("Evidence storage is not configured.")

    def delete(self, key: str) -> None:
        raise EvidenceStorageError("Evidence storage is not configured.")


class InMemoryEvidenceStore:
    """Thread-safe in-memory evidence store for tests; never an implicit production fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.objects: dict[str, StoredEvidence] = {}

    def put(self, key: str, content: bytes, mime: str) -> None:
        with self._lock:
            self.objects[key] = StoredEvidence(content=bytes(content), mime=mime)

    def get(self, key: str) -> StoredEvidence:
        with self._lock:
            item = self.objects.get(key)
        if item is None:
            raise EvidenceNotFoundError("Evidence object not found.")
        return item

    def delete(self, key: str) -> None:
        with self._lock:
            self.objects.pop(key, None)


def build_evidence_store(settings: Settings) -> EvidenceStore:
    """Build the runtime S3 store only when all explicit storage settings are configured."""
    if (
        settings.evidence_bucket
        and settings.evidence_s3_endpoint
        and settings.evidence_s3_access_key_id is not None
        and settings.evidence_s3_secret_access_key is not None
    ):
        return S3EvidenceStore(
            bucket=settings.evidence_bucket,
            endpoint_url=settings.evidence_s3_endpoint,
            region=settings.evidence_s3_region,
            access_key_id=settings.evidence_s3_access_key_id.get_secret_value(),
            secret_access_key=settings.evidence_s3_secret_access_key.get_secret_value(),
        )
    return UnconfiguredEvidenceStore()
