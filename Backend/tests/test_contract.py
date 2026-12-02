"""Whole OpenAPI 3.1 contract, including referenced JSON schema semantics."""

from copy import deepcopy
from pathlib import Path

import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate

from tests.test_api_schemas import normalize

SPEC = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "docs/guardian/openapi.yaml").read_text(encoding="utf-8")
)
OPERATIONS = [
    (path, method, operation)
    for path, methods in SPEC["paths"].items()
    for method, operation in methods.items()
]


def assert_payload(name, payload):
    schema = {"$ref": f"#/components/schemas/{name}", "components": SPEC["components"]}
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)


def canonical_ref(ref):
    name = ref.rsplit("/", 1)[-1]
    return {"ErrorEnvelope": "Error"}.get(name, name)


def test_all_39_contract_operations_are_implemented(guardian_app):
    live = TestClient(guardian_app).get("/openapi.json").json()
    validate(SPEC)
    validate(live)
    assert SPEC["info"]["version"] == "1.7.0"
    assert live["info"]["version"] == "1.7.0"
    assert len(SPEC["paths"]) == 34 and len(OPERATIONS) == 39
    expected_operations = {(f"/api/v1{p}", m) for p, m, _ in OPERATIONS}
    assert {(p, m) for p, methods in live["paths"].items() for m in methods} == expected_operations
    assert live["components"]["securitySchemes"] == SPEC["components"]["securitySchemes"]
    for path, method, expected in OPERATIONS:
        actual = live["paths"][f"/api/v1{path}"][method]
        assert actual["operationId"] == expected["operationId"]
        assert actual.get("tags", []) == expected.get("tags", [])
        assert actual.get("security", []) == expected.get("security", [])
        assert set(expected["responses"]) <= set(actual["responses"])
        assert {s for s in actual["responses"] if s.startswith("2")} == {
            s for s in expected["responses"] if s.startswith("2")
        }
        for status, response in expected["responses"].items():
            for media, content in response.get("content", {}).items():
                actual_schema = actual["responses"][status]["content"][media]["schema"]
                expected_schema = content["schema"]
                if "$ref" in expected_schema:
                    assert canonical_ref(actual_schema["$ref"]) == canonical_ref(
                        expected_schema["$ref"]
                    )
                else:
                    assert actual_schema == expected_schema
        if "requestBody" in expected:
            assert actual["requestBody"]["required"] is True
            for media, content in expected["requestBody"]["content"].items():
                assert canonical_ref(
                    actual["requestBody"]["content"][media]["schema"]["$ref"]
                ) == canonical_ref(content["schema"]["$ref"])
        actual_params = {(p["in"], p["name"]): p for p in actual.get("parameters", [])}
        expected_params = {(p["in"], p["name"]): p for p in expected.get("parameters", [])}
        assert set(actual_params) == set(expected_params)
        for key, parameter in expected_params.items():
            assert actual_params[key].get("required", False) == parameter.get("required", False)
            assert normalize(actual_params[key]["schema"], {}) == normalize(parameter["schema"], {})


def test_all_live_component_shapes_match_contract(guardian_app):
    live = TestClient(guardian_app).get("/openapi.json").json()
    schemas = deepcopy(live["components"]["schemas"])
    schemas["Error"] = schemas.pop("ErrorEnvelope")
    mismatches = {}
    for name, expected in SPEC["components"]["schemas"].items():
        if name not in schemas:
            mismatches[name] = "Missing schema"
        elif normalize(schemas[name], schemas) != normalize(expected, {}):
            mismatches[name] = {
                "live": normalize(schemas[name], schemas),
                "contract": normalize(expected, {}),
            }
    assert mismatches == {}


def test_multipart_analysis_uses_contract_reference(guardian_app):
    live = TestClient(guardian_app).get("/openapi.json").json()
    body = live["paths"]["/api/v1/analyses"]["post"]["requestBody"]
    assert body["content"]["multipart/form-data"]["schema"] == {
        "$ref": "#/components/schemas/CreateAnalysis"
    }


def test_maintenance_module_entrypoint_is_redacted(pg_engine, tmp_path):
    import json
    import os
    import subprocess
    import sys

    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("DATABASE_", "EVIDENCE_", "AI_", "BEDROCK_"))
    }
    env["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    result = subprocess.run(
        [sys.executable, "-m", "app.maintenance"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "postgresql" not in result.stdout + result.stderr
    assert json.loads(result.stdout)["failed_sandboxes"] == 0
