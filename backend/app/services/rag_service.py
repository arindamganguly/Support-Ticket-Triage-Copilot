import json

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.ticket import Ticket
from app.models.user import User
from app.prompts.knowledge_assistant import (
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

INSUFFICIENT_KNOWLEDGE_NOTE = (
    "No sufficiently relevant knowledge source was found. Review the ticket "
    "manually or confirm the correct guidance with an Admin before replying."
)


def _to_source_ref(match: RetrievedChunkMatch) -> KnowledgeSourceReference:
    return KnowledgeSourceReference(
        document_id=match.document_id,
        title=match.title,
        category=match.category,
        chunk_id=match.chunk_id,
        page_number=match.page_number,
        section_title=match.section_title,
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
    settings: Settings,
    llm_provider: LLMProvider | None,
    embedding_provider: EmbeddingProvider,
) -> KnowledgeAssistResponse:
    """Retrieve approved knowledge chunks and generate a strictly source-grounded reply draft."""
    retrieval_query = ticket_text.strip()

    retrieved = await search_published_knowledge(
        db,
        query_text=retrieval_query,
        settings=settings,
        embedding_provider=embedding_provider,
    )

    if not retrieved:
        return KnowledgeAssistResponse(
            ticket_id=ticket_id,
            answer=INSUFFICIENT_KNOWLEDGE_DRAFT,
            grounded=False,
            insufficient_information=True,
            sources=[],
            agent_note=INSUFFICIENT_KNOWLEDGE_NOTE,
            provider=llm_provider.provider_name if llm_provider else "deterministic_fallback",
            used_fallback=llm_provider is None,
            embedding_provider=embedding_provider.provider_name,
        )

    if llm_provider is None:
        draft, refs, note = _build_deterministic_grounded_fallback(
            retrieved,
            reason_note=(
                "Generated using retrieved Knowledge Base excerpts in demo fallback mode "
                "(no external LLM API key configured). Review and tailor before sending."
            ),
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
        )

    sys_instr, user_prompt = build_rag_prompt(
        ticket_text=ticket_text,
        ticket_topic=ticket_topic,
        chunks=retrieved,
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
    except (LLMProviderError, ValueError, json.JSONDecodeError, ValidationError):
        draft, refs, note = _build_deterministic_grounded_fallback(
            retrieved,
            reason_note=(
                "External LLM provider failed or returned invalid output; "
                "showing excerpt-grounded fallback draft from retrieved sources."
            ),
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
        )

    if parsed.insufficient_information or not parsed.grounded:
        return KnowledgeAssistResponse(
            ticket_id=ticket_id,
            answer=parsed.answer.strip() or INSUFFICIENT_KNOWLEDGE_DRAFT,
            grounded=False,
            insufficient_information=True,
            sources=[],
            agent_note=parsed.agent_note or INSUFFICIENT_KNOWLEDGE_NOTE,
            provider=llm_provider.provider_name,
            used_fallback=False,
            embedding_provider=embedding_provider.provider_name,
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
            answer=INSUFFICIENT_KNOWLEDGE_DRAFT,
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
    )


async def assist_existing_ticket_with_knowledge(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
    settings: Settings,
    llm_provider: LLMProvider | None,
    embedding_provider: EmbeddingProvider,
) -> KnowledgeAssistResponse:
    """Enforce ticket permissions and run Knowledge Base RAG assistance for a stored ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")

    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError(
            "You do not have permission to access this ticket."
        )

    return await generate_knowledge_assisted_reply(
        db,
        ticket_text=ticket.ticket_text,
        ticket_topic=ticket.topic,
        ticket_id=ticket.id,
        settings=settings,
        llm_provider=llm_provider,
        embedding_provider=embedding_provider,
    )
