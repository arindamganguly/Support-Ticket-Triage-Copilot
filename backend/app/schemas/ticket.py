from datetime import datetime
from pydantic import BaseModel, Field

from app.schemas.sla import SLAState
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


class StatusHistoryActorSummary(BaseModel):
    """Safe user summary shown for status change timeline entries."""

    id: str
    name: str
    email: str
    role: str


class TicketStatusHistoryItem(BaseModel):
    """Single chronological ticket status change entry."""

    id: str
    ticket_id: str
    old_status: TicketStatus | None = None
    new_status: TicketStatus
    changed_by: StatusHistoryActorSummary
    note: str | None = None
    created_at: datetime


class TicketStatusHistoryResponse(BaseModel):
    """Authorized status timeline and allowed actions for a ticket."""

    ticket_id: str
    current_status: TicketStatus
    allowed_next_statuses: list[TicketStatus]
    can_update_status: bool
    items: list[TicketStatusHistoryItem]


class UpdateTicketStatusRequest(BaseModel):
    """Request payload for updating a ticket's lifecycle status."""

    new_status: TicketStatus
    note: str | None = Field(default=None, max_length=1000)
    expected_status: TicketStatus | None = None


class UpdateTicketStatusResponse(BaseModel):
    """Response returned after a validated, atomic status change."""

    message: str
    ticket_id: str
    status: TicketStatus
    updated_at: datetime
    allowed_next_statuses: list[TicketStatus]
    history_entry: TicketStatusHistoryItem


class TicketStatusCountsResponse(BaseModel):
    """Permission-scoped ticket counts grouped by lifecycle status."""

    open: int
    in_progress: int
    waiting_for_customer: int
    resolved: int
    closed: int
    total: int
    scope: str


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
    first_response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    first_responded_at: datetime | None = None
    first_response_sla_state: SLAState | None = None
    resolution_sla_state: SLAState | None = None
    detected_language_code: str | None = None
    detected_language_name: str | None = None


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
    updated_at: datetime
    assigned_agent: AssignedAgentSummary | None = None
    assigned_at: datetime | None = None
    can_update_status: bool = False
    allowed_next_statuses: list[TicketStatus] = []
    first_response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    first_responded_at: datetime | None = None
    resolved_at: datetime | None = None
    first_response_sla_state: SLAState | None = None
    resolution_sla_state: SLAState | None = None
    can_record_first_response: bool = False
    detected_language_code: str | None = None
    detected_language_name: str | None = None
    language_detected_at: datetime | None = None
