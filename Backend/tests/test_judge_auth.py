from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth import judge
from app.main import create_app
from app.provision_judges import apply_manifest, generate_manifest
from tests.conftest import API, TEST_ORIGIN, guardian_test_settings


@pytest.fixture
def judge_browser(pg_engine):
    app = create_app(guardian_test_settings(GUARDIAN_AUTH_MODE="judge"))
    clients: list[TestClient] = []

    with TestClient(app):

        def open_browser() -> TestClient:
            client = TestClient(app)
            clients.append(client)
            return client

        yield open_browser

    for client in clients:
        client.close()


def provision(pg_engine, count: int = 2):
    manifest = generate_manifest(
        batch_name=f"auth-{uuid4().hex[:12]}",
        count=count,
        scenario="MAIN_REFUND",
        expires_at=(datetime.now(UTC) + timedelta(days=7)).isoformat(),
    )
    apply_manifest(pg_engine, manifest)
    return manifest


def account_for(manifest, workspace_index: int, actor: str):
    workspace = next(
        workspace
        for workspace in manifest["workspaces"]
        if workspace["workspace_index"] == workspace_index
    )
    return next(account for account in workspace["accounts"] if account["actor"] == actor)


def sign_in(client: TestClient, account: dict):
    return client.post(
        f"{API}/auth/login",
        json={"username": account["username"], "password": account["password"]},
        headers={"Origin": TEST_ORIGIN},
    )


def csrf_headers(me: dict):
    return {"Origin": TEST_ORIGIN, "X-CSRF-Token": me["actor_csrf_token"]}


def test_cafe_credentials_open_the_seeded_receiver_account(judge_browser, pg_engine):
    manifest = provision(pg_engine, count=1)
    customer, cafe = judge_browser(), judge_browser()
    linh_me = sign_in(customer, account_for(manifest, 1, "LINH")).json()
    login = sign_in(cafe, account_for(manifest, 1, "SHOP"))

    assert login.status_code == 200, login.text
    cafe_me = login.json()
    assert cafe_me["sandbox_id"] == linh_me["sandbox_id"]
    assert cafe_me["actor"]["role"] == "CUSTOMER"
    assert cafe_me["actor"]["display_name"] == "Corner Cafe (synthetic)"
    (wallet,) = cafe_me["accounts"]
    assert wallet["available_vnd"] == wallet["balance_vnd"] == 1_900_000
    assert cafe.get(f"{API}/me").json() == cafe_me


def test_judge_login_bad_credentials_logout_and_old_cookie_revocation(judge_browser, pg_engine):
    manifest = provision(pg_engine, count=1)
    account = account_for(manifest, 1, "LINH")
    client = judge_browser()

    assert client.get(f"{API}/auth/mode").json() == {"mode": "judge"}
    wrong_origin = client.post(
        f"{API}/auth/login",
        json={"username": account["username"], "password": account["password"]},
        headers={"Origin": "https://not-the-app.example"},
    )
    assert wrong_origin.status_code == 403
    assert wrong_origin.json()["error"]["code"] == "ORIGIN_DENIED"

    invalid = client.post(
        f"{API}/auth/login",
        json={"username": account["username"], "password": "not-the-password"},
        headers={"Origin": TEST_ORIGIN},
    )
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert account["username"] not in invalid.text

    signed_in = sign_in(client, account)
    assert signed_in.status_code == 200, signed_in.text
    assert signed_in.json()["actor"]["role"] == "CUSTOMER"
    assert signed_in.json()["sandbox_id"]
    assert "httponly" in signed_in.headers["set-cookie"].lower()
    assert client.get(f"{API}/me").json() == signed_in.json()
    replaced_token = client.cookies.get("guardian_session")

    switched = sign_in(client, account_for(manifest, 1, "AN"))
    assert switched.status_code == 200, switched.text
    assert switched.json()["actor"]["display_name"] == "An"
    assert client.get(f"{API}/me").json() == switched.json()
    current_token = client.cookies.get("guardian_session")

    replaced_browser = judge_browser()
    replaced_browser.cookies.set("guardian_session", replaced_token)
    assert replaced_browser.get(f"{API}/me").status_code == 401

    bad_csrf = client.post(
        f"{API}/auth/logout",
        headers={**csrf_headers(switched.json()), "X-CSRF-Token": "invalid"},
    )
    assert bad_csrf.status_code == 403
    assert bad_csrf.json()["error"]["code"] == "CSRF_FAILED"
    signed_out = client.post(f"{API}/auth/logout", headers=csrf_headers(switched.json()))
    assert signed_out.status_code == 204, signed_out.text
    assert any(
        "max-age=0" in cookie.lower() for cookie in signed_out.headers.get_list("set-cookie")
    )
    assert client.get(f"{API}/me").status_code == 401

    old_browser = judge_browser()
    old_browser.cookies.set("guardian_session", current_token)
    assert old_browser.get(f"{API}/me").status_code == 401


def test_judge_mode_rejects_demo_cookies_and_customer_ops_access(
    judge_browser, guardian_app, pg_engine
):
    manifest = provision(pg_engine, count=2)
    customer = judge_browser()
    operator = judge_browser()
    foreign_operator = judge_browser()

    customer_me = sign_in(customer, account_for(manifest, 1, "LINH")).json()
    operator_me = sign_in(operator, account_for(manifest, 1, "OPS")).json()
    foreign_me = sign_in(foreign_operator, account_for(manifest, 2, "OPS")).json()
    assert customer_me["sandbox_id"] == operator_me["sandbox_id"]
    assert customer_me["sandbox_id"] != foreign_me["sandbox_id"]

    customer_ops_read = customer.get(f"{API}/ops/reports")
    assert customer_ops_read.status_code == 403
    assert customer_ops_read.json()["error"]["code"] == "FORBIDDEN"

    recipient_id = customer.get(f"{API}/recipients").json()["items"][0]["id"]
    report_response = customer.post(
        f"{API}/reports",
        json={
            "client_request_id": str(uuid4()),
            "recipient_account_id": recipient_id,
            "narrative": "Synthetic report created by Linh for judge isolation testing.",
        },
        headers=csrf_headers(customer_me),
    )
    assert report_response.status_code == 201, report_response.text
    report_id = report_response.json()["id"]

    same_workspace_reports = operator.get(f"{API}/ops/reports").json()["items"]
    assert any(report["id"] == report_id for report in same_workspace_reports)
    assert foreign_operator.get(f"{API}/ops/reports/{report_id}").status_code == 404

    order = next(
        order
        for order in customer.get(f"{API}/orders").json()["items"]
        if order["order_reference"] == "SHOP-4502"
    )
    refund_id = order["refund"]["id"]
    customer_settlement = customer.post(
        f"{API}/ops/refunds/{refund_id}/settle", headers=csrf_headers(customer_me)
    )
    assert customer_settlement.status_code == 403
    assert customer_settlement.json()["error"]["code"] == "FORBIDDEN"

    first_settlement = operator.post(
        f"{API}/ops/refunds/{refund_id}/settle", headers=csrf_headers(operator_me)
    )
    repeated_settlement = operator.post(
        f"{API}/ops/refunds/{refund_id}/settle", headers=csrf_headers(operator_me)
    )
    assert first_settlement.status_code == 200, first_settlement.text
    assert repeated_settlement.json() == first_settlement.json()
    assert first_settlement.json()["status"] == "SETTLED"

    foreign_settlement = foreign_operator.post(
        f"{API}/ops/refunds/{refund_id}/settle", headers=csrf_headers(foreign_me)
    )
    assert foreign_settlement.status_code == 404

    demo_client = TestClient(guardian_app)
    bootstrap = demo_client.post(
        f"{API}/demo/sessions",
        json={"scenario": "MAIN_REFUND"},
        headers={"Origin": TEST_ORIGIN},
    )
    demo_client.close()
    legacy_controller = judge_browser()
    legacy_controller.cookies.set("guardian_demo", bootstrap.cookies.get("guardian_demo"))
    legacy_controller.cookies.set("guardian_session", bootstrap.cookies.get("guardian_session"))
    assert legacy_controller.get(f"{API}/me").status_code == 401
    blocked = legacy_controller.post(
        f"{API}/demo/actors/select",
        json={"actor_id": bootstrap.json()["actors"][0]["id"]},
        headers={
            "Origin": TEST_ORIGIN,
            "X-CSRF-Token": bootstrap.json()["controller_csrf_token"],
        },
    )
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "AUTH_MODE_DENIED"
    assert (
        legacy_controller.post(
            f"{API}/demo/sessions",
            json={"scenario": "FALSE_POSITIVE"},
            headers={"Origin": TEST_ORIGIN},
        ).status_code
        == 403
    )


def test_account_login_attempts_are_bounded(judge_browser, pg_engine, monkeypatch):
    manifest = provision(pg_engine, count=1)
    account = account_for(manifest, 1, "AN")
    monkeypatch.setattr(judge, "_ACCOUNT_ATTEMPT_LIMIT", 1)
    client = judge_browser()

    first = client.post(
        f"{API}/auth/login",
        json={"username": account["username"], "password": "wrong"},
        headers={"Origin": TEST_ORIGIN},
    )
    limited = sign_in(client, account)
    assert first.status_code == 401
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "LOGIN_RATE_LIMITED"
    assert int(limited.headers["Retry-After"]) > 0
