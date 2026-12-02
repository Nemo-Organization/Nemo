"""Every protected operation: credential, role, Origin/CSRF and foreign resource checks."""

from uuid import uuid4

import pytest

from app.auth.service import ACTOR_COOKIE
from app.evidence.storage import InMemoryEvidenceStore
from tests.ai_support import first_order, make_image_bytes, post_analysis
from tests.money_support import error_code, open_sandbox, operator_in, writes
from tests.notice_support import notice_case, publish
from tests.report_support import report_body
from tests.restriction_support import RESTRICTIONS
from tests.test_contract import OPERATIONS, assert_payload

PROTECTED = [(p, m, o) for p, m, o in OPERATIONS if o.get("security")]
SHARED = {"getMe", "getAnalysis", "getEvidence", "judgeLogout"}
JUDGE_ONLY = {"judgeLogout", "settleJudgeRefund"}


@pytest.mark.parametrize(
    "path,method,operation", PROTECTED, ids=[o["operationId"] for _, _, o in PROTECTED]
)
def test_every_protected_operation_denies_missing_or_wrong_identity(
    browser,
    guardian_app,
    path,
    method,
    operation,
):
    guardian_app.state.evidence_store = InMemoryEvidenceStore()
    customer = open_sandbox(browser())
    ops = operator_in(browser(), customer)
    foreign = open_sandbox(browser())
    foreign_ops = operator_in(browser(), foreign)
    transfer = foreign.held("RISK_RECIPIENT", 20_000)
    order = first_order(foreign)
    analysis = post_analysis(
        foreign,
        text="Synthetic A-017",
        transfer_id=transfer["id"],
        image=("synthetic.png", make_image_bytes(), "image/png"),
    ).json()
    report_id, batch_id = notice_case(foreign, foreign_ops)
    assert publish(foreign_ops, report_id, batch_id).status_code == 200
    notice_id = foreign.client.get("/api/v1/notifications").json()["items"][0]["id"]
    restriction_id = foreign_ops.client.get(RESTRICTIONS).json()["items"][0]["id"]
    operation_id = operation["operationId"]
    controller = "demoCookie" in operation["security"][0]
    good = customer if controller or not path.startswith("/ops/") else ops
    wrong = ops if good is customer else customer
    target_id = (
        report_id
        if "/reports/" in path
        else analysis["id"]
        if "/analyses/" in path
        else restriction_id
        if "/recipient-restrictions/" in path
        else notice_id
        if "/notifications/" in path
        else order["refund"]["id"]
        if "/refunds/" in path
        else transfer["id"]
    )
    url = "/api/v1" + path.replace("{id}", target_id)
    body = {}
    if operation_id == "selectActor":
        body = {"actor_id": foreign.actor_id("Linh")}
    elif operation_id == "createTransfer":
        body = {
            "client_request_id": str(uuid4()),
            "sender_account_id": customer.wallet_id,
            "recipient_account_id": foreign.recipient_id("CAFE"),
            "amount_vnd": 1,
        }
    elif operation_id == "createReport":
        body = report_body(customer, recipient_account_id=foreign.recipient_id("CAFE"))
    elif operation_id == "reviewReport":
        body = {"status": "RESOLVED", "reason": "Scoped review"}
    elif operation_id == "investigateReport":
        body = {"client_request_id": str(uuid4())}
    elif operation_id == "reviewHold":
        body = {"decision": "APPROVE", "reason": "Scoped review"}
    elif operation_id == "createRestriction":
        body = {
            "recipient_account_id": foreign.recipient_id("CAFE"),
            "action": "WARN",
            "reason": "Scoped review",
            "evidence_report_ids": [report_id],
            "expires_at": customer.bootstrap["expires_at"],
        }
    elif operation_id == "revokeRestriction":
        body = {"reason": "Scoped review"}
    elif operation_id == "publishNotices":
        body = {
            "batch_id": batch_id,
            "title": "Precaution",
            "body": "Verify through official support.",
        }
    params = {"batch_id": batch_id} if operation_id == "previewNotice" else {}

    def request(client, headers):
        kwargs = {"headers": headers, "params": params}
        if operation_id == "createAnalysis":
            kwargs["data"] = {
                "client_request_id": str(uuid4()),
                "transfer_id": transfer["id"],
                "text": "Synthetic evidence",
            }
        elif method != "get":
            kwargs["json"] = body
        return client.request(method, url, **kwargs)

    def denied(response, status, code=None):
        assert response.status_code == status, (operation_id, response.text)
        assert_payload("Error", response.json())
        if code:
            assert error_code(response) == code

    token = customer.bootstrap["controller_csrf_token"] if controller else good.csrf
    denied(
        request(
            browser(),
            {
                **writes(token),
                "X-Actor-Role": "OPERATOR",
                "X-Actor-ID": foreign_ops.actor_id("Ops"),
                "X-Sandbox-ID": str(foreign.sandbox_id),
            },
        ),
        401,
    )
    if method != "get":
        denied(request(good.client, {"X-CSRF-Token": token}), 403, "ORIGIN_DENIED")
        denied(request(good.client, {"Origin": "http://localhost:3000"}), 403, "CSRF_FAILED")
        denied(request(good.client, writes("incorrect-csrf")), 403, "CSRF_FAILED")
    if controller:
        actor_only = browser()
        actor_only.cookies.set(ACTOR_COOKIE, customer.client.cookies.get(ACTOR_COOKIE))
        denied(request(actor_only, writes(token)), 401)
    elif operation_id not in SHARED:
        denied(
            request(
                wrong.client,
                {
                    **writes(wrong.csrf),
                    "X-Actor-Role": "CUSTOMER" if good is customer else "OPERATOR",
                },
            ),
            403,
            "FORBIDDEN",
        )
    if operation_id in JUDGE_ONLY:
        denied(request(good.client, writes(token)), 403, "AUTH_MODE_DENIED")
    elif "{id}" in path or operation_id in {
        "selectActor",
        "createTransfer",
        "createAnalysis",
        "createReport",
        "createRestriction",
    }:
        denied(request(good.client, writes(token)), 404, "NOT_FOUND")
        assert (
            request(good.client, writes(token)).json()["error"]["message"] == "Resource not found."
        )
    elif method == "get":
        response = request(good.client, writes(token))
        assert response.status_code == 200, response.text
        assert str(foreign.sandbox_id) not in response.text
        assert transfer["id"] not in response.text
        assert report_id not in response.text
        assert analysis["id"] not in response.text
