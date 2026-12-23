from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient

from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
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


def test_feedback_quality_analytics_separations_formulas_filters_and_scoping():
    app, settings, session_factory, email_service = _make_shared_app()
    admin_client = TestClient(app)
    agent1_client = TestClient(app)
    agent2_client = TestClient(app)
    if True:
        admin_login = create_admin_and_login(
            admin_client,
            session_factory=session_factory,
            email_service=email_service,
            email="fbanalytics-admin@example.com",
        )
        agent1_login = register_and_login(
            agent1_client,
            email_service=email_service,
            name="Agent Alpha",
            email="fbanalytics-alpha@example.com",
        )
        agent2_login = register_and_login(
            agent2_client,
            email_service=email_service,
            name="Agent Beta",
            email="fbanalytics-beta@example.com",
        )

        admin_id = admin_login["user"]["id"]
        agent1_id = agent1_login["user"]["id"]
        agent2_id = agent2_login["user"]["id"]

        now = datetime.now(timezone.utc)
        t_in = now - timedelta(days=2)
        t_out = now - timedelta(days=45)

        with session_factory() as db:
            # Ticket 1: Agent1, billing, high, resolved, Hindi, gemini, feedback 5*, usage USED_AS_GENERATED, triage YES/YES, rubric PASS
            t1 = Ticket(
                id="tkt-1",
                user_id=agent1_id,
                assigned_to_id=agent1_id,
                ticket_text="Hindi billing ticket",
                topic="billing",
                urgency="high",
                priority_score=3,
                confidence=0.92,
                reason="Duplicate bill",
                suggested_next_step="Refund",
                draft_reply="Namaste, refund issued.",
                human_review_required=False,
                provider="gemini",
                used_fallback=False,
                detected_language_code="hi",
                detected_language_name="Hindi",
                status="resolved",
                resolved_at=t_in,
                created_at=t_in,
                updated_at=t_in,
            )
            # Ticket 2: Agent1, technical_issue, medium, closed, English, deterministic_fallback, feedback 3*, usage EDITED, triage NO/UNSURE, rubric NEEDS_IMPROVEMENT
            t2 = Ticket(
                id="tkt-2",
                user_id=agent1_id,
                assigned_to_id=agent1_id,
                ticket_text="English tech ticket",
                topic="technical_issue",
                urgency="medium",
                priority_score=2,
                confidence=0.75,
                reason="Timeout error",
                suggested_next_step="Inspect logs",
                draft_reply="We are investigating.",
                human_review_required=False,
                provider="deterministic_fallback",
                used_fallback=True,
                detected_language_code="en",
                detected_language_name="English",
                status="closed",
                resolved_at=t_in,
                created_at=t_in,
                updated_at=t_in,
            )
            # Ticket 3: Agent1, billing, low, resolved, English, gemini, link generated (NO customer submission yet) -> tests response_rate = 2/3!
            t3 = Ticket(
                id="tkt-3",
                user_id=agent1_id,
                assigned_to_id=agent1_id,
                ticket_text="Unanswered feedback opportunity",
                topic="billing",
                urgency="low",
                priority_score=1,
                confidence=0.88,
                reason="Invoice copy",
                suggested_next_step="Send PDF",
                draft_reply="Here is your invoice.",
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
            # Ticket 4: Agent2, account_access, high, resolved, English, gemini, feedback 1*, usage REJECTED, triage YES/NO
            t4 = Ticket(
                id="tkt-4",
                user_id=agent2_id,
                assigned_to_id=agent2_id,
                ticket_text="Locked out of portal",
                topic="account_access",
                urgency="high",
                priority_score=3,
                confidence=0.80,
                reason="2FA locked",
                suggested_next_step="Unlock",
                draft_reply="Try resetting password.",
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
            # Out-of-window historical ticket (excluded by default 30d window)
            t5_old = Ticket(
                id="tkt-5-old",
                user_id=agent1_id,
                assigned_to_id=agent1_id,
                ticket_text="Old resolved ticket",
                topic="billing",
                urgency="low",
                priority_score=1,
                confidence=0.9,
                reason="Old",
                suggested_next_step="Old",
                draft_reply="Old",
                human_review_required=False,
                provider="gemini",
                used_fallback=False,
                detected_language_code="en",
                detected_language_name="English",
                status="resolved",
                resolved_at=t_out,
                created_at=t_out,
                updated_at=t_out,
            )
            db.add_all([t1, t2, t3, t4, t5_old])
            db.flush()

            # Tokens & Customer Feedback
            tok1 = TicketFeedbackToken(
                id="tok-1",
                ticket_id="tkt-1",
                token_hash=hash_feedback_token("raw-1", settings),
                created_by_user_id=admin_id,
                expires_at=t_in + timedelta(days=30),
                used_at=t_in,
                created_at=t_in,
            )
            tok2 = TicketFeedbackToken(
                id="tok-2",
                ticket_id="tkt-2",
                token_hash=hash_feedback_token("raw-2", settings),
                created_by_user_id=agent1_id,
                expires_at=t_in + timedelta(days=30),
                used_at=t_in,
                created_at=t_in,
            )
            tok3 = TicketFeedbackToken(
                id="tok-3",
                ticket_id="tkt-3",
                token_hash=hash_feedback_token("raw-3", settings),
                created_by_user_id=agent1_id,
                expires_at=t_in + timedelta(days=30),
                created_at=t_in,
            )
            tok4 = TicketFeedbackToken(
                id="tok-4",
                ticket_id="tkt-4",
                token_hash=hash_feedback_token("raw-4", settings),
                created_by_user_id=agent2_id,
                expires_at=t_in + timedelta(days=30),
                used_at=t_in,
                created_at=t_in,
            )
            tok5 = TicketFeedbackToken(
                id="tok-5",
                ticket_id="tkt-5-old",
                token_hash=hash_feedback_token("raw-5", settings),
                created_by_user_id=agent1_id,
                expires_at=t_out + timedelta(days=30),
                used_at=t_out,
                created_at=t_out,
            )
            db.add_all([tok1, tok2, tok3, tok4, tok5])
            db.flush()

            db.add_all(
                [
                    CustomerTicketFeedback(
                        id="fb-1",
                        ticket_id="tkt-1",
                        token_id="tok-1",
                        rating=5,
                        comment="Great",
                        submitted_at=t_in,
                    ),
                    CustomerTicketFeedback(
                        id="fb-2",
                        ticket_id="tkt-2",
                        token_id="tok-2",
                        rating=3,
                        comment="Okay",
                        submitted_at=t_in,
                    ),
                    CustomerTicketFeedback(
                        id="fb-4",
                        ticket_id="tkt-4",
                        token_id="tok-4",
                        rating=1,
                        comment="Wrong answer",
                        submitted_at=t_in,
                    ),
                    CustomerTicketFeedback(
                        id="fb-5",
                        ticket_id="tkt-5-old",
                        token_id="tok-5",
                        rating=5,
                        comment="Old",
                        submitted_at=t_out,
                    ),
                ]
            )

            # AI outputs & reviews
            outs = [
                AIOutput(
                    id="out-1-tri",
                    ticket_id="tkt-1",
                    output_type="TRIAGE_ANALYSIS",
                    version=1,
                    content="Duplicate bill",
                    predicted_topic="billing",
                    predicted_urgency="high",
                    language_code="hi",
                    provider="gemini",
                    used_fallback=False,
                    created_at=t_in,
                ),
                AIOutput(
                    id="out-1-rep",
                    ticket_id="tkt-1",
                    output_type="REPLY_DRAFT",
                    version=1,
                    content="Namaste, refund issued.",
                    language_code="hi",
                    provider="gemini",
                    used_fallback=False,
                    created_at=t_in,
                ),
                AIOutput(
                    id="out-2-tri",
                    ticket_id="tkt-2",
                    output_type="TRIAGE_ANALYSIS",
                    version=1,
                    content="Timeout error",
                    predicted_topic="technical_issue",
                    predicted_urgency="medium",
                    language_code="en",
                    provider="deterministic_fallback",
                    used_fallback=True,
                    created_at=t_in,
                ),
                AIOutput(
                    id="out-2-rep",
                    ticket_id="tkt-2",
                    output_type="REPLY_DRAFT",
                    version=1,
                    content="We are investigating.",
                    language_code="en",
                    provider="deterministic_fallback",
                    used_fallback=True,
                    created_at=t_in,
                ),
                AIOutput(
                    id="out-4-tri",
                    ticket_id="tkt-4",
                    output_type="TRIAGE_ANALYSIS",
                    version=1,
                    content="2FA locked",
                    predicted_topic="account_access",
                    predicted_urgency="high",
                    language_code="en",
                    provider="gemini",
                    used_fallback=False,
                    created_at=t_in,
                ),
                AIOutput(
                    id="out-4-rep",
                    ticket_id="tkt-4",
                    output_type="REPLY_DRAFT",
                    version=1,
                    content="Try resetting password.",
                    language_code="en",
                    provider="gemini",
                    used_fallback=False,
                    created_at=t_in,
                ),
            ]
            db.add_all(outs)
            db.flush()

            reviews = [
                # Agent 1 reviews on Ticket 1
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-1",
                    ai_output_id="out-1-rep",
                    reviewer_user_id=agent1_id,
                    review_type="AGENT_USAGE",
                    usage_outcome="USED_AS_GENERATED",
                    usefulness_rating=5,
                    created_at=t_in,
                    updated_at=t_in,
                ),
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-1",
                    ai_output_id="out-1-tri",
                    reviewer_user_id=agent1_id,
                    review_type="TRIAGE_REVIEW",
                    category_correct="YES",
                    urgency_correct="YES",
                    created_at=t_in,
                    updated_at=t_in,
                ),
                # Admin quality review on Ticket 1
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-1",
                    ai_output_id="out-1-rep",
                    reviewer_user_id=admin_id,
                    review_type="HUMAN_QUALITY_REVIEW",
                    relevance_rating=5,
                    factual_correctness_rating=5,
                    grounding_rating=4,
                    tone_clarity_rating=5,
                    policy_safety_rating=5,
                    overall_decision="PASS",
                    created_at=t_in,
                    updated_at=t_in,
                ),
                # Agent 1 reviews on Ticket 2
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-2",
                    ai_output_id="out-2-rep",
                    reviewer_user_id=agent1_id,
                    review_type="AGENT_USAGE",
                    usage_outcome="EDITED",
                    usefulness_rating=4,
                    created_at=t_in,
                    updated_at=t_in,
                ),
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-2",
                    ai_output_id="out-2-tri",
                    reviewer_user_id=agent1_id,
                    review_type="TRIAGE_REVIEW",
                    category_correct="NO",
                    urgency_correct="UNSURE",
                    created_at=t_in,
                    updated_at=t_in,
                ),
                # Admin quality review on Ticket 2
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-2",
                    ai_output_id="out-2-rep",
                    reviewer_user_id=admin_id,
                    review_type="HUMAN_QUALITY_REVIEW",
                    relevance_rating=3,
                    factual_correctness_rating=3,
                    grounding_rating=None,
                    tone_clarity_rating=4,
                    policy_safety_rating=5,
                    overall_decision="NEEDS_IMPROVEMENT",
                    created_at=t_in,
                    updated_at=t_in,
                ),
                # Agent 2 reviews on Ticket 4
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-4",
                    ai_output_id="out-4-rep",
                    reviewer_user_id=agent2_id,
                    review_type="AGENT_USAGE",
                    usage_outcome="REJECTED",
                    usefulness_rating=1,
                    created_at=t_in,
                    updated_at=t_in,
                ),
                AIOutputReview(
                    id=str(uuid.uuid4()),
                    ticket_id="tkt-4",
                    ai_output_id="out-4-tri",
                    reviewer_user_id=agent2_id,
                    review_type="TRIAGE_REVIEW",
                    category_correct="YES",
                    urgency_correct="NO",
                    created_at=t_in,
                    updated_at=t_in,
                ),
            ]
            db.add_all(reviews)
            db.commit()

        # 1. Agent cannot access Admin feedback-quality endpoint (403)
        assert (
            agent1_client.get("/api/v1/admin/analytics/feedback-quality").status_code
            == 403
        )

        # 2. Admin cross-team analytics (last 30d covers tkt-1, tkt-2, tkt-3, tkt-4)
        start_q = (now - timedelta(days=7)).date().isoformat()
        end_q = (now + timedelta(days=1)).date().isoformat()
        admin_res = admin_client.get(
            f"/api/v1/admin/analytics/feedback-quality?start_date={start_q}&end_date={end_q}"
        )
        assert admin_res.status_code == 200, admin_res.text
        admin_data = admin_res.json()
        assert admin_data["scope"] == "organization"

        # CSAT: 3 submissions (ratings 5, 3, 1 -> avg 3.0), 4 opportunities (tkt-1..4), 3 responded -> 75.0%
        csat = admin_data["customer_satisfaction"]
        assert csat["submission_count"] == 3
        assert csat["average_rating"] == 3.0
        assert csat["eligible_opportunity_count"] == 4
        assert csat["responded_opportunity_count"] == 3
        assert csat["response_rate"] == 75.0

        # AI Quality strictly separate:
        aiq = admin_data["ai_quality"]
        assert aiq["total_usage_reviews"] == 3
        assert aiq["used_as_generated_count"] == 1
        assert aiq["edited_count"] == 1
        assert aiq["rejected_count"] == 1
        assert aiq["average_usefulness_rating"] == 3.33  # (5+4+1)/3 = 3.33

        # Triage accuracy: category YES=2, NO=1, UNSURE=0 -> 2/3 = 66.7%
        # Urgency accuracy: YES=1, NO=1, UNSURE=1 -> 1/2 = 50.0% (UNSURE excluded from accuracy denominator!)
        assert aiq["total_triage_reviews"] == 3
        assert aiq["category_yes_count"] == 2
        assert aiq["category_no_count"] == 1
        assert aiq["category_decided_count"] == 3
        assert aiq["category_correctness_rate"] == 66.7
        assert aiq["urgency_yes_count"] == 1
        assert aiq["urgency_no_count"] == 1
        assert aiq["urgency_unsure_count"] == 1
        assert aiq["urgency_decided_count"] == 2
        assert aiq["urgency_correctness_rate"] == 50.0

        # Rubric dimensions:
        assert aiq["total_quality_reviews"] == 2
        assert aiq["pass_count"] == 1
        assert aiq["needs_improvement_count"] == 1
        assert aiq["fail_count"] == 0
        rubric_map = {d["dimension"]: d for d in aiq["rubric_dimensions"]}
        assert rubric_map["relevance"]["average"] == 4.0
        assert rubric_map["relevance"]["count"] == 2
        assert rubric_map["grounding"]["average"] == 4.0
        assert rubric_map["grounding"]["count"] == 1

        # 3. Language & Provider filters work accurately
        hi_res = admin_client.get(
            f"/api/v1/admin/analytics/feedback-quality?start_date={start_q}&end_date={end_q}&language=hi&provider=gemini"
        )
        assert hi_res.status_code == 200
        hi_data = hi_res.json()
        assert hi_data["customer_satisfaction"]["submission_count"] == 1
        assert hi_data["customer_satisfaction"]["average_rating"] == 5.0
        assert hi_data["ai_quality"]["total_usage_reviews"] == 1
        assert hi_data["ai_quality"]["used_as_generated_rate"] == 100.0

        # 4. Agent personal scope excludes Agent 2's ticket/ratings/reviews
        ag1_res = agent1_client.get(
            f"/api/v1/agent/analytics/feedback-quality?start_date={start_q}&end_date={end_q}"
        )
        assert ag1_res.status_code == 200
        ag1_data = ag1_res.json()
        assert ag1_data["scope"] == "agent"
        assert ag1_data["customer_satisfaction"]["submission_count"] == 2  # ratings 5 & 3
        assert ag1_data["customer_satisfaction"]["average_rating"] == 4.0
        assert ag1_data["customer_satisfaction"]["eligible_opportunity_count"] == 3
        assert ag1_data["customer_satisfaction"]["responded_opportunity_count"] == 2
        assert ag1_data["customer_satisfaction"]["response_rate"] == 66.7
        assert ag1_data["ai_quality"]["total_usage_reviews"] == 2
        assert ag1_data["ai_quality"]["rejected_count"] == 0

        # 5. Empty period returns explicit zero counts and null averages/rates (never fabricated defaults)
        future_start = (now + timedelta(days=30)).date().isoformat()
        future_end = (now + timedelta(days=35)).date().isoformat()
        empty_res = admin_client.get(
            f"/api/v1/admin/analytics/feedback-quality?start_date={future_start}&end_date={future_end}"
        )
        assert empty_res.status_code == 200
        empty_data = empty_res.json()
        assert empty_data["customer_satisfaction"]["submission_count"] == 0
        assert empty_data["customer_satisfaction"]["average_rating"] is None
        assert empty_data["customer_satisfaction"]["response_rate"] is None
        assert empty_data["ai_quality"]["total_usage_reviews"] == 0
        assert empty_data["ai_quality"]["category_correctness_rate"] is None
        assert empty_data["ai_quality"]["urgency_correctness_rate"] is None
