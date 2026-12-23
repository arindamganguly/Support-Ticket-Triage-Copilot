from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.permissions import require_active_user
from app.core.security import LoginRateLimiter, get_client_ip
from app.db.session import get_db
from app.models.user import User
from app.schemas.feedback import (
    AIOutputReviewItem,
    AIOutputReviewsResponse,
    GenerateFeedbackLinkResponse,
    HumanQualityReviewRequest,
    PublicFeedbackFormStateResponse,
    RevokeFeedbackLinkResponse,
    SubmitPublicFeedbackRequest,
    SubmitPublicFeedbackResponse,
    TicketAIOutputsResponse,
    TicketFeedbackOverviewResponse,
    TriageReviewRequest,
    UsageReviewRequest,
)
from app.services.ai_output_service import (
    AIOutputNotFoundError,
    AIReviewPermissionError,
    AIReviewValidationError,
    list_reviews_for_ai_output,
    list_ticket_ai_outputs,
    record_human_quality_review,
    record_triage_review,
    record_usage_review,
)
from app.services.feedback_service import (
    FeedbackPermissionError,
    FeedbackStateError,
    PublicFeedbackTokenError,
    generate_feedback_link,
    get_ticket_feedback_overview,
    revoke_feedback_link,
    submit_public_feedback,
    validate_public_feedback_token,
)
from app.services.ticket_history_service import TicketAccessDeniedError
from app.services.ticket_lifecycle_service import LifecycleTicketNotFoundError

router = APIRouter(tags=["feedback-and-quality"])

feedback_public_rate_limiter = LoginRateLimiter()

_DB_UNAVAILABLE_DETAIL = (
    "Database unavailable. Confirm PostgreSQL is running and migrations are applied."
)


# ---------------------------------------------------------------------------
# Authenticated Customer Feedback Link Routes
# ---------------------------------------------------------------------------


@router.post(
    "/tickets/{ticket_id}/feedback-link",
    response_model=GenerateFeedbackLinkResponse,
    status_code=201,
)
def create_or_regenerate_feedback_link(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GenerateFeedbackLinkResponse:
    """Generate or regenerate a single-use customer feedback link for a resolved/closed ticket."""
    try:
        return generate_feedback_link(
            db,
            ticket_id=ticket_id,
            acting_user=current_user,
            settings=settings,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FeedbackPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FeedbackStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/tickets/{ticket_id}/feedback",
    response_model=TicketFeedbackOverviewResponse,
)
def get_ticket_feedback(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketFeedbackOverviewResponse:
    """Retrieve feedback link status and submitted rating/comment for an authorized ticket."""
    try:
        return get_ticket_feedback_overview(
            db,
            ticket_id=ticket_id,
            current_user=current_user,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.delete(
    "/tickets/{ticket_id}/feedback-link",
    response_model=RevokeFeedbackLinkResponse,
)
def delete_active_feedback_link(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> RevokeFeedbackLinkResponse:
    """Revoke any active unused customer feedback link for an authorized ticket."""
    try:
        return revoke_feedback_link(
            db,
            ticket_id=ticket_id,
            acting_user=current_user,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FeedbackPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FeedbackStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


# ---------------------------------------------------------------------------
# Public Token-Only Customer Feedback Routes (No ticket data leaked)
# ---------------------------------------------------------------------------


@router.get(
    "/public/feedback/{token}",
    response_model=PublicFeedbackFormStateResponse,
)
def validate_public_feedback(
    token: str,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PublicFeedbackFormStateResponse:
    """Check whether a public feedback token is eligible without disclosing ticket details."""
    ip = get_client_ip(request)
    rate_key = f"public_feedback_get:{ip}"
    feedback_public_rate_limiter.check_allowed(
        key=rate_key,
        max_attempts=60,
        window_seconds=300,
        detail="Too many feedback validation requests. Please try again later.",
    )
    feedback_public_rate_limiter.record_failure(key=rate_key, window_seconds=300)

    try:
        return validate_public_feedback_token(
            db,
            raw_token=token,
            settings=settings,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/public/feedback/{token}",
    response_model=SubmitPublicFeedbackResponse,
)
def submit_public_feedback_route(
    token: str,
    payload: SubmitPublicFeedbackRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SubmitPublicFeedbackResponse:
    """Atomically consume a valid feedback token and persist the customer rating/comment."""
    ip = get_client_ip(request)
    rate_key = f"public_feedback_post:{ip}"
    feedback_public_rate_limiter.check_allowed(
        key=rate_key,
        max_attempts=30,
        window_seconds=300,
        detail="Too many feedback submission attempts. Please try again later.",
    )
    feedback_public_rate_limiter.record_failure(key=rate_key, window_seconds=300)

    try:
        return submit_public_feedback(
            db,
            raw_token=token,
            payload=payload,
            settings=settings,
        )
    except PublicFeedbackTokenError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FeedbackStateError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


# ---------------------------------------------------------------------------
# Authenticated Internal AI Output Snapshots & Quality Review Routes
# ---------------------------------------------------------------------------


@router.get(
    "/tickets/{ticket_id}/ai-outputs",
    response_model=TicketAIOutputsResponse,
)
def list_ai_outputs_for_ticket(
    ticket_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketAIOutputsResponse:
    """Return immutable AI output versions/snapshots for an authorized ticket."""
    try:
        return list_ticket_ai_outputs(
            db,
            ticket_id=ticket_id,
            current_user=current_user,
        )
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/tickets/{ticket_id}/ai-outputs/{output_id}/usage-review",
    response_model=AIOutputReviewItem,
)
def submit_usage_review(
    ticket_id: str,
    output_id: str,
    payload: UsageReviewRequest,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AIOutputReviewItem:
    """Record or update agent usage outcome and optional usefulness rating for a reply draft."""
    try:
        return record_usage_review(
            db,
            ticket_id=ticket_id,
            output_id=output_id,
            payload=payload,
            current_user=current_user,
        )
    except (LifecycleTicketNotFoundError, AIOutputNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except AIReviewValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/tickets/{ticket_id}/ai-outputs/{output_id}/triage-review",
    response_model=AIOutputReviewItem,
)
def submit_triage_review(
    ticket_id: str,
    output_id: str,
    payload: TriageReviewRequest,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AIOutputReviewItem:
    """Record or update category and urgency correctness for a triage analysis snapshot."""
    try:
        return record_triage_review(
            db,
            ticket_id=ticket_id,
            output_id=output_id,
            payload=payload,
            current_user=current_user,
        )
    except (LifecycleTicketNotFoundError, AIOutputNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except AIReviewValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/tickets/{ticket_id}/ai-outputs/{output_id}/quality-review",
    response_model=AIOutputReviewItem,
)
def submit_human_quality_review(
    ticket_id: str,
    output_id: str,
    payload: HumanQualityReviewRequest,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AIOutputReviewItem:
    """Submit or update an authorized human quality rubric review for an AI reply draft."""
    try:
        return record_human_quality_review(
            db,
            ticket_id=ticket_id,
            output_id=output_id,
            payload=payload,
            current_user=current_user,
        )
    except (LifecycleTicketNotFoundError, AIOutputNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (TicketAccessDeniedError, AIReviewPermissionError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except AIReviewValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/tickets/{ticket_id}/ai-outputs/{output_id}/reviews",
    response_model=AIOutputReviewsResponse,
)
def get_reviews_for_ai_output(
    ticket_id: str,
    output_id: str,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AIOutputReviewsResponse:
    """Return authorized reviews linked to a specific immutable AI output snapshot."""
    try:
        return list_reviews_for_ai_output(
            db,
            ticket_id=ticket_id,
            output_id=output_id,
            current_user=current_user,
        )
    except (LifecycleTicketNotFoundError, AIOutputNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc
