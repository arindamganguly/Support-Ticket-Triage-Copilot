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


class FeedbackQualityAppliedFilters(AnalyticsAppliedFilters):
    """Echo of validated server-side filters applied to feedback & quality analytics."""

    language: str | None = None
    provider: str | None = None
    review_type: str | None = None


class RatingBucketItem(BaseModel):
    """Count and share for one 1-5 rating score."""

    rating: int
    label: str
    count: int
    percentage: float


class CustomerSatisfactionMetrics(BaseModel):
    """Customer satisfaction aggregates strictly separate from internal AI evaluations."""

    submission_count: int
    average_rating: float | None = None
    rating_distribution: list[RatingBucketItem]
    eligible_opportunity_count: int
    responded_opportunity_count: int
    response_rate: float | None = None


class DimensionRubricAverage(BaseModel):
    """Average human quality score and sample size for a single rubric dimension."""

    dimension: str
    label: str
    average: float | None = None
    count: int


class AIQualityMetrics(BaseModel):
    """Internal agent usage, triage correctness, and human rubric quality aggregates."""

    total_usage_reviews: int
    used_as_generated_count: int
    edited_count: int
    rejected_count: int
    used_as_generated_rate: float | None = None
    edited_rate: float | None = None
    rejected_rate: float | None = None
    usefulness_rating_count: int
    average_usefulness_rating: float | None = None

    total_triage_reviews: int
    category_yes_count: int
    category_no_count: int
    category_unsure_count: int
    category_missing_count: int
    category_decided_count: int
    category_correctness_rate: float | None = None

    urgency_yes_count: int
    urgency_no_count: int
    urgency_unsure_count: int
    urgency_missing_count: int
    urgency_decided_count: int
    urgency_correctness_rate: float | None = None

    total_quality_reviews: int
    pass_count: int
    needs_improvement_count: int
    fail_count: int
    rubric_dimensions: list[DimensionRubricAverage]


class FeedbackQualityAnalyticsResponse(BaseModel):
    """Separated Customer Satisfaction & Internal AI Quality analytics response."""

    period: AnalyticsPeriod
    scope: str
    filters: FeedbackQualityAppliedFilters
    customer_satisfaction: CustomerSatisfactionMetrics
    ai_quality: AIQualityMetrics
    metric_notes: list[str] = Field(default_factory=list)
