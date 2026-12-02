from app.investigation.schemas import ModelTurn, ToolCallRequest
from tests.conftest import API
from tests.money_support import writes


def model_turn(payload=None, calls=()):
    return ModelTurn(
        stop_reason="tool_use" if calls else "end_turn",
        tool_calls=list(calls),
        text="",
        structured_output=payload,
        input_tokens=10,
        output_tokens=20,
        provider="fake-provider",
        model="fake-vision-v1",
    )


def tool(name, **arguments):
    return ToolCallRequest(call_id=name, name=name, arguments=arguments)


def investigate(ops, report_id, key):
    return ops.client.post(
        f"{API}/ops/reports/{report_id}/investigate",
        json={"client_request_id": str(key)},
        headers=writes(ops.csrf),
    )


def last_payload(call):
    return call.messages[-1]["content"][-1]["payload"]
