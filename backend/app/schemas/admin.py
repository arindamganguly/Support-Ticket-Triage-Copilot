from datetime import datetime

from pydantic import BaseModel, field_validator

from app.schemas.auth import UserRole
from app.schemas.sla import SLAState
from app.schemas.ticket import AssignedAgentSummary
from app.schemas.triage import TicketStatus, TicketTopic, TicketUrgency


class AdminOverviewResponse(BaseModel):
    """High-level platform counts for the Admin dashboard."""

    total_users: int
    admin_count: int
    agent_count: int
    active_users: int
    disabled_users: int
    total_tickets: int


class AdminUserItem(BaseModel):
    """Safe user record displayed in Admin User Management."""

    id: str
    name: str
    email: str
    role: UserRole
    is_verified: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdminUsersListResponse(BaseModel):
    """Paginated list of users for Admins."""

    items: list[AdminUserItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class UpdateUserRoleRequest(BaseModel):
    """Payload to change a user's role."""

    role: UserRole

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class UpdateUserStatusRequest(BaseModel):
    """Payload to activate or deactivate a user account."""

    is_active: bool


class AdminUserActionResponse(BaseModel):
    """Response returned after updating a user's role or status."""

    message: str
    user: AdminUserItem


class AdminTicketItem(BaseModel):
    """Saved ticket record with optional owner details for Admin oversight."""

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
    owner_id: str | None = None
    owner_name: str | None = None
    owner_email: str | None = None
    assigned_to_id: str | None = None
    assigned_agent: AssignedAgentSummary | None = None
    assigned_at: datetime | None = None
    first_response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    first_responded_at: datetime | None = None
    first_response_sla_state: SLAState | None = None
    resolution_sla_state: SLAState | None = None


class AdminTicketsListResponse(BaseModel):
    """Paginated list of all saved tickets across users."""

    items: list[AdminTicketItem]
    total: int
    page: int
    page_size: int
    total_pages: int
