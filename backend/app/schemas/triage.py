from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, field_validator

from app.schemas.knowledge import KnowledgeAssistResponse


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
    WAITING_FOR_CUSTOMER = "waiting_for_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"

    @classmethod
    def _missing_(cls, value: object) -> "TicketStatus | None":
        if isinstance(value, str):
            normalized = value.strip().lower()
            for member in cls:
                if member.value == normalized:
                    return member
        return None


ACTIVE_TICKET_STATUSES = {
    TicketStatus.OPEN.value,
    TicketStatus.IN_PROGRESS.value,
    TicketStatus.WAITING_FOR_CUSTOMER.value,
}

TERMINAL_TICKET_STATUSES = {
    TicketStatus.RESOLVED.value,
    TicketStatus.CLOSED.value,
}

ALLOWED_STATUS_TRANSITIONS: dict[TicketStatus, tuple[TicketStatus, ...]] = {
    TicketStatus.OPEN: (
        TicketStatus.IN_PROGRESS,
        TicketStatus.CLOSED,
    ),
    TicketStatus.IN_PROGRESS: (
        TicketStatus.WAITING_FOR_CUSTOMER,
        TicketStatus.RESOLVED,
        TicketStatus.OPEN,
    ),
    TicketStatus.WAITING_FOR_CUSTOMER: (
        TicketStatus.IN_PROGRESS,
        TicketStatus.RESOLVED,
        TicketStatus.OPEN,
    ),
    TicketStatus.RESOLVED: (
        TicketStatus.CLOSED,
        TicketStatus.IN_PROGRESS,
    ),
    TicketStatus.CLOSED: (TicketStatus.OPEN,),
}


def get_allowed_next_statuses(current_status: TicketStatus | str) -> list[TicketStatus]:
    """Return allowed target statuses for a given current ticket status."""
    parsed = (
        current_status
        if isinstance(current_status, TicketStatus)
        else TicketStatus(current_status)
    )
    return list(ALLOWED_STATUS_TRANSITIONS.get(parsed, ()))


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
    use_knowledge_base: bool = Field(
        default=False,
        description="When true, retrieve published Knowledge Base chunks to ground the suggested reply.",
    )
    reply_language: str | None = Field(
        default=None,
        max_length=16,
        description="Optional ISO 639-1 code for the suggested reply (defaults to detected customer language).",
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
    knowledge_assist: KnowledgeAssistResponse | None = None
    detected_language_code: str | None = None
    detected_language_name: str | None = None
    language_detected_at: datetime | None = None
    language_uncertain: bool = False
    triage_output_id: str | None = None
    reply_output_id: str | None = None
