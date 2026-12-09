from datetime import datetime
from pydantic import BaseModel

from app.schemas.triage import TicketStatus, TicketTopic, TicketUrgency


class SampleTicket(BaseModel):
    """Synthetic labeled sample ticket used for demo and evaluation."""

    id: str
    ticket_text: str
    expected_topic: TicketTopic
    expected_urgency: TicketUrgency
    expected_human_review: bool = False


class SampleTicketsResponse(BaseModel):
    """Response payload listing sample tickets."""

    total: int
    tickets: list[SampleTicket]
    dataset_note: str


class AssignedAgentSummary(BaseModel):
    """Minimal safe summary of a user assigned to or auditing a ticket."""

    id: str
    name: str
    email: str


class TicketHistoryItem(BaseModel):
    """Compact summary of a saved ticket record for paginated history lists."""

    ticket_id: str
    ticket_preview: str
    topic: TicketTopic
    urgency: TicketUrgency
    status: TicketStatus = TicketStatus.OPEN
    priority_score: int
    confidence: float
    human_review_required: bool
    provider: str
    used_fallback: bool
    created_at: datetime
    assigned_agent: AssignedAgentSummary | None = None
    assigned_at: datetime | None = None


class TicketHistoryListResponse(BaseModel):
    """Paginated response containing saved ticket summaries ordered newest first."""

    items: list[TicketHistoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class TicketDetailResponse(BaseModel):
    """Full stored ticket and saved AI triage result."""

    ticket_id: str
    ticket_text: str
    topic: TicketTopic
    urgency: TicketUrgency
    status: TicketStatus = TicketStatus.OPEN
    priority_score: int
    confidence: float
    reason: str
    suggested_next_step: str
    draft_reply: str
    human_review_required: bool
    provider: str
    used_fallback: bool
    fallback_reason: str | None = None
    created_at: datetime
    assigned_agent: AssignedAgentSummary | None = None
    assigned_at: datetime | None = None
