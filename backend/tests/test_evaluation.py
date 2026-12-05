from fastapi.testclient import TestClient

from app.api.routes.triage import get_triage_service
from app.core.config import Settings
from app.main import create_app
from app.schemas.triage import TicketTopic, TicketUrgency
from app.services.evaluation_service import clear_evaluation_cache
from app.services.triage_service import TriageService


def test_sample_tickets_cover_taxonomy_and_urgencies():
    clear_evaluation_cache()
    app = create_app()
    client = TestClient(app)

    res = client.get("/api/v1/tickets/samples")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 30
    tickets = data["tickets"]
    assert len(tickets) == 30

    ids = {t["id"] for t in tickets}
    assert len(ids) == 30

    topics = {t["expected_topic"] for t in tickets}
    urgencies = {t["expected_urgency"] for t in tickets}
    assert topics == {topic.value for topic in TicketTopic}
    assert urgencies == {urgency.value for urgency in TicketUrgency}


def test_evaluation_run_and_cached_results():
    clear_evaluation_cache()
    app = create_app()
    fallback_service = TriageService(settings=Settings(GEMINI_API_KEY=""))
    app.dependency_overrides[get_triage_service] = lambda: fallback_service
    client = TestClient(app)

    run_res = client.post(
        "/api/v1/evaluation/run",
        json={"manual_minutes_per_ticket": 4.0, "assisted_minutes_per_ticket": 1.5},
    )
    assert run_res.status_code == 200
    summary = run_res.json()

    assert summary["total_tickets"] == 30
    assert len(summary["results"]) == 30
    assert summary["fallback_count"] == 30
    assert summary["fallback_rate"] == 1.0
    assert summary["used_fallback_any"] is True
    assert summary["estimated_minutes_saved"] == 75.0

    # Verify accuracy counts strictly match per-ticket results
    actual_topic_ok = sum(1 for r in summary["results"] if r["topic_correct"])
    actual_urgency_ok = sum(1 for r in summary["results"] if r["urgency_correct"])
    actual_exact_ok = sum(1 for r in summary["results"] if r["exact_match"])
    assert summary["topic_correct"] == actual_topic_ok
    assert summary["urgency_correct"] == actual_urgency_ok
    assert summary["exact_match_correct"] == actual_exact_ok

    # Verify GET /results returns cached evaluation and supports updated time assumptions
    get_res = client.get(
        "/api/v1/evaluation/results",
        params={"manual_minutes_per_ticket": 5.0, "assisted_minutes_per_ticket": 2.0},
    )
    assert get_res.status_code == 200
    updated = get_res.json()
    assert updated["estimated_minutes_saved"] == 90.0
