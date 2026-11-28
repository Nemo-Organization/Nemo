"""Task 9: Private evidence upload validation, S3 adapter configuration, and scoped retrieval."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.evidence.storage import (
    EvidenceStorageError,
    InMemoryEvidenceStore,
    S3EvidenceStore,
    make_evidence_key,
)
from app.evidence.validation import MAX_IMAGE_BYTES, validate_image_upload
from app.investigation.schemas import ModelTurn
from tests.ai_support import (
    ANALYSES,
    ScriptedModel,
    ai_run_row,
    make_ai_app,
    make_image_bytes,
    post_analysis,
)
from tests.money_support import (
    actor_in,
    error_code,
    open_sandbox,
    operator_in,
    with_controller,
)


def _simple_text_turn(transcription: str) -> ModelTurn:
    return ModelTurn(
        stop_reason="end_turn",
        tool_calls=[],
        text="",
        structured_output={
            "evidence": {
                "transcription": transcription,
                "requested_action": "OTHER",
                "additional_actions": [],
                "claimed_transfer_direction": "UNKNOWN",
                "claimed_purpose": "General message",
                "quotes": [
                    {
                        "source": "IMAGE_TRANSCRIPTION",
                        "text": transcription,
                        "report_id": None,
                    }
                ],
                "extracted_references": [],
                "missing_information": [],
            },
            "findings": [],
            "recommended_checks": [],
            "limitations": [],
        },
        input_tokens=120,
        output_tokens=60,
        provider="fake-provider",
        model="fake-vision-v1",
    )


def test_invalid_mime_decoding_and_size_rejected(pg_engine: Engine):
    png = make_image_bytes("PNG")
    jpeg = make_image_bytes("JPEG")
    webp = make_image_bytes("WEBP")

    for raw, declared, expected_mime in (
        (png, "image/png", "image/png"),
        (jpeg, "image/jpeg", "image/jpeg"),
        (webp, "image/webp", "image/webp"),
    ):
        validated = validate_image_upload(raw, declared)
        assert validated.mime == expected_mime
        assert validated.content == raw

    # Invalid cases must fail validation cleanly (never accept corrupted/mislabelled bytes).
    oversized = b"\x89PNG" + b"0" * MAX_IMAGE_BYTES
    gif = make_image_bytes("GIF")
    # Corrupt one byte inside the IDAT chunk of a valid PNG -> Pillow raises SyntaxError on CRC.
    idat_pos = png.index(b"IDAT")
    corrupt_crc_png = bytearray(png)
    corrupt_crc_png[idat_pos + 6] ^= 0xFF
    # 5000x4000 solid PNG (> 16M pixels) compresses tiny but must be rejected as pixel bomb.
    pixel_bomb = make_image_bytes("PNG", size=(5000, 4000))
    for bad_bytes, declared in (
        (b"", "image/png"),
        (oversized, "image/png"),
        (gif, "image/gif"),
        (gif, "image/png"),
        (b"not-an-image-payload", "image/png"),
        (png, "image/jpeg"),  # declared MIME disagrees with decoded format
        (png[:12], "image/png"),  # truncated PNG
        (bytes(corrupt_crc_png), "image/png"),  # bad PNG IDAT checksum (SyntaxError)
        (pixel_bomb, "image/png"),  # >16M pixels decompression bomb
    ):
        with pytest.raises(Exception) as exc_info:
            validate_image_upload(bad_bytes, declared)
        assert getattr(exc_info.value, "status_code", 422) == 422

    # HTTP route also rejects invalid image uploads with 422 VALIDATION_ERROR without calling AI.
    model = ScriptedModel(turns=[_simple_text_turn("unused")])
    store = InMemoryEvidenceStore()
    app = make_ai_app(reasoning_model=model, evidence_store=store)
    with TestClient(app) as client:
        linh = open_sandbox(client)
        for bad_upload in (
            ("fake.png", b"not-a-png", "image/png"),
            ("anim.gif", gif, "image/gif"),
            ("mismatch.jpg", png, "image/jpeg"),
            ("huge.png", oversized, "image/png"),
            ("corrupt.png", bytes(corrupt_crc_png), "image/png"),
            ("bomb.png", pixel_bomb, "image/png"),
        ):
            res = post_analysis(linh, image=bad_upload)
            assert (res.status_code, error_code(res)) == (422, "VALIDATION_ERROR"), res.text
        # Neither image nor text supplied -> 422
        empty = post_analysis(linh)
        assert (empty.status_code, error_code(empty)) == (422, "VALIDATION_ERROR")
        # Oversized text (>12,000 chars) -> 422
        too_long = post_analysis(linh, text="a" * 12_001)
        assert (too_long.status_code, error_code(too_long)) == (422, "VALIDATION_ERROR")
    assert model.calls == []
    assert store.objects == {}


def test_private_evidence_access_owner_and_same_sandbox_ops_only(pg_engine: Engine):
    png = make_image_bytes("PNG", color=(12, 34, 56))
    model = ScriptedModel(
        turns=[_simple_text_turn("Synthetic message"), _simple_text_turn("Text only")]
    )
    store = InMemoryEvidenceStore()
    app = make_ai_app(reasoning_model=model, evidence_store=store)
    with (
        TestClient(app) as linh_c,
        TestClient(app) as an_c,
        TestClient(app) as ops_c,
        TestClient(app) as other_c,
        TestClient(app) as other_ops_c,
        TestClient(app) as anon_c,
        TestClient(app) as ctrl_c,
    ):
        linh = open_sandbox(linh_c)
        an = actor_in(an_c, linh, "An")
        ops = operator_in(ops_c, linh)
        other = open_sandbox(other_c)
        other_ops = operator_in(other_ops_c, other)

        created = post_analysis(linh, image=("shot.png", png, "image/png"))
        assert created.status_code == 201, created.text
        body = created.json()
        assert body["evidence_available"] is True
        run_id = body["id"]

        # Stored object key is server-generated, scoped, and never contains raw client filename.
        row = ai_run_row(pg_engine, run_id)
        assert row.evidence_object_key is not None
        assert "shot.png" not in row.evidence_object_key
        assert str(linh.sandbox_id) in row.evidence_object_key

        # Owning customer and same-sandbox operator can stream the exact image bytes.
        for allowed in (linh.client, ops.client):
            ev = allowed.get(f"{ANALYSES}/{run_id}/evidence")
            assert ev.status_code == 200
            assert ev.content == png
            assert ev.headers["content-type"].startswith("image/png")
            assert ev.headers["cache-control"] == "no-store"
            assert ev.headers["x-content-type-options"] == "nosniff"

        # Other customer in same sandbox, other sandbox users/ops, unknown ID -> 404; unauth -> 401.
        for denied_client, path, status, code in (
            (an.client, f"{ANALYSES}/{run_id}/evidence", 404, "NOT_FOUND"),
            (other.client, f"{ANALYSES}/{run_id}/evidence", 404, "NOT_FOUND"),
            (other_ops.client, f"{ANALYSES}/{run_id}/evidence", 404, "NOT_FOUND"),
            (linh.client, f"{ANALYSES}/{uuid.uuid4()}/evidence", 404, "NOT_FOUND"),
            (anon_c, f"{ANALYSES}/{run_id}/evidence", 401, "SESSION_EXPIRED"),
            (
                with_controller(ctrl_c, linh),
                f"{ANALYSES}/{run_id}/evidence",
                401,
                "SESSION_EXPIRED",
            ),
        ):
            res = denied_client.get(path)
            assert (res.status_code, error_code(res)) == (status, code)

        # Text-only analysis has no image -> evidence_available=False and /evidence returns 404.
        text_only = post_analysis(linh, text="Plain text message only")
        assert text_only.status_code == 201, text_only.text
        assert text_only.json()["evidence_available"] is False
        no_img = linh.client.get(f"{ANALYSES}/{text_only.json()['id']}/evidence")
        assert (no_img.status_code, error_code(no_img)) == (404, "NOT_FOUND")


def test_storage_outage_never_claims_evidence_available(pg_engine: Engine):
    class FailingStore:
        def put(self, key: str, content: bytes, mime: str) -> None:
            raise EvidenceStorageError("Simulated S3 outage")

        def get(self, key: str) -> Any:
            raise EvidenceStorageError("Simulated S3 outage")

        def delete(self, key: str) -> None:
            return None

    model = ScriptedModel(turns=[_simple_text_turn("should not run")])
    app = make_ai_app(reasoning_model=model, evidence_store=FailingStore())
    with TestClient(app) as client:
        linh = open_sandbox(client)
        res = post_analysis(linh, image=("shot.png", make_image_bytes("PNG"), "image/png"))
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["status"] == "FAILED"
        assert body["finding"] == "UNCERTAIN"
        assert body["evidence_available"] is False
        assert body["error_code"] == "EVIDENCE_STORAGE_UNAVAILABLE"
        assert model.calls == []
        row = ai_run_row(pg_engine, body["id"])
        assert row.evidence_object_key.startswith(f"sandboxes/{linh.sandbox_id}/analyses/")
        assert row.evidence_mime is None
        ev = linh.client.get(f"{ANALYSES}/{body['id']}/evidence")
        assert (ev.status_code, error_code(ev)) == (404, "NOT_FOUND")


def test_s3_store_uses_explicit_neon_endpoint_path_style_and_sigv4(monkeypatch):
    captured: dict[str, Any] = {}

    class FakeS3Client:
        def put_object(self, **kwargs: Any) -> None:
            captured["put"] = kwargs

        def get_object(self, **kwargs: Any) -> dict[str, Any]:
            captured["get"] = kwargs

            class FakeStream:
                def read(self) -> bytes:
                    return b"imgbytes"

                def close(self) -> None:
                    captured["stream_closed"] = True

            return {"Body": FakeStream(), "ContentType": "image/png"}

        def delete_object(self, **kwargs: Any) -> None:
            captured["delete"] = kwargs

    class FakeSession:
        def __init__(self, **kwargs: Any) -> None:
            captured["session_kwargs"] = kwargs

        def client(self, service: str, **kwargs: Any) -> FakeS3Client:
            captured["service"] = service
            captured["client_kwargs"] = kwargs
            return FakeS3Client()

    import boto3

    monkeypatch.setattr(boto3.session, "Session", FakeSession)
    store = S3EvidenceStore(
        bucket="guardian-private-evidence",
        endpoint_url="https://s3.neon.example",
        region="auto",
        access_key_id="neon-key-id",
        secret_access_key="neon-secret",
    )
    key = make_evidence_key(uuid.uuid4(), uuid.uuid4(), "image/png")
    store.put(key, b"imgbytes", "image/png")
    fetched = store.get(key)
    store.delete(key)

    assert captured["service"] == "s3"
    assert captured["session_kwargs"] == {
        "aws_access_key_id": "neon-key-id",
        "aws_secret_access_key": "neon-secret",
        "region_name": "auto",
    }
    assert captured["client_kwargs"]["endpoint_url"] == "https://s3.neon.example"
    cfg = captured["client_kwargs"]["config"]
    assert cfg.signature_version == "s3v4"
    assert cfg.s3["addressing_style"] == "path"
    assert captured["put"]["Bucket"] == "guardian-private-evidence"
    assert captured["put"]["Key"] == key
    assert captured["put"]["ContentType"] == "image/png"
    assert "ACL" not in captured["put"]
    assert fetched.content == b"imgbytes"
    assert fetched.mime == "image/png"
    assert captured.get("stream_closed") is True
    assert captured["delete"]["Key"] == key


def test_db_failure_after_s3_upload_triggers_compensating_delete(pg_engine: Engine):
    from sqlalchemy.orm import Session

    from app.auth.principal import Principal
    from app.investigation.service import AnalysisInput, create_analysis
    from app.settings import Settings

    store = InMemoryEvidenceStore()
    deleted_keys: list[str] = []
    orig_delete = store.delete

    def tracking_delete(key: str) -> None:
        deleted_keys.append(key)
        orig_delete(key)

    store.delete = tracking_delete  # type: ignore[method-assign]

    app = make_ai_app(
        reasoning_model=ScriptedModel(turns=[_simple_text_turn("unused")]),
        evidence_store=store,
    )
    with TestClient(app) as client:
        linh = open_sandbox(client)

    failed_after_upload = False

    def flaky_session_factory() -> Session:
        nonlocal failed_after_upload
        if store.objects and not failed_after_upload:
            failed_after_upload = True
            raise RuntimeError("Simulated DB drop right after S3 put")
        return Session(pg_engine)

    principal = Principal(
        sandbox_id=linh.sandbox_id,
        actor_id=uuid.UUID(linh.actor_id("Linh")),
        role="CUSTOMER",
        request_id="req-s3-comp",
    )
    with pytest.raises(RuntimeError, match="Simulated DB drop"):
        create_analysis(
            flaky_session_factory,
            principal,
            AnalysisInput(
                client_request_id=uuid.uuid4(),
                image_bytes=make_image_bytes("PNG"),
                image_mime="image/png",
            ),
            settings=Settings(_env_file=None),
            evidence_store=store,
            reasoning_model=ScriptedModel(turns=[_simple_text_turn("unused")]),
        )
    assert len(deleted_keys) == 1
    assert store.objects == {}


def test_get_evidence_openapi_omits_spurious_json_content(guardian_app):
    generated = TestClient(guardian_app).get("/openapi.json").json()
    content = generated["paths"]["/api/v1/analyses/{id}/evidence"]["get"]["responses"]["200"][
        "content"
    ]
    assert "application/json" not in content
    assert set(content.keys()) == {"image/png", "image/jpeg", "image/webp"}
