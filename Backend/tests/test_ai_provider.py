"""Task 9 unit tests for provider adapters, JSON extraction, and bounded runner retry/repair."""

from __future__ import annotations

import json
import os
import time
import uuid
from typing import Any

import httpx
import pytest
from botocore.exceptions import ClientError, ConnectTimeoutError, ReadTimeoutError
from pydantic import SecretStr
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.auth.principal import Principal
from app.evidence.storage import InMemoryEvidenceStore
from app.investigation.provider import (
    BedrockConverseModel,
    BedrockProxyModel,
    OpenAICompatibleModel,
    ProviderError,
    UnconfiguredModel,
    build_reasoning_model,
    extract_json_object,
)
from app.investigation.runner import InvestigationRunner
from app.investigation.schemas import InvestigationContext, ModelTurn, ToolCallRequest, ToolSchema
from app.investigation.tools import ToolGateway
from app.settings import Settings
from tests.ai_support import ScriptedModel, make_ai_app, post_analysis
from tests.money_support import open_sandbox


def test_extract_json_object_handles_fences_and_braces_in_prose():
    assert extract_json_object('{"evidence": {"requested_action": "PAY_FEE"}}') == {
        "evidence": {"requested_action": "PAY_FEE"}
    }
    fenced = 'Here is the result:\n```json\n{"evidence": {"requested_action": "OTHER"}}\n```\nDone.'
    assert extract_json_object(fenced) == {"evidence": {"requested_action": "OTHER"}}
    # Curly braces in surrounding prose must NOT break extraction of the real JSON object.
    noisy = (
        "Note {status: draft} before output.\n"
        '{"evidence": {"requested_action": "PAY_PURCHASE"}, "findings": []}\n'
        "Trailing note {done}."
    )
    assert extract_json_object(noisy) == {
        "evidence": {"requested_action": "PAY_PURCHASE"},
        "findings": [],
    }
    ops_noisy = 'Note {"step": 1}\n{"related_reports": [], "missing_information": []}\nDone.'
    assert extract_json_object(ops_noisy) == {"related_reports": [], "missing_information": []}
    assert extract_json_object("no json here at all") is None
    assert extract_json_object("[1, 2, 3]") is None


def test_bedrock_proxy_model_payload_reasoning_filter_and_error_mapping(monkeypatch):
    captured: dict[str, Any] = {}

    def fake_handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["secret"] = request.headers.get("X-Proxy-Secret")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "stopReason": "end_turn",
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [
                            {"reasoningContent": {"reasoningText": {"text": "SECRET_COT"}}},
                            {"text": '{"evidence": {"requested_action": "PAY_FEE"}}'},
                        ],
                    }
                },
                "usage": {"inputTokens": 321, "outputTokens": 123},
            },
        )

    real_client = httpx.Client

    def patched_client(*args: Any, **kwargs: Any) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(fake_handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", patched_client)
    model = BedrockProxyModel(
        proxy_url="https://proxy.example/",
        proxy_secret="top-secret",
        model_name="global.amazon.nova-2-lite-v1:0",
    )
    turn = model.next(
        system_prompt="SYS",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image", "mime": "image/png", "bytes": b"\x89PNG"},
                    {"type": "text", "text": "Inspect"},
                ],
            }
        ],
        tool_schemas=[ToolSchema(name="t", description="d", input_schema={"type": "object"})],
        remaining_seconds=10.0,
        max_output_tokens=512,
    )
    assert captured["url"] == "https://proxy.example/converse"
    assert captured["secret"] == "top-secret"
    img_block = captured["body"]["payload"]["messages"][0]["content"][0]["image"]
    assert img_block["format"] == "png"
    assert isinstance(img_block["source"]["bytes"], str)  # base64 encoded for JSON proxy
    assert "SECRET_COT" not in turn.text
    assert turn.structured_output == {"evidence": {"requested_action": "PAY_FEE"}}
    assert (turn.input_tokens, turn.output_tokens) == (321, 123)

    # Error mappings: 504 -> MODEL_TIMEOUT, 429 -> MODEL_RATE_LIMITED, non-dict 200 -> INVALID.
    for status_code, body, expected_code, expected_transient in (
        (504, {"message": "Gateway Timeout"}, "MODEL_TIMEOUT", False),
        (429, {"message": "Too Many Requests"}, "MODEL_RATE_LIMITED", False),
        (503, {"message": "Service Unavailable"}, "MODEL_UNAVAILABLE", True),
        (200, ["not", "a", "dict"], "MODEL_INVALID_OUTPUT", False),
    ):

        def make_resp(
            _req: httpx.Request,
            sc: int = status_code,
            payload: Any = body,
        ) -> httpx.Response:
            return httpx.Response(sc, json=payload)

        monkeypatch.setattr(
            httpx,
            "Client",
            lambda *a, h=make_resp, **kw: real_client(
                timeout=kw.get("timeout"), transport=httpx.MockTransport(h)
            ),
        )
        with pytest.raises(ProviderError) as exc_info:
            model.next(
                system_prompt="SYS",
                messages=[{"role": "user", "content": [{"type": "text", "text": "hi"}]}],
                tool_schemas=[],
                remaining_seconds=5.0,
                max_output_tokens=256,
            )
        assert exc_info.value.code == expected_code
        assert exc_info.value.transient is expected_transient


def test_bedrock_converse_bearer_does_not_mutate_env_and_handles_connect_timeout(monkeypatch):
    monkeypatch.delenv("AWS_BEARER_TOKEN_BEDROCK", raising=False)
    captured: dict[str, Any] = {"events": [], "closed": False}

    class FakeEvents:
        def register(self, event_name: str, handler: Any) -> None:
            captured["events"].append((event_name, handler))

    class FakeMeta:
        events = FakeEvents()

    class FakeClient:
        meta = FakeMeta()

        def converse(self, **kwargs: Any) -> dict[str, Any]:
            captured["converse"] = kwargs
            return {
                "stopReason": "end_turn",
                "output": {"message": {"content": [{"text": '{"evidence": {}}'}]}},
                "usage": {"inputTokens": 10, "outputTokens": 5},
            }

        def close(self) -> None:
            captured["closed"] = True

    class FakeSession:
        def __init__(self, **kwargs: Any) -> None:
            captured["session_kwargs"] = kwargs

        def client(self, service: str, **kwargs: Any) -> FakeClient:
            captured["service"] = service
            captured["client_kwargs"] = kwargs
            return FakeClient()

    import boto3

    monkeypatch.setattr(boto3.session, "Session", FakeSession)
    model = BedrockConverseModel(
        region="ap-southeast-1",
        model_name="global.amazon.nova-2-lite-v1:0",
        api_key="ephemeral-bearer-token",
    )
    turn = model.next(
        system_prompt="SYS",
        messages=[
            {
                "role": "user",
                "content": [{"type": "image", "mime": "image/jpeg", "bytes": b"\xff\xd8"}],
            }
        ],
        tool_schemas=[],
        remaining_seconds=0.5,
        max_output_tokens=256,
    )
    assert "AWS_BEARER_TOKEN_BEDROCK" not in os.environ
    assert captured["closed"] is True
    assert captured["events"], "Bearer token must be attached via per-client botocore event hook"
    event_name, handler = captured["events"][0]
    assert event_name == "before-send.bedrock-runtime.*"
    fake_req = type("Req", (), {"headers": {}})()
    handler(request=fake_req)
    assert fake_req.headers["Authorization"] == "Bearer ephemeral-bearer-token"
    # Raw bytes (not base64) for direct boto3 Converse.
    img = captured["converse"]["messages"][0]["content"][0]["image"]
    assert img["format"] == "jpeg"
    assert img["source"]["bytes"] == b"\xff\xd8"
    # Timeout respects remaining_seconds without overshooting to 1.0s.
    assert captured["client_kwargs"]["config"].read_timeout <= 0.5
    assert turn.structured_output == {"evidence": {}}

    # Verify ConnectTimeoutError, ReadTimeoutError, and ThrottlingException mappings.
    for exc_to_raise, expected_code in (
        (ConnectTimeoutError(endpoint_url="https://bedrock.example"), "MODEL_TIMEOUT"),
        (ReadTimeoutError(endpoint_url="https://bedrock.example"), "MODEL_TIMEOUT"),
        (
            ClientError(
                {
                    "Error": {"Code": "ThrottlingException", "Message": "slow down"},
                    "ResponseMetadata": {"HTTPStatusCode": 429},
                },
                "Converse",
            ),
            "MODEL_RATE_LIMITED",
        ),
    ):

        def _make_failing_session(err: Exception) -> type:
            class FailingClient(FakeClient):
                def converse(self, **kwargs: Any) -> dict[str, Any]:
                    raise err

            class FailingSession(FakeSession):
                def client(self, service: str, **kwargs: Any) -> FakeClient:
                    return FailingClient()

            return FailingSession

        monkeypatch.setattr(boto3.session, "Session", _make_failing_session(exc_to_raise))
        with pytest.raises(ProviderError) as exc_info:
            model.next(
                system_prompt="SYS",
                messages=[{"role": "user", "content": [{"type": "text", "text": "x"}]}],
                tool_schemas=[],
                remaining_seconds=5.0,
                max_output_tokens=256,
            )
        assert exc_info.value.code == expected_code


def test_openai_compatible_model_uses_string_assistant_content_and_maps_504(monkeypatch):
    captured: dict[str, Any] = {}

    def fake_handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content.decode("utf-8"))
        captured["auth"] = request.headers.get("Authorization")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{"evidence": {"requested_action": "OTHER"}}'},
                    }
                ],
                "usage": {"prompt_tokens": 50, "completion_tokens": 25},
            },
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda *a, **kw: real_client(
            timeout=kw.get("timeout"), transport=httpx.MockTransport(fake_handler)
        ),
    )
    model = OpenAICompatibleModel(
        base_url="https://api.openai-compat.example/v1",
        api_key="sk-test",
        model_name="llama-vision",
    )
    turn = model.next(
        system_prompt="SYS",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image", "mime": "image/png", "bytes": b"\x89PNG"},
                    {"type": "text", "text": "Check"},
                ],
            },
            {"role": "assistant", "content": [{"type": "text", "text": "bad json"}]},
            {"role": "user", "content": [{"type": "text", "text": "Repair"}]},
        ],
        tool_schemas=[],
        remaining_seconds=8.0,
        max_output_tokens=512,
    )
    assert captured["auth"] == "Bearer sk-test"
    # Assistant text-only message MUST be a plain string (not a content array) for OpenAI/Groq.
    assistant_msg = captured["body"]["messages"][2]
    assert assistant_msg == {"role": "assistant", "content": "bad json"}
    assert turn.structured_output == {"evidence": {"requested_action": "OTHER"}}

    # 504 maps to MODEL_TIMEOUT.
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda *a, **kw: real_client(
            timeout=kw.get("timeout"),
            transport=httpx.MockTransport(lambda _r: httpx.Response(504, text="timeout")),
        ),
    )
    with pytest.raises(ProviderError) as exc_info:
        model.next(
            system_prompt="SYS",
            messages=[{"role": "user", "content": [{"type": "text", "text": "x"}]}],
            tool_schemas=[],
            remaining_seconds=5.0,
            max_output_tokens=256,
        )
    assert exc_info.value.code == "MODEL_TIMEOUT"


def test_build_reasoning_model_factory_variants(monkeypatch):
    for env_name in (
        "AI_PROVIDER",
        "AI_MODEL",
        "AI_API_KEY",
        "AI_PROXY_URL",
        "BEDROCK_ACCESS_KEY_ID",
        "BEDROCK_SECRET_ACCESS_KEY",
        "BEDROCK_SESSION_TOKEN",
    ):
        monkeypatch.delenv(env_name, raising=False)

    assert isinstance(build_reasoning_model(Settings(_env_file=None)), UnconfiguredModel)
    assert build_reasoning_model(Settings(_env_file=None)).is_configured is False

    proxy = build_reasoning_model(
        Settings(
            _env_file=None,
            ai_provider="bedrock_proxy",
            ai_model="global.amazon.nova-2-lite-v1:0",
            ai_proxy_url="https://lambda.example",
            ai_api_key=SecretStr("secret"),
        )
    )
    assert isinstance(proxy, BedrockProxyModel) and proxy.is_configured is True

    direct = build_reasoning_model(
        Settings(
            _env_file=None,
            ai_provider="bedrock",
            ai_model="global.amazon.nova-2-lite-v1:0",
            bedrock_region="ap-southeast-1",
            bedrock_access_key_id=SecretStr("AKIA"),
            bedrock_secret_access_key=SecretStr("SECRET"),
        )
    )
    assert isinstance(direct, BedrockConverseModel) and direct.is_configured is True

    oa = build_reasoning_model(
        Settings(
            _env_file=None,
            ai_provider="openai_compatible",
            ai_model="gpt-4o-mini",
            ai_proxy_url="https://api.example/v1",
            ai_api_key=SecretStr("sk-123"),
        )
    )
    assert isinstance(oa, OpenAICompatibleModel) and oa.is_configured is True


def test_runner_transient_retry_schema_repair_rate_limit_and_not_found_tool_result(
    pg_engine: Engine,
):
    valid_payload = {
        "evidence": {
            "transcription": "",
            "requested_action": "OTHER",
            "additional_actions": [],
            "claimed_transfer_direction": "UNKNOWN",
            "claimed_purpose": "Note",
            "quotes": [],
            "extracted_references": [],
            "missing_information": [],
        },
        "findings": [],
        "recommended_checks": [],
        "limitations": [],
    }
    valid_turn = ModelTurn(
        stop_reason="end_turn",
        tool_calls=[],
        text="",
        structured_output=valid_payload,
        input_tokens=40,
        output_tokens=20,
        provider="fake-provider",
        model="fake-v1",
    )

    # 1) Transient 5xx retries once and succeeds on request #2.
    retry_model = ScriptedModel(
        turns=[ProviderError("MODEL_UNAVAILABLE", "503", transient=True), valid_turn]
    )
    app_retry = make_ai_app(reasoning_model=retry_model, evidence_store=InMemoryEvidenceStore())
    from fastapi.testclient import TestClient

    with TestClient(app_retry) as c:
        linh = open_sandbox(c)
        r = post_analysis(linh, text="Transient test")
        assert r.status_code == 201 and r.json()["status"] == "SUCCEEDED"
        assert len(retry_model.calls) == 2

    # 2) 429 MODEL_RATE_LIMITED does NOT retry.
    rate_model = ScriptedModel(
        turns=[ProviderError("MODEL_RATE_LIMITED", "429", transient=False), valid_turn]
    )
    app_rate = make_ai_app(reasoning_model=rate_model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app_rate) as c:
        linh = open_sandbox(c)
        r = post_analysis(linh, text="Rate limit test")
        assert r.status_code == 201
        assert r.json()["status"] == "FAILED"
        assert r.json()["error_code"] == "MODEL_RATE_LIMITED"
        assert len(rate_model.calls) == 1

    # 3) Whitespace-only / invalid output triggers schema repair with non-blank assistant text.
    repair_model = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="end_turn",
                tool_calls=[],
                text="   \n  ",
                structured_output=None,
                input_tokens=30,
                output_tokens=5,
                provider="fake-provider",
                model="fake-v1",
            ),
            valid_turn,
        ]
    )
    app_repair = make_ai_app(reasoning_model=repair_model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app_repair) as c:
        linh = open_sandbox(c)
        r = post_analysis(linh, text="Repair test")
        assert r.status_code == 201 and r.json()["status"] == "SUCCEEDED"
        assert len(repair_model.calls) == 2
        # Assistant repair echo must never be whitespace-only (Bedrock rejects blank text blocks).
        assistant_echo = repair_model.calls[1].messages[-2]["content"][0]["text"]
        assert assistant_echo.strip() != ""

    # 4) Exhausting repair turns yields MODEL_INVALID_OUTPUT (within max 3 model requests).
    bad_turn = ModelTurn(
        stop_reason="end_turn",
        tool_calls=[],
        text="not json",
        structured_output=None,
        input_tokens=10,
        output_tokens=5,
        provider="fake-provider",
        model="fake-v1",
    )
    invalid_model = ScriptedModel(turns=[bad_turn])
    app_invalid = make_ai_app(reasoning_model=invalid_model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app_invalid) as c:
        linh = open_sandbox(c)
        r = post_analysis(linh, text="Invalid output test")
        assert r.status_code == 201
        assert r.json()["status"] == "FAILED"
        assert r.json()["error_code"] == "MODEL_INVALID_OUTPUT"
        assert len(invalid_model.calls) == 3

    # 5) NOT_FOUND tool result sends ok=True to model while keeping activity status=NOT_FOUND.
    tool_model = ScriptedModel(
        turns=[
            ModelTurn(
                stop_reason="tool_use",
                tool_calls=[
                    ToolCallRequest(call_id="c1", name="get_customer_context", arguments={})
                ],
                text="   ",
                structured_output=None,
                input_tokens=20,
                output_tokens=10,
                provider="fake-provider",
                model="fake-v1",
            ),
            valid_turn,
        ]
    )
    app_tool = make_ai_app(reasoning_model=tool_model, evidence_store=InMemoryEvidenceStore())
    with TestClient(app_tool) as c:
        linh = open_sandbox(c)
        r = post_analysis(linh, text="No linked order/transfer")
        assert r.status_code == 201 and r.json()["status"] == "SUCCEEDED"
        assert r.json()["dossier"]["activity"][0]["status"] == "NOT_FOUND"
        # Turn 2 messages: assistant block has no blank text; tool_result has ok=True.
        turn2_msgs = tool_model.calls[1].messages
        assert all(b.get("type") != "text" for b in turn2_msgs[1]["content"])
        assert turn2_msgs[2]["content"][0]["ok"] is True

    # Direct runner call honors unconfigured short-circuit without calling session_factory.
    runner = InvestigationRunner(
        model=UnconfiguredModel(),
        tool_gateway=ToolGateway(lambda: Session(pg_engine)),
        session_factory=lambda: (_ for _ in ()).throw(AssertionError("must not touch DB")),
        global_daily_limit=10,
    )
    ctx = InvestigationContext(
        principal=Principal(
            sandbox_id=uuid.uuid4(),
            actor_id=uuid.uuid4(),
            role="CUSTOMER",
            request_id="req-unconfigured",
        ),
        run_id=uuid.uuid4(),
        kind="TEXT_ANALYSIS",
        linked_transfer_id=None,
        linked_order_id=None,
        customer_text="hi",
        image_bytes=None,
        image_mime=None,
        deadline_monotonic=time.monotonic() + 10.0,
    )
    res = runner.run_customer(ctx)
    assert (res.status, res.error_code, res.model_requests) == ("FAILED", "MODEL_UNAVAILABLE", 0)


def test_initial_customer_messages_declare_exact_input_channels_and_targeted_repair_feedback(
    monkeypatch,
):
    from contextlib import nullcontext

    from app.investigation import runner as runner_mod
    from app.investigation.prompts import CUSTOMER_SYSTEM_PROMPT
    from app.investigation.runner import _build_initial_customer_messages

    # Prompt must explicitly forbid action codes inside findings[].signal.
    assert "never put action codes" in CUSTOMER_SYSTEM_PROMPT.lower()

    base_principal = Principal(
        sandbox_id=uuid.uuid4(),
        actor_id=uuid.uuid4(),
        role="CUSTOMER",
        request_id="req-channels",
    )
    img_only_ctx = InvestigationContext(
        principal=base_principal,
        run_id=uuid.uuid4(),
        kind="IMAGE_ANALYSIS",
        linked_transfer_id=None,
        linked_order_id=None,
        customer_text=None,
        image_bytes=b"\x89PNG",
        image_mime="image/png",
        deadline_monotonic=time.monotonic() + 10.0,
    )
    img_only_text = _build_initial_customer_messages(img_only_ctx)[0]["content"][-1]["text"]
    assert "SCREENSHOT ONLY" in img_only_text
    assert "IMAGE_TRANSCRIPTION" in img_only_text
    assert "src_image_transcription" in img_only_text

    text_only_ctx = InvestigationContext(
        principal=base_principal,
        run_id=uuid.uuid4(),
        kind="TEXT_ANALYSIS",
        linked_transfer_id=None,
        linked_order_id=None,
        customer_text="Ung truoc 20k",
        image_bytes=None,
        image_mime=None,
        deadline_monotonic=time.monotonic() + 10.0,
    )
    text_only_text = _build_initial_customer_messages(text_only_ctx)[0]["content"][-1]["text"]
    assert "CUSTOMER TEXT ONLY" in text_only_text
    assert "src_customer_text" in text_only_text

    # When ValidationError occurs on findings.0.signal, repair prompt includes the failing path.
    bad_signal_turn = ModelTurn(
        stop_reason="end_turn",
        tool_calls=[],
        text='{"evidence": {"requested_action": "PAY_FEE"}, "findings": [{"signal": "PAY_FEE"}]}',
        structured_output={
            "evidence": {
                "transcription": "",
                "requested_action": "PAY_FEE",
                "additional_actions": [],
                "claimed_transfer_direction": "OUTGOING",
                "claimed_purpose": "Refund fee",
                "quotes": [],
                "extracted_references": [],
                "missing_information": [],
            },
            "findings": [
                {
                    "id": "f1",
                    "statement": "Fee demanded",
                    "relation": "SUPPORTS_CONCERN",
                    "signal": "PAY_FEE",
                    "supports": [
                        {
                            "kind": "quote",
                            "source_id": "src_customer_text",
                            "exact_quote": "20k",
                        }
                    ],
                }
            ],
            "recommended_checks": [],
            "limitations": [],
        },
        input_tokens=50,
        output_tokens=40,
        provider="fake-provider",
        model="fake-v1",
    )
    fixed_turn = ModelTurn(
        stop_reason="end_turn",
        tool_calls=[],
        text="",
        structured_output={
            "evidence": {
                "transcription": "",
                "requested_action": "PAY_FEE",
                "additional_actions": [],
                "claimed_transfer_direction": "OUTGOING",
                "claimed_purpose": "Refund fee",
                "quotes": [{"source": "CUSTOMER_TEXT", "text": "20k"}],
                "extracted_references": [],
                "missing_information": [],
            },
            "findings": [],
            "recommended_checks": [],
            "limitations": [],
        },
        input_tokens=60,
        output_tokens=30,
        provider="fake-provider",
        model="fake-v1",
    )
    monkeypatch.setattr(runner_mod, "reserve_model_request", lambda *a, **kw: True)
    model = ScriptedModel(turns=[bad_signal_turn, fixed_turn])
    runner = InvestigationRunner(
        model=model,
        tool_gateway=ToolGateway(lambda: nullcontext()),  # type: ignore[arg-type]
        session_factory=lambda: nullcontext(),  # type: ignore[arg-type]
        global_daily_limit=10,
    )
    res = runner.run_customer(text_only_ctx)
    assert res.status == "SUCCEEDED"
    assert len(model.calls) == 2
    repair_prompt = model.calls[1].messages[-1]["content"][0]["text"]
    assert "findings.0.signal" in repair_prompt
