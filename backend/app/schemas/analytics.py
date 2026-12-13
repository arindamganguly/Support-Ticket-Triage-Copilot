from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.triage import TicketStatus, TicketTopic, TicketUrgency


class AnalyticsGroupBy(str, Enum):
    """Supported time-bucket granularities for trend charts."""

    DAY = "day"
    WEEK = "week"
    MONTH = "month"


class AnalyticsPeriod(BaseModel):
    """Normalized UTC period metadata returned with every analytics response."""

    start: datetime
    end: datetime
    start_date: date
    end_date: date
    timezone: str = "UTC"
    group_by: AnalyticsGroupBy


class AnalyticsAppliedFilters(BaseModel):
    """Echo of validated server-side filters applied to the query."""

    category: TicketTopic | None = None
    urgency: TicketUrgency | None = None
    status: TicketStatus | None = None
    agent_id: str | None = None


class AdminAnalyticsOverviewResponse(BaseModel):
    """Organization-wide analytics overview KPIs for Admins."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    tickets_created: int
    tickets_resolved: int
    currently_open: int
    average_first_response_seconds: float | None = None
    first_response_eligible_count: int
    average_resolution_seconds: float | None = None
    resolution_eligible_count: int
    sla_compliance_rate: float | None = None
    sla_eligible_count: int
    sla_met_count: int
    sla_breached_count: int
    sla_not_measurable_count: int
    metric_notes: list[str] = Field(default_factory=list)


class AgentAnalyticsOverviewResponse(BaseModel):
    """Scoped performance overview KPIs for the authenticated Agent."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    tickets_assigned_in_period: int
    tickets_created: int
    currently_assigned_active: int
    currently_assigned_total: int
    tickets_resolved: int
    average_first_response_seconds: float | None = None
    first_response_eligible_count: int
    first_response_unattributed_count: int
    average_resolution_seconds: float | None = None
    resolution_eligible_count: int
    sla_compliance_rate: float | None = None
    sla_eligible_count: int
    sla_met_count: int
    sla_breached_count: int
    sla_not_measurable_count: int
    metric_notes: list[str] = Field(default_factory=list)


class TrendBucketItem(BaseModel):
    """Single time bucket in the ticket volume and SLA breach trend."""

    bucket: str
    label: str
    created_count: int
    resolved_count: int
    breached_count: int


class TicketTrendsResponse(BaseModel):
    """Time-series ticket volume and SLA breach counts."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    total_created: int
    total_resolved: int
    total_breached: int
    series: list[TrendBucketItem]


class CategoryDistributionItem(BaseModel):
    """Ticket count and share for one persisted category."""

    category: str
    label: str
    count: int
    percentage: float


class CategoryDistributionResponse(BaseModel):
    """Category breakdown across tickets created in the selected period."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    total_tickets: int
    items: list[CategoryDistributionItem]


class UrgencyDistributionItem(BaseModel):
    """Ticket count and share for one persisted urgency tier."""

    urgency: str
    label: str
    count: int
    percentage: float


class UrgencyDistributionResponse(BaseModel):
    """Urgency breakdown across tickets created in the selected period."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    total_tickets: int
    items: list[UrgencyDistributionItem]


class StatusDistributionItem(BaseModel):
    """Ticket count and share for one lifecycle status."""

    status: str
    label: str
    count: int
    percentage: float


class StatusDistributionResponse(BaseModel):
    """Status breakdown across tickets in the selected scope."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    total_tickets: int
    basis: str
    items: list[StatusDistributionItem]


class AgentPerformanceItem(BaseModel):
    """Consistent workload and performance metrics for one Agent (Admin only)."""

    agent_id: str
    name: str
    email: str
    is_active: bool
    active_workload: int
    tickets_assigned_in_period: int
    tickets_resolved_in_period: int
    average_first_response_seconds: float | None = None
    first_response_eligible_count: int
    average_resolution_seconds: float | None = None
    resolution_eligible_count: int
    sla_compliance_rate: float | None = None
    sla_eligible_count: int
    sla_met_count: int
    sla_breached_count: int


class AgentPerformanceResponse(BaseModel):
    """Organization-wide Agent performance comparison table (Admin only)."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    items: list[AgentPerformanceItem]


class SLATargetBreakdown(BaseModel):
    """Target-level SLA state counts."""

    met: int
    breached: int
    on_track: int
    at_risk: int
    missing: int


class SLAUrgencyBreakdownItem(BaseModel):
    """SLA compliance breakdown for a single urgency tier."""

    urgency: str
    label: str
    total: int
    eligible: int
    met: int
    breached: int
    not_measurable: int
    compliance_rate: float | None = None


class SLAPerformanceResponse(BaseModel):
    """SLA compliance, breach, and target-level analytics."""

    period: AnalyticsPeriod
    filters: AnalyticsAppliedFilters
    total_tickets: int
    eligible_count: int
    met_count: int
    breached_count: int
    not_measurable_count: int
    in_progress_count: int
    missing_or_invalid_count: int
    compliance_rate: float | None = None
    first_response: SLATargetBreakdown
    resolution: SLATargetBreakdown
    by_urgency: list[SLAUrgencyBreakdownItem]
