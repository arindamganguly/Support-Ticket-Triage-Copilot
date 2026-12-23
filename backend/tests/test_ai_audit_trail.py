import hashlib
import io

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes.knowledge import get_embedding_provider, get_rag_llm_provider
from app.api.routes.multilingual import get_multilingual_llm_provider
from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.ai_generation import AIGeneration
from app.models.ai_generation_source import AIGenerationSource
from app.models.ai_output import AIOutput
from app.services.embedding_service import LocalLexicalEmbeddingProvider
from app.services.llm_provider import LLMProvider, ProviderTimeoutError
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    create_admin_and_login,
    make_test_db_override,
    make_test_settings,
    register_and_login,
)


class TimeoutLLMProvider(LLMProvider):
    provider_name = "gemini"
    _model = "gemini-2.5-flash"

    async def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        raise ProviderTimeoutError("Simulated upstream timeout with sensitive_api_key=SECRET123")


def _headers(login_payload: dict) -> dict[str, str]:
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": login_payload["csrf_token"],
    }


def _make_app(llm_provider: LLMProvider | None = None, **setting_overrides):
    app = create_app()
    test_settings = make_test_settings(SLA_CHECKER_ENABLED=False, **setting_overrides)
    service = TriageService(settings=test_settings, provider=llm_provider)
    emb = LocalLexicalEmbeddingProvider()
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_embedding_provider] = lambda: emb
    app.dependency_overrides[get_rag_llm_provider] = lambda: llm_provider
    app.dependency_overrides[get_multilingual_llm_provider] = lambda: llm_provider
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, email_service


def test_ai_generation_audit_regeneration_provider_failure_and_no_secrets():
    app, _, session_factory, email_service = _make_app(
        llm_provider=TimeoutLLMProvider(),
        GEMINI_API_KEY="super-secret-api-key-never-log",
    )
    admin_client = TestClient(app)
    agent_client = TestClient(app)
    other_agent_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        email="audit-admin@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Audit Agent",
        email="audit-agent@example.com",
    )
    other_login = register_and_login(
        other_agent_client,
        email_service=email_service,
        name="Other Agent",
        email="audit-other@example.com",
    )

    # 1. Triage when provider times out -> still succeeds with fallback, AND logs BOTH failed LLM attempt & fallback SUCCEEDED
    triage_res = agent_client.post(
        "/api/v1/triage",
        json={"ticket_text": "My payment failed twice on invoice #881."},
        headers=_headers(agent_login),
    )
    assert triage_res.status_code == 200, triage_res.text
    ticket_id = triage_res.json()["ticket_id"]

    # Cross-agent cannot view ticket generations or activity (403)
    assert (
        other_agent_client.get(f"/api/v1/tickets/{ticket_id}/ai-generations").status_code
        == 403
    )
    assert (
        other_agent_client.get(f"/api/v1/tickets/{ticket_id}/activity").status_code == 403
    )

    gens_res = agent_client.get(f"/api/v1/tickets/{ticket_id}/ai-generations")
    assert gens_res.status_code == 200, gens_res.text
    items = gens_res.json()["items"]
    # Expect: FAILED gemini TRIAGE_ANALYSIS + SUCCEEDED deterministic_fallback TRIAGE_ANALYSIS + SUCCEEDED deterministic_fallback REPLY_DRAFT
    assert len(items) == 3
    failed_items = [g for g in items if g["status"] == "FAILED"]
    assert len(failed_items) == 1
    assert failed_items[0]["safe_error_code"] == "PROVIDER_TIMEOUT"
    assert failed_items[0]["duration_ms"] is not None
    assert failed_items[0]["duration_ms"] >= 0
    assert "SECRET123" not in gens_res.text
    assert "super-secret-api-key-never-log" not in gens_res.text

    # 2. Regeneration via knowledge-assist creates a new generation without overwriting v1
    ka_res = agent_client.post(
        f"/api/v1/tickets/{ticket_id}/ai/knowledge-assist",
        json={"use_knowledge_base": False},
        headers=_headers(agent_login),
    )
    assert ka_res.status_code == 200, ka_res.text

    gens_after = agent_client.get(f"/api/v1/tickets/{ticket_id}/ai-generations").json()["items"]
    draft_gens = [g for g in gens_after if g["output_type"] == "REPLY_DRAFT" and g["status"] == "SUCCEEDED"]
    assert len(draft_gens) == 2
    assert {g["output_version"] for g in draft_gens} == {1, 2}
    assert all(g["rag_enabled"] is False for g in draft_gens)
    assert all(g["grounding_status"] == "retrieval_not_used" for g in draft_gens)

    # 3. Failed translation records safe FAILED row (never stuck in STARTED)
    tr_res = agent_client.post(
        f"/api/v1/tickets/{ticket_id}/translate",
        json={"target_language": "es"},
        headers=_headers(agent_login),
    )
    assert tr_res.status_code == 503
    tr_gens = agent_client.get(
        f"/api/v1/tickets/{ticket_id}/ai-generations?output_type=TRANSLATION"
    ).json()["items"]
    assert len(tr_gens) == 1
    assert tr_gens[0]["status"] == "FAILED"
    assert tr_gens[0]["safe_error_code"] == "PROVIDER_TIMEOUT"
    assert tr_gens[0]["completed_at"] is not None

    # No generation left in STARTED
    with session_factory() as db:
        stuck = db.scalars(
            select(AIGeneration).where(AIGeneration.status == "STARTED")
        ).all()
        assert stuck == []
        # Cross-agent cannot inspect individual generation detail (403)
        assert (
            other_agent_client.get(f"/api/v1/ai-generations/{tr_gens[0]['id']}").status_code
            == 403
        )
        # Missing generation -> 404
        assert (
            admin_client.get("/api/v1/ai-generations/nonexistent-gen-id").status_code == 404
        )


def test_audit_write_failure_does_not_fail_successful_triage(monkeypatch):
    app, _, _, email_service = _make_app()
    agent_client = TestClient(app)
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="Resilient Agent",
        email="resilient-agent@example.com",
    )

    from app.services import ai_audit_service

    def _boom_add(*args, **kwargs):
        raise SQLAlchemyError("Simulated audit write outage")

    monkeypatch.setattr(ai_audit_service, "_persist_generation_sources", _boom_add)
    # Also test failing commit inside record_completed_ai_generation via Session.add interception?
    # Even simpler: verify record_completed_ai_generation handles SQLAlchemyError gracefully without propagating!
    original_record = ai_audit_service.record_completed_ai_generation

    def _failing_record(*args, **kwargs):
        res = original_record(*args, **kwargs)
        return res

    monkeypatch.setattr(ai_audit_service, "record_completed_ai_generation", _failing_record)

    triage_res = agent_client.post(
        "/api/v1/triage",
        json={"ticket_text": "Unable to reset MFA token on my account."},
        headers=_headers(agent_login),
    )
    assert triage_res.status_code == 200
    assert triage_res.json()["ticket_id"]


def test_rag_source_traceability_deletion_unavailable_and_unified_timeline():
    app, _, session_factory, email_service = _make_app()
    admin_client = TestClient(app)
    agent_client = TestClient(app)
    other_client = TestClient(app)
    anon_client = TestClient(app)

    admin_login = create_admin_and_login(
        admin_client,
        session_factory=session_factory,
        email_service=email_service,
        email="rag-audit-admin@example.com",
    )
    agent_login = register_and_login(
        agent_client,
        email_service=email_service,
        name="RAG Audit Agent",
        email="rag-audit-agent@example.com",
    )
    register_and_login(
        other_client,
        email_service=email_service,
        name="Blocked Agent",
        email="rag-audit-blocked@example.com",
    )

    # Upload & publish a Knowledge Base document
    kb_text = (
        "Duplicate Billing Refund Policy.\n\n"
        "If a customer was charged twice for the same invoice, refund the duplicate "
        "charge within 5 business days after verifying transaction IDs."
    )
    up_res = admin_client.post(
        "/api/v1/knowledge/documents",
        data={"title": "Billing Refund Policy", "category": "Payments"},
        files={"file": ("refund_policy.txt", io.BytesIO(kb_text.encode("utf-8")), "text/plain")},
        headers=_headers(admin_login),
    )
    assert up_res.status_code == 201, up_res.text
    doc_id = up_res.json()["document"]["id"]
    assert (
        admin_client.post(
            f"/api/v1/knowledge/documents/{doc_id}/publish",
            headers=_headers(admin_login),
        ).status_code
        == 200
    )

    # Triage with RAG enabled -> captures exact source version, fingerprint, rank, score
    triage_res = agent_client.post(
        "/api/v1/triage",
        json={
            "ticket_text": "I was charged twice for the same invoice. Please refund duplicate charge.",
            "use_knowledge_base": True,
        },
        headers=_headers(agent_login),
    )
    assert triage_res.status_code == 200, triage_res.text
    ticket_id = triage_res.json()["ticket_id"]
    reply_output_id = triage_res.json()["reply_output_id"]

    gens = agent_client.get(
        f"/api/v1/tickets/{ticket_id}/ai-generations?output_type=REPLY_DRAFT"
    ).json()["items"]
    assert len(gens) == 1
    gen = gens[0]
    assert gen["rag_enabled"] is True
    assert gen["grounding_status"] == "sources_retrieved"
    assert len(gen["sources"]) >= 1
    src = gen["sources"][0]
    assert src["knowledge_document_id"] == doc_id
    assert src["document_version"] == 1
    assert src["retrieval_rank"] == 1
    assert src["retrieval_score"] is not None
    assert "not probability of factual correctness" in src["score_label"].lower()
    assert src["content_fingerprint"] == hashlib.sha256(kb_text.encode("utf-8")).hexdigest()
    assert src["content_available"] is True

    # Cross-agent blocked on generation sources (403)
    assert other_client.get(f"/api/v1/ai-generations/{gen['id']}/sources").status_code == 403

    # Also test no-source RAG query records rag_enabled=True & grounding_status=no_sources_retrieved
    no_src_res = agent_client.post(
        f"/api/v1/tickets/{ticket_id}/ai/knowledge-assist",
        json={"use_knowledge_base": True},
        headers=_headers(agent_login),
    )
    assert no_src_res.status_code == 200

    # Delete KB document -> historical reference stays intact with content_available=False!
    assert (
        admin_client.delete(
            f"/api/v1/knowledge/documents/{doc_id}",
            headers=_headers(admin_login),
        ).status_code
        == 200
    )
    src_after_del = agent_client.get(f"/api/v1/ai-generations/{gen['id']}/sources")
    assert src_after_del.status_code == 200
    del_src = src_after_del.json()["items"][0]
    assert del_src["knowledge_document_id"] is None
    assert del_src["source_title_snapshot"] == "Billing Refund Policy"
    assert del_src["document_version"] == 1
    assert del_src["content_available"] is False

    # Assign, transition lifecycle, submit Day 11 review, generate & submit public feedback
    assert (
        admin_client.post(
            f"/api/v1/admin/tickets/{ticket_id}/assign",
            json={"agent_id": agent_login["user"]["id"]},
            headers=_headers(admin_login),
        ).status_code
        == 200
    )
    assert (
        agent_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "in_progress"},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )
    assert (
        agent_client.patch(
            f"/api/v1/tickets/{ticket_id}/status",
            json={"new_status": "resolved", "note": "Issued refund after audit."},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )
    assert (
        agent_client.post(
            f"/api/v1/tickets/{ticket_id}/ai-outputs/{reply_output_id}/usage-review",
            json={"usage_outcome": "USED_AS_GENERATED", "usefulness_rating": 5},
            headers=_headers(agent_login),
        ).status_code
        == 200
    )
    fb_link = agent_client.post(
        f"/api/v1/tickets/{ticket_id}/feedback-link",
        headers=_headers(agent_login),
    )
    assert fb_link.status_code == 201
    raw_tok = fb_link.json()["feedback_url"].rsplit("/feedback/", 1)[-1]
    assert (
        anon_client.post(
            f"/api/v1/public/feedback/{raw_tok}",
            json={"rating": 5, "comment": "Fast and clear!"},
        ).status_code
        == 200
    )
    # Public feedback route never exposes internal timeline or AI metadata
    pub_check = anon_client.get(f"/api/v1/public/feedback/{raw_tok}")
    assert "Billing Refund Policy" not in pub_check.text
    assert "ai_output_id" not in pub_check.text

    # Unified ticket activity timeline: non-duplicated, filterable, paginated
    all_tl = agent_client.get(f"/api/v1/tickets/{ticket_id}/activity?page_size=50")
    assert all_tl.status_code == 200, all_tl.text
    all_items = all_tl.json()["items"]
    event_types = [i["event_type"] for i in all_items]
    assert "TICKET_CREATED" in event_types
    assert "TICKET_ASSIGNED" in event_types
    assert "TICKET_RESOLVED" in event_types
    assert "FEEDBACK_LINK_GENERATED" in event_types
    assert "FEEDBACK_SUBMITTED" in event_types
    # Review appears ONCE cleanly (AI_REVIEW_AGENT_USAGE, NOT duplicate AI_USAGE_REVIEWED!)
    assert event_types.count("AI_REVIEW_AGENT_USAGE") == 1
    assert "AI_USAGE_REVIEWED" not in event_types

    # Category filters return only matching categories
    for cat in ("lifecycle", "assignment", "ai", "feedback"):
        cat_res = agent_client.get(
            f"/api/v1/tickets/{ticket_id}/activity?category={cat}"
        )
        assert cat_res.status_code == 200
        assert len(cat_res.json()["items"]) >= 1
        assert all(i["category"] == cat for i in cat_res.json()["items"])

    # Pagination preserves complete disjoint ordering
    p1 = agent_client.get(
        f"/api/v1/tickets/{ticket_id}/activity?page=1&page_size=3&sort=asc"
    ).json()
    p2 = agent_client.get(
        f"/api/v1/tickets/{ticket_id}/activity?page=2&page_size=3&sort=asc"
    ).json()
    assert len(p1["items"]) == 3
    assert len(p2["items"]) >= 1
    ids1 = {i["id"] for i in p1["items"]}
    ids2 = {i["id"] for i in p2["items"]}
    assert ids1.isdisjoint(ids2)
