from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select

from app.api.routes.triage import get_triage_service
from app.cli.provision_admin import (
    AdminProvisioningError,
    main as provision_admin_cli_main,
    provision_admin_by_email,
    provision_admin_from_values,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.user import User
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    create_admin_and_login,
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


def test_public_registration_ignores_client_supplied_role_and_status():
    app, _, session_factory, email_service = _make_shared_app()
    client = TestClient(app)

    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Sneaky User",
            "email": "sneaky@example.com",
            "password": "SecurePassword123!",
            "role": "admin",
            "is_active": False,
            "is_verified": True,
        },
    )
    assert res.status_code == 201
    user_payload = res.json()["user"]
    assert user_payload["role"] == "agent"
    assert user_payload["is_active"] is True
    assert user_payload["is_verified"] is False
    assert "password_hash" not in user_payload

    with session_factory() as db:
        db_user = db.scalar(select(User).where(User.email == "sneaky@example.com"))
        assert db_user is not None
        assert db_user.role == "agent"
        assert db_user.is_active is True
        assert db_user.is_verified is False

    # Verify OTP and login keep role='agent'
    otp = email_service.latest_otp_for("sneaky@example.com")
    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "sneaky@example.com", "otp": otp},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verified"] is True

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "sneaky@example.com", "password": "SecurePassword123!"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == "agent"
    assert login_res.json()["user"]["is_active"] is True


def test_unauthenticated_and_agent_cannot_access_admin_endpoints():
    app, _, _, email_service = _make_shared_app()
    anon_client = TestClient(app)
    agent_client = TestClient(app)

    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Agent One",
        email="agent1@example.com",
    )
    agent_id = agent_login["user"]["id"]

    # Unauthenticated -> 401
    assert anon_client.get("/api/v1/admin/overview").status_code == 401
    assert anon_client.get("/api/v1/admin/users").status_code == 401
    assert anon_client.get("/api/v1/admin/tickets").status_code == 401
    assert (
        anon_client.patch(
            f"/api/v1/admin/users/{agent_id}/role",
            json={"role": "admin"},
        ).status_code
        == 401
    )

    # Agent -> 403 on all Admin routes (including self-promotion)
    for path in (
        "/api/v1/admin/overview",
        "/api/v1/admin/users",
        "/api/v1/admin/tickets",
    ):
        res = agent_client.get(path)
        assert res.status_code == 403, f"Expected 403 on {path}, got {res.status_code}"

    promote_attempt = agent_client.patch(
        f"/api/v1/admin/users/{agent_id}/role",
        json={"role": "admin"},
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": agent_login["csrf_token"],
        },
    )
    assert promote_attempt.status_code == 403

    status_attempt = agent_client.patch(
        f"/api/v1/admin/users/{agent_id}/status",
        json={"is_active": False},
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": agent_login["csrf_token"],
        },
    )
    assert status_attempt.status_code == 403


def test_admin_can_manage_users_promote_demote_disable_and_protect_last_admin():
    app, _, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        name="Admin One",
        email="admin1@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Agent Two",
        email="agent2@example.com",
    )
    admin_id = admin_login["user"]["id"]
    agent_id = agent_login["user"]["id"]
    admin_headers = {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": admin_login["csrf_token"],
    }

    # Overview counts reflect real DB state
    overview_res = admin_client.get("/api/v1/admin/overview")
    assert overview_res.status_code == 200
    overview = overview_res.json()
    assert overview["total_users"] == 2
    assert overview["admin_count"] == 1
    assert overview["agent_count"] == 1
    assert overview["active_users"] == 2
    assert overview["disabled_users"] == 0

    # User list omits sensitive fields like password_hash
    users_res = admin_client.get("/api/v1/admin/users?page=1&page_size=10")
    assert users_res.status_code == 200
    users_body = users_res.json()
    assert users_body["total"] == 2
    for item in users_body["items"]:
        assert "password_hash" not in item
        assert "password" not in item

    # Cannot disable self
    self_disable = admin_client.patch(
        f"/api/v1/admin/users/{admin_id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert self_disable.status_code == 400

    # Cannot demote the last active Admin
    demote_last = admin_client.patch(
        f"/api/v1/admin/users/{admin_id}/role",
        json={"role": "agent"},
        headers=admin_headers,
    )
    assert demote_last.status_code == 400

    # Invalid role rejected with 422
    invalid_role = admin_client.patch(
        f"/api/v1/admin/users/{agent_id}/role",
        json={"role": "superadmin"},
        headers=admin_headers,
    )
    assert invalid_role.status_code == 422

    # Promote Agent Two -> Admin
    promote_res = admin_client.patch(
        f"/api/v1/admin/users/{agent_id}/role",
        json={"role": "admin"},
        headers=admin_headers,
    )
    assert promote_res.status_code == 200
    assert promote_res.json()["user"]["role"] == "admin"

    # Now Admin One CAN demote Agent Two back to Agent (since Admin One remains active Admin)
    demote_second = admin_client.patch(
        f"/api/v1/admin/users/{agent_id}/role",
        json={"role": "agent"},
        headers=admin_headers,
    )
    assert demote_second.status_code == 200
    assert demote_second.json()["user"]["role"] == "agent"

    # Disable Agent Two -> blocks Agent Two's existing session and login
    disable_res = admin_client.patch(
        f"/api/v1/admin/users/{agent_id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert disable_res.status_code == 200
    assert disable_res.json()["user"]["is_active"] is False

    # Existing session for disabled user fails with 403 ACCOUNT_DISABLED
    me_disabled = agent_client.get("/api/v1/auth/me")
    assert me_disabled.status_code == 403
    assert me_disabled.json()["detail"]["code"] == "ACCOUNT_DISABLED"

    tickets_disabled = agent_client.get("/api/v1/tickets")
    assert tickets_disabled.status_code == 403

    # Disabled user cannot log in even with valid password
    login_disabled = TestClient(app).post(
        "/api/v1/auth/login",
        json={"email": "agent2@example.com", "password": "StrongPassword123!"},
    )
    assert login_disabled.status_code == 403
    assert login_disabled.json()["detail"]["code"] == "ACCOUNT_DISABLED"

    # Re-activating restores access
    reactivate_res = admin_client.patch(
        f"/api/v1/admin/users/{agent_id}/status",
        json={"is_active": True},
        headers=admin_headers,
    )
    assert reactivate_res.status_code == 200
    assert reactivate_res.json()["user"]["is_active"] is True
    assert agent_client.get("/api/v1/auth/me").status_code == 200


def test_unverified_user_cannot_login_even_if_active_admin_checks_remain_strict():
    app, _, _, _ = _make_shared_app()
    client = TestClient(app)

    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Pending User",
            "email": "pending@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg_res.status_code == 201

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "pending@example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 403
    assert login_res.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"


def test_provision_admin_cli_is_idempotent_and_safe():
    app, _, session_factory, email_service = _make_shared_app()
    client = TestClient(app)

    # 1. Provision initial Admin via CLI --from-env
    exit_code = provision_admin_cli_main(
        ["--from-env"],
        session_factory=session_factory,
        env_resolver=lambda: (
            "Bootstrap Admin",
            "bootstrap-admin@example.com",
            "BootstrapPass123!",
        ),
    )
    assert exit_code == 0

    # Running --from-env a second time must succeed idempotently without duplicate Admins
    exit_code_repeat = provision_admin_cli_main(
        ["--from-env"],
        session_factory=session_factory,
        env_resolver=lambda: (
            "Bootstrap Admin",
            "bootstrap-admin@example.com",
            "BootstrapPass123!",
        ),
    )
    assert exit_code_repeat == 0

    # Running --from-env with a different email also skips creating duplicate initial Admin
    with session_factory() as db:
        second_bootstrap = provision_admin_from_values(
            db,
            name="Another Admin",
            email="second-bootstrap@example.com",
            password="BootstrapPass123!",
        )
        assert second_bootstrap.action == "unchanged"
        admin_count = db.scalar(
            select(func.count(User.id)).where(User.role == "admin")
        )
        assert admin_count == 1

    # Provisioned Admin can immediately sign in via API
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "bootstrap-admin@example.com",
            "password": "BootstrapPass123!",
        },
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == "admin"

    # 2. Promoting an unverified user fails cleanly
    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Unverified Agent",
            "email": "unverified-cli@example.com",
            "password": "StrongPassword123!",
        },
    )
    with session_factory() as db:
        with pytest.raises(AdminProvisioningError):
            provision_admin_by_email(db, email="unverified-cli@example.com")

    # Verify email then promote idempotently via CLI
    otp = email_service.latest_otp_for("unverified-cli@example.com")
    assert (
        client.post(
            "/api/v1/auth/verify-email",
            json={"email": "unverified-cli@example.com", "otp": otp},
        ).status_code
        == 200
    )

    assert (
        provision_admin_cli_main(
            ["--email", "unverified-cli@example.com"],
            session_factory=session_factory,
        )
        == 0
    )
    # Repeat promote is idempotent no-op
    assert (
        provision_admin_cli_main(
            ["--email", "unverified-cli@example.com"],
            session_factory=session_factory,
        )
        == 0
    )
