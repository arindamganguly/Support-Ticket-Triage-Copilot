from collections.abc import Generator
from dataclasses import dataclass

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes.auth import get_email_service
from app.core.config import Settings
from app.core.security import login_rate_limiter, resend_ip_rate_limiter
from app.db.base import Base
from app.models import (  # noqa: F401 - register models on Base.metadata
    EmailVerificationOTP,
    Ticket,
    User,
)
from app.services.email_service import EmailDeliveryError, EmailService


TEST_AUTH_SECRET = "test-auth-secret-with-more-than-32-characters"
TEST_OTP_HASH_SECRET = "test-otp-hmac-secret-with-more-than-32-chars"


@dataclass
class SentVerificationEmail:
    to_email: str
    user_name: str
    otp: str
    expiry_minutes: int


class CaptureEmailService(EmailService):
    """Test double capturing outgoing verification OTP emails without SMTP network calls."""

    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.sent: list[SentVerificationEmail] = []

    def send_verification_otp(
        self,
        to_email: str,
        user_name: str,
        otp: str,
        expiry_minutes: int,
    ) -> None:
        if self.should_fail:
            raise EmailDeliveryError("Simulated SMTP failure (no credentials exposed).")
        self.sent.append(
            SentVerificationEmail(
                to_email=to_email,
                user_name=user_name,
                otp=otp,
                expiry_minutes=expiry_minutes,
            )
        )

    def latest_otp_for(self, email: str) -> str:
        normalized = email.strip().lower()
        for item in reversed(self.sent):
            if item.to_email == normalized:
                return item.otp
        raise AssertionError(f"No verification email recorded for {normalized}")


@pytest.fixture(autouse=True)
def _reset_rate_limiters() -> Generator[None, None, None]:
    """Ensure rate limiter state never leaks between tests."""
    login_rate_limiter.clear_all()
    resend_ip_rate_limiter.clear_all()
    yield
    login_rate_limiter.clear_all()
    resend_ip_rate_limiter.clear_all()


def make_test_settings(**overrides: object) -> Settings:
    """Create Settings for tests without reading developer .env files."""
    defaults: dict[str, object] = {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "",
        "LLM_MODEL": "gemini-2.5-flash",
        "FRONTEND_ORIGIN": "http://localhost:3000",
        "FRONTEND_URL": "http://localhost:3000",
        "AUTH_SECRET": TEST_AUTH_SECRET,
        "OTP_HASH_SECRET": TEST_OTP_HASH_SECRET,
        "OTP_EXPIRY_MINUTES": 10,
        "OTP_RESEND_COOLDOWN_SECONDS": 60,
        "OTP_MAX_ATTEMPTS": 5,
        "OTP_MAX_SENDS_PER_HOUR": 5,
        "OTP_RESEND_IP_LIMIT_PER_HOUR": 20,
        "COOKIE_SECURE": False,
        "COOKIE_SAMESITE": "lax",
        "LOGIN_RATE_LIMIT_ATTEMPTS": 5,
        "LOGIN_RATE_LIMIT_WINDOW_SECONDS": 60,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def make_test_db_override():
    """Return a FastAPI get_db override backed by an isolated in-memory database."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    return _override_get_db, TestingSessionLocal


def attach_test_email_service(app, email_service: CaptureEmailService | None = None) -> CaptureEmailService:
    """Attach a CaptureEmailService override to the FastAPI app."""
    service = email_service or CaptureEmailService()
    app.dependency_overrides[get_email_service] = lambda: service
    return service


def register_and_login(
    client: TestClient,
    email_service: CaptureEmailService | None = None,
    name: str = "Alex Morgan",
    email: str = "alex@example.com",
    password: str = "StrongPassword123!",
) -> dict:
    """Register a user, verify email OTP via test double, and sign in."""
    captured = email_service
    if captured is None:
        override = client.app.dependency_overrides.get(get_email_service)  # type: ignore[union-attr]
        if override is None:
            captured = attach_test_email_service(client.app)
        else:
            captured = override()

    reg_res = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg_res.status_code == 201, reg_res.text

    otp = captured.latest_otp_for(email)
    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "otp": otp},
    )
    assert verify_res.status_code == 200, verify_res.text

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200, login_res.text
    return login_res.json()


def promote_user_to_admin(session_factory: sessionmaker[Session], email: str) -> User:
    """Promote an existing user to admin directly in the test database."""
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == email.strip().lower()))
        assert user is not None, f"User {email} not found in test DB"
        user.role = "admin"
        user.is_active = True
        user.is_verified = True
        db.commit()
        db.refresh(user)
        return user


def create_admin_and_login(
    client: TestClient,
    session_factory: sessionmaker[Session],
    email_service: CaptureEmailService | None = None,
    name: str = "Primary Admin",
    email: str = "admin@example.com",
    password: str = "AdminStrongPass123!",
) -> dict:
    """Register, verify, promote to admin in DB, and sign in via /login."""
    captured = email_service
    if captured is None:
        override = client.app.dependency_overrides.get(get_email_service)  # type: ignore[union-attr]
        if override is None:
            captured = attach_test_email_service(client.app)
        else:
            captured = override()

    reg_res = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg_res.status_code == 201, reg_res.text

    otp = captured.latest_otp_for(email)
    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "otp": otp},
    )
    assert verify_res.status_code == 200, verify_res.text

    promote_user_to_admin(session_factory, email=email)

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200, login_res.text
    return login_res.json()
