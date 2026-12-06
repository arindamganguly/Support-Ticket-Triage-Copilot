from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.security import login_rate_limiter
from app.db.base import Base
from app.models import Ticket, User  # noqa: F401 - register models on Base.metadata


TEST_AUTH_SECRET = "test-auth-secret-with-more-than-32-characters"


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> Generator[None, None, None]:
    """Ensure rate limiter state never leaks between tests."""
    login_rate_limiter.clear_all()
    yield
    login_rate_limiter.clear_all()


def make_test_settings(**overrides: object) -> Settings:
    """Create Settings for tests without reading developer .env files."""
    defaults: dict[str, object] = {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "",
        "LLM_MODEL": "gemini-2.5-flash",
        "FRONTEND_ORIGIN": "http://localhost:3000",
        "AUTH_SECRET": TEST_AUTH_SECRET,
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


def register_and_login(
    client: TestClient,
    name: str = "Alex Morgan",
    email: str = "alex@example.com",
    password: str = "StrongPassword123!",
) -> dict:
    """Register a user and sign in using the TestClient cookie jar."""
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg_res.status_code == 201, reg_res.text

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200, login_res.text
    return login_res.json()
