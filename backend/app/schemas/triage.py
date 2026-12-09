from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class TicketTopic(str, Enum):
    """Allowed support ticket topic taxonomy."""

    BILLING = "billing"
    TECHNICAL_ISSUE = "technical_issue"
    ACCOUNT_ACCESS = "account_access"
    ORDER_DELIVERY = "order_delivery"
    CANCELLATION = "cancellation"
    OTHER = "other"


class TicketUrgency(str, Enum):
    """Allowed urgency levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TicketStatus(str, Enum):
    """Allowed lifecycle statuses for support tickets."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING = "pending"
    RESOLVED = "resolved"
    CLOSED = "closed"


ACTIVE_TICKET_STATUSES = {
    TicketStatus.OPEN.value,
    TicketStatus.IN_PROGRESS.value,
    TicketStatus.PENDING.value,
}

TERMINAL_TICKET_STATUSES = {
    TicketStatus.RESOLVED.value,
    TicketStatus.CLOSED.value,
}


URGENCY_TO_PRIORITY_SCORE: dict[TicketUrgency, int] = {
    TicketUrgency.LOW: 1,
    TicketUrgency.MEDIUM: 2,
    TicketUrgency.HIGH: 3,
    TicketUrgency.CRITICAL: 4,
}


class TriageRequest(BaseModel):
    """Request payload for triaging a single support ticket."""

    ticket_text: str = Field(
        ...,
        max_length=10000,
        description="Raw customer support ticket text.",
    )

    @field_validator("ticket_text")
    @classmethod
    def validate_non_empty_ticket(cls, value: str) -> str:
        """Ensure ticket_text is not empty or whitespace-only."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Ticket text must not be empty.")
        return cleaned


class LLMTriageOutput(BaseModel):
    """Structured output contract expected from the LLM provider."""

    topic: TicketTopic
    urgency: TicketUrgency
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str = Field(..., min_length=1, max_length=600)
    suggested_next_step: str = Field(..., min_length=1, max_length=600)
    draft_reply: str = Field(..., min_length=1, max_length=3000)
    human_review_required: bool = False


class TriageAnalysis(BaseModel):
    """Validated triage analysis produced by the triage service prior to persistence."""

    topic: TicketTopic
    urgency: TicketUrgency
    priority_score: int = Field(..., ge=1, le=4)
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str
    suggested_next_step: str
    draft_reply: str
    human_review_required: bool
    provider: str
    used_fallback: bool
    fallback_reason: str | None = None


class TriageResponse(TriageAnalysis):
    """API response returned for a triaged and persisted support ticket."""

    ticket_id: str
    created_at: datetime
