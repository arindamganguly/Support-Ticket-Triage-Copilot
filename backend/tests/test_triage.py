import json
from fastapi.testclient import TestClient

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.schemas.triage import TicketTopic, TicketUrgency
from app.services.llm_provider import (
    LLMProvider,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from app.services.triage_service import TriageService
from tests.conftest import make_test_db_override, make_test_settings, register_and_login


class StubLLMProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(self, responses: list[str | Exception]) -> None:
        self._responses = list(responses)
        self.calls = 0

    async def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        self.calls += 1
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _make_client_with_service(service: TriageService) -> TestClient:
    app = create_app()
    test_settings = make_test_settings()
    db_override, _ = make_test_db_override()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    client = TestClient(app)
    register_and_login(client)
    return client


def test_triage_rejects_empty_and_whitespace_tickets():
    service = TriageService(settings=make_test_settings())
    client = _make_client_with_service(service)

    for invalid in ["", "   \n\t  "]:
        res = client.post("/api/v1/triage", json={"ticket_text": invalid})
        assert res.status_code == 422
        body = res.json()
        assert body["error_type"] == "validation_error"


def test_triage_rejects_overlong_ticket():
    service = TriageService(settings=make_test_settings())
    client = _make_client_with_service(service)

    res = client.post("/api/v1/triage", json={"ticket_text": "a" * 10001})
    assert res.status_code == 422


def test_triage_primary_demo_fallback_mode():
    service = TriageService(settings=make_test_settings())
    client = _make_client_with_service(service)

    res = client.post(
        "/api/v1/triage",
        json={
            "ticket_text": (
                "I was charged twice for my subscription this morning. "
                "I have attached the two transaction IDs. Please refund the duplicate payment."
            )
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["topic"] == TicketTopic.BILLING.value
    assert data["urgency"] == TicketUrgency.HIGH.value
    assert data["priority_score"] == 3
    assert data["ticket_id"]
    assert data["created_at"]
    assert data["used_fallback"] is True
    assert data["provider"] == "deterministic_fallback"
    assert data["fallback_reason"] is not None
    assert "duplicate" in data["draft_reply"].lower() or "billing" in data["draft_reply"].lower()


def test_triage_security_signal_requires_human_review_and_critical():
    service = TriageService(settings=make_test_settings())
    client = _make_client_with_service(service)

    res = client.post(
        "/api/v1/triage",
        json={
            "ticket_text": (
                "I received a suspicious login alert from an unknown device and believe "
                "my account was compromised."
            )
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["urgency"] == TicketUrgency.CRITICAL.value
    assert data["priority_score"] == 4
    assert data["human_review_required"] is True


def test_triage_angry_tone_alone_is_not_critical():
    service = TriageService(settings=make_test_settings())
    client = _make_client_with_service(service)

    res = client.post(
        "/api/v1/triage",
        json={
            "ticket_text": (
                "THIS IS UNACCEPTABLE!! My delivery is two days late again!! "
                "Tell me when my package will arrive!"
            )
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["topic"] == TicketTopic.ORDER_DELIVERY.value
    assert data["urgency"] != TicketUrgency.CRITICAL.value


def test_triage_llm_provider_success_and_normalization():
    provider = StubLLMProvider(
        [
            json.dumps(
                {
                    "topic": " Billing ",
                    "urgency": "HIGH",
                    "confidence": 0.92,
                    "reason": "Customer reports a duplicate charge.",
                    "suggested_next_step": "Verify transaction records.",
                    "draft_reply": "Thank you for contacting us. We will verify the charges.",
                    "human_review_required": False,
                }
            )
        ]
    )
    service = TriageService(settings=make_test_settings(), provider=provider)
    client = _make_client_with_service(service)

    res = client.post(
        "/api/v1/triage",
        json={"ticket_text": "I was charged twice for my monthly subscription."},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["topic"] == "billing"
    assert data["urgency"] == "high"
    assert data["priority_score"] == 3
    assert data["used_fallback"] is False
    assert data["provider"] == "gemini"
    assert provider.calls == 1


def test_triage_retries_once_on_invalid_json_then_succeeds():
    provider = StubLLMProvider(
        [
            "not valid json at all",
            json.dumps(
                {
                    "topic": "account_access",
                    "urgency": "medium",
                    "confidence": 0.85,
                    "reason": "User cannot sign in after password reset.",
                    "suggested_next_step": "Check reset token status.",
                    "draft_reply": "Thanks for reaching out. Let us check your sign-in status.",
                    "human_review_required": False,
                }
            ),
        ]
    )
    service = TriageService(settings=make_test_settings(), provider=provider)
    client = _make_client_with_service(service)

    res = client.post(
        "/api/v1/triage",
        json={"ticket_text": "I cannot sign in after resetting my password."},
    )
    assert res.status_code == 200
    data = res.json()
    assert provider.calls == 2
    assert data["used_fallback"] is False
    assert data["topic"] == "account_access"


def test_triage_falls_back_on_provider_timeout_and_rate_limit():
    for error in [ProviderTimeoutError("timed out"), ProviderRateLimitError("429")]:
        provider = StubLLMProvider([error])
        service = TriageService(settings=make_test_settings(), provider=provider)
        client = _make_client_with_service(service)

        res = client.post(
            "/api/v1/triage",
            json={"ticket_text": "Please cancel my subscription before renewal."},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["used_fallback"] is True
        assert data["topic"] == "cancellation"
        assert data["provider"] == "deterministic_fallback"
