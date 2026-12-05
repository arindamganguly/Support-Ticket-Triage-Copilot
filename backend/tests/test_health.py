from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


def test_health_reports_fallback_when_api_key_missing():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        LLM_PROVIDER="gemini",
        GEMINI_API_KEY="",
        LLM_MODEL="gemini-2.5-flash",
    )
    client = TestClient(app)

    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["provider_configured"] is False
    assert data["fallback_mode"] is True
    assert "gemini_api_key" not in data


def test_health_reports_configured_without_exposing_secret():
    app = create_app()
    secret_value = "test-secret-value-not-exposed"
    app.dependency_overrides[get_settings] = lambda: Settings(
        LLM_PROVIDER="gemini",
        GEMINI_API_KEY=secret_value,
        LLM_MODEL="gemini-2.5-flash",
    )
    client = TestClient(app)

    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert secret_value not in response.text
    data = response.json()
    assert data["provider_configured"] is True
    assert data["fallback_mode"] is False
