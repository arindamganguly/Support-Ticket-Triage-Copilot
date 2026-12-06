import json
import time
from fastapi.testclient import TestClient

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.services.llm_provider import LLMProvider
from app.services.triage_service import TriageService
from tests.conftest import make_test_db_override, make_test_settings, register_and_login


class CountingStubProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(self) -> None:
        self.calls = 0

    async def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        self.calls += 1
        return json.dumps(
            {
                "topic": "billing",
                "urgency": "high",
                "confidence": 0.93,
                "reason": "Customer reports a duplicate charge on their subscription.",
                "suggested_next_step": "Verify both transaction records.",
                "draft_reply": "Thank you for reaching out. We are reviewing the duplicate charge.",
                "human_review_required": False,
            }
        )


def _create_client(provider: LLMProvider | None = None) -> TestClient:
    app = create_app()
    test_settings = make_test_settings()
    service = TriageService(
        settings=test_settings,
        provider=provider,
    )
    db_override, _ = make_test_db_override()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    client = TestClient(app)
    register_and_login(client)
    return client


def test_history_empty_state_and_invalid_ticket_does_not_persist():
    client = _create_client()

    empty_res = client.get("/api/v1/tickets")
    assert empty_res.status_code == 200
    assert empty_res.json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 10,
        "total_pages": 0,
    }

    bad_res = client.post("/api/v1/triage", json={"ticket_text": "   "})
    assert bad_res.status_code == 422

    still_empty = client.get("/api/v1/tickets")
    assert still_empty.status_code == 200
    assert still_empty.json()["total"] == 0


def test_triage_saves_ticket_and_lists_newest_first_with_pagination():
    client = _create_client()

    first_res = client.post(
        "/api/v1/triage",
        json={"ticket_text": "First ticket: cannot sign in after password reset."},
    )
    assert first_res.status_code == 200
    first = first_res.json()
    assert first["ticket_id"]
    assert first["created_at"]

    time.sleep(0.02)

    second_res = client.post(
        "/api/v1/triage",
        json={"ticket_text": "Second ticket: please cancel my subscription before renewal."},
    )
    assert second_res.status_code == 200
    second = second_res.json()

    time.sleep(0.02)

    third_res = client.post(
        "/api/v1/triage",
        json={"ticket_text": "Third ticket: I was charged twice for my subscription."},
    )
    assert third_res.status_code == 200
    third = third_res.json()

    # Page 1 with page_size=2 should return third then second (newest first)
    page1_res = client.get("/api/v1/tickets", params={"page": 1, "page_size": 2})
    assert page1_res.status_code == 200
    page1 = page1_res.json()
    assert page1["total"] == 3
    assert page1["total_pages"] == 2
    assert page1["page"] == 1
    assert page1["page_size"] == 2
    assert [item["ticket_id"] for item in page1["items"]] == [
        third["ticket_id"],
        second["ticket_id"],
    ]

    # Page 2 should return first
    page2_res = client.get("/api/v1/tickets", params={"page": 2, "page_size": 2})
    assert page2_res.status_code == 200
    page2 = page2_res.json()
    assert [item["ticket_id"] for item in page2["items"]] == [first["ticket_id"]]


def test_get_ticket_detail_reads_saved_result_without_calling_llm_again():
    provider = CountingStubProvider()
    client = _create_client(provider=provider)

    ticket_text = (
        "I was charged twice for my subscription this morning. "
        "Please refund the duplicate payment."
    )
    triage_res = client.post("/api/v1/triage", json={"ticket_text": ticket_text})
    assert triage_res.status_code == 200
    created = triage_res.json()
    assert provider.calls == 1

    # Retrieve detail twice and confirm LLM is never invoked again
    for _ in range(2):
        detail_res = client.get(f"/api/v1/tickets/{created['ticket_id']}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["ticket_id"] == created["ticket_id"]
        assert detail["ticket_text"] == ticket_text
        assert detail["topic"] == created["topic"]
        assert detail["urgency"] == created["urgency"]
        assert detail["priority_score"] == created["priority_score"]
        assert detail["confidence"] == created["confidence"]
        assert detail["reason"] == created["reason"]
        assert detail["suggested_next_step"] == created["suggested_next_step"]
        assert detail["draft_reply"] == created["draft_reply"]
        assert detail["human_review_required"] == created["human_review_required"]
        assert detail["provider"] == created["provider"]
        assert detail["used_fallback"] == created["used_fallback"]

    assert provider.calls == 1


def test_get_missing_ticket_returns_404_and_samples_route_unaffected():
    client = _create_client()

    missing_res = client.get("/api/v1/tickets/non-existent-id-12345")
    assert missing_res.status_code == 404
    assert missing_res.json()["error_type"] == "http_error"

    samples_res = client.get("/api/v1/tickets/samples")
    assert samples_res.status_code == 200
    assert samples_res.json()["total"] == 30
