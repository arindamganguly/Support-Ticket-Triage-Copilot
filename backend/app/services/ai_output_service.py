from datetime import datetime, timezone
import json
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai_generation import AIGeneration
from app.models.ai_output import AIOutput
from app.models.ai_output_review import AIOutputReview
from app.models.ticket import Ticket
from app.models.ticket_audit_event import TicketAuditEvent
from app.models.user import User
from app.schemas.auth import UserRole
from app.schemas.feedback import (
    AIOutputReviewItem,
    AIOutputReviewsResponse,
    AIOutputSnapshotItem,
    AIOutputSourceSnapshot,
    AIOutputType,
    CorrectnessAssessment,
    HumanQualityReviewRequest,
    QualityDecision,
    ReviewType,
    TicketAIOutputsResponse,
    TriageReviewRequest,
    UsageOutcome,
    UsageReviewRequest,
)
from app.schemas.knowledge import KnowledgeSourceReference
from app.services.ticket_history_service import TicketAccessDeniedError, _ensure_utc
from app.services.ticket_lifecycle_service import (
    LifecycleTicketNotFoundError,
    can_user_view_ticket,
)


class AIOutputNotFoundError(Exception):
    """Raised when an AI output snapshot does not exist or does not belong to the ticket."""


class AIReviewValidationError(Exception):
    """Raised when a review type does not match the target AI output type."""


class AIReviewPermissionError(Exception):
    """Raised when caller lacks permission to submit the requested review type."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _serialize_sources(sources: list[KnowledgeSourceReference] | None) -> str | None:
    if not sources:
        return None
    payload = [
        {
            "document_id": s.document_id,
            "title": s.title,
            "chunk_id": s.chunk_id,
            "page_number": s.page_number,
            "section_title": s.section_title,
            "document_version": s.document_version,
            "content_fingerprint": s.content_fingerprint,
            "retrieval_rank": s.retrieval_rank,
            "retrieval_score": s.score,
        }
        for s in sources
    ]
    return json.dumps(payload)


def _parse_sources(sources_json: str | None) -> list[AIOutputSourceSnapshot]:
    if not sources_json:
        return []
    try:
        raw = json.loads(sources_json)
    except (ValueError, TypeError):
        return []
    if not isinstance(raw, list):
        return []
    items: list[AIOutputSourceSnapshot] = []
    for entry in raw:
        if isinstance(entry, dict) and entry.get("document_id") and entry.get("chunk_id"):
            items.append(
                AIOutputSourceSnapshot(
                    document_id=str(entry["document_id"]),
                    title=str(entry.get("title") or "Document"),
                    chunk_id=str(entry["chunk_id"]),
                    page_number=entry.get("page_number"),
                    section_title=entry.get("section_title"),
                    document_version=entry.get("document_version"),
                    content_fingerprint=entry.get("content_fingerprint"),
                    retrieval_rank=entry.get("retrieval_rank"),
                    retrieval_score=entry.get("retrieval_score"),
                )
            )
    return items


def _next_version(db: Session, *, ticket_id: str, output_type: str) -> int:
    max_v = db.scalar(
        select(func.max(AIOutput.version)).where(
            AIOutput.ticket_id == ticket_id,
            AIOutput.output_type == output_type,
        )
    )
    return (max_v or 0) + 1


def create_initial_triage_ai_outputs(
    db: Session,
    *,
    ticket: Ticket,
    model_name: str | None = None,
    prompt_version: str = "triage-v1",
    reply_sources: list[KnowledgeSourceReference] | None = None,
    reply_grounded: bool = False,
    reply_language_code: str | None = None,
    created_by_user_id: str | None = None,
) -> tuple[AIOutput, AIOutput]:
    """Create immutable initial TRIAGE_ANALYSIS and REPLY_DRAFT snapshots in current DB tx."""
    triage_out = AIOutput(
        id=str(uuid.uuid4()),
        ticket_id=ticket.id,
        output_type=AIOutputType.TRIAGE_ANALYSIS.value,
        version=1,
        content=ticket.reason,
        predicted_topic=ticket.topic,
        predicted_urgency=ticket.urgency,
        confidence=ticket.confidence,
        suggested_next_step=ticket.suggested_next_step,
        language_code=ticket.detected_language_code,
        provider=ticket.provider,
        model_name=model_name,
        used_fallback=ticket.used_fallback,
        grounded=False,
        sources_json=None,
        prompt_version=prompt_version,
        created_by_user_id=created_by_user_id,
        created_at=ticket.created_at,
    )
    reply_out = AIOutput(
        id=str(uuid.uuid4()),
        ticket_id=ticket.id,
        output_type=AIOutputType.REPLY_DRAFT.value,
        version=1,
        content=ticket.draft_reply,
        predicted_topic=ticket.topic,
        predicted_urgency=ticket.urgency,
        confidence=None,
        suggested_next_step=None,
        language_code=reply_language_code or ticket.detected_language_code,
        provider=ticket.provider,
        model_name=model_name,
        used_fallback=ticket.used_fallback,
        grounded=reply_grounded,
        sources_json=_serialize_sources(reply_sources),
        prompt_version="rag-v1" if reply_grounded else prompt_version,
        created_by_user_id=created_by_user_id,
        created_at=ticket.created_at,
    )
    db.add(triage_out)
    db.add(reply_out)
    db.flush()
    return triage_out, reply_out


def record_reply_draft_snapshot(
    db: Session,
    *,
    ticket: Ticket,
    draft_content: str,
    language_code: str | None,
    provider: str,
    model_name: str | None,
    used_fallback: bool,
    grounded: bool,
    sources: list[KnowledgeSourceReference] | None,
    created_by_user_id: str | None,
    prompt_version: str = "rag-v1",
) -> AIOutput:
    """Persist an immutable REPLY_DRAFT snapshot for subsequent KB/multilingual generation."""
    next_ver = _next_version(
        db, ticket_id=ticket.id, output_type=AIOutputType.REPLY_DRAFT.value
    )
    record = AIOutput(
        id=str(uuid.uuid4()),
        ticket_id=ticket.id,
        output_type=AIOutputType.REPLY_DRAFT.value,
        version=next_ver,
        content=draft_content,
        predicted_topic=ticket.topic,
        predicted_urgency=ticket.urgency,
        language_code=language_code or ticket.detected_language_code,
        provider=provider,
        model_name=model_name,
        used_fallback=used_fallback,
        grounded=grounded,
        sources_json=_serialize_sources(sources),
        prompt_version=prompt_version,
        created_by_user_id=created_by_user_id,
        created_at=_utc_now(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def ensure_ticket_ai_outputs_exist(db: Session, ticket: Ticket) -> None:
    """Backfill immutable v1 AI outputs for tickets seeded directly in tests or pre-Day 11."""
    count = (
        db.scalar(
            select(func.count())
            .select_from(AIOutput)
            .where(AIOutput.ticket_id == ticket.id)
        )
        or 0
    )
    if count == 0:
        create_initial_triage_ai_outputs(
            db,
            ticket=ticket,
            created_by_user_id=ticket.user_id,
        )
        db.commit()


def _to_output_item(
    row: AIOutput,
    *,
    generation_id: str | None = None,
) -> AIOutputSnapshotItem:
    return AIOutputSnapshotItem(
        id=row.id,
        ticket_id=row.ticket_id,
        output_type=AIOutputType(row.output_type),
        version=row.version,
        content=row.content,
        predicted_topic=row.predicted_topic,
        predicted_urgency=row.predicted_urgency,
        confidence=row.confidence,
        suggested_next_step=row.suggested_next_step,
        language_code=row.language_code,
        provider=row.provider,
        model_name=row.model_name,
        used_fallback=row.used_fallback,
        grounded=row.grounded,
        sources=_parse_sources(row.sources_json),
        prompt_version=row.prompt_version,
        generation_id=generation_id,
        created_at=_ensure_utc(row.created_at),
    )


def list_ticket_ai_outputs(
    db: Session,
    *,
    ticket_id: str,
    current_user: User,
) -> TicketAIOutputsResponse:
    """List immutable AI output snapshots for an authorized ticket."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")
    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    ensure_ticket_ai_outputs_exist(db, ticket)
    from app.services.ai_audit_service import ensure_ticket_ai_generations_exist

    ensure_ticket_ai_generations_exist(db, ticket)

    rows = db.scalars(
        select(AIOutput)
        .where(AIOutput.ticket_id == ticket.id)
        .order_by(AIOutput.created_at.asc(), AIOutput.version.asc())
    ).all()
    gen_rows = db.execute(
        select(AIGeneration.ai_output_id, AIGeneration.id).where(
            AIGeneration.ticket_id == ticket.id,
            AIGeneration.ai_output_id.is_not(None),
        )
    ).all()
    gen_by_output = {out_id: gid for out_id, gid in gen_rows if out_id}
    return TicketAIOutputsResponse(
        ticket_id=ticket.id,
        items=[
            _to_output_item(r, generation_id=gen_by_output.get(r.id))
            for r in rows
        ],
    )


def _get_authorized_output(
    db: Session,
    *,
    ticket_id: str,
    output_id: str,
    current_user: User,
) -> tuple[Ticket, AIOutput]:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise LifecycleTicketNotFoundError(f"Ticket '{ticket_id}' was not found.")
    if not can_user_view_ticket(ticket, current_user):
        raise TicketAccessDeniedError("You do not have permission to access this ticket.")

    output = db.get(AIOutput, output_id)
    if output is None or output.ticket_id != ticket.id:
        raise AIOutputNotFoundError(
            f"AI output '{output_id}' was not found for ticket '{ticket_id}'."
        )
    return ticket, output


def _to_review_item(review: AIOutputReview, reviewer: User) -> AIOutputReviewItem:
    return AIOutputReviewItem(
        id=review.id,
        ticket_id=review.ticket_id,
        ai_output_id=review.ai_output_id,
        reviewer_user_id=review.reviewer_user_id,
        reviewer_name=reviewer.name,
        reviewer_role=reviewer.role,
        review_type=ReviewType(review.review_type),
        usage_outcome=UsageOutcome(review.usage_outcome) if review.usage_outcome else None,
        usefulness_rating=review.usefulness_rating,
        category_correct=(
            CorrectnessAssessment(review.category_correct)
            if review.category_correct
            else None
        ),
        urgency_correct=(
            CorrectnessAssessment(review.urgency_correct)
            if review.urgency_correct
            else None
        ),
        relevance_rating=review.relevance_rating,
        factual_correctness_rating=review.factual_correctness_rating,
        grounding_rating=review.grounding_rating,
        tone_clarity_rating=review.tone_clarity_rating,
        policy_safety_rating=review.policy_safety_rating,
        overall_decision=(
            QualityDecision(review.overall_decision) if review.overall_decision else None
        ),
        reason=review.reason,
        reviewer_notes=review.reviewer_notes,
        created_at=_ensure_utc(review.created_at),
        updated_at=_ensure_utc(review.updated_at),
    )


def _upsert_review(
    db: Session,
    *,
    ticket: Ticket,
    output: AIOutput,
    reviewer: User,
    review_type: ReviewType,
    fields: dict,
    audit_event_type: str,
    audit_details: str,
) -> AIOutputReviewItem:
    existing = db.scalar(
        select(AIOutputReview).where(
            AIOutputReview.ai_output_id == output.id,
            AIOutputReview.reviewer_user_id == reviewer.id,
            AIOutputReview.review_type == review_type.value,
        )
    )
    now = _utc_now()
    if existing is not None:
        for k, v in fields.items():
            setattr(existing, k, v)
        existing.updated_at = now
        record = existing
    else:
        record = AIOutputReview(
            id=str(uuid.uuid4()),
            ticket_id=ticket.id,
            ai_output_id=output.id,
            reviewer_user_id=reviewer.id,
            review_type=review_type.value,
            created_at=now,
            updated_at=now,
            **fields,
        )
        db.add(record)

    db.add(
        TicketAuditEvent(
            id=str(uuid.uuid4()),
            ticket_id=ticket.id,
            actor_user_id=reviewer.id,
            event_type=audit_event_type,
            details=audit_details[:500],
            created_at=now,
        )
    )
    db.commit()
    db.refresh(record)
    return _to_review_item(record, reviewer)


def record_usage_review(
    db: Session,
    *,
    ticket_id: str,
    output_id: str,
    payload: UsageReviewRequest,
    current_user: User,
) -> AIOutputReviewItem:
    """Record or update an agent/admin usage outcome on an immutable REPLY_DRAFT output."""
    ticket, output = _get_authorized_output(
        db, ticket_id=ticket_id, output_id=output_id, current_user=current_user
    )
    if output.output_type != AIOutputType.REPLY_DRAFT.value:
        raise AIReviewValidationError(
            "Usage outcomes can only be recorded for REPLY_DRAFT AI outputs."
        )
    return _upsert_review(
        db,
        ticket=ticket,
        output=output,
        reviewer=current_user,
        review_type=ReviewType.AGENT_USAGE,
        fields={
            "usage_outcome": payload.usage_outcome.value,
            "usefulness_rating": payload.usefulness_rating,
            "reason": payload.reason,
        },
        audit_event_type="AI_USAGE_REVIEWED",
        audit_details=f"Recorded reply draft usage outcome ({payload.usage_outcome.value}) for output v{output.version}.",
    )


def record_triage_review(
    db: Session,
    *,
    ticket_id: str,
    output_id: str,
    payload: TriageReviewRequest,
    current_user: User,
) -> AIOutputReviewItem:
    """Record or update category/urgency correctness on an immutable TRIAGE_ANALYSIS output."""
    ticket, output = _get_authorized_output(
        db, ticket_id=ticket_id, output_id=output_id, current_user=current_user
    )
    if output.output_type != AIOutputType.TRIAGE_ANALYSIS.value:
        raise AIReviewValidationError(
            "Category and urgency reviews can only be recorded for TRIAGE_ANALYSIS AI outputs."
        )
    return _upsert_review(
        db,
        ticket=ticket,
        output=output,
        reviewer=current_user,
        review_type=ReviewType.TRIAGE_REVIEW,
        fields={
            "category_correct": payload.category_correct.value,
            "urgency_correct": payload.urgency_correct.value,
            "reason": payload.reason,
        },
        audit_event_type="AI_TRIAGE_REVIEWED",
        audit_details=(
            f"Recorded triage review (category={payload.category_correct.value}, "
            f"urgency={payload.urgency_correct.value}) for output v{output.version}."
        ),
    )


def record_human_quality_review(
    db: Session,
    *,
    ticket_id: str,
    output_id: str,
    payload: HumanQualityReviewRequest,
    current_user: User,
) -> AIOutputReviewItem:
    """Record or update an Admin human-quality rubric review on an immutable REPLY_DRAFT output."""
    if current_user.role != UserRole.ADMIN.value:
        raise AIReviewPermissionError(
            "Only Administrators may submit human quality rubric reviews."
        )

    ticket, output = _get_authorized_output(
        db, ticket_id=ticket_id, output_id=output_id, current_user=current_user
    )
    if output.output_type != AIOutputType.REPLY_DRAFT.value:
        raise AIReviewValidationError(
            "Human quality rubric reviews can only be submitted for REPLY_DRAFT AI outputs."
        )
    return _upsert_review(
        db,
        ticket=ticket,
        output=output,
        reviewer=current_user,
        review_type=ReviewType.HUMAN_QUALITY_REVIEW,
        fields={
            "relevance_rating": payload.relevance_rating,
            "factual_correctness_rating": payload.factual_correctness_rating,
            "grounding_rating": payload.grounding_rating,
            "tone_clarity_rating": payload.tone_clarity_rating,
            "policy_safety_rating": payload.policy_safety_rating,
            "overall_decision": payload.overall_decision.value,
            "reviewer_notes": payload.reviewer_notes,
        },
        audit_event_type="AI_QUALITY_REVIEWED",
        audit_details=(
            f"Submitted human quality review ({payload.overall_decision.value}) for output v{output.version}."
        ),
    )


def list_reviews_for_ai_output(
    db: Session,
    *,
    ticket_id: str,
    output_id: str,
    current_user: User,
) -> AIOutputReviewsResponse:
    """List reviews for an AI output, preventing agents from reading other agents' private notes."""
    _ticket, output = _get_authorized_output(
        db, ticket_id=ticket_id, output_id=output_id, current_user=current_user
    )
    stmt = (
        select(AIOutputReview, User)
        .join(User, AIOutputReview.reviewer_user_id == User.id)
        .where(
            AIOutputReview.ticket_id == ticket_id,
            AIOutputReview.ai_output_id == output.id,
        )
    )
    if current_user.role != UserRole.ADMIN.value:
        stmt = stmt.where(
            (AIOutputReview.reviewer_user_id == current_user.id)
            | (AIOutputReview.review_type == ReviewType.HUMAN_QUALITY_REVIEW.value)
        )

    rows = db.execute(
        stmt.order_by(AIOutputReview.created_at.asc())
    ).all()

    return AIOutputReviewsResponse(
        ticket_id=ticket_id,
        ai_output_id=output.id,
        can_submit_quality_review=current_user.role == UserRole.ADMIN.value,
        items=[_to_review_item(rev, usr) for rev, usr in rows],
    )
