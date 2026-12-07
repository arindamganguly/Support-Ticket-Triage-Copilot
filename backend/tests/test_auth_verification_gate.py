from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import create_app
from app.models.user import User
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    make_test_db_override,
    make_test_settings,
)


def _setup_app():
    app = create_app()
    test_settings = make_test_settings()
    service = TriageService(settings=test_settings)
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, email_service


def test_unverified_user_cannot_login_or_access_protected_ticket_apis():
    app, test_settings, session_factory, email_service = _setup_app()
    client = TestClient(app)

    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg_res.status_code == 201

    # Login before verification must be blocked with EMAIL_NOT_VERIFIED and no cookie
    blocked_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert blocked_login.status_code == 403
    assert blocked_login.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"
    assert test_settings.auth_cookie_name not in blocked_login.cookies

    # Even if a client presents a valid signed JWT for an unverified user, backend must deny access
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "alex@example.com"))
        assert user is not None
        unverified_token = create_access_token(
            user_id=user.id,
            email=user.email,
            settings=test_settings,
        )

    unverified_client = TestClient(app)
    unverified_client.cookies.set(test_settings.auth_cookie_name, unverified_token)

    for method, path, payload in [
        ("GET", "/api/v1/auth/me", None),
        ("GET", "/api/v1/tickets", None),
        ("GET", "/api/v1/tickets/samples", None),
        ("POST", "/api/v1/triage", {"ticket_text": "Charged twice"}),
        ("GET", "/api/v1/evaluation/results", None),
    ]:
        res = (
            unverified_client.post(path, json=payload)
            if method == "POST"
            else unverified_client.get(path)
        )
        assert res.status_code == 403
        assert res.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"

    # Verify via OTP, then confirm login and protected APIs succeed
    otp = email_service.latest_otp_for("alex@example.com")
    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": otp},
    )
    assert verify_res.status_code == 200

    ok_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert ok_login.status_code == 200

    triage_res = client.post(
        "/api/v1/triage",
        json={"ticket_text": "I was charged twice for my subscription."},
    )
    assert triage_res.status_code == 200
    assert client.get("/api/v1/tickets").status_code == 200
