"""Fresh-context review findings, reproduced before their fixes."""

import copy
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import models
from tests.ai_support import ScriptedModel, first_order, make_ai_app, post_analysis
from tests.conftest import guardian_test_settings
from tests.grouping_support import investigate, last_payload, model_turn, tool
from tests.money_support import db_clock, open_sandbox, operator_in
from tests.notice_support import preview
from tests.report_support import OPS_REPORTS, report_body, review, submit


def customer_result(text, *, reference="A-017"):
    return model_turn(
        {
            "evidence": {
                "transcription": "",
                "requested_action": "OTHER",
                "claimed_purpose": "Synthetic evidence",
                "quotes": [{"source": "CUSTOMER_TEXT", "text": text}],
                "extracted_references": [reference],
                "missing_information": [],
            }
        }
    )


@pytest.mark.parametrize("text", ["Only XA-017Y exists", "Only a-017 exists", "Only A-0170 exists"])
def test_partial_reference_never_enters_analysis_or_trace(pg_engine, text):
    app = make_ai_app(reasoning_model=ScriptedModel([customer_result(text)]))
    with TestClient(app):
        customer = open_sandbox(TestClient(app))
        response = post_analysis(customer, text=text)
        assert response.status_code == 201, response.text
        assert response.json()["status"] == "SUCCEEDED"
        assert response.json()["evidence"]["extracted_references"] == []
        report = submit(
            customer,
            report_body(
                customer, analysis_id=response.json()["id"], narrative="See attached analysis."
            ),
        ).json()
        ops = operator_in(TestClient(app), customer)
        assert (
            ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace").json()["status"] == "NO_REFERENCE"
        )


@pytest.mark.parametrize("text", ["Only XA-017Y exists", "Only a-017 exists", "Only A-0170 exists"])
def test_historical_analysis_trace_rechecks_exact_reference(pg_engine, text):
    app = make_ai_app(reasoning_model=ScriptedModel([customer_result(text)]))
    with TestClient(app):
        customer = open_sandbox(TestClient(app))
        analysis = post_analysis(customer, text=text).json()
        # Emulate an immutable legacy run admitted by the old substring validator.
        with Session(pg_engine) as db:
            run = db.get(models.AiRun, UUID(analysis["id"]))
            output = copy.deepcopy(run.output)
            output["public_result"]["evidence"]["extracted_references"] = ["A-017"]
            run.output = output
            db.commit()
            batch_id = db.scalar(
                select(models.TraceReference.batch_id).where(
                    models.TraceReference.sandbox_id == customer.sandbox_id,
                    models.TraceReference.code == "A-017",
                )
            )
        report = submit(
            customer,
            report_body(customer, analysis_id=analysis["id"], narrative="See attached analysis."),
        ).json()
        ops = operator_in(TestClient(app), customer)
        trace = ops.client.get(f"{OPS_REPORTS}/{report['id']}/trace")
        assert trace.status_code == 200, trace.text
        assert trace.json()["status"] == "NO_REFERENCE"
        assert review(ops, report["id"]).status_code == 200
        assert preview(ops, report["id"], str(batch_id)).status_code == 409


def test_read_case_exposes_original_text_public_analysis_and_indirect_transfer(pg_engine):
    text = "Synthetic request A-017; verify through official support."
    app = make_ai_app(reasoning_model=ScriptedModel([customer_result(text)]))
    observed = {}

    def after_read(call, _):
        observed.update(last_payload(call))
        return model_turn(
            calls=[tool("lookup_reference", code="A-017", source_id="src_root_customer_text")]
        )

    with TestClient(app):
        customer = open_sandbox(TestClient(app))
        transfer = customer.draft("NEW_RECIPIENT", 20_000)
        analysis = post_analysis(
            customer, text=text, transfer_id=transfer["id"], order_id=first_order(customer)["id"]
        ).json()
        root = submit(
            customer,
            report_body(customer, analysis_id=analysis["id"], narrative="See attached analysis."),
        ).json()
        ops = operator_in(TestClient(app), customer)
        app.state.reasoning_model = ScriptedModel(
            [model_turn(calls=[tool("read_case")]), after_read, model_turn({"related_reports": []})]
        )
        response = investigate(ops, root["id"], uuid4())
        assert response.status_code == 200, response.text
        case = observed["case"]
        assert case["analysis"]["public_result"]["evidence"]["requested_action"] == "OTHER"
        assert case["analysis"]["public_result"]["official_facts"]["return_fee_vnd"] == 0
        assert case["customer_text_excerpt"] == text
        assert case["official_facts"]["transfer_amount_vnd"] == 20_000
        assert case["transfer"]["id"] == transfer["id"]
        assert {s["kind"] for s in response.json()["dossier"]["sources"]} >= {
            "REPORT",
            "CUSTOMER_TEXT",
            "TRANSFER",
            "ORDER",
        }
        assert [a["status"] for a in response.json()["dossier"]["activity"]] == [
            "SUCCEEDED",
            "SUCCEEDED",
        ]
        assert not any(
            s["kind"] == "IMAGE_TRANSCRIPTION" for s in response.json()["dossier"]["sources"]
        )


@pytest.mark.parametrize(
    "payload", [{}, {"unrelated": True}, {"evidence": {"requested_action": "OTHER"}}]
)
def test_unrecognized_ops_json_cannot_succeed(pg_engine, payload):
    model = ScriptedModel([model_turn(payload)])
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        customer = open_sandbox(TestClient(app))
        root = submit(customer).json()
        ops = operator_in(TestClient(app), customer)
        response = investigate(ops, root["id"], uuid4())
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "FAILED"
        assert len(model.calls) == 3
        with Session(pg_engine) as db:
            assert (
                db.get(models.AiRun, UUID(response.json()["run_id"])).error_code
                == "MODEL_INVALID_OUTPUT"
            )


def test_forwarded_reference_cannot_project_proven_partner_culpability(pg_engine):
    accusation = "Partner A definitely leaked these records and is the proven offender."
    saved = {}

    def access(call, _):
        blocks = call.messages[-1]["content"]
        saved["report"] = blocks[0]["payload"]["reports"][0]
        batch_id = blocks[1]["payload"]["references"][0]["batch_id"]
        return model_turn(calls=[tool("get_batch_access_events", batch_id=batch_id)])

    def final(call, _):
        access_event = last_payload(call)["access_events"][0]
        candidate = saved["report"]
        return model_turn(
            {
                "related_reports": [
                    {
                        "report_id": candidate["report_id"],
                        "rationale": accusation,
                        "quotes": [
                            {
                                "source": "REPORT",
                                "report_id": candidate["report_id"],
                                "text": candidate["excerpt"][:20],
                            }
                        ],
                    }
                ],
                "findings": [
                    {
                        "id": "accusation",
                        "statement": accusation,
                        "relation": "SUPPORTS_CONCERN",
                        "supports": [
                            {
                                "kind": "fact",
                                "source_id": access_event["source_id"],
                                "field": "action",
                                "value": "READ",
                            }
                        ],
                    }
                ],
            }
        )

    model = ScriptedModel(
        [
            model_turn(
                calls=[
                    tool("search_related_reports", query="", limit=19),
                    tool("lookup_reference", code="A-017", source_id="src_root_report"),
                ]
            ),
            access,
            final,
        ]
    )
    app = make_ai_app(reasoning_model=model)
    with TestClient(app):
        customer = open_sandbox(TestClient(app))
        root = submit(customer).json()
        ops = operator_in(TestClient(app), customer)
        response = investigate(ops, root["id"], uuid4())
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["status"] == "SUCCEEDED"
        finding = data["dossier"]["findings"][0]
        assert finding["relation"] == "UNRESOLVED"
        assert accusation not in response.text
        assert "unverified" in data["related_reports"][0]["rationale"].lower()


def test_cli_redacts_adapter_construction_errors(pg_engine, capsys):
    from app.maintenance import main

    settings = guardian_test_settings(
        evidence_bucket="synthetic",
        evidence_s3_endpoint="synthetic-secret malformed endpoint",
        evidence_s3_region="auto",
        evidence_s3_access_key_id="synthetic-key",
        evidence_s3_secret_access_key="synthetic-secret",
    )
    result = main(settings=settings)
    output = capsys.readouterr()
    assert result == 1
    assert "synthetic-secret" not in output.out + output.err
    assert "Traceback" not in output.out + output.err
    assert "MAINTENANCE_UNAVAILABLE" in output.out


def test_recovered_grouping_replay_explains_timeout(pg_engine):
    from app.auth.principal import Principal
    from app.investigation.grouping import investigate_report
    from app.maintenance import reconcile_stale_runs

    def crash(_call, _):
        raise SystemExit("Synthetic process death during investigation")

    app = make_ai_app()
    with TestClient(app):
        customer = open_sandbox(TestClient(app))
        root = submit(customer).json()
        ops = operator_in(TestClient(app), customer)
        key = uuid4()
        principal = Principal(
            customer.sandbox_id, UUID(ops.actor_id("Ops")), "OPERATOR", "recovery-test"
        )
        with pytest.raises(SystemExit):
            investigate_report(
                lambda: Session(pg_engine),
                principal,
                UUID(root["id"]),
                key,
                settings=guardian_test_settings(),
                reasoning_model=ScriptedModel([crash]),
            )
        cutoff = db_clock(pg_engine) - timedelta(seconds=120)
        with Session(pg_engine) as db:
            db.execute(
                update(models.AiRun)
                .where(models.AiRun.sandbox_id == customer.sandbox_id)
                .values(created_at=cutoff)
            )
            db.commit()
            reconcile_stale_runs(db, cutoff)
        response = investigate(ops, root["id"], key)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "TIMED_OUT"
        assert response.json()["missing_information"]
        assert response.json()["dossier"]["limitations"]
        assert investigate(ops, root["id"], key).json() == response.json()


def test_new_response_timestamps_and_nested_sources_are_utc():
    from app.api import schemas as dto

    now = datetime(2026, 11, 29, 12, tzinfo=timezone(timedelta(hours=7)))
    identifier = uuid4()
    trace = dto.Trace(
        status="MATCHED_SCOPE",
        references=[
            dto.TraceReference(
                code="A-017",
                batch_id=identifier,
                batch_label="Synthetic batch",
                order_id=identifier,
                partner_id=identifier,
                partner_name="Synthetic partner",
                issued_at=now,
            )
        ],
        access_events=[
            dto.AccessEvent(
                id=identifier,
                batch_id=identifier,
                partner_id=identifier,
                action="READ",
                occurred_at=now,
            )
        ],
        candidate_customer_count=1,
        limitations=["Uncertain source."],
    )
    dossier = dto.InvestigationDossier(
        version="guardian-dossier-v1",
        sources=[
            dto.InvestigationSource(
                id="source_test",
                kind="REPORT",
                resource_id=identifier,
                label="Report",
                excerpt="Synthetic evidence",
                observed_at=now,
            )
        ],
        findings=[],
        activity=[],
        recommended_checks=[],
        limitations=[],
        citation_warnings=[],
    )
    objects = [
        dto.Report(
            id=identifier,
            recipient_account_id=identifier,
            transfer_id=None,
            analysis_id=None,
            narrative="Synthetic",
            status="RECEIVED",
            created_at=now,
            resolution_reason=None,
        ),
        trace,
        dto.Investigation(
            run_id=identifier,
            status="SUCCEEDED",
            related_reports=[],
            missing_information=[],
            citation_warnings=[],
            dossier=dossier,
            ran_at=now,
        ),
        dto.Notice(id=identifier, title="Precaution", body="Verify", created_at=now, read_at=now),
        dto.AuditEvent(
            id=identifier,
            actor_id=None,
            actor_kind="SYSTEM",
            event_type="TEST",
            target_type="REPORT",
            target_id=identifier,
            created_at=now,
            summary="Synthetic event",
        ),
    ]

    def dates(value):
        if isinstance(value, dict):
            return [d for v in value.values() for d in dates(v)]
        if isinstance(value, list):
            return [d for v in value for d in dates(v)]
        if isinstance(value, str) and value.startswith("2026-11-29T"):
            return [datetime.fromisoformat(value)]
        return []

    timestamps = [d for obj in objects for d in dates(obj.model_dump(mode="json"))]
    assert len(timestamps) == 8
    assert all(d.utcoffset() == timedelta(0) for d in timestamps)
