from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.user import User
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    make_test_db_override,
    make_test_settings,
    register_and_login,
)


def _make_shared_app():
    app = create_app()
    test_settings = make_test_settings()
    service = TriageService(settings=test_settings)
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, email_service


def test_register_hashes_password_and_rejects_duplicates():
    app, _, session_factory, email_service = _make_shared_app()
    client = TestClient(app)
    raw_password = "SecurePassword123!"

    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "  Alex.Morgan@Example.COM ",
            "password": raw_password,
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "alex.morgan@example.com"
    assert body["requires_verification"] is True
    assert body["email_sent"] is True
    assert body["user"]["email"] == "alex.morgan@example.com"
    assert body["user"]["name"] == "Alex Morgan"
    assert body["user"]["is_verified"] is False
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]
    assert raw_password not in res.text
    assert email_service.latest_otp_for("alex.morgan@example.com") not in res.text

    # Verify Argon2id hash stored in DB
    with session_factory() as db:
        db_user = db.scalar(select(User).where(User.email == "alex.morgan@example.com"))
        assert db_user is not None
        assert db_user.password_hash != raw_password
        assert db_user.password_hash.startswith("$argon2id$")
        assert db_user.is_verified is False

    # Duplicate email with different casing is rejected
    dup_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Another User",
            "email": "ALEX.MORGAN@example.com",
            "password": "AnotherStrongPassword1!",
        },
    )
    assert dup_res.status_code == 409


def test_register_validation_rejects_invalid_email_and_weak_password():
    app, _, _, _ = _make_shared_app()
    client = TestClient(app)

    bad_email = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex",
            "email": "not-an-email",
            "password": "StrongPassword123!",
        },
    )
    assert bad_email.status_code == 422

    short_pw = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex",
            "email": "alex@example.com",
            "password": "short",
        },
    )
    assert short_pw.status_code == 422


def test_login_sets_httponly_cookie_and_generic_error_on_failure():
    app, test_settings, _, email_service = _make_shared_app()
    client = TestClient(app)

    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    otp = email_service.latest_otp_for("alex@example.com")
    assert client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": otp},
    ).status_code == 200

    # Wrong password and unknown email must return identical generic 401 message
    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "WrongPassword!"},
    )
    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_pw.json()["detail"] == unknown_email.json()["detail"] == "Invalid email or password."

    # Successful login sets HttpOnly cookie and does not leak access token in JSON
    ok_res = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "StrongPassword123!"},
    )
    assert ok_res.status_code == 200
    data = ok_res.json()
    assert data["user"]["email"] == "alex@example.com"
    assert data["user"]["is_verified"] is True
    assert "access_token" not in data
    assert "token" not in data
    assert test_settings.auth_cookie_name in ok_res.cookies
    assert "HttpOnly" in ok_res.headers.get("set-cookie", "")

    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "alex@example.com"
    assert me_res.json()["user"]["is_verified"] is True


def test_login_rate_limiting_blocks_repeated_failures():
    app, test_settings, _, email_service = _make_shared_app()
    client = TestClient(app)

    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    otp = email_service.latest_otp_for("alex@example.com")
    client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": otp},
    )

    for _ in range(test_settings.login_rate_limit_attempts):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "alex@example.com", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "StrongPassword123!"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers


def test_protected_endpoints_require_auth_and_logout_invalidates_session():
    app, _, _, email_service = _make_shared_app()
    anon_client = TestClient(app)

    assert anon_client.get("/api/v1/health").status_code == 200
    assert anon_client.get("/api/v1/auth/me").status_code == 401
    assert anon_client.post("/api/v1/triage", json={"ticket_text": "Refund please"}).status_code == 401
    assert anon_client.get("/api/v1/tickets").status_code == 401
    assert anon_client.get("/api/v1/tickets/some-id").status_code == 401
    assert anon_client.get("/api/v1/tickets/samples").status_code == 401
    assert anon_client.get("/api/v1/evaluation/results").status_code == 401
    assert anon_client.post("/api/v1/evaluation/run").status_code == 401

    login_data = register_and_login(anon_client, email_service=email_service)
    assert anon_client.get("/api/v1/auth/me").status_code == 200

    logout_res = anon_client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": login_data["csrf_token"]},
    )
    assert logout_res.status_code == 200
    assert anon_client.get("/api/v1/auth/me").status_code == 401
    assert anon_client.get("/api/v1/tickets").status_code == 401


def test_csrf_protection_blocks_cross_origin_and_missing_token_on_browser_posts():
    app, _, _, email_service = _make_shared_app()
    client = TestClient(app)
    login_data = register_and_login(client, email_service=email_service)

    # Cross-origin browser POST must be rejected
    cross_origin = client.post(
        "/api/v1/triage",
        json={"ticket_text": "I was charged twice for my subscription."},
        headers={"Origin": "https://evil.example"},
    )
    assert cross_origin.status_code == 403

    # Trusted Origin without X-CSRF-Token must be rejected
    missing_csrf = client.post(
        "/api/v1/triage",
        json={"ticket_text": "I was charged twice for my subscription."},
        headers={"Origin": "http://localhost:3000"},
    )
    assert missing_csrf.status_code == 403

    # Trusted Origin with valid X-CSRF-Token succeeds
    valid_csrf = client.post(
        "/api/v1/triage",
        json={"ticket_text": "I was charged twice for my subscription."},
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": login_data["csrf_token"],
        },
    )
    assert valid_csrf.status_code == 200


def test_ticket_ownership_prevents_cross_user_access():
    app, _, _, email_service = _make_shared_app()
    client_a = TestClient(app)
    client_b = TestClient(app)

    register_and_login(
        client_a,
        email_service=email_service,
        name="User A",
        email="usera@example.com",
        password="PasswordUserA123!",
    )
    register_and_login(
        client_b,
        email_service=email_service,
        name="User B",
        email="userb@example.com",
        password="PasswordUserB123!",
    )

    triage_a = client_a.post(
        "/api/v1/triage",
        json={"ticket_text": "User A private billing issue: charged twice."},
    )
    assert triage_a.status_code == 200
    ticket_a_id = triage_a.json()["ticket_id"]

    triage_b = client_b.post(
        "/api/v1/triage",
        json={"ticket_text": "User B private issue: cannot sign in."},
    )
    assert triage_b.status_code == 200
    ticket_b_id = triage_b.json()["ticket_id"]

    # User A sees only User A's ticket
    list_a = client_a.get("/api/v1/tickets").json()
    assert [item["ticket_id"] for item in list_a["items"]] == [ticket_a_id]

    # User B sees only User B's ticket
    list_b = client_b.get("/api/v1/tickets").json()
    assert [item["ticket_id"] for item in list_b["items"]] == [ticket_b_id]

    # User A cannot read User B's ticket detail
    forbidden = client_a.get(f"/api/v1/tickets/{ticket_b_id}")
    assert forbidden.status_code == 403
