from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.api.routes.feedback import feedback_public_rate_limiter
from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.ai_output import AIOutput
from app.models.customer_ticket_feedback import CustomerTicketFeedback
from app.models.ticket_audit_event import TicketAuditEvent
from app.models.ticket_feedback_token import TicketFeedbackToken
from app.services.feedback_service import GENERIC_PUBLIC_INVALID_MESSAGE, hash_feedback_token
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    create_admin_and_login,
    make_test_db_override,
    make_test_settings,
    register_and_login,
)


@pytest.fixture(autouse=True)
def _clear_feedback_limiter():
    feedback_public_rate_limiter.clear_all()
    yield
    feedback_public_rate_limiter.clear_all()


def _make_app(**setting_overrides):
    app = create_app()
    test_settings = make_test_settings(
        SLA_CHECKER_ENABLED=False,
        FEEDBACK_TOKEN_EXPIRY_DAYS=30,
        FEEDBACK_COMMENT_MAX_LENGTH=1000,
        **setting_overrides,
    )
    service = TriageService(settings=test_settings)
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, email_service


def _headers(login_payload: dict) -> dict[str, str]:
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": login_payload["csrf_token"],
    }


def _create_ticket(client: TestClient, login_payload: dict, text: str) -> dict:
    res = client.post(
        "/api/v1/triage",
        json={"ticket_text": text},
        headers=_headers(login_payload),
    )
    assert res.status_code == 200, res.text
    return res.json()


def _assign_ticket(
    admin_client: TestClient,
    admin_login: dict,
    ticket_id: str,
    agent_id: str,
) -> None:
    res = admin_client.post(
        f"/api/v1/admin/tickets/{ticket_id}/assign",
        json={"agent_id": agent_id},
        headers=_headers(admin_login),
    )
    assert res.status_code == 200, res.text


def _transition_status(
    client: TestClient,
    login_payload: dict,
    ticket_id: str,
    new_status: str,
    note: str | None = None,
) -> None:
    payload: dict[str, str] = {"new_status": new_status}
    if note is not None:
        payload["note"] = note
    res = client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json=payload,
        headers=_headers(login_payload),
    )
    assert res.status_code == 200, res.text


def _extract_raw_token(feedback_url: str) -> str:
    assert "/feedback/" in feedback_url
    return feedback_url.rsplit("/feedback/", 1)[-1]


def test_feedback_link_permissions_lifecycle_and_token_security():
    app, settings, session_factory, email_service = _make_app()
    admin_client = TestClient(app)
    agent1_client = TestClient(app)
    agent2_client = TestClient(app)
    anon_client = TestClient(app)
    if True:
        admin_login = create_admin_and_login(
            admin_client,
            session_factory=session_factory,
            email_service=email_service,
            email="fb-admin@example.com",
        )
        agent1_login = register_and_login(
            agent1_client,
            email_service=email_service,
            name="Agent One",
            email="fb-agent1@example.com",
        )
        agent2_login = register_and_login(
            agent2_client,
            email_service=email_service,
            name="Agent Two",
            email="fb-agent2@example.com",
        )

        created = _create_ticket(
            agent1_client,
            agent1_login,
            "Billing invoice #991 shows a duplicate charge on my credit card.",
        )
        ticket_id = created["ticket_id"]

        # Unauthenticated request rejected (401)
        assert (
            anon_client.post(f"/api/v1/tickets/{ticket_id}/feedback-link").status_code
            == 401
        )

        # Assign to Agent One
        _assign_ticket(admin_client, admin_login, ticket_id, agent1_login["user"]["id"])

        # Other agent cannot manage or inspect feedback link
        assert (
            agent2_client.post(
                f"/api/v1/tickets/{ticket_id}/feedback-link",
                headers=_headers(agent2_login),
            ).status_code
            == 403
        )
        assert (
            agent2_client.get(f"/api/v1/tickets/{ticket_id}/feedback").status_code
            == 403
        )

        # Disallowed on OPEN, IN_PROGRESS, WAITING_FOR_CUSTOMER (409)
        assert (
            agent1_client.post(
                f"/api/v1/tickets/{ticket_id}/feedback-link",
                headers=_headers(agent1_login),
            ).status_code
            == 409
        )
        _transition_status(agent1_client, agent1_login, ticket_id, "in_progress")
        assert (
            agent1_client.post(
                f"/api/v1/tickets/{ticket_id}/feedback-link",
                headers=_headers(agent1_login),
            ).status_code
            == 409
        )
        _transition_status(
            agent1_client,
            agent1_login,
            ticket_id,
            "waiting_for_customer",
            note="Please share the transaction ID.",
        )
        assert (
            admin_client.post(
                f"/api/v1/tickets/{ticket_id}/feedback-link",
                headers=_headers(admin_login),
            ).status_code
            == 409
        )

        # Allowed once RESOLVED (and CLOSED)
        _transition_status(agent1_client, agent1_login, ticket_id, "resolved")
        gen1 = agent1_client.post(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(agent1_login),
        )
        assert gen1.status_code == 201, gen1.text
        gen1_body = gen1.json()
        raw_token1 = _extract_raw_token(gen1_body["feedback_url"])
        assert len(raw_token1) >= 32
        assert gen1_body["token_info"]["status"] == "ACTIVE"

        # Subsequent GET /feedback never exposes the raw token
        overview = agent1_client.get(f"/api/v1/tickets/{ticket_id}/feedback")
        assert overview.status_code == 200
        assert overview.json()["link_status"] == "ACTIVE"
        assert raw_token1 not in overview.text

        # DB stores only HMAC hash, never raw token (neither in tokens nor audit events)
        expected_hash1 = hash_feedback_token(raw_token1, settings)
        with session_factory() as db:
            db_token = db.scalar(
                select(TicketFeedbackToken).where(
                    TicketFeedbackToken.ticket_id == ticket_id
                )
            )
            assert db_token is not None
            assert db_token.token_hash == expected_hash1
            assert db_token.token_hash != raw_token1

            events = db.scalars(
                select(TicketAuditEvent).where(TicketAuditEvent.ticket_id == ticket_id)
            ).all()
            assert any(e.event_type == "FEEDBACK_LINK_GENERATED" for e in events)
            for evt in events:
                assert raw_token1 not in (evt.details or "")

        # Admin regenerating replaces & revokes old token
        gen2 = admin_client.post(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(admin_login),
        )
        assert gen2.status_code == 201
        raw_token2 = _extract_raw_token(gen2.json()["feedback_url"])
        assert raw_token2 != raw_token1

        # Old token rejected with generic message; new token valid
        pub_old = anon_client.get(f"/api/v1/public/feedback/{raw_token1}")
        assert pub_old.status_code == 200
        assert pub_old.json()["valid"] is False
        assert pub_old.json()["status_message"] == GENERIC_PUBLIC_INVALID_MESSAGE

        pub_new = anon_client.get(f"/api/v1/public/feedback/{raw_token2}")
        assert pub_new.status_code == 200
        pub_new_json = pub_new.json()
        assert pub_new_json["valid"] is True
        assert pub_new_json["max_comment_length"] == 1000
        assert "ticket_text" not in pub_new_json
        assert "Agent One" not in pub_new.text

        # Explicit DELETE revokes active link
        rev = agent1_client.delete(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(agent1_login),
        )
        assert rev.status_code == 200
        assert rev.json()["link_status"] == "REVOKED"
        assert (
            anon_client.get(f"/api/v1/public/feedback/{raw_token2}").json()["valid"]
            is False
        )


def test_public_feedback_validation_submission_reuse_expiry_reopen_and_xss():
    app, _, session_factory, email_service = _make_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)
    anon_client = TestClient(app)
    if True:
        admin_login = create_admin_and_login(
            admin_client,
            session_factory=session_factory,
            email_service=email_service,
            email="sub-admin@example.com",
        )
        agent_login = register_and_login(
            agent_client,
            email_service=email_service,
            name="Sub Agent",
            email="sub-agent@example.com",
        )
        t_resp = _create_ticket(
            admin_client,
            admin_login,
            "My password reset link expired before I could log in.",
        )
        ticket_id = t_resp["ticket_id"]
        _assign_ticket(admin_client, admin_login, ticket_id, agent_login["user"]["id"])
        _transition_status(agent_client, agent_login, ticket_id, "closed")

        # Expired token is rejected cleanly with generic message
        exp_gen = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(agent_login),
        )
        assert exp_gen.status_code == 201
        expired_token = _extract_raw_token(exp_gen.json()["feedback_url"])
        token_id = exp_gen.json()["token_info"]["id"]

        with session_factory() as db:
            row = db.get(TicketFeedbackToken, token_id)
            assert row is not None
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            db.commit()

        exp_get = anon_client.get(f"/api/v1/public/feedback/{expired_token}")
        assert exp_get.json()["valid"] is False
        assert exp_get.json()["status_message"] == GENERIC_PUBLIC_INVALID_MESSAGE
        exp_post = anon_client.post(
            f"/api/v1/public/feedback/{expired_token}",
            json={"rating": 4, "comment": "Too late"},
        )
        assert exp_post.status_code == 400
        assert exp_post.json()["detail"] == GENERIC_PUBLIC_INVALID_MESSAGE

        # Reopening CLOSED -> OPEN invalidates newly issued active token automatically
        reopen_gen = admin_client.post(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(admin_login),
        )
        assert reopen_gen.status_code == 201
        reopen_token = _extract_raw_token(reopen_gen.json()["feedback_url"])
        assert (
            anon_client.get(f"/api/v1/public/feedback/{reopen_token}").json()["valid"]
            is True
        )
        _transition_status(
            agent_client,
            agent_login,
            ticket_id,
            "open",
            note="Customer reported issue persists after reset.",
        )
        reopen_post = anon_client.post(
            f"/api/v1/public/feedback/{reopen_token}",
            json={"rating": 5},
        )
        assert reopen_post.status_code == 400
        assert reopen_post.json()["detail"] == GENERIC_PUBLIC_INVALID_MESSAGE

        # Re-resolve to RESOLVED and issue fresh token for validation & submission tests
        _transition_status(agent_client, agent_login, ticket_id, "in_progress")
        _transition_status(agent_client, agent_login, ticket_id, "resolved")
        good_gen = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(agent_login),
        )
        assert good_gen.status_code == 201
        raw_token = _extract_raw_token(good_gen.json()["feedback_url"])

        # Rating validation: 0 and 6 -> 422
        assert (
            anon_client.post(
                f"/api/v1/public/feedback/{raw_token}", json={"rating": 0}
            ).status_code
            == 422
        )
        assert (
            anon_client.post(
                f"/api/v1/public/feedback/{raw_token}", json={"rating": 6}
            ).status_code
            == 422
        )
        # Comment length > 1000 -> 422
        assert (
            anon_client.post(
                f"/api/v1/public/feedback/{raw_token}",
                json={"rating": 5, "comment": "x" * 1001},
            ).status_code
            == 422
        )

        # Valid submission with HTML/XSS-like plain text
        xss_comment = '<script>alert("xss")</script> Very helpful resolution!'
        ok_post = anon_client.post(
            f"/api/v1/public/feedback/{raw_token}",
            json={"rating": 5, "comment": xss_comment},
        )
        assert ok_post.status_code == 200, ok_post.text
        assert "submitted_at" in ok_post.json()

        # Reusing token immediately after submission fails cleanly
        reuse_post = anon_client.post(
            f"/api/v1/public/feedback/{raw_token}",
            json={"rating": 1, "comment": "Duplicate attempt"},
        )
        assert reuse_post.status_code == 400
        assert reuse_post.json()["detail"] == GENERIC_PUBLIC_INVALID_MESSAGE

        # Cannot generate another feedback link once feedback already submitted (409)
        regen_after_sub = admin_client.post(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(admin_login),
        )
        assert regen_after_sub.status_code == 409

        # Authorized ticket view sees verbatim plain-text comment and rating
        ov = agent_client.get(f"/api/v1/tickets/{ticket_id}/feedback")
        assert ov.status_code == 200
        ov_data = ov.json()
        assert ov_data["link_status"] == "SUBMITTED"
        assert ov_data["feedback"]["rating"] == 5
        assert ov_data["feedback"]["comment"] == xss_comment

        # Only one feedback row persisted in DB
        with session_factory() as db:
            rows = db.scalars(
                select(CustomerTicketFeedback).where(
                    CustomerTicketFeedback.ticket_id == ticket_id
                )
            ).all()
            assert len(rows) == 1
            assert rows[0].comment == xss_comment


def test_public_feedback_rate_limiting():
    app, _, _, _ = _make_app()
    anon_client = TestClient(app)
    if True:
        # Exceed POST public feedback rate limit (30 per 300s) -> 429
        statuses = [
            anon_client.post(
                "/api/v1/public/feedback/not-a-valid-token",
                json={"rating": 3},
            ).status_code
            for _ in range(31)
        ]
        assert statuses[:30] == [400] * 30
        assert statuses[30] == 429


def test_immutable_ai_outputs_and_internal_reviews_separation():
    app, _, session_factory, email_service = _make_app()
    admin_client = TestClient(app)
    agent1_client = TestClient(app)
    agent2_client = TestClient(app)
    anon_client = TestClient(app)
    if True:
        admin_login = create_admin_and_login(
            admin_client,
            session_factory=session_factory,
            email_service=email_service,
            email="ai-admin@example.com",
        )
        agent1_login = register_and_login(
            agent1_client,
            email_service=email_service,
            name="AI Agent One",
            email="ai-agent1@example.com",
        )
        agent2_login = register_and_login(
            agent2_client,
            email_service=email_service,
            name="AI Agent Two",
            email="ai-agent2@example.com",
        )

        # Create ticket via triage (creates v1 TRIAGE_ANALYSIS + v1 REPLY_DRAFT)
        triage_res = _create_ticket(
            agent1_client,
            agent1_login,
            "My order #4455 was delayed by 5 days and tracking froze.",
        )
        ticket_id = triage_res["ticket_id"]
        _assign_ticket(admin_client, admin_login, ticket_id, agent1_login["user"]["id"])

        # Generate a second draft version via knowledge-assist
        ka_res = agent1_client.post(
            f"/api/v1/tickets/{ticket_id}/ai/knowledge-assist",
            json={"top_k": 3},
            headers=_headers(agent1_login),
        )
        assert ka_res.status_code == 200, ka_res.text

        # List immutable AI outputs
        outputs_res = agent1_client.get(f"/api/v1/tickets/{ticket_id}/ai-outputs")
        assert outputs_res.status_code == 200, outputs_res.text
        items = outputs_res.json()["items"]
        triage_outputs = [i for i in items if i["output_type"] == "TRIAGE_ANALYSIS"]
        draft_outputs = [i for i in items if i["output_type"] == "REPLY_DRAFT"]
        assert len(triage_outputs) == 1
        assert len(draft_outputs) == 2
        assert [d["version"] for d in draft_outputs] == [1, 2]

        triage_out = triage_outputs[0]
        draft_out = draft_outputs[0]
        original_draft_content = draft_out["content"]

        # Mismatched ticket/output -> 404
        assert (
            agent1_client.post(
                f"/api/v1/tickets/nonexistent-ticket/ai-outputs/{draft_out['id']}/usage-review",
                json={"usage_outcome": "USED_AS_GENERATED"},
                headers=_headers(agent1_login),
            ).status_code
            == 404
        )

        # Wrong output type: usage-review on TRIAGE_ANALYSIS -> 422
        assert (
            agent1_client.post(
                f"/api/v1/tickets/{ticket_id}/ai-outputs/{triage_out['id']}/usage-review",
                json={"usage_outcome": "USED_AS_GENERATED"},
                headers=_headers(agent1_login),
            ).status_code
            == 422
        )

        # Wrong output type: triage-review on REPLY_DRAFT -> 422
        assert (
            agent1_client.post(
                f"/api/v1/tickets/{ticket_id}/ai-outputs/{draft_out['id']}/triage-review",
                json={"category_correct": "YES", "urgency_correct": "NO"},
                headers=_headers(agent1_login),
            ).status_code
            == 422
        )

        # Agent usage review + usefulness rating + private reason
        u_rev = agent1_client.post(
            f"/api/v1/tickets/{ticket_id}/ai-outputs/{draft_out['id']}/usage-review",
            json={
                "usage_outcome": "EDITED",
                "usefulness_rating": 4,
                "reason": "Needed specific carrier tracking disclaimer.",
            },
            headers=_headers(agent1_login),
        )
        assert u_rev.status_code == 200, u_rev.text
        assert u_rev.json()["usage_outcome"] == "EDITED"
        assert u_rev.json()["usefulness_rating"] == 4

        # Separate triage correctness review (category_correct + urgency_correct)
        t_rev = agent1_client.post(
            f"/api/v1/tickets/{ticket_id}/ai-outputs/{triage_out['id']}/triage-review",
            json={
                "category_correct": "YES",
                "urgency_correct": "UNSURE",
                "reason": "Borderline medium vs high urgency.",
            },
            headers=_headers(agent1_login),
        )
        assert t_rev.status_code == 200, t_rev.text
        assert t_rev.json()["category_correct"] == "YES"
        assert t_rev.json()["urgency_correct"] == "UNSURE"

        # Agent CANNOT submit Admin human quality rubric review -> 403
        agent_qr = agent1_client.post(
            f"/api/v1/tickets/{ticket_id}/ai-outputs/{draft_out['id']}/quality-review",
            json={
                "relevance_rating": 5,
                "factual_correctness_rating": 5,
                "grounding_rating": 4,
                "tone_clarity_rating": 5,
                "policy_safety_rating": 5,
                "overall_decision": "PASS",
                "reviewer_notes": "Attempted by agent",
            },
            headers=_headers(agent1_login),
        )
        assert agent_qr.status_code == 403

        # Admin submits 5-dimension human quality review on REPLY_DRAFT
        admin_qr = admin_client.post(
            f"/api/v1/tickets/{ticket_id}/ai-outputs/{draft_out['id']}/quality-review",
            json={
                "relevance_rating": 4,
                "factual_correctness_rating": 5,
                "grounding_rating": 3,
                "tone_clarity_rating": 5,
                "policy_safety_rating": 5,
                "overall_decision": "NEEDS_IMPROVEMENT",
                "reviewer_notes": "Should cite carrier SLA page directly.",
            },
            headers=_headers(admin_login),
        )
        assert admin_qr.status_code == 200, admin_qr.text
        assert admin_qr.json()["overall_decision"] == "NEEDS_IMPROVEMENT"
        assert admin_qr.json()["can_submit_quality_review"] if "can_submit_quality_review" in admin_qr.json() else True

        # Cross-agent cannot inspect Agent One's ticket AI outputs or reviews (403)
        assert (
            agent2_client.get(f"/api/v1/tickets/{ticket_id}/ai-outputs").status_code
            == 403
        )
        assert (
            agent2_client.get(
                f"/api/v1/tickets/{ticket_id}/ai-outputs/{draft_out['id']}/reviews"
            ).status_code
            == 403
        )

        # Immutable AIOutput content remains untouched after reviews
        with session_factory() as db:
            db_draft = db.get(AIOutput, draft_out["id"])
            assert db_draft is not None
            assert db_draft.content == original_draft_content

        # Public feedback link never exposes internal AI reviews or agent notes
        _transition_status(agent1_client, agent1_login, ticket_id, "in_progress")
        _transition_status(agent1_client, agent1_login, ticket_id, "resolved")
        gen = admin_client.post(
            f"/api/v1/tickets/{ticket_id}/feedback-link",
            headers=_headers(admin_login),
        )
        raw_tok = _extract_raw_token(gen.json()["feedback_url"])
        pub_payload = anon_client.get(f"/api/v1/public/feedback/{raw_tok}").text
        assert "Should cite carrier SLA page directly." not in pub_payload
        assert "Needed specific carrier tracking disclaimer." not in pub_payload
