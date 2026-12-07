from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.email_verification_otp import EmailVerificationOTP
from app.models.user import User
from app.services.email_service import build_verification_email_bodies
from app.services.otp_service import generate_numeric_otp
from tests.conftest import (
    CaptureEmailService,
    attach_test_email_service,
    make_test_db_override,
    make_test_settings,
)


def _setup_app(email_service: CaptureEmailService | None = None, **setting_overrides):
    app = create_app()
    test_settings = make_test_settings(**setting_overrides)
    db_override, session_factory = make_test_db_override()
    captured = attach_test_email_service(app, email_service)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, captured


def test_otp_generation_format_and_email_template_content():
    codes = [generate_numeric_otp() for _ in range(200)]
    for code in codes:
        assert len(code) == 6
        assert code.isdigit()

    subject, plain_text, html_body = build_verification_email_bodies(
        user_name="Alex Morgan",
        otp="042731",
        expiry_minutes=10,
    )
    assert subject == "Verify your email for Support Ticket Triage Copilot"
    assert "042731" in plain_text
    assert "10 minutes" in plain_text
    assert "042731" in html_body
    assert "10 minutes" in html_body


def test_register_stores_only_hmac_and_verifies_valid_otp():
    app, _, session_factory, email_service = _setup_app()
    client = TestClient(app)

    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["requires_verification"] is True
    assert data["email_sent"] is True
    otp = email_service.latest_otp_for("alex@example.com")
    assert otp not in res.text

    # Database stores only HMAC, never raw OTP
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "alex@example.com"))
        assert user is not None
        assert user.is_verified is False
        assert user.verified_at is None
        otp_row = db.scalar(
            select(EmailVerificationOTP).where(EmailVerificationOTP.user_id == user.id)
        )
        assert otp_row is not None
        assert otp_row.code_hash != otp
        assert len(otp_row.code_hash) == 64

    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": otp},
    )
    assert verify_res.status_code == 200
    assert verify_res.json() == {
        "message": "Email verified successfully.",
        "verified": True,
    }

    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "alex@example.com"))
        assert user is not None
        assert user.is_verified is True
        assert user.verified_at is not None
        otp_row = db.scalar(
            select(EmailVerificationOTP).where(EmailVerificationOTP.user_id == user.id)
        )
        assert otp_row is not None
        assert otp_row.consumed_at is not None

    # Reusing a consumed OTP must fail
    reuse_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": otp},
    )
    assert reuse_res.status_code == 400
    assert reuse_res.json()["detail"]["code"] == "INVALID_OR_EXPIRED_OTP"


def test_wrong_otp_increments_attempts_and_locks_at_limit():
    app, _, session_factory, email_service = _setup_app(OTP_MAX_ATTEMPTS=5)
    client = TestClient(app)

    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    real_otp = email_service.latest_otp_for("alex@example.com")
    wrong_otp = "000000" if real_otp != "000000" else "999999"

    for attempt in range(1, 5):
        res = client.post(
            "/api/v1/auth/verify-email",
            json={"email": "alex@example.com", "otp": wrong_otp},
        )
        assert res.status_code == 400
        assert res.json()["detail"]["code"] == "INVALID_OR_EXPIRED_OTP"
        with session_factory() as db:
            row = db.scalar(select(EmailVerificationOTP))
            assert row is not None
            assert row.attempt_count == attempt
            assert row.invalidated_at is None

    # 5th failed attempt locks/invalidates the OTP
    fifth = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": wrong_otp},
    )
    assert fifth.status_code == 429
    assert fifth.json()["detail"]["code"] == "OTP_MAX_ATTEMPTS_EXCEEDED"

    # Even the real OTP is now rejected because the OTP was invalidated
    after_lock = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": real_otp},
    )
    assert after_lock.status_code == 400
    assert after_lock.json()["detail"]["code"] == "INVALID_OR_EXPIRED_OTP"


def test_expired_otp_is_rejected():
    app, _, session_factory, email_service = _setup_app()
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

    with session_factory() as db:
        row = db.scalar(select(EmailVerificationOTP))
        assert row is not None
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": otp},
    )
    assert res.status_code == 400
    assert res.json()["detail"]["code"] == "INVALID_OR_EXPIRED_OTP"


def test_resend_cooldown_supersedes_old_otp_and_hourly_limit():
    app, _, session_factory, email_service = _setup_app(
        OTP_RESEND_COOLDOWN_SECONDS=60,
        OTP_MAX_SENDS_PER_HOUR=3,
    )
    client = TestClient(app)

    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    first_otp = email_service.latest_otp_for("alex@example.com")

    # Immediate resend before 60s cooldown is blocked
    too_soon = client.post(
        "/api/v1/auth/resend-verification-otp",
        json={"email": "alex@example.com"},
    )
    assert too_soon.status_code == 429
    assert too_soon.json()["detail"]["code"] == "OTP_COOLDOWN"
    assert "retry-after" in too_soon.headers

    # Simulate cooldown elapsed by moving last_sent_at back 61 seconds
    with session_factory() as db:
        row = db.scalar(
            select(EmailVerificationOTP).order_by(EmailVerificationOTP.created_at.desc())
        )
        assert row is not None
        row.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()

    resend_ok = client.post(
        "/api/v1/auth/resend-verification-otp",
        json={"email": "alex@example.com"},
    )
    assert resend_ok.status_code == 200
    assert "If the account can receive a verification code" in resend_ok.json()["message"]
    second_otp = email_service.latest_otp_for("alex@example.com")

    # Old OTP must no longer work
    if first_otp != second_otp:
        old_res = client.post(
            "/api/v1/auth/verify-email",
            json={"email": "alex@example.com", "otp": first_otp},
        )
        assert old_res.status_code == 400

    # Advance cooldown once more to hit 3rd send (hourly max = 3)
    with session_factory() as db:
        rows = db.scalars(
            select(EmailVerificationOTP).order_by(EmailVerificationOTP.created_at.desc())
        ).all()
        rows[0].last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()

    third_ok = client.post(
        "/api/v1/auth/resend-verification-otp",
        json={"email": "alex@example.com"},
    )
    assert third_ok.status_code == 200
    third_otp = email_service.latest_otp_for("alex@example.com")

    # 4th send within the hour must be rate-limited even after cooldown
    with session_factory() as db:
        rows = db.scalars(
            select(EmailVerificationOTP).order_by(EmailVerificationOTP.created_at.desc())
        ).all()
        rows[0].last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()

    hourly_blocked = client.post(
        "/api/v1/auth/resend-verification-otp",
        json={"email": "alex@example.com"},
    )
    assert hourly_blocked.status_code == 429
    assert hourly_blocked.json()["detail"]["code"] == "OTP_HOURLY_LIMIT_EXCEEDED"

    # Generic response for non-existent email does not disclose account absence
    unknown_resend = client.post(
        "/api/v1/auth/resend-verification-otp",
        json={"email": "does-not-exist@example.com"},
    )
    assert unknown_resend.status_code == 200
    assert unknown_resend.json() == resend_ok.json()

    # Latest issued OTP verifies cleanly
    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": third_otp},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verified"] is True


def test_smtp_failure_on_register_keeps_account_recoverable_via_resend():
    failing_mailer = CaptureEmailService(should_fail=True)
    app, _, session_factory, _ = _setup_app(email_service=failing_mailer)
    client = TestClient(app)

    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["requires_verification"] is True
    assert body["email_sent"] is False
    assert "smtp" not in res.text.lower()

    # Simulate SMTP recovering and user resending after cooldown
    failing_mailer.should_fail = False
    with session_factory() as db:
        row = db.scalar(select(EmailVerificationOTP))
        assert row is not None
        row.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()

    resend_res = client.post(
        "/api/v1/auth/resend-verification-otp",
        json={"email": "alex@example.com"},
    )
    assert resend_res.status_code == 200
    recovered_otp = failing_mailer.latest_otp_for("alex@example.com")

    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": "alex@example.com", "otp": recovered_otp},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verified"] is True
