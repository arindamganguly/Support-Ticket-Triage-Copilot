from datetime import datetime, timezone
import json
import logging
import math
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.ai_generation import AIGeneration
from app.models.ai_generation_source import AIGenerationSource
from app.models.ai_output import AIOutput
from app.models.ai_output_review import AIOutputReview
from app.models.knowledge_document import KnowledgeDocument
from app.models.ticket import Ticket
from app.models.ticket_assignment_history import TicketAssignmentHistory
from app.models.ticket_audit_event import TicketAuditEvent
from app.models.ticket_sla_event import TicketSLAEvent
from app.models.ticket_status_history import TicketStatusHistory
from app.models.user import User
from app.schemas.audit import (
    ActivityCategoryFilter,
    AIGenerationItem,
    AIGenerationOutputType,
    AIGenerationSourceItem,
    AIGenerationSourcesResponse,
    AIGenerationStatus,
    LinkedReviewSummary,
    TicketActivityItem,
    TicketActivityResponse,
    TicketAIGenerationsResponse,
)
from app.schemas.auth import UserRole
from app.schemas.feedback import (
    CorrectnessAssessment,
    QualityDecision,
    ReviewType,
    UsageOutcome,
)
from app.schemas.knowledge import KnowledgeSourceReference
from app.services.llm_provider import (
    LLMProviderError,
    ProviderConfigError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from app.services.ticket_history_service import (
    TicketAccessDeniedError,
    _ensure_utc,
    _ensure_utc_optional,
)
from app.services.ticket_lifecycle_service import (
    LifecycleTicketNotFoundError,
    can_user_view_ticket,
)

logger = logging.getLogger("app.audit")

_STATUS_LABELS: dict[str, str] = {
    "open": "Open",
    "in_progress": "In Progress",
    "waiting_for_customer": "Waiting for Customer",
    "resolved": "Resolved",
    "closed": "Closed",
}

_AI_REVIEW_AUDIT_EVENT_TYPES = {
    "AI_USAGE_REVIEWED",
    "AI_TRIAGE_REVIEWED",
    "AI_HUMAN_QUALITY_REVIEWED",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _compute_duration_ms(started_at: datetime, completed_at: datetime) -> int:
    start = _ensure_utc(started_at)
    end = _ensure_utc(completed_at)
    return max(0, int((end - start).total_seconds() * 1000))


def classify_safe_provider_error(exc_or_reason: Exception | str | None) -> str:
    """Map an exception instance or fallback reason string to a constant safe error code."""
    if isinstance(exc_or_reason, ProviderTimeoutError):
        return "PROVIDER_TIMEOUT"
    if isinstance(exc_or_reason, ProviderRateLimitError):
        return "PROVIDER_RATE_LIMIT"
    if isinstance(exc_or_reason, ProviderConfigError):
        return "PROVIDER_CONFIG_ERROR"
    if isinstance(exc_or_reason, LLMProviderError):
        return "PROVIDER_RESPONSE_ERROR"
    if isinstance(exc_or_reason, Exception):
        return "EXECUTION_ERROR"

    text = (exc_or_reason or "").lower()
    if "timed out" in text or "timeout" in text:
        return "PROVIDER_TIMEOUT"
    if "rate limit" in text:
        return "PROVIDER_RATE_LIMIT"
    if "credential" in text or "rejected" in text:
        return "PROVIDER_CONFIG_ERROR"
    if "schema validation" in text or "invalid" in text:
        return "SCHEMA_VALIDATION_ERROR"
    if "no valid llm api key" in text or "unconfigured" in text:
        return "PROVIDER_UNCONFIGURED"
    if "failed" in text:
        return "PROVIDER_RESPONSE_ERROR"
    return "EXECUTION_ERROR"


def _persist_generation_sources(
    db: Session,
    *,
    generation_id: str,
    sources: list[KnowledgeSourceReference] | None,
    created_at: datetime,
) -> None:
    if not sources:
        return
    doc_ids = {s.document_id for s in sources if s.document_id}
    existing_doc_ids: set[str] = set()
    if doc_ids:
        existing_doc_ids = set(
            db.scalars(
                select(KnowledgeDocument.id).where(KnowledgeDocument.id.in_(doc_ids))
            ).all()
        )
    for idx, src in enumerate(sources, start=1):
        rank = src.retrieval_rank if src.retrieval_rank is not None else idx
        safe_doc_id = src.document_id if src.document_id in existing_doc_ids else None
        db.add(
            AIGenerationSource(
                id=str(uuid.uuid4()),
                generation_id=generation_id,
                knowledge_document_id=safe_doc_id,
                document_version=src.document_version,
                content_fingerprint=src.content_fingerprint,
                chunk_id=src.chunk_id,
                source_title_snapshot=src.title[:200],
                source_section=src.section_title[:255] if src.section_title else None,
                page_number=src.page_number,
                retrieval_rank=rank,
                retrieval_score=src.score,
                created_at=created_at,
            )
        )


def start_ai_generation(
    db: Session,
    *,
    ticket_id: str,
    initiated_by_user_id: str | None,
    output_type: AIGenerationOutputType,
    provider: str,
    model_name: str | None = None,
    model_version: str | None = None,
    template_version: str | None = None,
    input_language: str | None = None,
    output_language: str | None = None,
    translation_applied: bool | None = None,
    rag_enabled: bool | None = None,
    started_at: datetime | None = None,
) -> tuple[str | None, datetime]:
    """Start a STARTED generation audit row safely without breaking primary execution on audit DB errors."""
    now = _ensure_utc(started_at) if started_at else _utc_now()
    gen_id = str(uuid.uuid4())
    try:
        record = AIGeneration(
            id=gen_id,
            ticket_id=ticket_id,
            initiated_by_user_id=initiated_by_user_id,
            ai_output_id=None,
            output_type=output_type.value,
            provider=provider[:64],
            model_name=model_name[:128] if model_name else None,
            model_version=model_version[:64] if model_version else None,
            template_version=template_version[:32] if template_version else None,
            input_language=input_language[:16] if input_language else None,
            output_language=output_language[:16] if output_language else None,
            translation_applied=translation_applied,
            rag_enabled=rag_enabled,
            used_fallback=False,
            status=AIGenerationStatus.STARTED.value,
            started_at=now,
        )
        db.add(record)
        db.commit()
        return gen_id, now
    except SQLAlchemyError as exc:
        logger.warning("Failed to persist STARTED ai_generation record: %s", type(exc).__name__)
        try:
            db.rollback()
        except SQLAlchemyError:
            pass
        return None, now


def complete_ai_generation(
    db: Session,
    *,
    generation_id: str | None,
    started_at: datetime,
    ai_output_id: str | None = None,
    provider: str | None = None,
    model_name: str | None = None,
    used_fallback: bool | None = None,
    output_language: str | None = None,
    translation_applied: bool | None = None,
    rag_enabled: bool | None = None,
    sources: list[KnowledgeSourceReference] | None = None,
    safe_error_code: str | None = None,
    evidence_summary: str | None = None,
    completed_at: datetime | None = None,
) -> None:
    """Finalize a STARTED generation as SUCCEEDED with actual duration and retrieved sources."""
    if not generation_id:
        return
    done_at = _ensure_utc(completed_at) if completed_at else _utc_now()
    try:
        record = db.get(AIGeneration, generation_id)
        if record is None:
            return
        record.status = AIGenerationStatus.SUCCEEDED.value
        record.completed_at = done_at
        record.duration_ms = _compute_duration_ms(started_at, done_at)
        if ai_output_id is not None:
            record.ai_output_id = ai_output_id
        if provider is not None:
            record.provider = provider[:64]
        if model_name is not None:
            record.model_name = model_name[:128]
        if used_fallback is not None:
            record.used_fallback = used_fallback
        if output_language is not None:
            record.output_language = output_language[:16]
        if translation_applied is not None:
            record.translation_applied = translation_applied
        if rag_enabled is not None:
            record.rag_enabled = rag_enabled
        if safe_error_code is not None:
            record.safe_error_code = safe_error_code[:64]
        if evidence_summary is not None:
            record.evidence_summary = evidence_summary[:500]
        _persist_generation_sources(
            db,
            generation_id=record.id,
            sources=sources,
            created_at=done_at,
        )
        db.commit()
    except SQLAlchemyError as exc:
        logger.warning("Failed to finalize SUCCEEDED ai_generation record: %s", type(exc).__name__)
        try:
            db.rollback()
        except SQLAlchemyError:
            pass


def fail_ai_generation(
    db: Session,
    *,
    generation_id: str | None,
    started_at: datetime,
    safe_error_code: str,
    status: AIGenerationStatus = AIGenerationStatus.FAILED,
    completed_at: datetime | None = None,
) -> None:
    """Mark a STARTED generation FAILED or CANCELLED cleanly so no row stays stuck in STARTED."""
    if not generation_id:
        return
    done_at = _ensure_utc(completed_at) if completed_at else _utc_now()
    try:
        record = db.get(AIGeneration, generation_id)
        if record is None:
            return
        record.status = status.value
        record.completed_at = done_at
        record.duration_ms = _compute_duration_ms(started_at, done_at)
        record.safe_error_code = safe_error_code[:64]
        db.commit()
    except SQLAlchemyError as exc:
        logger.warning("Failed to finalize FAILED/CANCELLED ai_generation record: %s", type(exc).__name__)
        try:
            db.rollback()
        except SQLAlchemyError:
            pass


def record_completed_ai_generation(
    db: Session,
    *,
    ticket_id: str,
    initiated_by_user_id: str | None,
    output_type: AIGenerationOutputType,
    status: AIGenerationStatus,
    provider: str,
    started_at: datetime,
    completed_at: datetime,
    ai_output_id: str | None = None,
    model_name: str | None = None,
    model_version: str | None = None,
    template_version: str | None = None,
    input_language: str | None = None,
    output_language: str | None = None,
    translation_applied: bool | None = None,
    rag_enabled: bool | None = None,
    used_fallback: bool = False,
    safe_error_code: str | None = None,
    evidence_summary: str | None = None,
    sources: list[KnowledgeSourceReference] | None = None,
) -> str | None:
    """Insert a complete generation audit record + sources safely without failing primary flows."""
    gen_id = str(uuid.uuid4())
    start_utc = _ensure_utc(started_at)
    end_utc = _ensure_utc(completed_at)
    try:
        record = AIGeneration(
            id=gen_id,
            ticket_id=ticket_id,
            initiated_by_user_id=initiated_by_user_id,
            ai_output_id=ai_output_id,
            output_type=output_type.value,
            provider=provider[:64],
            model_name=model_name[:128] if model_name else None,
            model_version=model_version[:64] if model_version else None,
            template_version=template_version[:32] if template_version else None,
            input_language=input_language[:16] if input_language else None,
            output_language=output_language[:16] if output_language else None,
            translation_applied=translation_applied,
            rag_enabled=rag_enabled,
            used_fallback=used_fallback,
            status=status.value,
            started_at=start_utc,
            completed_at=end_utc,
            duration_ms=_compute_duration_ms(start_utc, end_utc),
            safe_error_code=safe_error_code[:64] if safe_error_code else None,
            evidence_summary=evidence_summary[:500] if evidence_summary else None,
        )
        db.add(record)
        _persist_generation_sources(
            db,
            generation_id=gen_id,
            sources=sources,
            created_at=end_utc,
        )
        db.commit()
        return gen_id
    except SQLAlchemyError as exc:
        logger.warning("AI audit record persistence skipped: %s", type(exc).__name__)
        try:
            db.rollback()
        except SQLAlchemyError:
            pass
        return None


def ensure_ticket_ai_generations_exist(db: Session, ticket: Ticket) -> None:
    """Ensure pre-existing AIOutput rows (e.g., seeded in tests) have linked AIGeneration rows."""
    outputs = db.scalars(
        select(AIOutput).where(AIOutput.ticket_id == ticket.id)
    ).all()
    if not outputs:
        return

    existing_output_ids = set(
        db.scalars(
            select(AIGeneration.ai_output_id).where(
                AIGeneration.ticket_id == ticket.id,
                AIGeneration.ai_output_id.is_not(None),
            )
        ).all()
    )
    missing = [o for o in outputs if o.id not in existing_output_ids]
    if not missing:
        return

    for out in missing:
        gen_id = str(uuid.uuid4())
        rag_enabled: bool | None = True if out.grounded else None
        db.add(
            AIGeneration(
                id=gen_id,
                ticket_id=ticket.id,
                initiated_by_user_id=out.created_by_user_id or ticket.user_id,
                ai_output_id=out.id,
                output_type=out.output_type,
                provider=out.provider,
                model_name=out.model_name,
                template_version=out.prompt_version,
                output_language=out.language_code,
                rag_enabled=rag_enabled,
                used_fallback=out.used_fallback,
                status=AIGenerationStatus.SUCCEEDED.value,
                started_at=out.created_at,
                completed_at=out.created_at,
                duration_ms=None,
            )
        )
        if out.sources_json:
            try:
                parsed = json.loads(out.sources_json)
            except (ValueError, TypeError):
                parsed = []
            if isinstance(parsed, list):
                doc_ids = {
                    str(item["document_id"])
                    for item in parsed
                    if isinstance(item, dict) and item.get("document_id")
                }
                existing_docs = (
                    set(
                        db.scalars(
                            select(KnowledgeDocument.id).where(
                                KnowledgeDocument.id.in_(doc_ids)
                            )
                        ).all()
                    )
                    if doc_ids
                    else set()
                )
                for idx, item in enumerate(parsed, start=1):
                    if not isinstance(item, dict):
                        continue
                    raw_doc_id = item.get("document_id")
                    db.add(
                        AIGenerationSource(
                            id=str(uuid.uuid4()),
                            generation_id=gen_id,
                            knowledge_document_id=(
                                str(raw_doc_id)
                                if raw_doc_id and str(raw_doc_id) in existing_docs
                                else None
                            ),
                            document_version=item.get("document_version"),
                            content_fingerprint=item.get("content_fingerprint"),
                            chunk_id=(
                                str(item["chunk_id"]) if item.get("chunk_id") else None
                            ),
                            source_title_snapshot=str(item.get("title") or "Document")[:200],
                            source_section=(
                                str(item["section_title"])[:255]
                                if item.get("section_title")
                                else None
                            ),
                            page_number=item.get("page_number"),
                            retrieval_rank=item.get("retrieval_rank") or idx,
                            retrieval_score=item.get("retrieval_score")
                            if item.get("retrieval_score") is not None
                            else item.get("score"),
                            created_at=out.created_at,
                        )
                    )
    db.commit()


def _resolve_grounding_status(
    gen: AIGeneration,
    sources_count: int,
) -> str:
    if gen.output_type != AIGenerationOutputType.REPLY_DRAFT.value:
        return "not_applicable"
    if gen.rag_enabled is False:
        return "retrieval_not_used"
    if sources_count > 0:
        return "sources_retrieved"
    if gen.rag_enabled is True:
        return "no_sources_retrieved"
    return "not_available"


def _to_source_item(
    src: AIGenerationSource,
    *,
    doc: KnowledgeDocument | None,
    current_user: User,
) -> AIGenerationSourceItem:
    is_admin = current_user.role == UserRole.ADMIN.value
    content_available = False
    doc_status: str | None = None
    if doc is not None:
        doc_status = doc.status
        permitted = is_admin or doc.status == "PUBLISHED"
        version_matches = (
            src.document_version is None
            or doc.published_version == src.document_version
            or doc.version == src.document_version
        )
        content_available = permitted and version_matches

    return AIGenerationSourceItem(
        id=src.id,
        generation_id=src.generation_id,
        knowledge_document_id=src.knowledge_document_id,
        document_version=src.document_version,
        content_fingerprint=src.content_fingerprint,
        chunk_id=src.chunk_id,
        source_title_snapshot=src.source_title_snapshot,
        source_section=src.source_section,
        page_number=src.page_number,
        retrieval_rank=src.retrieval_rank,
        retrieval_score=src.retrieval_score,
        content_available=content_available,
        document_status=doc_status if (is_admin or (doc and doc.status == "PUBLISHED")) else None,
        created_at=_ensure_utc(src.created_at),
    )


def _build_review_summary(reviews: list[AIOutputReview]) -> LinkedReviewSummary:
    usage = [r for r in reviews if r.review_type == ReviewType.AGENT_USAGE.value]
    triage = [r for r in reviews if r.review_type == ReviewType.TRIAGE_REVIEW.value]
    quality = [r for r in reviews if r.review_type == ReviewType.HUMAN_QUALITY_REVIEW.value]

    usage.sort(key=lambda r: _ensure_utc(r.updated_at))
    triage.sort(key=lambda r: _ensure_utc(r.updated_at))
    quality.sort(key=lambda r: _ensure_utc(r.updated_at))

    latest_usage = usage[-1] if usage else None
    latest_triage = triage[-1] if triage else None
    latest_quality = quality[-1] if quality else None

    return LinkedReviewSummary(
        usage_review_count=len(usage),
        latest_usage_outcome=(
            UsageOutcome(latest_usage.usage_outcome)
            if latest_usage and latest_usage.usage_outcome
            else None
        ),
        latest_usefulness_rating=latest_usage.usefulness_rating if latest_usage else None,
        triage_review_count=len(triage),
        latest_category_correct=(
            CorrectnessAssessment(latest_triage.category_correct)
            if latest_triage and latest_triage.category_correct
            else None
        ),
        latest_urgency_correct=(
            CorrectnessAssessment(latest_triage.urgency_correct)
            if latest_triage and latest_triage.urgency_correct
            else None
        ),
        quality_review_count=len(quality),
        latest_quality_decision=(
            QualityDecision(latest_quality.overall_decision)
            if latest_quality and latest_quality.overall_decision
            else None
        ),
    )


def _hydrate_generation_items(
    db: Session,
    *,
    generations: list[AIGeneration],
    current_user: User,
) -> list[AIGenerationItem]:
    if not generations:
        return []

    gen_ids = [g.id for g in generations]
    output_ids = [g.ai_output_id for g in generations if g.ai_output_id]
    user_ids = {g.initiated_by_user_id for g in generations if g.initiated_by_user_id}

    outputs_by_id: dict[str, AIOutput] = {}
    if output_ids:
        for out in db.scalars(select(AIOutput).where(AIOutput.id.in_(output_ids))).all():
            outputs_by_id[out.id] = out

    users_by_id: dict[str, User] = {}
    if user_ids:
        for usr in db.scalars(select(User).where(User.id.in_(user_ids))).all():
            users_by_id[usr.id] = usr

    sources_by_gen: dict[str, list[AIGenerationSource]] = {gid: [] for gid in gen_ids}
    source_rows = db.scalars(
        select(AIGenerationSource)
        .where(AIGenerationSource.generation_id.in_(gen_ids))
        .order_by(AIGenerationSource.retrieval_rank.asc(), AIGenerationSource.created_at.asc())
    ).all()
    doc_ids = {s.knowledge_document_id for s in source_rows if s.knowledge_document_id}
    docs_by_id: dict[str, KnowledgeDocument] = {}
    if doc_ids:
        for doc in db.scalars(
            select(KnowledgeDocument).where(KnowledgeDocument.id.in_(doc_ids))
        ).all():
            docs_by_id[doc.id] = doc
    for s in source_rows:
        sources_by_gen.setdefault(s.generation_id, []).append(s)

    reviews_by_output: dict[str, list[AIOutputReview]] = {}
    if output_ids:
        rev_rows = db.scalars(
            select(AIOutputReview).where(AIOutputReview.ai_output_id.in_(output_ids))
        ).all()
        for rev in rev_rows:
            reviews_by_output.setdefault(rev.ai_output_id, []).append(rev)

    items: list[AIGenerationItem] = []
    for gen in generations:
        out = outputs_by_id.get(gen.ai_output_id) if gen.ai_output_id else None
        actor = users_by_id.get(gen.initiated_by_user_id) if gen.initiated_by_user_id else None
        gen_sources = [
            _to_source_item(
                s,
                doc=docs_by_id.get(s.knowledge_document_id) if s.knowledge_document_id else None,
                current_user=current_user,
            )
            for s in sources_by_gen.get(gen.id, [])
        ]
        revs = reviews_by_output.get(out.id, []) if out else []

        items.append(
            AIGenerationItem(
                id=gen.id,
                ticket_id=gen.ticket_id,
                initiated_by_user_id=gen.initiated_by_user_id,
                initiated_by_name=actor.name if actor else None,
                ai_output_id=gen.ai_output_id,
                output_type=AIGenerationOutputType(gen.output_type),
                output_version=out.version if out else None,
                provider=gen.provider,
                model_name=gen.model_name,
                model_version=gen.model_version,
                template_version=gen.template_version,
                input_language=gen.input_language,
                output_language=gen.output_language,
                translation_applied=gen.translation_applied,
                rag_enabled=gen.rag_enabled,
                used_fallback=gen.used_fallback,
                status=AIGenerationStatus(gen.status),
                started_at=_ensure_utc(gen.started_at),
                completed_at=_ensure_utc_optional(gen.completed_at),
                duration_ms=gen.duration_ms,
                safe_error_code=gen.safe_error_code,
                evidence_summary=gen.evidence_summary,
                grounding_status=_resolve_grounding_status(gen, len(gen_sources)),
                snapshot_content=out.content if out else None,
                predicted_topic=out.predicted_topic if out else None,
                predicted_urgency=out.predicted_urgency if out else None,
                confidence=out.confidence if out else None,
                suggested_next_step=out.suggested_next_step if out else None,
                sources=gen_sources,
                review_summary=_build_review_summary(revs),
            )
        )
    return items


def list_ticket_ai_generations(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
    page: int = 1,
    page_size: int = 20,
    output_type: AIGenerationOutputType | None = None,
    status: AIGenerationStatus | None = None,
) -> TicketAIGenerationsResponse:
    """List paginated AI generation audit records for an authorized ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")
    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    from app.services.ai_output_service import ensure_ticket_ai_outputs_exist

    ensure_ticket_ai_outputs_exist(db, ticket)
    ensure_ticket_ai_generations_exist(db, ticket)

    conditions = [AIGeneration.ticket_id == ticket.id]
    if output_type is not None:
        conditions.append(AIGeneration.output_type == output_type.value)
    if status is not None:
        conditions.append(AIGeneration.status == status.value)

    total = db.scalar(select(func.count()).select_from(AIGeneration).where(*conditions)) or 0
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size

    rows = db.scalars(
        select(AIGeneration)
        .where(*conditions)
        .order_by(AIGeneration.started_at.desc(), AIGeneration.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    return TicketAIGenerationsResponse(
        ticket_id=ticket.id,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=_hydrate_generation_items(db, generations=list(rows), current_user=current_user),
    )


def get_ai_generation_detail(
    db: Session,
    *,
    generation_id: str,
    current_user: User,
) -> AIGenerationItem:
    """Return safe audit metadata for a single AI generation after enforcing ticket RBAC."""
    gen = db.get(AIGeneration, generation_id)
    if gen is None:
        raise LifecycleTicketNotFoundError(f"AI generation '{generation_id}' was not found.")
    ticket = db.get(Ticket, gen.ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{gen.ticket_id}' was not found.")
    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this AI generation.")

    return _hydrate_generation_items(db, generations=[gen], current_user=current_user)[0]


def get_ai_generation_sources(
    db: Session,
    *,
    generation_id: str,
    current_user: User,
) -> AIGenerationSourcesResponse:
    """Return permitted Knowledge Base source references linked to one AI generation."""
    gen = db.get(AIGeneration, generation_id)
    if gen is None:
        raise LifecycleTicketNotFoundError(f"AI generation '{generation_id}' was not found.")
    ticket = db.get(Ticket, gen.ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{gen.ticket_id}' was not found.")
    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this AI generation.")

    source_rows = db.scalars(
        select(AIGenerationSource)
        .where(AIGenerationSource.generation_id == gen.id)
        .order_by(AIGenerationSource.retrieval_rank.asc(), AIGenerationSource.created_at.asc())
    ).all()
    doc_ids = {s.knowledge_document_id for s in source_rows if s.knowledge_document_id}
    docs_by_id: dict[str, KnowledgeDocument] = {}
    if doc_ids:
        for doc in db.scalars(
            select(KnowledgeDocument).where(KnowledgeDocument.id.in_(doc_ids))
        ).all():
            docs_by_id[doc.id] = doc

    items = [
        _to_source_item(
            s,
            doc=docs_by_id.get(s.knowledge_document_id) if s.knowledge_document_id else None,
            current_user=current_user,
        )
        for s in source_rows
    ]
    return AIGenerationSourcesResponse(
        generation_id=gen.id,
        ticket_id=gen.ticket_id,
        rag_enabled=gen.rag_enabled,
        items=items,
    )


def _format_status(value: str | None) -> str:
    if not value:
        return "None"
    return _STATUS_LABELS.get(value, value.replace("_", " ").title())


def get_ticket_activity_timeline(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
    category: ActivityCategoryFilter = ActivityCategoryFilter.ALL,
    sort: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> TicketActivityResponse:
    """Build a unified, deduplicated, paginated timeline for an authorized ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")
    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    from app.services.ai_output_service import ensure_ticket_ai_outputs_exist

    ensure_ticket_ai_outputs_exist(db, ticket)
    ensure_ticket_ai_generations_exist(db, ticket)

    events: list[TicketActivityItem] = []

    want_all = category == ActivityCategoryFilter.ALL

    # Load all candidate rows selectively by category
    status_rows = (
        db.scalars(
            select(TicketStatusHistory).where(TicketStatusHistory.ticket_id == ticket.id)
        ).all()
        if (want_all or category == ActivityCategoryFilter.LIFECYCLE)
        else []
    )
    assign_rows = (
        db.scalars(
            select(TicketAssignmentHistory).where(TicketAssignmentHistory.ticket_id == ticket.id)
        ).all()
        if (want_all or category == ActivityCategoryFilter.ASSIGNMENT)
        else []
    )
    sla_rows = (
        db.scalars(
            select(TicketSLAEvent).where(TicketSLAEvent.ticket_id == ticket.id)
        ).all()
        if (want_all or category == ActivityCategoryFilter.SLA)
        else []
    )
    gen_rows = (
        db.scalars(
            select(AIGeneration).where(AIGeneration.ticket_id == ticket.id)
        ).all()
        if (want_all or category == ActivityCategoryFilter.AI)
        else []
    )
    review_rows = (
        db.scalars(
            select(AIOutputReview).where(AIOutputReview.ticket_id == ticket.id)
        ).all()
        if (want_all or category == ActivityCategoryFilter.FEEDBACK)
        else []
    )
    audit_rows = (
        db.scalars(
            select(TicketAuditEvent).where(TicketAuditEvent.ticket_id == ticket.id)
        ).all()
        if (want_all or category == ActivityCategoryFilter.FEEDBACK)
        else []
    )

    # Batch-resolve all referenced user IDs cleanly (zero N+1)
    user_ids: set[str] = set()
    for r in status_rows:
        user_ids.add(r.changed_by_id)
    for r in assign_rows:
        user_ids.add(r.changed_by_id)
        if r.from_agent_id:
            user_ids.add(r.from_agent_id)
        user_ids.add(r.to_agent_id)
    for r in gen_rows:
        if r.initiated_by_user_id:
            user_ids.add(r.initiated_by_user_id)
    for r in review_rows:
        user_ids.add(r.reviewer_user_id)
    for r in audit_rows:
        if r.actor_user_id:
            user_ids.add(r.actor_user_id)

    users_by_id: dict[str, User] = {}
    if user_ids:
        for usr in db.scalars(select(User).where(User.id.in_(user_ids))).all():
            users_by_id[usr.id] = usr

    # Map ai_outputs & source counts for AI generation descriptions and review links
    gen_by_output_id: dict[str, AIGeneration] = {}
    output_ids_needed: set[str] = {r.ai_output_id for r in review_rows}
    for g in gen_rows:
        if g.ai_output_id:
            gen_by_output_id[g.ai_output_id] = g
            output_ids_needed.add(g.ai_output_id)

    if review_rows and not gen_rows:
        linked_gens = db.scalars(
            select(AIGeneration).where(
                AIGeneration.ticket_id == ticket.id,
                AIGeneration.ai_output_id.is_not(None),
            )
        ).all()
        for g in linked_gens:
            if g.ai_output_id:
                gen_by_output_id[g.ai_output_id] = g

    outputs_by_id: dict[str, AIOutput] = {}
    if output_ids_needed:
        for out in db.scalars(
            select(AIOutput).where(AIOutput.id.in_(output_ids_needed))
        ).all():
            outputs_by_id[out.id] = out

    source_counts_by_gen: dict[str, int] = {}
    if gen_rows:
        gen_id_list = [g.id for g in gen_rows]
        src_counts = db.execute(
            select(
                AIGenerationSource.generation_id,
                func.count(AIGenerationSource.id),
            )
            .where(AIGenerationSource.generation_id.in_(gen_id_list))
            .group_by(AIGenerationSource.generation_id)
        ).all()
        source_counts_by_gen = {gid: int(cnt) for gid, cnt in src_counts}

    # 1. Lifecycle events (TicketStatusHistory)
    for row in status_rows:
        actor = users_by_id.get(row.changed_by_id)
        actor_type = actor.role if actor and actor.role in ("admin", "agent") else "system"
        if row.old_status is None:
            title = "Ticket created"
            field_change = f"New → {_format_status(row.new_status)}"
            desc = (
                f"Support ticket created in {_format_status(row.new_status)} status"
                f" ({ticket.topic.replace('_', ' ')} / {ticket.urgency})."
            )
            evt_type = "TICKET_CREATED"
        elif row.new_status == "resolved":
            title = "Ticket resolved"
            field_change = f"{_format_status(row.old_status)} → Resolved"
            desc = row.note or "Ticket marked as Resolved."
            evt_type = "TICKET_RESOLVED"
        elif row.new_status == "closed":
            title = "Ticket closed"
            field_change = f"{_format_status(row.old_status)} → Closed"
            desc = row.note or "Ticket closed."
            evt_type = "TICKET_CLOSED"
        elif row.old_status in ("resolved", "closed") and row.new_status in ("open", "in_progress"):
            title = "Ticket reopened"
            field_change = f"{_format_status(row.old_status)} → {_format_status(row.new_status)}"
            desc = row.note or "Ticket reopened for follow-up."
            evt_type = "TICKET_REOPENED"
        else:
            title = "Ticket status changed"
            field_change = f"{_format_status(row.old_status)} → {_format_status(row.new_status)}"
            desc = row.note or f"Status transitioned from {_format_status(row.old_status)} to {_format_status(row.new_status)}."
            evt_type = "STATUS_CHANGED"

        events.append(
            TicketActivityItem(
                id=f"status:{row.id}",
                ticket_id=ticket.id,
                category=ActivityCategoryFilter.LIFECYCLE,
                event_type=evt_type,
                title=title,
                actor_type=actor_type,
                actor_user_id=row.changed_by_id,
                actor_name=actor.name if actor else None,
                occurred_at=_ensure_utc(row.created_at),
                field_change=field_change,
                description=desc,
            )
        )

    # 2. Assignment events (TicketAssignmentHistory)
    for row in assign_rows:
        actor = users_by_id.get(row.changed_by_id)
        from_agent = users_by_id.get(row.from_agent_id) if row.from_agent_id else None
        to_agent = users_by_id.get(row.to_agent_id)
        is_reassign = row.from_agent_id is not None
        from_label = from_agent.name if from_agent else "Unassigned"
        to_label = to_agent.name if to_agent else "Agent"
        events.append(
            TicketActivityItem(
                id=f"assign:{row.id}",
                ticket_id=ticket.id,
                category=ActivityCategoryFilter.ASSIGNMENT,
                event_type="TICKET_REASSIGNED" if is_reassign else "TICKET_ASSIGNED",
                title="Ticket reassigned" if is_reassign else "Ticket assigned",
                actor_type=actor.role if actor and actor.role in ("admin", "agent") else "admin",
                actor_user_id=row.changed_by_id,
                actor_name=actor.name if actor else None,
                occurred_at=_ensure_utc(row.changed_at),
                field_change=f"{from_label} → {to_label}",
                description=(
                    f"Reassigned ticket from {from_label} to {to_label}."
                    if is_reassign
                    else f"Assigned ticket to {to_label}."
                ),
            )
        )

    # 3. SLA events (TicketSLAEvent)
    for row in sla_rows:
        target_label = "First Response" if row.target_type == "FIRST_RESPONSE" else "Resolution"
        events.append(
            TicketActivityItem(
                id=f"sla:{row.id}",
                ticket_id=ticket.id,
                category=ActivityCategoryFilter.SLA,
                event_type=row.event_type,
                title=f"SLA {target_label} {row.new_state.replace('_', ' ').lower()}",
                actor_type="system",
                actor_user_id=None,
                actor_name="SLA Monitor",
                occurred_at=_ensure_utc(row.occurred_at),
                field_change=(
                    f"{row.old_state} → {row.new_state}"
                    if row.old_state
                    else row.new_state
                ),
                description=row.details or f"{target_label} SLA entered {row.new_state} state.",
            )
        )

    # 4. AI generation events (AIGeneration)
    for gen in gen_rows:
        out = outputs_by_id.get(gen.ai_output_id) if gen.ai_output_id else None
        initiator = users_by_id.get(gen.initiated_by_user_id) if gen.initiated_by_user_id else None
        src_cnt = source_counts_by_gen.get(gen.id, 0)

        type_labels = {
            "TRIAGE_ANALYSIS": "AI triage analysis",
            "REPLY_DRAFT": "AI reply draft",
            "TRANSLATION": "AI translation",
            "LANGUAGE_DETECTION": "AI language detection",
        }
        base_label = type_labels.get(gen.output_type, "AI generation")
        ver_suffix = f" v{out.version}" if out else ""
        if gen.status == AIGenerationStatus.FAILED.value:
            title = f"{base_label} failed"
            desc = (
                f"Provider '{gen.provider}' reported safe error '{gen.safe_error_code or 'EXECUTION_ERROR'}'"
                + (f" ({gen.duration_ms} ms)." if gen.duration_ms is not None else ".")
            )
        elif gen.status == AIGenerationStatus.CANCELLED.value:
            title = f"{base_label} cancelled"
            desc = f"{base_label} cancelled before completion."
        else:
            title = f"{base_label}{ver_suffix} generated"
            parts = [f"Provider: {gen.provider}"]
            if gen.model_name:
                parts.append(f"model: {gen.model_name}")
            if gen.output_type == "REPLY_DRAFT":
                if src_cnt > 0:
                    parts.append(f"{src_cnt} KB source{'s' if src_cnt != 1 else ''} cited")
                elif gen.rag_enabled is True:
                    parts.append("RAG enabled (0 sources matched)")
                elif gen.rag_enabled is False:
                    parts.append("RAG not used")
            if gen.output_language:
                parts.append(f"lang: {gen.output_language}")
            if gen.duration_ms is not None:
                parts.append(f"{gen.duration_ms} ms")
            desc = "; ".join(parts) + "."

        field_change = None
        if out and out.output_type == "TRIAGE_ANALYSIS" and out.predicted_topic and out.predicted_urgency:
            field_change = f"{out.predicted_topic.replace('_', ' ')} / {out.predicted_urgency}"
        elif gen.output_type == "TRANSLATION" and gen.input_language and gen.output_language:
            field_change = f"{gen.input_language} → {gen.output_language}"

        events.append(
            TicketActivityItem(
                id=f"gen:{gen.id}",
                ticket_id=ticket.id,
                category=ActivityCategoryFilter.AI,
                event_type=f"AI_{gen.output_type}_{gen.status}",
                title=title,
                actor_type="ai",
                actor_user_id=gen.initiated_by_user_id,
                actor_name=initiator.name if initiator else "AI System",
                occurred_at=_ensure_utc(gen.started_at),
                field_change=field_change,
                description=desc,
                generation_id=gen.id,
                ai_output_id=gen.ai_output_id,
            )
        )

    # 5. Internal AI review events (deduplicated from AIOutputReview)
    for rev in review_rows:
        reviewer = users_by_id.get(rev.reviewer_user_id)
        linked_gen = gen_by_output_id.get(rev.ai_output_id)
        linked_out = outputs_by_id.get(rev.ai_output_id)
        ver_str = f"v{linked_out.version}" if linked_out else "snapshot"
        actor_type = reviewer.role if reviewer and reviewer.role in ("admin", "agent") else "agent"

        if rev.review_type == ReviewType.AGENT_USAGE.value:
            title = f"AI reply draft ({ver_str}) reviewed"
            outcome_label = (rev.usage_outcome or "reviewed").replace("_", " ").lower()
            field_change = rev.usage_outcome
            desc = f"Recorded usage outcome: {outcome_label}"
            if rev.usefulness_rating is not None:
                desc += f" (usefulness {rev.usefulness_rating}/5)"
            desc += "."
        elif rev.review_type == ReviewType.TRIAGE_REVIEW.value:
            title = f"AI triage ({ver_str}) evaluated"
            field_change = f"cat:{rev.category_correct or '?'} / urg:{rev.urgency_correct or '?'}"
            desc = (
                f"Triage evaluation recorded (category correct: {rev.category_correct or 'N/A'}, "
                f"urgency correct: {rev.urgency_correct or 'N/A'})."
            )
        else:
            title = f"Human AI quality rubric ({ver_str}) submitted"
            field_change = rev.overall_decision
            desc = f"Admin quality evaluation decision: {rev.overall_decision or 'Recorded'}."

        events.append(
            TicketActivityItem(
                id=f"review:{rev.id}",
                ticket_id=ticket.id,
                category=ActivityCategoryFilter.FEEDBACK,
                event_type=f"AI_REVIEW_{rev.review_type}",
                title=title,
                actor_type=actor_type,
                actor_user_id=rev.reviewer_user_id,
                actor_name=reviewer.name if reviewer else None,
                occurred_at=_ensure_utc(rev.updated_at or rev.created_at),
                field_change=field_change,
                description=desc,
                generation_id=linked_gen.id if linked_gen else None,
                ai_output_id=rev.ai_output_id,
            )
        )

    # 6. Customer feedback lifecycle events from TicketAuditEvent (excluding duplicate AI review rows)
    for aud in audit_rows:
        if aud.event_type in _AI_REVIEW_AUDIT_EVENT_TYPES:
            continue
        actor = users_by_id.get(aud.actor_user_id) if aud.actor_user_id else None
        if aud.event_type == "FEEDBACK_SUBMITTED":
            title = "Customer feedback submitted"
            actor_type = "customer"
            actor_name = "Customer"
        elif aud.event_type == "FEEDBACK_LINK_GENERATED":
            title = "Customer feedback link generated"
            actor_type = actor.role if actor and actor.role in ("admin", "agent") else "agent"
            actor_name = actor.name if actor else None
        elif aud.event_type == "FEEDBACK_LINK_REGENERATED":
            title = "Customer feedback link regenerated"
            actor_type = actor.role if actor and actor.role in ("admin", "agent") else "agent"
            actor_name = actor.name if actor else None
        elif aud.event_type == "FEEDBACK_LINK_REVOKED":
            title = "Customer feedback link revoked"
            actor_type = actor.role if actor and actor.role in ("admin", "agent") else "system"
            actor_name = actor.name if actor else None
        else:
            title = aud.event_type.replace("_", " ").title()
            actor_type = actor.role if actor and actor.role in ("admin", "agent") else "system"
            actor_name = actor.name if actor else None

        events.append(
            TicketActivityItem(
                id=f"audit:{aud.id}",
                ticket_id=ticket.id,
                category=ActivityCategoryFilter.FEEDBACK,
                event_type=aud.event_type,
                title=title,
                actor_type=actor_type,
                actor_user_id=aud.actor_user_id,
                actor_name=actor_name,
                occurred_at=_ensure_utc(aud.created_at),
                description=aud.details or title,
            )
        )

    reverse = sort.lower() != "asc"
    events.sort(
        key=lambda item: (item.occurred_at, item.id),
        reverse=reverse,
    )

    total = len(events)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size
    page_items = events[offset : offset + page_size]

    return TicketActivityResponse(
        ticket_id=ticket.id,
        category=category,
        sort="asc" if not reverse else "desc",
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=page_items,
    )
