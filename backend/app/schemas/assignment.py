from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, field_validator

from app.schemas.admin import AdminTicketItem
from app.schemas.sla import SLAState
from app.schemas.ticket import AssignedAgentSummary
from app.schemas.triage import TicketStatus, TicketTopic, TicketUrgency


class AssignmentFilter(str, Enum):
    """Filter values for ticket assignment queues."""

    ALL = "all"
    ASSIGNED = "assigned"
    UNASSIGNED = "unassigned"


class AssignTicketRequest(BaseModel):
    """Payload for assigning or reassigning a ticket to an active Agent."""

    agent_id: str = Field(..., min_length=1, max_length=36)
    expected_assigned_to_id: str | None = Field(default=None, max_length=36)

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Target agent_id is required.")
        return cleaned


class TicketAssignmentHistoryItem(BaseModel):
    """Single historical assignment/reassignment audit record."""

    id: str
    ticket_id: str
    from_agent: AssignedAgentSummary | None = None
    to_agent: AssignedAgentSummary
    changed_by: AssignedAgentSummary
    changed_at: datetime


class TicketAssignmentHistoryResponse(BaseModel):
    """List of assignment transitions for one ticket."""

    items: list[TicketAssignmentHistoryItem]


class AssignTicketResponse(BaseModel):
    """Response returned after assigning or reassigning a ticket."""

    message: str
    changed: bool
    assignment_history_id: str | None = None
    ticket: AdminTicketItem


class AgentWorkloadItem(BaseModel):
    """Database-aggregated workload counts for an active verified Agent."""

    agent_id: str
    name: str
    email: str
    active_ticket_count: int
    open_count: int
    in_progress_count: int
    waiting_for_customer_count: int
    total_assigned_count: int


class AgentWorkloadListResponse(BaseModel):
    """List of active verified Agents and their current workload."""

    items: list[AgentWorkloadItem]


class AgentTicketItem(BaseModel):
    """Ticket record displayed inside an Agent's assigned queue."""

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
    assigned_at: datetime | None = None
    first_response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    first_responded_at: datetime | None = None
    first_response_sla_state: SLAState | None = None
    resolution_sla_state: SLAState | None = None


class AgentTicketsListResponse(BaseModel):
    """Paginated list of tickets assigned to the authenticated Agent."""

    items: list[AgentTicketItem]
    total: int
    page: int
    page_size: int
    total_pages: int
