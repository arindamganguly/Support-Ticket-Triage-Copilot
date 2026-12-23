from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.analytics import AIQualityMetrics, AnalyticsPeriod
from app.schemas.feedback import CorrectnessAssessment, QualityDecision, UsageOutcome


class AIGenerationOutputType(str, Enum):
    """Audit-tracked AI operation output types."""

    TRIAGE_ANALYSIS = "TRIAGE_ANALYSIS"
    REPLY_DRAFT = "REPLY_DRAFT"
    TRANSLATION = "TRANSLATION"
    LANGUAGE_DETECTION = "LANGUAGE_DETECTION"


class AIGenerationStatus(str, Enum):
    """Lifecycle states of an AI generation audit record."""

    STARTED = "STARTED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ActivityCategoryFilter(str, Enum):
    """Unified ticket timeline filter categories."""

    ALL = "all"
    LIFECYCLE = "lifecycle"
    ASSIGNMENT = "assignment"
    AI = "ai"
    SLA = "sla"
    FEEDBACK = "feedback"


class AIGenerationSourceItem(BaseModel):
    """Traceable Knowledge Base source metadata recorded at generation time."""

    id: str
    generation_id: str
    knowledge_document_id: str | None = None
    document_version: int | None = None
    content_fingerprint: str | None = None
    chunk_id: str | None = None
    source_title_snapshot: str
    source_section: str | None = None
    page_number: int | None = None
    retrieval_rank: int | None = None
    retrieval_score: float | None = None
    score_label: str = "Cosine similarity (not probability of factual correctness)"
    content_available: bool = False
    document_status: str | None = None
    created_at: datetime


class AIGenerationSourcesResponse(BaseModel):
    """Permitted Knowledge Base source references linked to one AI generation."""

    generation_id: str
    ticket_id: str
    rag_enabled: bool | None = None
    items: list[AIGenerationSourceItem] = Field(default_factory=list)


class LinkedReviewSummary(BaseModel):
    """Permitted summary of Day 11 evaluations linked to an AI generation's snapshot."""

    usage_review_count: int = 0
    latest_usage_outcome: UsageOutcome | None = None
    latest_usefulness_rating: int | None = None
    triage_review_count: int = 0
    latest_category_correct: CorrectnessAssessment | None = None
    latest_urgency_correct: CorrectnessAssessment | None = None
    quality_review_count: int = 0
    latest_quality_decision: QualityDecision | None = None


class AIGenerationItem(BaseModel):
    """Safe, evidence-based audit DTO for a single AI generation attempt."""

    id: str
    ticket_id: str
    initiated_by_user_id: str | None = None
    initiated_by_name: str | None = None
    ai_output_id: str | None = None
    output_type: AIGenerationOutputType
    output_version: int | None = None
    provider: str
    model_name: str | None = None
    model_version: str | None = None
    template_version: str | None = None
    input_language: str | None = None
    output_language: str | None = None
    translation_applied: bool | None = None
    rag_enabled: bool | None = None
    used_fallback: bool
    status: AIGenerationStatus
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int | None = None
    safe_error_code: str | None = None
    evidence_summary: str | None = None
    grounding_status: str
    snapshot_content: str | None = None
    predicted_topic: str | None = None
    predicted_urgency: str | None = None
    confidence: float | None = None
    suggested_next_step: str | None = None
    sources: list[AIGenerationSourceItem] = Field(default_factory=list)
    review_summary: LinkedReviewSummary = Field(default_factory=LinkedReviewSummary)


class TicketAIGenerationsResponse(BaseModel):
    """Paginated AI generation audit records for a permitted ticket."""

    ticket_id: str
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[AIGenerationItem] = Field(default_factory=list)


class TicketActivityItem(BaseModel):
    """Normalized chronological event item for the unified ticket timeline."""

    id: str
    ticket_id: str
    category: ActivityCategoryFilter
    event_type: str
    title: str
    actor_type: str
    actor_user_id: str | None = None
    actor_name: str | None = None
    occurred_at: datetime
    field_change: str | None = None
    description: str
    generation_id: str | None = None
    ai_output_id: str | None = None


class TicketActivityResponse(BaseModel):
    """Unified, deduplicated, paginated timeline for an authorized ticket."""

    ticket_id: str
    category: ActivityCategoryFilter
    sort: str
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[TicketActivityItem] = Field(default_factory=list)


class AIGovernanceDatePoint(BaseModel):
    """Daily count of AI generation attempts and terminal outcomes."""

    date: str
    total: int
    succeeded: int
    failed: int


class AIGovernanceBreakdownItem(BaseModel):
    """Count and percentage share for an output type, provider, or language bucket."""

    key: str
    label: str
    count: int
    percentage: float


class AIGovernanceLatencyStats(BaseModel):
    """Latency summary computed strictly across successful generations with recorded duration."""

    sample_count: int
    average_ms: float | None = None
    min_ms: int | None = None
    max_ms: int | None = None
    p50_ms: int | None = None
    p95_ms: int | None = None


class AIGovernanceAppliedFilters(BaseModel):
    """Echo of server-validated filters applied to AI governance analytics."""

    start_date: date
    end_date: date
    output_type: AIGenerationOutputType | None = None
    provider: str | None = None
    language: str | None = None
    rag_enabled: bool | None = None
    status: AIGenerationStatus | None = None


class AIGovernanceResponse(BaseModel):
    """Admin (or Agent-scoped) AI governance metrics strictly separate from CSAT."""

    period: AnalyticsPeriod
    scope: str
    filters: AIGovernanceAppliedFilters
    total_attempts: int
    completed_attempts: int
    in_progress_count: int
    cancelled_count: int
    succeeded_count: int
    failed_count: int
    success_rate: float | None = None
    failure_rate: float | None = None
    latency: AIGovernanceLatencyStats
    rag_eligible_count: int
    rag_enabled_count: int
    rag_usage_share: float | None = None
    by_date: list[AIGovernanceDatePoint] = Field(default_factory=list)
    by_output_type: list[AIGovernanceBreakdownItem] = Field(default_factory=list)
    by_provider: list[AIGovernanceBreakdownItem] = Field(default_factory=list)
    by_language: list[AIGovernanceBreakdownItem] = Field(default_factory=list)
    ai_quality: AIQualityMetrics
    metric_notes: list[str] = Field(default_factory=list)
