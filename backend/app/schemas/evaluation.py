from pydantic import BaseModel, Field

from app.schemas.triage import TicketTopic, TicketUrgency


class EvaluationRunRequest(BaseModel):
    """Optional parameters for running an evaluation."""

    manual_minutes_per_ticket: float = Field(default=4.0, ge=0.1, le=120.0)
    assisted_minutes_per_ticket: float = Field(default=1.5, ge=0.0, le=120.0)


class TicketEvaluationResult(BaseModel):
    """Per-ticket comparison between expected labels and triage prediction."""

    id: str
    ticket_text: str
    expected_topic: TicketTopic
    expected_urgency: TicketUrgency
    predicted_topic: TicketTopic
    predicted_urgency: TicketUrgency
    priority_score: int = Field(..., ge=1, le=4)
    confidence: float = Field(..., ge=0.0, le=1.0)
    topic_correct: bool
    urgency_correct: bool
    exact_match: bool
    human_review_required: bool
    reason: str
    used_fallback: bool
    provider: str
    error: str | None = None


class EvaluationSummaryResponse(BaseModel):
    """Aggregated evaluation metrics and per-ticket comparison results."""

    total_tickets: int
    topic_correct: int
    topic_accuracy: float
    urgency_correct: int
    urgency_accuracy: float
    exact_match_correct: int
    exact_match_accuracy: float
    fallback_count: int
    fallback_rate: float
    manual_minutes_per_ticket: float
    assisted_minutes_per_ticket: float
    estimated_minutes_saved: float
    provider: str
    used_fallback_any: bool
    dataset_note: str
    results: list[TicketEvaluationResult]
