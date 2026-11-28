import json
import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app import models
from app.investigation.provider import ProviderError
from tests.ai_support import ScriptedModel, make_ai_app
from tests.grouping_support import investigate, last_payload, model_turn, tool
from tests.money_support import open_sandbox, operator_in
from tests.report_support import OPS_REPORTS, report_body, submit


def setup_case(app):
    customer = open_sandbox(TestClient(app))
    root = submit(customer)
    assert root.status_code == 201, root.text
    ops = operator_in(TestClient(app), customer)
    return customer, ops, root.json()


def test_grouping_caps_20_and_replays_snapshot(pg_engine):
    model = ScriptedModel(
        [
            model_turn(calls=[tool("search_related_reports", query="", limit=19)]),
            model_turn({"related_reports": [], "missing_information": []}),
        ]
    )
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        customer, ops, root = setup_case(app)
        for _ in range(24):
            assert submit(customer).status_code == 201
        key = uuid4()
        first = investigate(ops, root["id"], key)
        assert first.status_code == 200, first.text
        result = first.json()
        assert result["status"] == "SUCCEEDED"
        assert result["ran_at"]
        assert {
            "read_case",
            "search_related_reports",
            "lookup_reference",
            "get_batch_access_events",
        } == set(model.calls[0].tool_names)
        with Session(pg_engine) as db:
            row = db.get(models.AiRun, UUID(result["run_id"]))
            snapshot = json.loads(row.input_text)
            assert len(snapshot["reports"]) == 20
            assert snapshot["report_id"] == root["id"]
        assert submit(customer).status_code == 201
        assert investigate(ops, root["id"], key).json() == result
        assert len(model.calls) == 2
        other = submit(customer).json()
        assert investigate(ops, other["id"], key).status_code == 409
        detail = ops.client.get(f"{OPS_REPORTS}/{root['id']}").json()
        assert detail["latest_investigation"] == result
        assert "_execution" not in first.text


def test_invalid_report_ids_and_quotes_are_dropped(pg_engine):
    observed = {}

    def final(call, _):
        payload = last_payload(call)
        candidate = payload["reports"][0]
        observed.update(candidate)
        return model_turn(
            {
                "related_reports": [
                    {
                        "report_id": candidate["report_id"],
                        "rationale": "Similar source wording.",
                        "quotes": [
                            {
                                "source": "REPORT",
                                "text": candidate["excerpt"][:20],
                                "report_id": candidate["report_id"],
                            },
                            {
                                "source": "REPORT",
                                "text": "invented quotation",
                                "report_id": candidate["report_id"],
                            },
                        ],
                    },
                    {"report_id": str(uuid4()), "rationale": "Invented", "quotes": []},
                    {"report_id": observed["root"], "rationale": "Target self link", "quotes": []},
                    {"report_id": observed["foreign"], "rationale": "Foreign", "quotes": []},
                ],
                "findings": [
                    {
                        "id": "invented",
                        "statement": "Unsupported claim",
                        "relation": "SUPPORTS_CONCERN",
                        "supports": [
                            {"kind": "quote", "source_id": "made_up_source", "exact_quote": "A-017"}
                        ],
                    }
                ],
            }
        )

    model = ScriptedModel(
        [model_turn(calls=[tool("search_related_reports", query="", limit=19)]), final]
    )
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        customer, ops, root = setup_case(app)
        observed["root"] = root["id"]
        observed["foreign"] = submit(open_sandbox(TestClient(app))).json()["id"]
        assert submit(customer).status_code == 201
        response = investigate(ops, root["id"], uuid4())
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["status"] == "SUCCEEDED"
        assert len(result["related_reports"]) == 1
        related = result["related_reports"][0]
        assert len(related["quotes"]) == 1
        assert related["summary"] and related["status"] == observed["status"]
        assert result["citation_warnings"]
        assert result["dossier"]["findings"] == []


def test_ops_access_events_require_batch_established_in_run(pg_engine):
    seen = {}

    def first(call, _):
        return model_turn(
            calls=[
                tool("get_batch_access_events", batch_id=seen["batch"]),
                tool("lookup_reference", code="A-017", source_id="src_root_report"),
            ]
        )

    def second(call, _):
        receipts = call.messages[-1]["content"]
        assert receipts[0]["payload"]["status"] == "DENIED"
        assert receipts[1]["ok"] is True
        return model_turn(calls=[tool("get_batch_access_events", batch_id=seen["batch"])])

    model = ScriptedModel([first, second, model_turn({"related_reports": []})])
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        customer, ops, root = setup_case(app)
        with Session(pg_engine) as db:
            seen["batch"] = str(
                db.scalar(
                    select(models.TraceReference.batch_id).where(
                        models.TraceReference.sandbox_id == customer.sandbox_id,
                        models.TraceReference.code == "A-017",
                    )
                )
            )
        statements = []

        def capture(_c, _cu, statement, _p, _ct, _em):
            statements.append(statement)

        event.listen(app.state.db_engine, "before_cursor_execute", capture)
        try:
            response = investigate(ops, root["id"], uuid4())
        finally:
            event.remove(app.state.db_engine, "before_cursor_execute", capture)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["status"] == "SUCCEEDED"
        assert [a["status"] for a in result["dossier"]["activity"]] == [
            "DENIED",
            "SUCCEEDED",
            "SUCCEEDED",
        ]
        assert any(s["kind"] == "ACCESS_EVENT" for s in result["dossier"]["sources"])
        assert sum("SET TRANSACTION READ ONLY" in s for s in statements) == 2
        assert sum("SET LOCAL statement_timeout" in s for s in statements) == 2


def test_invented_source_never_authorizes_publication(pg_engine):
    model = ScriptedModel(
        [
            model_turn(calls=[tool("lookup_reference", code="A-017", source_id="made_up")]),
            model_turn({"related_reports": []}),
        ]
    )
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        customer, ops, root = setup_case(app)
        no_code = submit(
            customer, report_body(customer, narrative="No supported reference.")
        ).json()
        response = investigate(ops, no_code["id"], uuid4())
        assert response.status_code == 200, response.text
        assert response.json()["dossier"]["activity"][0]["status"] == "DENIED"
        trace = ops.client.get(f"{OPS_REPORTS}/{no_code['id']}/trace").json()
        assert trace["status"] == "NO_REFERENCE"
        with Session(pg_engine) as db:
            assert (
                db.scalar(
                    select(models.Notification.id).where(
                        models.Notification.sandbox_id == customer.sandbox_id
                    )
                )
                is None
            )


@pytest.mark.parametrize(
    "code,status", [("MODEL_TIMEOUT", "TIMED_OUT"), ("MODEL_UNAVAILABLE", "FAILED")]
)
def test_grouping_failure_is_persisted_and_replayed(pg_engine, code, status):
    model = ScriptedModel([ProviderError(code, "Synthetic provider outage", transient=False)])
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        _, ops, root = setup_case(app)
        key = uuid4()
        response = investigate(ops, root["id"], key)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status
        assert response.json()["missing_information"]
        assert any(s["kind"] == "REPORT" for s in response.json()["dossier"]["sources"])
        assert investigate(ops, root["id"], key).json() == response.json()


def test_ops_provider_io_does_not_hold_auth_transaction_or_block_cancel(pg_engine):
    started, release = threading.Event(), threading.Event()

    def blocking(_call, _):
        started.set()
        assert release.wait(5)
        return model_turn({"related_reports": []})

    app = make_ai_app(reasoning_model=ScriptedModel([blocking]))
    with TestClient(app):
        customer, ops, root = setup_case(app)
        held = customer.held("RISK_RECIPIENT", 20_000)
        with ThreadPoolExecutor() as pool:
            future = pool.submit(investigate, ops, root["id"], uuid4())
            try:
                assert started.wait(5)
                assert app.state.db_engine.pool.checkedout() == 0
                assert customer.client.get("/api/v1/health").status_code == 200
                assert customer.cancel(held["id"]).status_code == 200
            finally:
                release.set()
            assert future.result().status_code == 200


def test_ops_late_model_result_cannot_succeed(pg_engine):
    import time

    def late(_call, _):
        time.sleep(1.1)
        return model_turn({"related_reports": []})

    app = make_ai_app(reasoning_model=ScriptedModel([late]), ai_timeout_seconds=1)
    with TestClient(app):
        _, ops, root = setup_case(app)
        response = investigate(ops, root["id"], uuid4())
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "TIMED_OUT"


def test_read_case_exposes_citable_official_fact_snapshot(pg_engine):
    from tests.ai_support import first_order, post_analysis

    def final(_call, _):
        return model_turn(
            {
                "related_reports": [],
                "findings": [
                    {
                        "id": "official_fee",
                        "statement": "Verified return fee is zero.",
                        "relation": "SUPPORTS_CONCERN",
                        "supports": [
                            {
                                "kind": "fact",
                                "source_id": "src_order",
                                "field": "return_fee_vnd",
                                "value": 0,
                            }
                        ],
                    }
                ],
            }
        )

    model = ScriptedModel([model_turn(calls=[tool("read_case")]), final])
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        customer, ops, _ = setup_case(app)
        transfer = customer.draft("NEW_RECIPIENT", 20_000)
        analysis = post_analysis(
            customer, order_id=first_order(customer)["id"], transfer_id=transfer["id"], text="A-017"
        ).json()
        # The injected script above is intended for Ops only; reset the provider calls.
        model.calls.clear()
        root = submit(
            customer, report_body(customer, transfer_id=transfer["id"], analysis_id=analysis["id"])
        ).json()
        result = investigate(ops, root["id"], uuid4())
        assert result.status_code == 200, result.text
        dossier = result.json()["dossier"]
        assert {s["kind"] for s in dossier["sources"]} >= {"TRANSFER", "ORDER", "REPORT"}
        assert len(dossier["findings"]) == 1


def test_ops_tools_validate_arguments_and_enforce_shared_bounds(pg_engine):
    def first(_call, _):
        return model_turn(
            calls=[
                tool("read_case", sandbox_id=str(uuid4())),
                tool("search_related_reports", query="x" * 241, limit=19),
                tool("search_related_reports", query="", limit=True),
                tool("read_case"),
            ]
        )

    model = ScriptedModel([first, model_turn(calls=[tool("read_case")])])
    app = make_ai_app(reasoning_model=model, ai_max_model_requests=10, ai_max_tool_calls=10)
    with TestClient(app):
        _, ops, root = setup_case(app)
        response = investigate(ops, root["id"], uuid4())
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "FAILED"
        activity = response.json()["dossier"]["activity"]
        assert [r["status"] for r in activity] == ["DENIED", "DENIED", "DENIED", "SUCCEEDED"]
        with Session(pg_engine) as db:
            run = db.get(models.AiRun, UUID(response.json()["run_id"]))
            assert run.error_code == "AI_BUDGET_EXCEEDED"
            assert run.output["_execution"]["tool_calls"] == 4
