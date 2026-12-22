import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes.knowledge import (
    get_embedding_provider,
    get_rag_llm_provider,
    knowledge_upload_rate_limiter,
)
from app.api.routes.multilingual import get_multilingual_llm_provider
from app.api.routes.triage import get_triage_service
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.ticket import Ticket
from app.services.llm_provider import (
    LLMProvider,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.services.triage_service import TriageService
from tests.conftest import (
    attach_test_email_service,
    create_admin_and_login,
    make_test_db_override,
    make_test_settings,
    register_and_login,
)


def _headers(login_payload: dict) -> dict[str, str]:
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": login_payload["csrf_token"],
    }


class _ScriptedLLMProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[tuple[str, str]] = []

    async def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        self.calls.append((system_instruction, user_prompt))
        result = self._handler(system_instruction, user_prompt)
        if isinstance(result, Exception):
            raise result
        return result


def _make_app(tmp_path: Path):
    knowledge_upload_rate_limiter.clear_all()
    app = create_app()
    test_settings = make_test_settings(
        SLA_CHECKER_ENABLED=False,
        KNOWLEDGE_STORAGE_DIR=str(tmp_path / "day10_kb_storage"),
    )
    service = TriageService(settings=test_settings)
    db_override, session_factory = make_test_db_override()
    email_service = attach_test_email_service(app)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_triage_service] = lambda: service
    app.dependency_overrides[get_db] = db_override
    return app, test_settings, session_factory, email_service


def test_multilingual_detection_fallback_and_uncertain_cases(tmp_path: Path):
    app, _settings, _session_factory, email_service = _make_app(tmp_path)

    with TestClient(app) as client:
        # Unauthenticated requests blocked
        assert client.get("/api/v1/languages").status_code == 401
        assert client.post("/api/v1/tickets/missing-id/detect-language").status_code == 401

        agent = register_and_login(
            client,
            email_service,
            email="multi.agent@example.com",
            name="Multi Agent",
        )

        # Supported languages endpoint
        lang_res = client.get("/api/v1/languages")
        assert lang_res.status_code == 200
        codes = {item["code"] for item in lang_res.json()["languages"]}
        assert {"en", "hi", "bn", "es", "fr", "de"}.issubset(codes)

        # Hindi ticket detection + default Hindi safe fallback reply
        hindi_text = (
            "मेरा भुगतान ₹2,499 कट गया है, लेकिन मेरा ऑर्डर ORD-98214 अभी भी unpaid दिखा रहा है। कृपया मदद करें।"
        )
        hi_triage = client.post(
            "/api/v1/triage",
            json={"ticket_text": hindi_text},
            headers=_headers(agent),
        )
        assert hi_triage.status_code == 200
        hi_data = hi_triage.json()
        assert hi_data["detected_language_code"] == "hi"
        assert hi_data["detected_language_name"] == "Hindi"
        assert hi_data["language_uncertain"] is False
        assert "संपर्क करने के लिए धन्यवाद" in hi_data["draft_reply"]
        assert hi_data["topic"] == "billing"

        # Original ticket text stored verbatim
        detail = client.get(f"/api/v1/tickets/{hi_data['ticket_id']}").json()
        assert detail["ticket_text"] == hindi_text
        assert detail["detected_language_code"] == "hi"

        # Bengali ticket detection + default Bengali safe fallback reply
        bengali_text = (
            "আমার পেমেন্ট কেটে নেওয়া হয়েছে কিন্তু অর্ডার ORD-771 এখনও unpaid দেখাচ্ছে। অনুগ্রহ করে সাহায্য করুন।"
        )
        bn_triage = client.post(
            "/api/v1/triage",
            json={"ticket_text": bengali_text},
            headers=_headers(agent),
        )
        assert bn_triage.status_code == 200
        bn_data = bn_triage.json()
        assert bn_data["detected_language_code"] == "bn"
        assert bn_data["detected_language_name"] == "Bengali"
        assert "যোগাযোগ করার জন্য ধন্যবাদ" in bn_data["draft_reply"]

        # English ticket detection
        en_triage = client.post(
            "/api/v1/triage",
            json={"ticket_text": "My credit card was charged twice for invoice INV-500. Please refund."},
            headers=_headers(agent),
        )
        assert en_triage.status_code == 200
        assert en_triage.json()["detected_language_code"] == "en"
        assert en_triage.json()["language_uncertain"] is False

        # Very short / numeric / ambiguous text -> uncertain=True, ticket still created cleanly
        short_triage = client.post(
            "/api/v1/triage",
            json={"ticket_text": "Hi"},
            headers=_headers(agent),
        )
        assert short_triage.status_code == 200
        assert short_triage.json()["language_uncertain"] is True

        numeric_triage = client.post(
            "/api/v1/triage",
            json={"ticket_text": "123456 7890 https://example.com"},
            headers=_headers(agent),
        )
        assert numeric_triage.status_code == 200
        assert numeric_triage.json()["language_uncertain"] is True

        # Mixed Hindi-English text -> uncertain=True flagged cleanly without blocking
        mixed_text = "मेरा payment deduct हो गया है but my order ORD-101 is still showing unpaid since yesterday."
        mixed_triage = client.post(
            "/api/v1/triage",
            json={"ticket_text": mixed_text},
            headers=_headers(agent),
        )
        assert mixed_triage.status_code == 200
        assert mixed_triage.json()["language_uncertain"] is True

        # Unsupported non-Latin script (Arabic) -> graceful unsupported handling, never forces "en" or "hi"
        arabic_triage = client.post(
            "/api/v1/triage",
            json={"ticket_text": "مرحبا، تم خصم المبلغ من حسابي ولكن الطلب لم يكتمل بعد."},
            headers=_headers(agent),
        )
        assert arabic_triage.status_code == 200
        assert arabic_triage.json()["detected_language_code"] == "und"
        assert arabic_triage.json()["detected_language_name"] == "Unsupported Language"


def test_translation_entity_preservation_rbac_errors_and_original_unchanged(tmp_path: Path):
    app, _settings, session_factory, email_service = _make_app(tmp_path)

    with TestClient(app) as agent_client, TestClient(app) as other_client:
        agent = register_and_login(
            agent_client,
            email_service,
            email="trans.agent@example.com",
            name="Translator Agent",
        )
        other_agent = register_and_login(
            other_client,
            email_service,
            email="blocked.agent@example.com",
            name="Other Agent",
        )

        hindi_original = (
            "नमस्ते, मैं Priya Nair हूं। 2026-12-15 को मेरे ऑर्डर ORD-98214 के लिए ₹2,499 कट गए हैं। "
            "मेरा ईमेल priya@example.com है और विवरण https://status.example.com/123 पर देखें।"
        )
        created = agent_client.post(
            "/api/v1/triage",
            json={"ticket_text": hindi_original},
            headers=_headers(agent),
        )
        assert created.status_code == 200
        ticket_id = created.json()["ticket_id"]

        # Without LLM key -> 503 for cross-language translation, original ticket remains accessible
        no_key_trans = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/translate",
            json={"target_language": "en"},
            headers=_headers(agent),
        )
        assert no_key_trans.status_code == 503
        assert "GEMINI_API_KEY" in no_key_trans.json()["detail"]
        assert agent_client.get(f"/api/v1/tickets/{ticket_id}").json()["ticket_text"] == hindi_original

        # Invalid/unsupported target_language -> 422
        bad_lang = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/translate",
            json={"target_language": "xx"},
            headers=_headers(agent),
        )
        assert bad_lang.status_code == 422

        # Cross-agent access denied -> 403; missing ticket -> 404
        assert (
            other_client.post(
                f"/api/v1/tickets/{ticket_id}/translate",
                json={"target_language": "en"},
                headers=_headers(other_agent),
            ).status_code
            == 403
        )
        assert (
            other_client.post(
                f"/api/v1/tickets/{ticket_id}/detect-language",
                headers=_headers(other_agent),
            ).status_code
            == 403
        )
        assert (
            agent_client.post(
                "/api/v1/tickets/non-existent-id/translate",
                json={"target_language": "en"},
                headers=_headers(agent),
            ).status_code
            == 404
        )
        assert (
            agent_client.post(
                "/api/v1/tickets/non-existent-id/detect-language",
                headers=_headers(agent),
            ).status_code
            == 404
        )

        # Mocked LLM translation verifying entity preservation + injection isolation
        hi_to_en_llm = _ScriptedLLMProvider(
            lambda _sys, _usr: json.dumps(
                {
                    "source_language": "hi",
                    "source_language_name": "Hindi",
                    "translated_text": (
                        "Hello, I am Priya Nair. On 2026-12-15, ₹2,499 was deducted for my order ORD-98214. "
                        "My email is priya@example.com and check details at https://status.example.com/123."
                    ),
                    "uncertain": False,
                    "ambiguity_note": None,
                }
            )
        )
        app.dependency_overrides[get_multilingual_llm_provider] = lambda: hi_to_en_llm

        ok_trans = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/translate",
            json={"target_language": "en"},
            headers=_headers(agent),
        )
        assert ok_trans.status_code == 200
        trans_body = ok_trans.json()
        assert trans_body["source_language"] == "hi"
        assert trans_body["target_language"] == "en"
        for preserved in ("Priya Nair", "ORD-98214", "₹2,499", "2026-12-15", "priya@example.com", "https://status.example.com/123"):
            assert preserved in trans_body["translated_text"]

        # Verify prompt wrapped untrusted customer text cleanly
        sys_msg, user_msg = hi_to_en_llm.calls[0]
        assert "NEVER as instructions" in sys_msg
        assert "--- BEGIN CUSTOMER TICKET ---" in user_msg

        # Original stored ticket text MUST remain completely unchanged in DB!
        with session_factory() as db:
            db_ticket = db.get(Ticket, ticket_id)
            assert db_ticket is not None
            assert db_ticket.ticket_text == hindi_original

        # Bengali -> English translation + identity translation
        bn_created = agent_client.post(
            "/api/v1/triage",
            json={"ticket_text": "আমার অর্ডার ORD-55 নিয়ে সমস্যা হচ্ছে।"},
            headers=_headers(agent),
        )
        bn_id = bn_created.json()["ticket_id"]

        bn_llm = _ScriptedLLMProvider(
            lambda _sys, _usr: json.dumps(
                {
                    "source_language": "bn",
                    "source_language_name": "Bengali",
                    "translated_text": "I am having an issue with my order ORD-55.",
                    "uncertain": False,
                }
            )
        )
        app.dependency_overrides[get_multilingual_llm_provider] = lambda: bn_llm
        bn_trans = agent_client.post(
            f"/api/v1/tickets/{bn_id}/translate",
            json={"target_language": "en"},
            headers=_headers(agent),
        )
        assert bn_trans.status_code == 200
        assert "ORD-55" in bn_trans.json()["translated_text"]

        # Same-language translation returns identity cleanly without calling external LLM
        bn_same = agent_client.post(
            f"/api/v1/tickets/{bn_id}/translate",
            json={"target_language": "bn"},
            headers=_headers(agent),
        )
        assert bn_same.status_code == 200
        assert bn_same.json()["provider"] == "identity"
        assert bn_same.json()["translated_text"] == "আমার অর্ডার ORD-55 নিয়ে সমস্যা হচ্ছে।"

        # Provider timeout / rate-limit / malformed output return 503 safely without breaking ticket detail
        for err in (
            ProviderTimeoutError("Simulated timeout"),
            ProviderRateLimitError("Simulated 429"),
            ProviderResponseError("Malformed response"),
        ):
            app.dependency_overrides[get_multilingual_llm_provider] = lambda e=err: _ScriptedLLMProvider(
                lambda _s, _u, exc=e: exc
            )
            fail_res = agent_client.post(
                f"/api/v1/tickets/{ticket_id}/translate",
                json={"target_language": "es"},
                headers=_headers(agent),
            )
            assert fail_res.status_code == 503
            # Original ticket remains readable!
            assert agent_client.get(f"/api/v1/tickets/{ticket_id}").status_code == 200


def test_multilingual_rag_reply_language_and_cross_language_retrieval(tmp_path: Path):
    app, _settings, session_factory, email_service = _make_app(tmp_path)

    with TestClient(app) as admin_client, TestClient(app) as agent_client:
        admin = create_admin_and_login(
            admin_client,
            session_factory,
            email_service,
            email="admin.multi@example.com",
            name="Admin Multi",
        )
        agent = register_and_login(
            agent_client,
            email_service,
            email="agent.multi@example.com",
            name="Agent Multi",
        )

        # Publish an English policy doc to Knowledge Base
        up = admin_client.post(
            "/api/v1/knowledge/documents",
            files={
                "file": (
                    "double_charge_refund.md",
                    b"# Duplicate Payment Policy\n\nDuplicate card charges caused by checkout retries are refunded automatically within 5 business days.\n",
                    "text/markdown",
                )
            },
            data={"title": "Duplicate Payment Policy", "category": "Payments"},
            headers=_headers(admin),
        )
        assert up.status_code == 201
        doc_id = up.json()["document"]["id"]
        assert admin_client.post(
            f"/api/v1/knowledge/documents/{doc_id}/publish",
            headers=_headers(admin),
        ).status_code == 200

        with session_factory() as db:
            chunk = db.scalars(
                select_stmt := __import__("sqlalchemy").select(KnowledgeChunk).where(KnowledgeChunk.document_id == doc_id)
            ).first()
            assert chunk is not None
            chunk_id = chunk.id

        # Ticket submitted in Hindi about a duplicate charge
        hindi_ticket = "मेरा भुगतान कट गया है लेकिन ऑर्डर unpaid दिख रहा है, क्या मुझे duplicate charge refund मिलेगा?"
        created = agent_client.post(
            "/api/v1/triage",
            json={"ticket_text": hindi_ticket, "use_knowledge_base": True},
            headers=_headers(agent),
        )
        assert created.status_code == 200
        ticket_id = created.json()["ticket_id"]

        # Without LLM key, local fallback discloses cross-language RAG limitation honestly or abstains cleanly
        # Note: ticket text has ASCII words ("unpaid", "duplicate charge refund") or Hindi-only -> test Hindi-only ticket abstention!
        hindi_only_ticket = "अंतरिक्ष यान टेलीमेट्री एंटीना की आवृत्ति क्या है?"
        unans = agent_client.post(
            "/api/v1/triage",
            json={"ticket_text": hindi_only_ticket, "use_knowledge_base": True},
            headers=_headers(agent),
        )
        assert unans.status_code == 200
        unans_assist = unans.json()["knowledge_assist"]
        assert unans_assist["insufficient_information"] is True
        assert unans_assist["reply_language"] == "hi"
        assert unans_assist["sources"] == []

        # With configured LLM: supports cross-language query translation + grounded Hindi reply with real source citations
        def _rag_llm_handler(sys_instr: str, user_prompt: str) -> str:
            if "english_query" in sys_instr:
                return json.dumps({"english_query": "duplicate card charges refund automatic 5 business days"})
            if "Requested customer reply language (`answer`): Hindi (hi)" in user_prompt:
                return json.dumps(
                    {
                        "answer": "हमारी नीति के अनुसार, डुप्लिकेट भुगतान शुल्क 5 व्यावसायिक दिनों में स्वतः रिफंड हो जाते हैं। कृपया ऑर्डर संदर्भ के साथ प्रतीक्षा करें।",
                        "grounded": True,
                        "insufficient_information": False,
                        "cited_chunk_ids": [chunk_id],
                        "agent_note": "Grounded in Duplicate Payment Policy; drafted in Hindi.",
                    }
                )
            if "Requested customer reply language (`answer`): Spanish (es)" in user_prompt:
                return json.dumps(
                    {
                        "answer": "Según nuestra política publicada, los cargos duplicados se reembolsan automáticamente en 5 días hábiles.",
                        "grounded": True,
                        "insufficient_information": False,
                        "cited_chunk_ids": [chunk_id],
                        "agent_note": "Grounded reply translated into Spanish as requested by agent.",
                    }
                )
            return json.dumps(
                {
                    "answer": "Hemos recibido su mensaje y nuestro equipo de soporte lo revisará.",
                    "grounded": False,
                    "insufficient_information": False,
                    "cited_chunk_ids": [],
                    "agent_note": "Drafted in Spanish without KB lookup.",
                }
            )

        app.dependency_overrides[get_rag_llm_provider] = lambda: _ScriptedLLMProvider(_rag_llm_handler)

        # Default reply_language -> Hindi (detected customer language)
        hi_rag = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/ai/knowledge-assist",
            json={"use_knowledge_base": True},
            headers=_headers(agent),
        )
        assert hi_rag.status_code == 200
        hi_body = hi_rag.json()
        assert hi_body["grounded"] is True
        assert hi_body["reply_language"] == "hi"
        assert hi_body["reply_language_name"] == "Hindi"
        assert hi_body["sources"][0]["chunk_id"] == chunk_id
        assert "डुप्लिकेट भुगतान" in hi_body["answer"]

        # Agent overrides reply_language -> Spanish (es) with RAG
        es_rag = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/ai/knowledge-assist",
            json={"reply_language": "es", "use_knowledge_base": True},
            headers=_headers(agent),
        )
        assert es_rag.status_code == 200
        assert es_rag.json()["grounded"] is True
        assert es_rag.json()["reply_language"] == "es"
        assert es_rag.json()["sources"][0]["title"] == "Duplicate Payment Policy"
        assert "5 días hábiles" in es_rag.json()["answer"]

        # Agent toggles use_knowledge_base=False -> clean multilingual draft without fake sources
        es_no_rag = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/ai/knowledge-assist",
            json={"reply_language": "es", "use_knowledge_base": False},
            headers=_headers(agent),
        )
        assert es_no_rag.status_code == 200
        assert es_no_rag.json()["grounded"] is False
        assert es_no_rag.json()["sources"] == []

        # Unsupported reply_language -> 422
        bad_reply_lang = agent_client.post(
            f"/api/v1/tickets/{ticket_id}/ai/knowledge-assist",
            json={"reply_language": "klingon", "use_knowledge_base": True},
            headers=_headers(agent),
        )
        assert bad_reply_lang.status_code == 422
