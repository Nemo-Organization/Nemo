from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.evidence.storage import InMemoryEvidenceStore
from tests.ai_support import make_ai_app
from tests.journey_support import JourneyModel, main_journey
from tests.test_contract import OPERATIONS


@pytest.mark.parametrize("failure", [None, "MODEL_UNAVAILABLE", "MODEL_TIMEOUT"])
def test_main_refund_exact_balances_and_audience(pg_engine, failure):
    app = make_ai_app(reasoning_model=JourneyModel(failure), evidence_store=InMemoryEvidenceStore())
    with TestClient(app):
        result = main_journey(app, pg_engine, failure=failure)
        try:
            judge_only = {"judgeLogin", "judgeLogout", "settleJudgeRefund"}
            demo_operations = {op["operationId"] for _, _, op in OPERATIONS} - judge_only
            assert result["successes"] == demo_operations
        finally:
            for client in result["clients"]:
                client.close()


def test_independent_sandbox_same_journey(pg_engine):
    app = make_ai_app(reasoning_model=JourneyModel(), evidence_store=InMemoryEvidenceStore())
    with TestClient(app), ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: main_journey(app, pg_engine), range(2)))
        first, second = results
        try:
            assert first["customer"].sandbox_id != second["customer"].sandbox_id
            assert first["notice_ids"].isdisjoint(second["notice_ids"])
            assert (
                first["ops"].client.get(f"/api/v1/ops/reports/{second['report_id']}").status_code
                == 404
            )
            assert (
                second["customer"]
                .client.get(f"/api/v1/analyses/{first['analysis_id']}")
                .status_code
                == 404
            )
        finally:
            for result in results:
                for client in result["clients"]:
                    client.close()
