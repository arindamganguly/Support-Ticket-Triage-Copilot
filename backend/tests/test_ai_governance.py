import csv
from datetime import datetime, timedelta, timezone
import io
import uuid

from fastapi.testclient import TestClient

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.ai_generation import AIGeneration
from app.models.ai_output import AIOutput
from app.models.ai_output_review import AIOutputReview
from app.models.customer_ticket_feedback import CustomerTicketFeedback
from app.models.ticket import Ticket
from app.models.ticket_feedback_token import TicketFeedbackToken
from app.services.feedback_service import hash_feedback_token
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
    test_settings = make_test_settings(SLA_CHECKER_ENABLED=False)
    service = TriageService(settings=test_settings)
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, email_service


def test_ai_governance_metrics_denominators_filters_rbac_and_safe_csv_export():
    app, settings, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent1_client = TestClient(app)
    agent2_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        email="gov-admin@example.com",
    )
    agent1_login = register_and_login(
        agent1_client,
        email_service=email_service,
        name="Gov Agent 1",
        email="gov-agent1@example.com",
    )
    agent2_login = register_and_login(
        agent2_client,
        email_service=email_service,
        name="Gov Agent 2",
        email="gov-agent2@example.com",
    )

    admin_id = admin_login["user"]["id"]
    agent1_id = agent1_login["user"]["id"]
    agent2_id = agent2_login["user"]["id"]

    now = datetime.now(timezone.utc)
    t_in = now - timedelta(days=1)

    with session_factory() as db:
        t1 = Ticket(
            id="gov-tkt-1",
            user_id=agent1_id,
            assigned_to_id=agent1_id,
            ticket_text="SENSITIVE_CUSTOMER_TEXT =SUM(1,2) secret billing text",
            topic="billing",
            urgency="high",
            priority_score=3,
            confidence=0.9,
            reason="Billing double charge",
            suggested_next_step="Refund",
            draft_reply="FULL_DRAFT_REPLY_SHOULD_NOT_BE_IN_EXPORT",
            human_review_required=False,
            provider="gemini",
            used_fallback=False,
            detected_language_code="en",
            detected_language_name="English",
            status="resolved",
            resolved_at=t_in,
            created_at=t_in,
            updated_at=t_in,
        )
        t2 = Ticket(
            id="gov-tkt-2",
            user_id=agent2_id,
            assigned_to_id=agent2_id,
            ticket_text="Second ticket for Agent 2",
            topic="technical_issue",
            urgency="medium",
            priority_score=2,
            confidence=0.8,
            reason="Timeout",
            suggested_next_step="Check logs",
            draft_reply="Another draft reply",
            human_review_required=False,
            provider="gemini",
            used_fallback=False,
            detected_language_code="hi",
            detected_language_name="Hindi",
            status="open",
            created_at=t_in,
            updated_at=t_in,
        )
        db.add_all([t1, t2])
        db.flush()

        # CSAT submitted on t1 (must NEVER leak into AI governance response or export!)
        tok1 = TicketFeedbackToken(
            id="gov-tok-1",
            ticket_id="gov-tkt-1",
            token_hash=hash_feedback_token("RAW_FEEDBACK_TOKEN_XYZ", settings),
            created_by_user_id=admin_id,
            expires_at=t_in + timedelta(days=30),
            used_at=t_in,
            created_at=t_in,
        )
        db.add(tok1)
        db.flush()
        db.add(
            CustomerTicketFeedback(
                id="gov-fb-1",
                ticket_id="gov-tkt-1",
                token_id="gov-tok-1",
                rating=5,
                comment="CUSTOMER_COMMENT_MUST_NOT_EXPORT",
                submitted_at=t_in,
            )
        )

        # Immutable AI outputs for t1
        out1_reply = AIOutput(
            id="gov-out-1",
            ticket_id="gov-tkt-1",
            output_type="REPLY_DRAFT",
            version=1,
            content="FULL_DRAFT_REPLY_SHOULD_NOT_BE_IN_EXPORT",
            language_code="en",
            provider="gemini",
            model_name="gemini-2.5-flash",
            used_fallback=False,
            grounded=True,
            created_by_user_id=agent1_id,
            created_at=t_in,
        )
        db.add(out1_reply)
        db.flush()

        # Linked Day 11 reviews on gov-out-1
        db.add(
            AIOutputReview(
                id=str(uuid.uuid4()),
                ticket_id="gov-tkt-1",
                ai_output_id="gov-out-1",
                reviewer_user_id=agent1_id,
                review_type="AGENT_USAGE",
                usage_outcome="EDITED",
                usefulness_rating=4,
                created_at=t_in,
                updated_at=t_in,
            )
        )
        db.add(
            AIOutputReview(
                id=str(uuid.uuid4()),
                ticket_id="gov-tkt-1",
                ai_output_id="gov-out-1",
                reviewer_user_id=admin_id,
                review_type="HUMAN_QUALITY_REVIEW",
                relevance_rating=5,
                factual_correctness_rating=5,
                tone_clarity_rating=5,
                policy_safety_rating=5,
                overall_decision="PASS",
                created_at=t_in,
                updated_at=t_in,
            )
        )

        # 5 AI generation records across statuses & durations:
        # g1: Agent1, REPLY_DRAFT, SUCCEEDED, duration=200ms, rag_enabled=True, en, gemini
        # g2: Agent1, TRIAGE_ANALYSIS, SUCCEEDED, duration=400ms, rag_enabled=False, en, gemini
        # g3: Agent1, TRANSLATION, FAILED, duration=150ms, rag_enabled=None (unknown/NA), hi, gemini (test formula injection in model_name)
        # g4: Agent2, REPLY_DRAFT, STARTED (in-progress, excluded from completed_attempts!), duration=None, rag_enabled=True, hi, gemini
        # g5: Agent2, REPLY_DRAFT, CANCELLED (excluded from completed_attempts!), duration=None, rag_enabled=False, hi, deterministic_fallback
        db.add_all(
            [
                AIGeneration(
                    id="gen-1",
                    ticket_id="gov-tkt-1",
                    initiated_by_user_id=agent1_id,
                    ai_output_id="gov-out-1",
                    output_type="REPLY_DRAFT",
                    provider="gemini",
                    model_name="=cmd|' /C calc'!A0",  # verify CSV formula escaping!
                    template_version="rag-v1",
                    input_language="en",
                    output_language="en",
                    translation_applied=False,
                    rag_enabled=True,
                    used_fallback=False,
                    status="SUCCEEDED",
                    started_at=t_in,
                    completed_at=t_in + timedelta(milliseconds=200),
                    duration_ms=200,
                ),
                AIGeneration(
                    id="gen-2",
                    ticket_id="gov-tkt-1",
                    initiated_by_user_id=agent1_id,
                    output_type="TRIAGE_ANALYSIS",
                    provider="gemini",
                    model_name="gemini-2.5-flash",
                    template_version="triage-v1",
                    input_language="en",
                    output_language="en",
                    translation_applied=False,
                    rag_enabled=False,
                    used_fallback=False,
                    status="SUCCEEDED",
                    started_at=t_in,
                    completed_at=t_in + timedelta(milliseconds=400),
                    duration_ms=400,
                ),
                AIGeneration(
                    id="gen-3",
                    ticket_id="gov-tkt-1",
                    initiated_by_user_id=agent1_id,
                    output_type="TRANSLATION",
                    provider="gemini",
                    model_name="gemini-2.5-flash",
                    template_version="translation-v1",
                    input_language="en",
                    output_language="hi",
                    translation_applied=True,
                    rag_enabled=None,
                    used_fallback=False,
                    status="FAILED",
                    started_at=t_in,
                    completed_at=t_in + timedelta(milliseconds=150),
                    duration_ms=150,
                    safe_error_code="PROVIDER_TIMEOUT",
                ),
                AIGeneration(
                    id="gen-4",
                    ticket_id="gov-tkt-2",
                    initiated_by_user_id=agent2_id,
                    output_type="REPLY_DRAFT",
                    provider="gemini",
                    model_name="gemini-2.5-flash",
                    rag_enabled=True,
                    used_fallback=False,
                    status="STARTED",
                    started_at=t_in,
                ),
                AIGeneration(
                    id="gen-5",
                    ticket_id="gov-tkt-2",
                    initiated_by_user_id=agent2_id,
                    output_type="REPLY_DRAFT",
                    provider="deterministic_fallback",
                    model_name="deterministic_fallback",
                    rag_enabled=False,
                    used_fallback=True,
                    status="CANCELLED",
                    started_at=t_in,
                    completed_at=t_in,
                    duration_ms=10,
                ),
            ]
        )
        db.commit()

    start_q = (now - timedelta(days=5)).date().isoformat()
    end_q = (now + timedelta(days=1)).date().isoformat()

    # 1. Agent CANNOT access Admin-only AI governance or CSV export (403)
    assert (
        agent1_client.get("/api/v1/admin/analytics/ai-governance").status_code == 403
    )
    assert (
        agent1_client.get("/api/v1/admin/analytics/ai-governance/export").status_code
        == 403
    )

    # 2. Admin organization-wide governance metrics match documented denominators
    res = admin_client.get(
        f"/api/v1/admin/analytics/ai-governance?start_date={start_q}&end_date={end_q}"
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["scope"] == "organization"
    assert "customer_satisfaction" not in data  # CSAT strictly separate!

    assert data["total_attempts"] == 5
    assert data["in_progress_count"] == 1
    assert data["cancelled_count"] == 1
    assert data["succeeded_count"] == 2
    assert data["failed_count"] == 1
    assert data["completed_attempts"] == 3  # 2 succeeded + 1 failed (excludes STARTED/CANCELLED!)
    assert data["success_rate"] == 66.7
    assert data["failure_rate"] == 33.3

    # Latency uses ONLY valid SUCCEEDED durations: (200 + 400) / 2 = 300.0 ms
    assert data["latency"]["sample_count"] == 2
    assert data["latency"]["average_ms"] == 300.0
    assert data["latency"]["min_ms"] == 200
    assert data["latency"]["max_ms"] == 400

    # RAG usage excludes rag_enabled=None (gen-3): 2 True out of 4 non-null -> 50.0%
    assert data["rag_eligible_count"] == 4
    assert data["rag_enabled_count"] == 2
    assert data["rag_usage_share"] == 50.0

    # Day 11 linked reviews included cleanly
    assert data["ai_quality"]["total_usage_reviews"] == 1
    assert data["ai_quality"]["edited_count"] == 1
    assert data["ai_quality"]["pass_count"] == 1

    # 3. Filters work accurately (output_type, provider, language, rag_enabled, generation_status)
    rag_res = admin_client.get(
        f"/api/v1/admin/analytics/ai-governance?start_date={start_q}&end_date={end_q}&rag_enabled=true&generation_status=SUCCEEDED"
    )
    assert rag_res.status_code == 200, rag_res.text
    rag_data = rag_res.json()
    assert rag_data["total_attempts"] == 1
    assert rag_data["succeeded_count"] == 1
    assert rag_data["latency"]["average_ms"] == 200.0

    # Invalid generation_status rejected cleanly (422)
    assert (
        admin_client.get(
            f"/api/v1/admin/analytics/ai-governance?start_date={start_q}&end_date={end_q}&generation_status=INVALID"
        ).status_code
        == 422
    )

    # 4. Agent personal scope only counts Agent 1's tickets (gen-1..3)
    ag1_res = agent1_client.get(
        f"/api/v1/agent/analytics/ai-governance?start_date={start_q}&end_date={end_q}"
    )
    assert ag1_res.status_code == 200
    ag1_data = ag1_res.json()
    assert ag1_data["scope"] == "agent"
    assert ag1_data["total_attempts"] == 3
    assert ag1_data["in_progress_count"] == 0

    # 5. Empty period returns 0 / None without fabricated values
    future_s = (now + timedelta(days=20)).date().isoformat()
    future_e = (now + timedelta(days=25)).date().isoformat()
    empty = admin_client.get(
        f"/api/v1/admin/analytics/ai-governance?start_date={future_s}&end_date={future_e}"
    ).json()
    assert empty["total_attempts"] == 0
    assert empty["completed_attempts"] == 0
    assert empty["success_rate"] is None
    assert empty["failure_rate"] is None
    assert empty["latency"]["sample_count"] == 0
    assert empty["latency"]["average_ms"] is None
    assert empty["rag_usage_share"] is None

    # 6. Admin CSV export excludes secrets/customer text/full replies and escapes formula injection
    csv_res = admin_client.get(
        f"/api/v1/admin/analytics/ai-governance/export?start_date={start_q}&end_date={end_q}"
    )
    assert csv_res.status_code == 200
    csv_text = csv_res.text
    assert "SENSITIVE_CUSTOMER_TEXT" not in csv_text
    assert "FULL_DRAFT_REPLY_SHOULD_NOT_BE_IN_EXPORT" not in csv_text
    assert "CUSTOMER_COMMENT_MUST_NOT_EXPORT" not in csv_text
    assert "RAW_FEEDBACK_TOKEN_XYZ" not in csv_text
    assert "'=cmd|' /C calc'!A0" in csv_text

    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == 5
    gen1_row = next(r for r in rows if r["generation_id"] == "gen-1")
    assert gen1_row["latest_usage_outcome"] == "EDITED"
    assert gen1_row["latest_quality_decision"] == "PASS"
