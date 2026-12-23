import asyncio
from datetime import datetime, timezone
import json

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.languages import SupportedLanguage, resolve_supported_language
from app.models.ticket import Ticket
from app.models.user import User
from app.prompts.knowledge_assistant import (
    build_multilingual_reply_prompt,
    build_rag_prompt,
    build_rag_repair_prompt,
)
from app.schemas.knowledge import (
    KnowledgeAssistResponse,
    KnowledgeSourceReference,
    LLMRAGOutput,
)
from app.services.embedding_service import EmbeddingProvider
from app.services.llm_provider import LLMProvider, LLMProviderError
from app.services.ticket_history_service import TicketAccessDeniedError
from app.services.ticket_lifecycle_service import (
    LifecycleTicketNotFoundError,
    can_user_view_ticket,
)
from app.services.translation_service import (
    translate_query_for_rag,
    validate_supported_language,
)
from app.services.triage_service import _strip_json_fences
from app.services.vector_search import (
    RetrievedChunkMatch,
    search_published_knowledge,
)

INSUFFICIENT_KNOWLEDGE_DRAFT = (
    "Thank you for contacting support. We have received your request and a "
    "support specialist is reviewing the details so we can follow up with "
    "accurate guidance."
)

LOCALIZED_SAFE_ACKNOWLEDGEMENTS: dict[str, str] = {
    "en": INSUFFICIENT_KNOWLEDGE_DRAFT,
    "hi": (
        "संपर्क करने के लिए धन्यवाद। हमें आपका अनुरोध प्राप्त हो गया है और हमारे सहायता विशेषज्ञ "
        "विवरण की समीक्षा कर रहे हैं ताकि आपको सही जानकारी दी जा सके।"
    ),
    "bn": (
        "যোগাযোগ করার জন্য ধন্যবাদ। আমরা আপনার অনুরোধটি পেয়েছি এবং আমাদের সাপোর্ট বিশেষজ্ঞরা "
        "সঠিক তথ্য সহ উত্তর দেওয়ার জন্য বিষয়টি পর্যালোচনা করছেন।"
    ),
    "es": (
        "Gracias por contactarnos. Hemos recibido su solicitud y un especialista de soporte "
        "está revisando los detalles para responderle con información precisa."
    ),
    "fr": (
        "Merci de nous avoir contactés. Nous avons bien reçu votre demande et un spécialiste "
        "du support examine actuellement les détails afin de vous répondre avec précision."
    ),
    "de": (
        "Vielen Dank für Ihre Nachricht. Wir haben Ihre Anfrage erhalten und ein Support-Spezialist "
        "prüft derzeit die Details, um Ihnen eine genaue Rückmeldung zu geben."
    ),
}

INSUFFICIENT_KNOWLEDGE_NOTE = (
    "No sufficiently relevant knowledge source was found. Review the ticket "
    "manually or confirm the correct guidance with an Admin before replying."
)


def localized_safe_acknowledgement(language_code: str | None) -> str:
    """Return a cautious non-policy acknowledgement draft in a supported language."""
    if language_code and language_code in LOCALIZED_SAFE_ACKNOWLEDGEMENTS:
        return LOCALIZED_SAFE_ACKNOWLEDGEMENTS[language_code]
    return INSUFFICIENT_KNOWLEDGE_DRAFT


def _resolve_target_reply_language(
    *,
    requested_reply_language: str | None,
    detected_language_code: str | None,
) -> SupportedLanguage:
    if requested_reply_language and requested_reply_language.strip():
        return validate_supported_language(requested_reply_language, "reply_language")
    detected = resolve_supported_language(detected_language_code)
    if detected is not None:
        return detected
    english = resolve_supported_language("en")
    assert english is not None
    return english


def _to_source_ref(match: RetrievedChunkMatch) -> KnowledgeSourceReference:
    return KnowledgeSourceReference(
        document_id=match.document_id,
        title=match.title,
        category=match.category,
        chunk_id=match.chunk_id,
        page_number=match.page_number,
        section_title=match.section_title,
        document_version=match.document_version,
        content_fingerprint=match.content_fingerprint,
        retrieval_rank=match.retrieval_rank,
        excerpt=match.excerpt,
        score=match.score,
    )


def _parse_rag_json(raw_text: str) -> LLMRAGOutput:
    cleaned = _strip_json_fences(raw_text)
    payload = json.loads(cleaned)
    if not isinstance(payload, dict):
        raise ValueError("RAG response JSON must be an object.")
    return LLMRAGOutput.model_validate(payload)


def _build_deterministic_grounded_fallback(
    chunks: list[RetrievedChunkMatch],
    *,
    reason_note: str,
    reply_language: SupportedLanguage,
) -> tuple[str, list[KnowledgeSourceReference], str]:
    """Compose a transparent, excerpt-grounded reply draft without inventing any policy."""
    top_chunks = chunks[:2]
    excerpt_lines = []
    for item in top_chunks:
        location = (
            f" (page {item.page_number})"
            if item.page_number is not None
            else (f" ({item.section_title})" if item.section_title else "")
        )
        excerpt_lines.append(f"- According to {item.title}{location}: {item.excerpt}")

    if reply_language.code != "en":
        intro = localized_safe_acknowledgement(reply_language.code)
        draft = (
            f"{intro}\n\n"
            f"[Reference excerpts in Knowledge Base for agent translation into {reply_language.name}]:\n"
            + "\n".join(excerpt_lines)
        )
        full_note = (
            f"{reason_note} Reply language set to {reply_language.name}, but live LLM "
            "translation is unavailable; review and translate the cited policy excerpts before sending."
        )
        return draft, [_to_source_ref(item) for item in top_chunks], full_note

    draft = (
        "Hello,\n\n"
        "Thank you for reaching out to support. Based on our published support documentation:\n\n"
        + "\n".join(excerpt_lines)
        + "\n\nPlease let us know if you need any further clarification, and our team will assist.\n\n"
        "Best regards,\nSupport Team"
    )
    return draft, [_to_source_ref(item) for item in top_chunks], reason_note


async def generate_knowledge_assisted_reply(
    db: Session,
    *,
    ticket_text: str,
    ticket_topic: str | None = None,
    ticket_id: str | None = None,
    reply_language: str | None = None,
    detected_language_code: str | None = None,
    use_knowledge_base: bool = True,
    settings: Settings,
    llm_provider: LLMProvider | None,
    embedding_provider: EmbeddingProvider,
) -> KnowledgeAssistResponse:
    """Retrieve approved knowledge chunks and generate a strictly source-grounded reply draft."""
    target_lang = _resolve_target_reply_language(
        requested_reply_language=reply_language,
        detected_language_code=detected_language_code,
    )

    if not use_knowledge_base:
        if llm_provider is None:
            return KnowledgeAssistResponse(
                ticket_id=ticket_id,
                answer=localized_safe_acknowledgement(target_lang.code),
                grounded=False,
                insufficient_information=False,
                sources=[],
                agent_note=(
                    f"Drafted safe acknowledgement in {target_lang.name} without Knowledge Base "
                    "lookup (deterministic fallback mode). Review and tailor before sending."
                ),
                provider="deterministic_fallback",
                used_fallback=True,
                embedding_provider=embedding_provider.provider_name,
                reply_language=target_lang.code,
                reply_language_name=target_lang.name,
            )

        sys_instr, user_prompt = build_multilingual_reply_prompt(
            ticket_text=ticket_text,
            ticket_topic=ticket_topic,
            reply_language_code=target_lang.code,
            reply_language_name=target_lang.name,
        )
        try:
            raw = await llm_provider.generate_json(sys_instr, user_prompt)
            parsed = _parse_rag_json(raw)
            return KnowledgeAssistResponse(
                ticket_id=ticket_id,
                answer=parsed.answer.strip() or localized_safe_acknowledgement(target_lang.code),
                grounded=False,
                insufficient_information=False,
                sources=[],
                agent_note=parsed.agent_note
                or f"Drafted in {target_lang.name} without Knowledge Base lookup. Human review required.",
                provider=llm_provider.provider_name,
                used_fallback=False,
                embedding_provider=embedding_provider.provider_name,
                reply_language=target_lang.code,
                reply_language_name=target_lang.name,
            )
        except (LLMProviderError, ValueError, json.JSONDecodeError, ValidationError) as exc:
            from app.services.ai_audit_service import classify_safe_provider_error

            resp = KnowledgeAssistResponse(
                ticket_id=ticket_id,
                answer=localized_safe_acknowledgement(target_lang.code),
                grounded=False,
                insufficient_information=False,
                sources=[],
                agent_note=(
                    f"External LLM failed; returning safe {target_lang.name} acknowledgement. "
                    "Human review required."
                ),
                provider="deterministic_fallback",
                used_fallback=True,
                embedding_provider=embedding_provider.provider_name,
                reply_language=target_lang.code,
                reply_language_name=target_lang.name,
            )
            resp._failure_code = classify_safe_provider_error(exc)
            return resp

    retrieval_query = ticket_text.strip()
    cross_language_note: str | None = None
    is_non_english = bool(
        detected_language_code and detected_language_code.strip().lower() != "en"
    )

    retrieved = await search_published_knowledge(
        db,
        query_text=retrieval_query,
        settings=settings,
        embedding_provider=embedding_provider,
    )

    # Cross-language retrieval aid: if non-English query returned no hits (or local lexical mode),
    # translate search query via configured LLM without modifying stored ticket_text.
    if not retrieved and is_non_english:
        if llm_provider is not None:
            translated_q = await translate_query_for_rag(
                ticket_text=retrieval_query,
                llm_provider=llm_provider,
            )
            if translated_q:
                retrieved = await search_published_knowledge(
                    db,
                    query_text=translated_q,
                    settings=settings,
                    embedding_provider=embedding_provider,
                )
                if retrieved:
                    cross_language_note = (
                        "Retrieved Knowledge Base sources using an English search query derived "
                        "from the non-English ticket while keeping original ticket text unchanged."
                    )
        elif embedding_provider.provider_name == "local_lexical_fallback":
            cross_language_note = (
                "Cross-language Knowledge Base retrieval with local lexical fallback cannot match "
                "non-English scripts against English documents without an active LLM or multilingual "
                "embedding key. Translate the ticket or search manually in Knowledge Base."
            )

    if not retrieved:
        return KnowledgeAssistResponse(
            ticket_id=ticket_id,
            answer=localized_safe_acknowledgement(target_lang.code),
            grounded=False,
            insufficient_information=True,
            sources=[],
            agent_note=(
                f"{INSUFFICIENT_KNOWLEDGE_NOTE}"
                + (f" ({cross_language_note})" if cross_language_note else "")
            ),
            provider=llm_provider.provider_name if llm_provider else "deterministic_fallback",
            used_fallback=llm_provider is None,
            embedding_provider=embedding_provider.provider_name,
            reply_language=target_lang.code,
            reply_language_name=target_lang.name,
            cross_language_note=cross_language_note,
        )

    if llm_provider is None:
        draft, refs, note = _build_deterministic_grounded_fallback(
            retrieved,
            reason_note=(
                "Generated using retrieved Knowledge Base excerpts in demo fallback mode "
                "(no external LLM API key configured). Review and tailor before sending."
            ),
            reply_language=target_lang,
        )
        return KnowledgeAssistResponse(
            ticket_id=ticket_id,
            answer=draft,
            grounded=True,
            insufficient_information=False,
            sources=refs,
            agent_note=note,
            provider="deterministic_fallback",
            used_fallback=True,
            embedding_provider=embedding_provider.provider_name,
            reply_language=target_lang.code,
            reply_language_name=target_lang.name,
            cross_language_note=cross_language_note,
        )

    sys_instr, user_prompt = build_rag_prompt(
        ticket_text=ticket_text,
        ticket_topic=ticket_topic,
        chunks=retrieved,
        reply_language_code=target_lang.code,
        reply_language_name=target_lang.name,
    )

    parsed: LLMRAGOutput | None = None
    try:
        raw_output = await llm_provider.generate_json(sys_instr, user_prompt)
        try:
            parsed = _parse_rag_json(raw_output)
        except (ValueError, json.JSONDecodeError, ValidationError) as exc:
            repair_sys, repair_user = build_rag_repair_prompt(
                previous_output=raw_output,
                validation_error=str(exc),
            )
            repaired_raw = await llm_provider.generate_json(repair_sys, repair_user)
            parsed = _parse_rag_json(repaired_raw)
    except (LLMProviderError, ValueError, json.JSONDecodeError, ValidationError) as exc:
        from app.services.ai_audit_service import classify_safe_provider_error

        draft, refs, note = _build_deterministic_grounded_fallback(
            retrieved,
            reason_note=(
                "External LLM provider failed or returned invalid output; "
                "showing excerpt-grounded fallback draft from retrieved sources."
            ),
            reply_language=target_lang,
        )
        resp = KnowledgeAssistResponse(
            ticket_id=ticket_id,
            answer=draft,
            grounded=True,
            insufficient_information=False,
            sources=refs,
            agent_note=note,
            provider="deterministic_fallback",
            used_fallback=True,
            embedding_provider=embedding_provider.provider_name,
            reply_language=target_lang.code,
            reply_language_name=target_lang.name,
            cross_language_note=cross_language_note,
        )
        resp._failure_code = classify_safe_provider_error(exc)
        return resp

    if parsed.insufficient_information or not parsed.grounded:
        return KnowledgeAssistResponse(
            ticket_id=ticket_id,
            answer=parsed.answer.strip() or localized_safe_acknowledgement(target_lang.code),
            grounded=False,
            insufficient_information=True,
            sources=[],
            agent_note=parsed.agent_note or INSUFFICIENT_KNOWLEDGE_NOTE,
            provider=llm_provider.provider_name,
            used_fallback=False,
            embedding_provider=embedding_provider.provider_name,
            reply_language=target_lang.code,
            reply_language_name=target_lang.name,
            cross_language_note=cross_language_note,
        )

    # Strictly validate cited chunk IDs against retrieved chunks to prevent hallucinated citations
    by_chunk_id = {match.chunk_id: match for match in retrieved}
    valid_citations: list[KnowledgeSourceReference] = []
    seen_ids: set[str] = set()
    for cid in parsed.cited_chunk_ids:
        if cid in by_chunk_id and cid not in seen_ids:
            seen_ids.add(cid)
            valid_citations.append(_to_source_ref(by_chunk_id[cid]))

    if not valid_citations:
        return KnowledgeAssistResponse(
            ticket_id=ticket_id,
            answer=localized_safe_acknowledgement(target_lang.code),
            grounded=False,
            insufficient_information=True,
            sources=[],
            agent_note=(
                "Model output did not cite valid retrieved Knowledge Base sources. "
                + INSUFFICIENT_KNOWLEDGE_NOTE
            ),
            provider=llm_provider.provider_name,
            used_fallback=False,
            embedding_provider=embedding_provider.provider_name,
            reply_language=target_lang.code,
            reply_language_name=target_lang.name,
            cross_language_note=cross_language_note,
        )

    return KnowledgeAssistResponse(
        ticket_id=ticket_id,
        answer=parsed.answer.strip(),
        grounded=True,
        insufficient_information=False,
        sources=valid_citations,
        agent_note=parsed.agent_note,
        provider=llm_provider.provider_name,
        used_fallback=False,
        embedding_provider=embedding_provider.provider_name,
        reply_language=target_lang.code,
        reply_language_name=target_lang.name,
        cross_language_note=cross_language_note,
    )


async def assist_existing_ticket_with_knowledge(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
    settings: Settings,
    llm_provider: LLMProvider | None,
    embedding_provider: EmbeddingProvider,
    reply_language: str | None = None,
    use_knowledge_base: bool = True,
) -> KnowledgeAssistResponse:
    """Enforce ticket permissions and run Knowledge Base RAG assistance for a stored ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError(
            "You do not have permission to access this ticket."
        )

    from app.schemas.audit import AIGenerationOutputType, AIGenerationStatus
    from app.services.ai_audit_service import (
        complete_ai_generation,
        fail_ai_generation,
        record_completed_ai_generation,
        start_ai_generation,
    )
    from app.services.ai_output_service import record_reply_draft_snapshot

    prompt_ver = "rag-v1" if use_knowledge_base else "multilingual-reply-v1"
    attempted_provider = (
        llm_provider.provider_name if llm_provider is not None else "deterministic_fallback"
    )
    attempted_model = (
        getattr(llm_provider, "_model", None)
        if llm_provider is not None
        else "deterministic_fallback"
    )
    started_at = datetime.now(timezone.utc)
    gen_id, started_at = start_ai_generation(
        db,
        ticket_id=ticket.id,
        initiated_by_user_id=current_user.id,
        output_type=AIGenerationOutputType.REPLY_DRAFT,
        provider=attempted_provider,
        model_name=attempted_model,
        template_version=prompt_ver,
        input_language=ticket.detected_language_code,
        rag_enabled=use_knowledge_base,
        started_at=started_at,
    )

    try:
        result = await generate_knowledge_assisted_reply(
            db,
            ticket_text=ticket.ticket_text,
            ticket_topic=ticket.topic,
            ticket_id=ticket.id,
            reply_language=reply_language,
            detected_language_code=ticket.detected_language_code,
            use_knowledge_base=use_knowledge_base,
            settings=settings,
            llm_provider=llm_provider,
            embedding_provider=embedding_provider,
        )
    except asyncio.CancelledError:
        fail_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            safe_error_code="GENERATION_CANCELLED",
            status=AIGenerationStatus.CANCELLED,
        )
        raise
    except Exception:
        fail_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            safe_error_code="RAG_EXECUTION_ERROR",
            status=AIGenerationStatus.FAILED,
        )
        raise

    completed_at = datetime.now(timezone.utc)
    model_name = (
        getattr(llm_provider, "_model", None)
        if llm_provider is not None and not result.used_fallback
        else "deterministic_fallback"
    )
    snapshot = record_reply_draft_snapshot(
        db,
        ticket=ticket,
        draft_content=result.answer,
        language_code=result.reply_language or ticket.detected_language_code,
        provider=result.provider,
        model_name=model_name,
        used_fallback=result.used_fallback,
        grounded=result.grounded,
        sources=result.sources,
        created_by_user_id=current_user.id,
        prompt_version=prompt_ver,
    )

    failure_code = getattr(result, "_failure_code", None)
    translation_applied = bool(
        result.reply_language
        and ticket.detected_language_code
        and result.reply_language != ticket.detected_language_code
    )
    if failure_code and llm_provider is not None:
        fail_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            safe_error_code=failure_code,
            status=AIGenerationStatus.FAILED,
            completed_at=completed_at,
        )
        record_completed_ai_generation(
            db,
            ticket_id=ticket.id,
            initiated_by_user_id=current_user.id,
            output_type=AIGenerationOutputType.REPLY_DRAFT,
            status=AIGenerationStatus.SUCCEEDED,
            provider=result.provider,
            model_name=model_name,
            template_version=prompt_ver,
            input_language=ticket.detected_language_code,
            output_language=result.reply_language or ticket.detected_language_code,
            translation_applied=translation_applied,
            rag_enabled=use_knowledge_base,
            used_fallback=True,
            ai_output_id=snapshot.id,
            started_at=started_at,
            completed_at=completed_at,
            evidence_summary=result.agent_note,
            sources=result.sources,
        )
    else:
        complete_ai_generation(
            db,
            generation_id=gen_id,
            started_at=started_at,
            completed_at=completed_at,
            ai_output_id=snapshot.id,
            provider=result.provider,
            model_name=model_name,
            used_fallback=result.used_fallback,
            output_language=result.reply_language or ticket.detected_language_code,
            translation_applied=translation_applied,
            rag_enabled=use_knowledge_base,
            sources=result.sources,
            evidence_summary=result.agent_note,
        )
    return result.model_copy(update={"ai_output_id": snapshot.id})
