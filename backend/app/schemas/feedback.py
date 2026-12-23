from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class AIOutputType(str, Enum):
    """Immutable AI output artifact types tracked per ticket."""

    TRIAGE_ANALYSIS = "TRIAGE_ANALYSIS"
    REPLY_DRAFT = "REPLY_DRAFT"


class ReviewType(str, Enum):
    """Distinct evaluation workflows for AI outputs."""

    AGENT_USAGE = "AGENT_USAGE"
    TRIAGE_REVIEW = "TRIAGE_REVIEW"
    HUMAN_QUALITY_REVIEW = "HUMAN_QUALITY_REVIEW"


class UsageOutcome(str, Enum):
    """Agent action recorded against an AI reply draft."""

    USED_AS_GENERATED = "USED_AS_GENERATED"
    EDITED = "EDITED"
    REJECTED = "REJECTED"


class CorrectnessAssessment(str, Enum):
    """Agent assessment of AI triage category or urgency prediction."""

    YES = "YES"
    NO = "NO"
    UNSURE = "UNSURE"


class QualityDecision(str, Enum):
    """Authorized human reviewer decision on an AI reply draft."""

    PASS = "PASS"
    NEEDS_IMPROVEMENT = "NEEDS_IMPROVEMENT"
    FAIL = "FAIL"


class FeedbackLinkStatus(str, Enum):
    """Lifecycle states of a customer feedback link for a ticket."""

    NOT_GENERATED = "NOT_GENERATED"
    ACTIVE = "ACTIVE"
    SUBMITTED = "SUBMITTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


RATING_LABELS: dict[int, str] = {
    1: "Very poor",
    2: "Poor",
    3: "Fair",
    4: "Good",
    5: "Excellent",
}


class CustomerFeedbackTokenInfo(BaseModel):
    """Non-sensitive token metadata (never includes raw token)."""

    id: str
    status: FeedbackLinkStatus
    created_at: datetime
    expires_at: datetime
    used_at: datetime | None = None
    revoked_at: datetime | None = None


class GenerateFeedbackLinkResponse(BaseModel):
    """Returned once upon link creation/regeneration; contains raw URL only once."""

    message: str
    ticket_id: str
    feedback_url: str
    token_info: CustomerFeedbackTokenInfo


class RevokeFeedbackLinkResponse(BaseModel):
    """Confirmation returned after revoking an active unused feedback link."""

    message: str
    ticket_id: str
    link_status: FeedbackLinkStatus


class CustomerFeedbackRecord(BaseModel):
    """Submitted customer rating & optional comment (visible only to authorized staff)."""

    id: str
    ticket_id: str
    rating: int = Field(..., ge=1, le=5)
    comment: str | None = None
    submitted_at: datetime


class TicketFeedbackOverviewResponse(BaseModel):
    """Authorized feedback status and details for a ticket."""

    ticket_id: str
    ticket_status: str
    can_manage_link: bool
    eligible_for_feedback: bool
    link_status: FeedbackLinkStatus
    token_info: CustomerFeedbackTokenInfo | None = None
    feedback: CustomerFeedbackRecord | None = None


class PublicFeedbackFormStateResponse(BaseModel):
    """Minimal public validation payload revealing zero ticket/customer data."""

    valid: bool
    status_message: str
    max_comment_length: int
    rating_labels: dict[int, str]


class SubmitPublicFeedbackRequest(BaseModel):
    """Customer satisfaction submission payload."""

    rating: int = Field(..., ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SubmitPublicFeedbackResponse(BaseModel):
    """Minimal public confirmation after successful feedback submission."""

    message: str
    submitted_at: datetime


class AIOutputSourceSnapshot(BaseModel):
    """Compact citation metadata stored alongside an immutable RAG output."""

    document_id: str
    title: str
    chunk_id: str
    page_number: int | None = None
    section_title: str | None = None
    document_version: int | None = None
    content_fingerprint: str | None = None
    retrieval_rank: int | None = None
    retrieval_score: float | None = None


class AIOutputSnapshotItem(BaseModel):
    """Immutable snapshot of a generated AI triage analysis or reply draft."""

    id: str
    ticket_id: str
    output_type: AIOutputType
    version: int
    content: str | None = None
    predicted_topic: str | None = None
    predicted_urgency: str | None = None
    confidence: float | None = None
    suggested_next_step: str | None = None
    language_code: str | None = None
    provider: str
    model_name: str | None = None
    used_fallback: bool
    grounded: bool
    sources: list[AIOutputSourceSnapshot] = Field(default_factory=list)
    prompt_version: str | None = None
    generation_id: str | None = None
    created_at: datetime


class TicketAIOutputsResponse(BaseModel):
    """All immutable AI output snapshots recorded for a ticket."""

    ticket_id: str
    items: list[AIOutputSnapshotItem]


class UsageReviewRequest(BaseModel):
    """Agent action & optional usefulness evaluation on a reply draft."""

    usage_outcome: UsageOutcome
    usefulness_rating: int | None = Field(default=None, ge=1, le=5)
    reason: str | None = Field(default=None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class TriageReviewRequest(BaseModel):
    """Separate evaluation of AI category & urgency prediction correctness."""

    category_correct: CorrectnessAssessment
    urgency_correct: CorrectnessAssessment
    reason: str | None = Field(default=None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class HumanQualityReviewRequest(BaseModel):
    """Admin/authorized reviewer multi-dimension quality rubric for a reply draft."""

    relevance_rating: int = Field(..., ge=1, le=5)
    factual_correctness_rating: int = Field(..., ge=1, le=5)
    grounding_rating: int | None = Field(default=None, ge=1, le=5)
    tone_clarity_rating: int = Field(..., ge=1, le=5)
    policy_safety_rating: int = Field(..., ge=1, le=5)
    overall_decision: QualityDecision
    reviewer_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("reviewer_notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AIOutputReviewItem(BaseModel):
    """Saved internal review entry linked to a specific AIOutput snapshot."""

    id: str
    ticket_id: str
    ai_output_id: str
    reviewer_user_id: str
    reviewer_name: str
    reviewer_role: str
    review_type: ReviewType
    usage_outcome: UsageOutcome | None = None
    usefulness_rating: int | None = None
    category_correct: CorrectnessAssessment | None = None
    urgency_correct: CorrectnessAssessment | None = None
    relevance_rating: int | None = None
    factual_correctness_rating: int | None = None
    grounding_rating: int | None = None
    tone_clarity_rating: int | None = None
    policy_safety_rating: int | None = None
    overall_decision: QualityDecision | None = None
    reason: str | None = None
    reviewer_notes: str | None = None
    created_at: datetime
    updated_at: datetime


class AIOutputReviewsResponse(BaseModel):
    """Authorized reviews for a specific immutable AI output."""

    ticket_id: str
    ai_output_id: str
    can_submit_quality_review: bool
    items: list[AIOutputReviewItem]
