from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.schemas.triage import TicketStatus, TicketUrgency


class SLAState(str, Enum):
    """Supported SLA target compliance states."""

    ON_TRACK = "on_track"
    AT_RISK = "at_risk"
    MET = "met"
    BREACHED = "breached"

    @classmethod
    def _missing_(cls, value: object) -> "SLAState | None":
        if isinstance(value, str):
            normalized = value.strip().lower()
            for member in cls:
                if member.value == normalized:
                    return member
        return None


class SLATargetType(str, Enum):
    """SLA clock target types."""

    FIRST_RESPONSE = "FIRST_RESPONSE"
    RESOLUTION = "RESOLUTION"


class SLAPolicyItem(BaseModel):
    """Configured SLA policy row for an urgency tier."""

    id: str
    urgency: TicketUrgency
    first_response_minutes: int
    resolution_minutes: int
    warning_threshold_percent: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SLAPoliciesListResponse(BaseModel):
    """All urgency-tier SLA policies."""

    items: list[SLAPolicyItem]


class UpdateSLAPolicyRequest(BaseModel):
    """Validated payload for updating one urgency tier's SLA policy."""

    first_response_minutes: int = Field(..., ge=1, le=10080)
    resolution_minutes: int = Field(..., ge=1, le=43200)
    warning_threshold_percent: int = Field(..., ge=1, le=90)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_target_order(self) -> "UpdateSLAPolicyRequest":
        if self.first_response_minutes > self.resolution_minutes:
            raise ValueError(
                "First response target cannot exceed resolution target."
            )
        return self


class SLATargetStatus(BaseModel):
    """Live backend-computed SLA status for either First Response or Resolution."""

    target_type: SLATargetType
    due_at: datetime | None = None
    completed_at: datetime | None = None
    state: SLAState
    minutes_remaining: int | None = None
    warning_threshold_percent: int
    is_active: bool


class TicketSLAEventItem(BaseModel):
    """Audit event row recorded for a ticket's SLA timeline."""

    id: str
    ticket_id: str
    event_type: str
    target_type: SLATargetType
    old_state: str | None = None
    new_state: str
    occurred_at: datetime
    details: str | None = None


class TicketSLAOverviewResponse(BaseModel):
    """Complete SLA targets, states, and event history for one ticket."""

    ticket_id: str
    urgency: TicketUrgency
    ticket_status: TicketStatus
    can_record_first_response: bool
    first_response: SLATargetStatus
    resolution: SLATargetStatus
    events: list[TicketSLAEventItem]


class RecordFirstResponseResult(BaseModel):
    """Response returned when an Agent or Admin marks first response handled."""

    message: str
    recorded: bool
    ticket_id: str
    first_responded_at: datetime
    first_response_sla_state: SLAState
    event: TicketSLAEventItem | None = None


class AdminSLASummaryResponse(BaseModel):
    """Real database-backed SLA compliance summary across stored tickets."""

    at_risk_tickets: int
    first_response_breaches: int
    resolution_breaches: int
    meeting_both_slas: int
    active_evaluated_tickets: int
