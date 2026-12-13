from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import DateTime, and_, case, cast, func, literal, or_, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.ticket_assignment_history import TicketAssignmentHistory
from app.models.ticket_status_history import TicketStatusHistory
from app.models.user import User
from app.schemas.analytics import (
    AdminAnalyticsOverviewResponse,
    AgentAnalyticsOverviewResponse,
    AgentPerformanceItem,
    AgentPerformanceResponse,
    AnalyticsAppliedFilters,
    AnalyticsGroupBy,
    AnalyticsPeriod,
    CategoryDistributionItem,
    CategoryDistributionResponse,
    SLAPerformanceResponse,
    SLATargetBreakdown,
    SLAUrgencyBreakdownItem,
    StatusDistributionItem,
    StatusDistributionResponse,
    TicketTrendsResponse,
    TrendBucketItem,
    UrgencyDistributionItem,
    UrgencyDistributionResponse,
)
from app.schemas.auth import UserRole
from app.schemas.triage import (
    TERMINAL_TICKET_STATUSES,
    TicketStatus,
    TicketTopic,
    TicketUrgency,
)

MAX_CUSTOM_RANGE_DAYS = 365
DEFAULT_RANGE_DAYS = 30

CATEGORY_LABELS: dict[str, str] = {
    TicketTopic.BILLING.value: "Billing",
    TicketTopic.TECHNICAL_ISSUE.value: "Technical Issue",
    TicketTopic.ACCOUNT_ACCESS.value: "Account Access",
    TicketTopic.ORDER_DELIVERY.value: "Order / Delivery",
    TicketTopic.CANCELLATION.value: "Cancellation",
    TicketTopic.OTHER.value: "Other",
    "uncategorized": "Uncategorized",
}

URGENCY_LABELS: dict[str, str] = {
    TicketUrgency.CRITICAL.value: "Critical",
    TicketUrgency.HIGH.value: "High",
    TicketUrgency.MEDIUM.value: "Medium",
    TicketUrgency.LOW.value: "Low",
    "unspecified": "Unspecified",
}

URGENCY_ORDER: dict[str, int] = {
    TicketUrgency.CRITICAL.value: 0,
    TicketUrgency.HIGH.value: 1,
    TicketUrgency.MEDIUM.value: 2,
    TicketUrgency.LOW.value: 3,
    "unspecified": 4,
}

STATUS_LABELS: dict[str, str] = {
    TicketStatus.OPEN.value: "Open",
    TicketStatus.IN_PROGRESS.value: "In Progress",
    TicketStatus.WAITING_FOR_CUSTOMER.value: "Waiting for Customer",
    TicketStatus.RESOLVED.value: "Resolved",
    TicketStatus.CLOSED.value: "Closed",
}

STATUS_ORDER: list[str] = [
    TicketStatus.OPEN.value,
    TicketStatus.IN_PROGRESS.value,
    TicketStatus.WAITING_FOR_CUSTOMER.value,
    TicketStatus.RESOLVED.value,
    TicketStatus.CLOSED.value,
]


class AnalyticsValidationError(Exception):
    """Raised when analytics query parameters fail validation."""


class AnalyticsPermissionError(Exception):
    """Raised when a caller requests analytics outside their authorized scope."""


@dataclass(frozen=True)
class ResolvedAnalyticsFilters:
    """Validated UTC time window and attribute filters shared across analytics and CSV exports."""

    start: datetime
    end: datetime
    start_date: date
    end_date: date
    group_by: AnalyticsGroupBy
    category: TicketTopic | None = None
    urgency: TicketUrgency | None = None
    status: TicketStatus | None = None
    agent_id: str | None = None

    def to_period_schema(self) -> AnalyticsPeriod:
        return AnalyticsPeriod(
            start=self.start,
            end=self.end,
            start_date=self.start_date,
            end_date=self.end_date,
            timezone="UTC",
            group_by=self.group_by,
        )

    def to_applied_filters_schema(self) -> AnalyticsAppliedFilters:
        return AnalyticsAppliedFilters(
            category=self.category,
            urgency=self.urgency,
            status=self.status,
            agent_id=self.agent_id,
        )


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _dialect_name(db: Session) -> str:
    bind = db.get_bind()
    return bind.dialect.name if bind is not None else "postgresql"


def resolve_analytics_filters(
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    category: TicketTopic | None = None,
    urgency: TicketUrgency | None = None,
    status: TicketStatus | None = None,
    agent_id: str | None = None,
    group_by: AnalyticsGroupBy | None = None,
    is_admin: bool = True,
    current_user_id: str | None = None,
    now: datetime | None = None,
) -> ResolvedAnalyticsFilters:
    """Validate and normalize date range, grouping, and role-scoped filters."""
    if (start_date is None) != (end_date is None):
        raise AnalyticsValidationError(
            "Provide both start_date and end_date, or omit both to use the default last 30 days."
        )

    effective_now = now.astimezone(timezone.utc) if now else _utc_now()
    if start_date is None or end_date is None:
        resolved_end_date = effective_now.date()
        resolved_start_date = resolved_end_date - timedelta(days=DEFAULT_RANGE_DAYS - 1)
    else:
        resolved_start_date = start_date
        resolved_end_date = end_date

    if resolved_start_date > resolved_end_date:
        raise AnalyticsValidationError("start_date cannot be after end_date.")

    span_days = (resolved_end_date - resolved_start_date).days
    if span_days > MAX_CUSTOM_RANGE_DAYS:
        raise AnalyticsValidationError(
            f"Custom date range cannot exceed {MAX_CUSTOM_RANGE_DAYS + 1} days ({MAX_CUSTOM_RANGE_DAYS}-day span)."
        )

    cleaned_agent_id = agent_id.strip() if agent_id and agent_id.strip() else None
    if not is_admin:
        if cleaned_agent_id is not None and cleaned_agent_id != current_user_id:
            raise AnalyticsPermissionError(
                "Agents cannot filter analytics by another agent."
            )
        # Never trust a client-supplied agent_id for agent-scoped queries.
        cleaned_agent_id = None

    if group_by is not None:
        resolved_group_by = group_by
    elif span_days <= 31:
        resolved_group_by = AnalyticsGroupBy.DAY
    elif span_days <= 120:
        resolved_group_by = AnalyticsGroupBy.WEEK
    else:
        resolved_group_by = AnalyticsGroupBy.MONTH

    start_dt = datetime(
        resolved_start_date.year,
        resolved_start_date.month,
        resolved_start_date.day,
        0,
        0,
        0,
        tzinfo=timezone.utc,
    )
    end_dt = datetime(
        resolved_end_date.year,
        resolved_end_date.month,
        resolved_end_date.day,
        0,
        0,
        0,
        tzinfo=timezone.utc,
    ) + timedelta(days=1)

    return ResolvedAnalyticsFilters(
        start=start_dt,
        end=end_dt,
        start_date=resolved_start_date,
        end_date=resolved_end_date,
        group_by=resolved_group_by,
        category=category,
        urgency=urgency,
        status=status,
        agent_id=cleaned_agent_id,
    )


def build_ticket_attribute_conditions(
    filters: ResolvedAnalyticsFilters,
    *,
    scope_agent_id: str | None = None,
) -> list[Any]:
    """Return SQLAlchemy filter conditions for ticket attributes and mandatory authorization scope."""
    conditions: list[Any] = []
    if scope_agent_id is not None:
        conditions.append(Ticket.assigned_to_id == scope_agent_id)
    elif filters.agent_id is not None:
        conditions.append(Ticket.assigned_to_id == filters.agent_id)

    if filters.category is not None:
        conditions.append(Ticket.topic == filters.category.value)
    if filters.urgency is not None:
        conditions.append(Ticket.urgency == filters.urgency.value)
    if filters.status is not None:
        conditions.append(Ticket.status == filters.status.value)
    return conditions


def _seconds_diff_expr(dialect_name: str, start_col: Any, end_col: Any) -> Any:
    if dialect_name == "sqlite":
        return (func.julianday(end_col) - func.julianday(start_col)) * 86400.0
    return func.extract("epoch", end_col - start_col)


def _bucket_expr(dialect_name: str, col: Any, group_by: AnalyticsGroupBy) -> Any:
    if dialect_name == "sqlite":
        if group_by == AnalyticsGroupBy.DAY:
            return func.strftime("%Y-%m-%d", col)
        if group_by == AnalyticsGroupBy.WEEK:
            return func.date(col, "weekday 0", "-6 days")
        return func.strftime("%Y-%m-01", col)

    utc_col = func.timezone("UTC", col)
    if group_by == AnalyticsGroupBy.DAY:
        return func.to_char(utc_col, "YYYY-MM-DD")
    if group_by == AnalyticsGroupBy.WEEK:
        return func.to_char(func.date_trunc("week", utc_col), "YYYY-MM-DD")
    return func.to_char(func.date_trunc("month", utc_col), "YYYY-MM-01")


def _latest_resolution_subquery():
    """Return subquery selecting the latest qualifying 'resolved' status-history row per ticket."""
    ranked = (
        select(
            TicketStatusHistory.ticket_id.label("ticket_id"),
            TicketStatusHistory.created_at.label("resolved_at"),
            TicketStatusHistory.changed_by_id.label("resolved_by_id"),
            func.row_number()
            .over(
                partition_by=TicketStatusHistory.ticket_id,
                order_by=(
                    TicketStatusHistory.created_at.desc(),
                    TicketStatusHistory.id.desc(),
                ),
            )
            .label("rn"),
        )
        .where(TicketStatusHistory.new_status == TicketStatus.RESOLVED.value)
        .subquery("ranked_resolutions")
    )
    return (
        select(
            ranked.c.ticket_id,
            ranked.c.resolved_at,
            ranked.c.resolved_by_id,
        )
        .where(ranked.c.rn == 1)
        .subquery("latest_resolutions")
    )


def _effective_resolved_at_expr(latest_res: Any) -> Any:
    """Return latest qualifying resolution timestamp only when ticket remains in a terminal status."""
    return case(
        (
            Ticket.status.in_(TERMINAL_TICKET_STATUSES),
            func.coalesce(latest_res.c.resolved_at, Ticket.resolved_at),
        ),
        else_=cast(None, DateTime(timezone=True)),
    )


def _target_sla_state_expr(
    *,
    dialect_name: str,
    due_col: Any,
    completed_col: Any,
    now: datetime,
) -> Any:
    """SQL expression mirroring sla_service.compute_target_sla_state for DB-side aggregation."""
    total_sec = _seconds_diff_expr(dialect_name, Ticket.created_at, due_col)
    rem_sec = _seconds_diff_expr(dialect_name, literal(now, type_=DateTime(timezone=True)), due_col)
    warn_pct = func.coalesce(Ticket.sla_warning_threshold_percent, 20)
    valid_due = and_(due_col.is_not(None), due_col >= Ticket.created_at)

    return case(
        (~valid_due, "missing"),
        (and_(completed_col.is_not(None), completed_col <= due_col), "met"),
        (and_(completed_col.is_not(None), completed_col > due_col), "breached"),
        (
            and_(
                completed_col.is_(None),
                Ticket.status == TicketStatus.CLOSED.value,
                Ticket.updated_at > due_col,
            ),
            "breached",
        ),
        (
            and_(
                completed_col.is_(None),
                Ticket.status == TicketStatus.CLOSED.value,
            ),
            "on_track",
        ),
        (and_(completed_col.is_(None), due_col < now), "breached"),
        (
            and_(
                completed_col.is_(None),
                rem_sec >= 0,
                total_sec > 0,
                (rem_sec * 100.0) <= (total_sec * warn_pct),
            ),
            "at_risk",
        ),
        else_="on_track",
    )


def _ticket_sla_outcome_exprs(
    *,
    dialect_name: str,
    effective_resolved_at: Any,
    now: datetime,
):
    """Build SQL expressions for ticket-level and target-level SLA outcomes."""
    fr_state = _target_sla_state_expr(
        dialect_name=dialect_name,
        due_col=Ticket.first_response_due_at,
        completed_col=Ticket.first_responded_at,
        now=now,
    )
    res_completed = case(
        (Ticket.status.in_(TERMINAL_TICKET_STATUSES), effective_resolved_at),
        else_=cast(None, DateTime(timezone=True)),
    )
    res_state = _target_sla_state_expr(
        dialect_name=dialect_name,
        due_col=Ticket.resolution_due_at,
        completed_col=res_completed,
        now=now,
    )

    is_breached = or_(fr_state == "breached", res_state == "breached")
    has_any_valid = or_(fr_state != "missing", res_state != "missing")
    all_valid_met = and_(
        has_any_valid,
        fr_state.in_(("met", "missing")),
        res_state.in_(("met", "missing")),
    )
    is_met = and_(~is_breached, all_valid_met)
    is_missing_only = and_(~is_breached, ~is_met, fr_state == "missing", res_state == "missing")
    return fr_state, res_state, is_met, is_breached, is_missing_only


def _compute_rate(met: int, eligible: int) -> float | None:
    if eligible <= 0:
        return None
    return round((met / eligible) * 100.0, 1)


def _round_seconds(val: Any) -> float | None:
    if val is None:
        return None
    return round(float(val), 1)


def _generate_bucket_sequence(
    start_date: date,
    end_date: date,
    group_by: AnalyticsGroupBy,
) -> list[tuple[str, str]]:
    """Generate ordered (bucket_key, display_label) pairs covering [start_date, end_date]."""
    buckets: list[tuple[str, str]] = []
    seen: set[str] = set()

    if group_by == AnalyticsGroupBy.DAY:
        cursor = start_date
        while cursor <= end_date:
            key = cursor.isoformat()
            label = cursor.strftime("%b %d")
            buckets.append((key, label))
            cursor += timedelta(days=1)
        return buckets

    if group_by == AnalyticsGroupBy.WEEK:
        cursor = start_date - timedelta(days=start_date.weekday())
        while cursor <= end_date:
            key = cursor.isoformat()
            if key not in seen:
                seen.add(key)
                buckets.append((key, f"Wk {cursor.strftime('%b %d')}"))
            cursor += timedelta(days=7)
        return buckets

    cursor = date(start_date.year, start_date.month, 1)
    while cursor <= end_date:
        key = cursor.isoformat()
        if key not in seen:
            seen.add(key)
            buckets.append((key, cursor.strftime("%b %Y")))
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return buckets


def _latest_agent_assignment_subquery(agent_id: str | None = None):
    """Latest assignment timestamp per (ticket_id, to_agent_id) from TicketAssignmentHistory."""
    stmt = select(
        TicketAssignmentHistory.ticket_id.label("ticket_id"),
        TicketAssignmentHistory.to_agent_id.label("to_agent_id"),
        func.max(TicketAssignmentHistory.changed_at).label("assigned_at"),
    )
    if agent_id is not None:
        stmt = stmt.where(TicketAssignmentHistory.to_agent_id == agent_id)
    return stmt.group_by(
        TicketAssignmentHistory.ticket_id,
        TicketAssignmentHistory.to_agent_id,
    ).subquery("latest_agent_assignments")


def get_admin_analytics_overview(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    now: datetime | None = None,
) -> AdminAnalyticsOverviewResponse:
    """Compute organization-wide KPIs for the Admin analytics dashboard in SQL."""
    effective_now = now.astimezone(timezone.utc) if now else _utc_now()
    dialect = _dialect_name(db)
    latest_res = _latest_resolution_subquery()
    eff_res_at = _effective_resolved_at_expr(latest_res)
    attr_conditions = build_ticket_attribute_conditions(filters)

    in_created_period = and_(
        Ticket.created_at >= filters.start,
        Ticket.created_at < filters.end,
    )
    in_resolved_period = and_(
        eff_res_at.is_not(None),
        eff_res_at >= filters.start,
        eff_res_at < filters.end,
    )

    fr_sec_expr = _seconds_diff_expr(dialect, Ticket.created_at, Ticket.first_responded_at)
    res_sec_expr = _seconds_diff_expr(dialect, Ticket.created_at, eff_res_at)
    _, _, is_sla_met, is_sla_breached, _ = _ticket_sla_outcome_exprs(
        dialect_name=dialect,
        effective_resolved_at=eff_res_at,
        now=effective_now,
    )

    stmt = (
        select(
            func.coalesce(
                func.sum(case((in_created_period, 1), else_=0)),
                0,
            ).label("tickets_created"),
            func.coalesce(
                func.sum(case((in_resolved_period, 1), else_=0)),
                0,
            ).label("tickets_resolved"),
            func.coalesce(
                func.sum(
                    case((Ticket.status.notin_(TERMINAL_TICKET_STATUSES), 1), else_=0)
                ),
                0,
            ).label("currently_open"),
            func.avg(
                case(
                    (
                        and_(
                            in_created_period,
                            Ticket.first_responded_at.is_not(None),
                            Ticket.first_responded_at >= Ticket.created_at,
                        ),
                        fr_sec_expr,
                    ),
                    else_=None,
                )
            ).label("avg_fr_seconds"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                in_created_period,
                                Ticket.first_responded_at.is_not(None),
                                Ticket.first_responded_at >= Ticket.created_at,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("fr_eligible_count"),
            func.avg(
                case(
                    (
                        and_(
                            in_resolved_period,
                            eff_res_at >= Ticket.created_at,
                        ),
                        res_sec_expr,
                    ),
                    else_=None,
                )
            ).label("avg_res_seconds"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                in_resolved_period,
                                eff_res_at >= Ticket.created_at,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("res_eligible_count"),
            func.coalesce(
                func.sum(case((and_(in_created_period, is_sla_met), 1), else_=0)),
                0,
            ).label("sla_met_count"),
            func.coalesce(
                func.sum(case((and_(in_created_period, is_sla_breached), 1), else_=0)),
                0,
            ).label("sla_breached_count"),
        )
        .select_from(Ticket)
        .outerjoin(latest_res, Ticket.id == latest_res.c.ticket_id)
    )
    if attr_conditions:
        stmt = stmt.where(*attr_conditions)

    row = db.execute(stmt).one()
    tickets_created = int(row.tickets_created or 0)
    sla_met = int(row.sla_met_count or 0)
    sla_breached = int(row.sla_breached_count or 0)
    sla_eligible = sla_met + sla_breached
    sla_not_measurable = max(0, tickets_created - sla_eligible)

    return AdminAnalyticsOverviewResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        tickets_created=tickets_created,
        tickets_resolved=int(row.tickets_resolved or 0),
        currently_open=int(row.currently_open or 0),
        average_first_response_seconds=_round_seconds(row.avg_fr_seconds),
        first_response_eligible_count=int(row.fr_eligible_count or 0),
        average_resolution_seconds=_round_seconds(row.avg_res_seconds),
        resolution_eligible_count=int(row.res_eligible_count or 0),
        sla_compliance_rate=_compute_rate(sla_met, sla_eligible),
        sla_eligible_count=sla_eligible,
        sla_met_count=sla_met,
        sla_breached_count=sla_breached,
        sla_not_measurable_count=sla_not_measurable,
        metric_notes=[
            "Response and resolution durations use continuous wall-clock UTC elapsed time.",
            "Tickets resolved counts tickets in resolved/closed status using their latest qualifying resolution event.",
            "Currently open reflects a live snapshot of non-terminal tickets matching your attribute filters.",
            "SLA compliance rate excludes tickets without a final measurable outcome (pending or missing SLA deadlines).",
        ],
    )


def get_agent_analytics_overview(
    db: Session,
    *,
    current_user: User,
    filters: ResolvedAnalyticsFilters,
    now: datetime | None = None,
) -> AgentAnalyticsOverviewResponse:
    """Compute Agent-scoped performance KPIs strictly for tickets assigned to current_user."""
    effective_now = now.astimezone(timezone.utc) if now else _utc_now()
    dialect = _dialect_name(db)
    latest_res = _latest_resolution_subquery()
    eff_res_at = _effective_resolved_at_expr(latest_res)
    latest_assign = _latest_agent_assignment_subquery(agent_id=current_user.id)
    eff_assign_at = func.coalesce(latest_assign.c.assigned_at, Ticket.assigned_at)

    attr_conditions = build_ticket_attribute_conditions(
        filters,
        scope_agent_id=current_user.id,
    )

    in_created_period = and_(
        Ticket.created_at >= filters.start,
        Ticket.created_at < filters.end,
    )
    in_assigned_period = and_(
        eff_assign_at.is_not(None),
        eff_assign_at >= filters.start,
        eff_assign_at < filters.end,
    )
    resolved_by_agent_in_period = and_(
        eff_res_at.is_not(None),
        latest_res.c.resolved_by_id == current_user.id,
        eff_res_at >= filters.start,
        eff_res_at < filters.end,
    )

    fr_sec_expr = _seconds_diff_expr(dialect, Ticket.created_at, Ticket.first_responded_at)
    res_sec_expr = _seconds_diff_expr(dialect, Ticket.created_at, eff_res_at)
    _, _, is_sla_met, is_sla_breached, _ = _ticket_sla_outcome_exprs(
        dialect_name=dialect,
        effective_resolved_at=eff_res_at,
        now=effective_now,
    )

    fr_attributed = and_(
        in_created_period,
        Ticket.first_responded_at.is_not(None),
        Ticket.first_responded_by_id == current_user.id,
        Ticket.first_responded_at >= Ticket.created_at,
    )
    fr_unattributed = and_(
        in_created_period,
        Ticket.first_responded_at.is_not(None),
        Ticket.first_responded_by_id.is_(None),
    )

    stmt = (
        select(
            func.coalesce(
                func.sum(case((in_assigned_period, 1), else_=0)),
                0,
            ).label("tickets_assigned_in_period"),
            func.coalesce(
                func.sum(case((in_created_period, 1), else_=0)),
                0,
            ).label("tickets_created"),
            func.coalesce(
                func.sum(
                    case((Ticket.status.notin_(TERMINAL_TICKET_STATUSES), 1), else_=0)
                ),
                0,
            ).label("currently_assigned_active"),
            func.count(Ticket.id).label("currently_assigned_total"),
            func.coalesce(
                func.sum(case((resolved_by_agent_in_period, 1), else_=0)),
                0,
            ).label("tickets_resolved"),
            func.avg(case((fr_attributed, fr_sec_expr), else_=None)).label(
                "avg_fr_seconds"
            ),
            func.coalesce(func.sum(case((fr_attributed, 1), else_=0)), 0).label(
                "fr_eligible_count"
            ),
            func.coalesce(func.sum(case((fr_unattributed, 1), else_=0)), 0).label(
                "fr_unattributed_count"
            ),
            func.avg(
                case(
                    (
                        and_(
                            resolved_by_agent_in_period,
                            eff_res_at >= Ticket.created_at,
                        ),
                        res_sec_expr,
                    ),
                    else_=None,
                )
            ).label("avg_res_seconds"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                resolved_by_agent_in_period,
                                eff_res_at >= Ticket.created_at,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("res_eligible_count"),
            func.coalesce(
                func.sum(case((and_(in_created_period, is_sla_met), 1), else_=0)),
                0,
            ).label("sla_met_count"),
            func.coalesce(
                func.sum(case((and_(in_created_period, is_sla_breached), 1), else_=0)),
                0,
            ).label("sla_breached_count"),
        )
        .select_from(Ticket)
        .outerjoin(latest_res, Ticket.id == latest_res.c.ticket_id)
        .outerjoin(latest_assign, Ticket.id == latest_assign.c.ticket_id)
        .where(*attr_conditions)
    )

    row = db.execute(stmt).one()
    tickets_created = int(row.tickets_created or 0)
    sla_met = int(row.sla_met_count or 0)
    sla_breached = int(row.sla_breached_count or 0)
    sla_eligible = sla_met + sla_breached
    sla_not_measurable = max(0, tickets_created - sla_eligible)
    unattributed_fr = int(row.fr_unattributed_count or 0)

    notes = [
        "All metrics are restricted to tickets currently assigned to your account.",
        "Resolved counts include only tickets whose latest qualifying resolution was recorded by you.",
        "First response duration includes only responses explicitly attributed to your account.",
    ]
    if unattributed_fr > 0:
        notes.append(
            f"{unattributed_fr} ticket(s) in this period had a first response recorded without responder attribution and were excluded from first-response averages."
        )

    return AgentAnalyticsOverviewResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        tickets_assigned_in_period=int(row.tickets_assigned_in_period or 0),
        tickets_created=tickets_created,
        currently_assigned_active=int(row.currently_assigned_active or 0),
        currently_assigned_total=int(row.currently_assigned_total or 0),
        tickets_resolved=int(row.tickets_resolved or 0),
        average_first_response_seconds=_round_seconds(row.avg_fr_seconds),
        first_response_eligible_count=int(row.fr_eligible_count or 0),
        first_response_unattributed_count=unattributed_fr,
        average_resolution_seconds=_round_seconds(row.avg_res_seconds),
        resolution_eligible_count=int(row.res_eligible_count or 0),
        sla_compliance_rate=_compute_rate(sla_met, sla_eligible),
        sla_eligible_count=sla_eligible,
        sla_met_count=sla_met,
        sla_breached_count=sla_breached,
        sla_not_measurable_count=sla_not_measurable,
        metric_notes=notes,
    )


def get_ticket_trends(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
    now: datetime | None = None,
) -> TicketTrendsResponse:
    """Compute time-bucketed created, resolved, and SLA-breached counts in SQL."""
    effective_now = now.astimezone(timezone.utc) if now else _utc_now()
    dialect = _dialect_name(db)
    latest_res = _latest_resolution_subquery()
    eff_res_at = _effective_resolved_at_expr(latest_res)
    attr_conditions = build_ticket_attribute_conditions(
        filters,
        scope_agent_id=scope_agent_id,
    )

    _, _, _, is_sla_breached, _ = _ticket_sla_outcome_exprs(
        dialect_name=dialect,
        effective_resolved_at=eff_res_at,
        now=effective_now,
    )

    created_bucket = _bucket_expr(dialect, Ticket.created_at, filters.group_by).label("bucket")
    created_stmt = (
        select(
            created_bucket,
            func.count(Ticket.id).label("created_count"),
            func.coalesce(
                func.sum(case((is_sla_breached, 1), else_=0)),
                0,
            ).label("breached_count"),
        )
        .select_from(Ticket)
        .outerjoin(latest_res, Ticket.id == latest_res.c.ticket_id)
        .where(
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            *attr_conditions,
        )
        .group_by(created_bucket)
    )
    created_rows = db.execute(created_stmt).all()

    resolved_bucket = _bucket_expr(dialect, eff_res_at, filters.group_by).label("bucket")
    resolved_conditions = [
        eff_res_at.is_not(None),
        eff_res_at >= filters.start,
        eff_res_at < filters.end,
        *attr_conditions,
    ]
    if scope_agent_id is not None:
        resolved_conditions.append(latest_res.c.resolved_by_id == scope_agent_id)

    resolved_stmt = (
        select(
            resolved_bucket,
            func.count(Ticket.id).label("resolved_count"),
        )
        .select_from(Ticket)
        .outerjoin(latest_res, Ticket.id == latest_res.c.ticket_id)
        .where(*resolved_conditions)
        .group_by(resolved_bucket)
    )
    resolved_rows = db.execute(resolved_stmt).all()

    created_map: dict[str, tuple[int, int]] = {
        str(row.bucket): (int(row.created_count or 0), int(row.breached_count or 0))
        for row in created_rows
        if row.bucket is not None
    }
    resolved_map: dict[str, int] = {
        str(row.bucket): int(row.resolved_count or 0)
        for row in resolved_rows
        if row.bucket is not None
    }

    series: list[TrendBucketItem] = []
    total_created = 0
    total_resolved = 0
    total_breached = 0
    for key, label in _generate_bucket_sequence(
        filters.start_date,
        filters.end_date,
        filters.group_by,
    ):
        c_cnt, b_cnt = created_map.get(key, (0, 0))
        r_cnt = resolved_map.get(key, 0)
        total_created += c_cnt
        total_resolved += r_cnt
        total_breached += b_cnt
        series.append(
            TrendBucketItem(
                bucket=key,
                label=label,
                created_count=c_cnt,
                resolved_count=r_cnt,
                breached_count=b_cnt,
            )
        )

    return TicketTrendsResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        total_created=total_created,
        total_resolved=total_resolved,
        total_breached=total_breached,
        series=series,
    )


def get_category_distribution(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
) -> CategoryDistributionResponse:
    """Aggregate ticket counts by persisted category (mapping missing values to Uncategorized)."""
    attr_conditions = build_ticket_attribute_conditions(
        filters,
        scope_agent_id=scope_agent_id,
    )
    normalized_topic = func.coalesce(
        func.nullif(func.lower(func.trim(Ticket.topic)), ""),
        "uncategorized",
    ).label("category_key")

    rows = db.execute(
        select(normalized_topic, func.count(Ticket.id).label("cnt"))
        .select_from(Ticket)
        .where(
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            *attr_conditions,
        )
        .group_by(normalized_topic)
        .order_by(func.count(Ticket.id).desc(), normalized_topic.asc())
    ).all()

    counts: dict[str, int] = {}
    for row in rows:
        raw_key = str(row.category_key or "uncategorized")
        key = raw_key if raw_key in CATEGORY_LABELS else "uncategorized"
        counts[key] = counts.get(key, 0) + int(row.cnt or 0)

    total = sum(counts.values())
    items = [
        CategoryDistributionItem(
            category=cat,
            label=CATEGORY_LABELS.get(cat, cat.replace("_", " ").title()),
            count=cnt,
            percentage=round((cnt / total) * 100.0, 1) if total > 0 else 0.0,
        )
        for cat, cnt in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]

    return CategoryDistributionResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        total_tickets=total,
        items=items,
    )


def get_urgency_distribution(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
) -> UrgencyDistributionResponse:
    """Aggregate ticket counts by persisted urgency (mapping unknown values to Unspecified)."""
    attr_conditions = build_ticket_attribute_conditions(
        filters,
        scope_agent_id=scope_agent_id,
    )
    normalized_urgency = func.coalesce(
        func.nullif(func.lower(func.trim(Ticket.urgency)), ""),
        "unspecified",
    ).label("urgency_key")

    rows = db.execute(
        select(normalized_urgency, func.count(Ticket.id).label("cnt"))
        .select_from(Ticket)
        .where(
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            *attr_conditions,
        )
        .group_by(normalized_urgency)
    ).all()

    counts: dict[str, int] = {}
    for row in rows:
        raw_key = str(row.urgency_key or "unspecified")
        key = raw_key if raw_key in URGENCY_LABELS else "unspecified"
        counts[key] = counts.get(key, 0) + int(row.cnt or 0)

    total = sum(counts.values())
    ordered_keys = [
        TicketUrgency.CRITICAL.value,
        TicketUrgency.HIGH.value,
        TicketUrgency.MEDIUM.value,
        TicketUrgency.LOW.value,
    ]
    if counts.get("unspecified", 0) > 0:
        ordered_keys.append("unspecified")

    items = (
        [
            UrgencyDistributionItem(
                urgency=urg,
                label=URGENCY_LABELS[urg],
                count=counts.get(urg, 0),
                percentage=round((counts.get(urg, 0) / total) * 100.0, 1),
            )
            for urg in ordered_keys
        ]
        if total > 0
        else []
    )

    return UrgencyDistributionResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        total_tickets=total,
        items=items,
    )


def get_status_distribution(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
) -> StatusDistributionResponse:
    """Aggregate current lifecycle status counts for tickets created in the selected period."""
    attr_conditions = build_ticket_attribute_conditions(
        filters,
        scope_agent_id=scope_agent_id,
    )
    rows = db.execute(
        select(Ticket.status, func.count(Ticket.id).label("cnt"))
        .select_from(Ticket)
        .where(
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            *attr_conditions,
        )
        .group_by(Ticket.status)
    ).all()

    counts = {str(row.status): int(row.cnt or 0) for row in rows}
    total = sum(counts.values())

    items = (
        [
            StatusDistributionItem(
                status=st,
                label=STATUS_LABELS.get(st, st),
                count=counts.get(st, 0),
                percentage=round((counts.get(st, 0) / total) * 100.0, 1),
            )
            for st in STATUS_ORDER
        ]
        if total > 0
        else []
    )

    return StatusDistributionResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        total_tickets=total,
        basis="created_at_in_period",
        items=items,
    )


def get_agent_performance(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    now: datetime | None = None,
) -> AgentPerformanceResponse:
    """Compute per-agent workload, throughput, response/resolution times, and SLA compliance (Admin only)."""
    effective_now = now.astimezone(timezone.utc) if now else _utc_now()
    dialect = _dialect_name(db)
    latest_res = _latest_resolution_subquery()
    eff_res_at = _effective_resolved_at_expr(latest_res)

    # Identify agents to include (active verified agents, or the filtered agent_id)
    agent_query = select(User).where(
        User.role == UserRole.AGENT.value,
        User.is_verified.is_(True),
    )
    if filters.agent_id is not None:
        agent_query = select(User).where(User.id == filters.agent_id)
    else:
        agent_query = agent_query.where(User.is_active.is_(True))

    agents = db.scalars(agent_query.order_by(User.name.asc(), User.email.asc())).all()
    if not agents:
        return AgentPerformanceResponse(
            period=filters.to_period_schema(),
            filters=filters.to_applied_filters_schema(),
            items=[],
        )

    agent_ids = [agent.id for agent in agents]
    attr_conditions = build_ticket_attribute_conditions(filters)

    # 1. Active workload snapshot (current non-terminal tickets assigned per agent)
    workload_rows = db.execute(
        select(
            Ticket.assigned_to_id.label("agent_id"),
            func.count(Ticket.id).label("active_workload"),
        )
        .select_from(Ticket)
        .where(
            Ticket.assigned_to_id.in_(agent_ids),
            Ticket.status.notin_(TERMINAL_TICKET_STATUSES),
            *attr_conditions,
        )
        .group_by(Ticket.assigned_to_id)
    ).all()
    workload_map = {str(r.agent_id): int(r.active_workload or 0) for r in workload_rows}

    # 2. Distinct tickets assigned to each agent in [start, end)
    # Use assignment history when available; supplement with Ticket.assigned_at when no history exists.
    hist_assign_rows = db.execute(
        select(
            TicketAssignmentHistory.to_agent_id.label("agent_id"),
            func.count(func.distinct(TicketAssignmentHistory.ticket_id)).label("assigned_cnt"),
        )
        .select_from(TicketAssignmentHistory)
        .join(Ticket, Ticket.id == TicketAssignmentHistory.ticket_id)
        .where(
            TicketAssignmentHistory.to_agent_id.in_(agent_ids),
            TicketAssignmentHistory.changed_at >= filters.start,
            TicketAssignmentHistory.changed_at < filters.end,
            *attr_conditions,
        )
        .group_by(TicketAssignmentHistory.to_agent_id)
    ).all()
    assigned_map = {str(r.agent_id): int(r.assigned_cnt or 0) for r in hist_assign_rows}

    # Fallback for tickets directly assigned in fixtures without TicketAssignmentHistory rows
    no_hist_exists = ~select(TicketAssignmentHistory.id).where(
        TicketAssignmentHistory.ticket_id == Ticket.id,
        TicketAssignmentHistory.to_agent_id == Ticket.assigned_to_id,
    ).exists()
    direct_assign_rows = db.execute(
        select(
            Ticket.assigned_to_id.label("agent_id"),
            func.count(Ticket.id).label("assigned_cnt"),
        )
        .select_from(Ticket)
        .where(
            Ticket.assigned_to_id.in_(agent_ids),
            Ticket.assigned_at.is_not(None),
            Ticket.assigned_at >= filters.start,
            Ticket.assigned_at < filters.end,
            no_hist_exists,
            *attr_conditions,
        )
        .group_by(Ticket.assigned_to_id)
    ).all()
    for r in direct_assign_rows:
        aid = str(r.agent_id)
        assigned_map[aid] = assigned_map.get(aid, 0) + int(r.assigned_cnt or 0)

    # 3. Resolved in period and avg resolution duration attributed by latest resolving actor
    res_sec_expr = _seconds_diff_expr(dialect, Ticket.created_at, eff_res_at)
    resolved_rows = db.execute(
        select(
            latest_res.c.resolved_by_id.label("agent_id"),
            func.count(Ticket.id).label("resolved_cnt"),
            func.avg(
                case((eff_res_at >= Ticket.created_at, res_sec_expr), else_=None)
            ).label("avg_res_seconds"),
            func.coalesce(
                func.sum(case((eff_res_at >= Ticket.created_at, 1), else_=0)),
                0,
            ).label("res_eligible_cnt"),
        )
        .select_from(Ticket)
        .join(latest_res, Ticket.id == latest_res.c.ticket_id)
        .where(
            latest_res.c.resolved_by_id.in_(agent_ids),
            eff_res_at.is_not(None),
            eff_res_at >= filters.start,
            eff_res_at < filters.end,
            *attr_conditions,
        )
        .group_by(latest_res.c.resolved_by_id)
    ).all()
    resolved_map = {
        str(r.agent_id): (
            int(r.resolved_cnt or 0),
            _round_seconds(r.avg_res_seconds),
            int(r.res_eligible_cnt or 0),
        )
        for r in resolved_rows
    }

    # 4. First response duration attributed to first_responded_by_id
    fr_sec_expr = _seconds_diff_expr(dialect, Ticket.created_at, Ticket.first_responded_at)
    fr_rows = db.execute(
        select(
            Ticket.first_responded_by_id.label("agent_id"),
            func.avg(fr_sec_expr).label("avg_fr_seconds"),
            func.count(Ticket.id).label("fr_eligible_cnt"),
        )
        .select_from(Ticket)
        .where(
            Ticket.first_responded_by_id.in_(agent_ids),
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            Ticket.first_responded_at.is_not(None),
            Ticket.first_responded_at >= Ticket.created_at,
            *attr_conditions,
        )
        .group_by(Ticket.first_responded_by_id)
    ).all()
    fr_map = {
        str(r.agent_id): (_round_seconds(r.avg_fr_seconds), int(r.fr_eligible_cnt or 0))
        for r in fr_rows
    }

    # 5. SLA compliance per currently assigned agent for tickets created in [start, end)
    _, _, is_sla_met, is_sla_breached, _ = _ticket_sla_outcome_exprs(
        dialect_name=dialect,
        effective_resolved_at=eff_res_at,
        now=effective_now,
    )
    sla_rows = db.execute(
        select(
            Ticket.assigned_to_id.label("agent_id"),
            func.coalesce(func.sum(case((is_sla_met, 1), else_=0)), 0).label("met_cnt"),
            func.coalesce(func.sum(case((is_sla_breached, 1), else_=0)), 0).label(
                "breached_cnt"
            ),
        )
        .select_from(Ticket)
        .outerjoin(latest_res, Ticket.id == latest_res.c.ticket_id)
        .where(
            Ticket.assigned_to_id.in_(agent_ids),
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            *attr_conditions,
        )
        .group_by(Ticket.assigned_to_id)
    ).all()
    sla_map = {
        str(r.agent_id): (int(r.met_cnt or 0), int(r.breached_cnt or 0))
        for r in sla_rows
    }

    items: list[AgentPerformanceItem] = []
    for agent in agents:
        aid = agent.id
        resolved_cnt, avg_res_sec, res_eligible = resolved_map.get(aid, (0, None, 0))
        avg_fr_sec, fr_eligible = fr_map.get(aid, (None, 0))
        sla_met, sla_breached = sla_map.get(aid, (0, 0))
        sla_eligible = sla_met + sla_breached
        items.append(
            AgentPerformanceItem(
                agent_id=aid,
                name=agent.name,
                email=agent.email,
                is_active=agent.is_active,
                active_workload=workload_map.get(aid, 0),
                tickets_assigned_in_period=assigned_map.get(aid, 0),
                tickets_resolved_in_period=resolved_cnt,
                average_first_response_seconds=avg_fr_sec,
                first_response_eligible_count=fr_eligible,
                average_resolution_seconds=avg_res_sec,
                resolution_eligible_count=res_eligible,
                sla_compliance_rate=_compute_rate(sla_met, sla_eligible),
                sla_eligible_count=sla_eligible,
                sla_met_count=sla_met,
                sla_breached_count=sla_breached,
            )
        )

    return AgentPerformanceResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        items=items,
    )


def get_sla_performance(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
    now: datetime | None = None,
) -> SLAPerformanceResponse:
    """Aggregate SLA compliance, breach counts, target breakdowns, and urgency tiers in SQL."""
    effective_now = now.astimezone(timezone.utc) if now else _utc_now()
    dialect = _dialect_name(db)
    latest_res = _latest_resolution_subquery()
    eff_res_at = _effective_resolved_at_expr(latest_res)
    attr_conditions = build_ticket_attribute_conditions(
        filters,
        scope_agent_id=scope_agent_id,
    )

    fr_state, res_state, is_met, is_breached, is_missing_only = _ticket_sla_outcome_exprs(
        dialect_name=dialect,
        effective_resolved_at=eff_res_at,
        now=effective_now,
    )
    normalized_urgency = func.coalesce(
        func.nullif(func.lower(func.trim(Ticket.urgency)), ""),
        "unspecified",
    ).label("urgency_key")

    rows = db.execute(
        select(
            normalized_urgency,
            func.count(Ticket.id).label("total"),
            func.coalesce(func.sum(case((is_met, 1), else_=0)), 0).label("met_cnt"),
            func.coalesce(func.sum(case((is_breached, 1), else_=0)), 0).label("breached_cnt"),
            func.coalesce(func.sum(case((is_missing_only, 1), else_=0)), 0).label(
                "missing_only_cnt"
            ),
            func.coalesce(func.sum(case((fr_state == "met", 1), else_=0)), 0).label("fr_met"),
            func.coalesce(func.sum(case((fr_state == "breached", 1), else_=0)), 0).label(
                "fr_breached"
            ),
            func.coalesce(func.sum(case((fr_state == "on_track", 1), else_=0)), 0).label(
                "fr_on_track"
            ),
            func.coalesce(func.sum(case((fr_state == "at_risk", 1), else_=0)), 0).label(
                "fr_at_risk"
            ),
            func.coalesce(func.sum(case((fr_state == "missing", 1), else_=0)), 0).label(
                "fr_missing"
            ),
            func.coalesce(func.sum(case((res_state == "met", 1), else_=0)), 0).label("res_met"),
            func.coalesce(func.sum(case((res_state == "breached", 1), else_=0)), 0).label(
                "res_breached"
            ),
            func.coalesce(func.sum(case((res_state == "on_track", 1), else_=0)), 0).label(
                "res_on_track"
            ),
            func.coalesce(func.sum(case((res_state == "at_risk", 1), else_=0)), 0).label(
                "res_at_risk"
            ),
            func.coalesce(func.sum(case((res_state == "missing", 1), else_=0)), 0).label(
                "res_missing"
            ),
        )
        .select_from(Ticket)
        .outerjoin(latest_res, Ticket.id == latest_res.c.ticket_id)
        .where(
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            *attr_conditions,
        )
        .group_by(normalized_urgency)
    ).all()

    total_tickets = 0
    total_met = 0
    total_breached = 0
    total_missing_only = 0

    fr_counts = {"met": 0, "breached": 0, "on_track": 0, "at_risk": 0, "missing": 0}
    res_counts = {"met": 0, "breached": 0, "on_track": 0, "at_risk": 0, "missing": 0}
    urgency_agg: dict[str, dict[str, int]] = {}

    for row in rows:
        raw_urg = str(row.urgency_key or "unspecified")
        urg = raw_urg if raw_urg in URGENCY_LABELS else "unspecified"
        row_total = int(row.total or 0)
        row_met = int(row.met_cnt or 0)
        row_breached = int(row.breached_cnt or 0)
        row_missing = int(row.missing_only_cnt or 0)

        total_tickets += row_total
        total_met += row_met
        total_breached += row_breached
        total_missing_only += row_missing

        fr_counts["met"] += int(row.fr_met or 0)
        fr_counts["breached"] += int(row.fr_breached or 0)
        fr_counts["on_track"] += int(row.fr_on_track or 0)
        fr_counts["at_risk"] += int(row.fr_at_risk or 0)
        fr_counts["missing"] += int(row.fr_missing or 0)

        res_counts["met"] += int(row.res_met or 0)
        res_counts["breached"] += int(row.res_breached or 0)
        res_counts["on_track"] += int(row.res_on_track or 0)
        res_counts["at_risk"] += int(row.res_at_risk or 0)
        res_counts["missing"] += int(row.res_missing or 0)

        bucket = urgency_agg.setdefault(urg, {"total": 0, "met": 0, "breached": 0})
        bucket["total"] += row_total
        bucket["met"] += row_met
        bucket["breached"] += row_breached

    eligible = total_met + total_breached
    not_measurable = max(0, total_tickets - eligible)
    in_progress = max(0, not_measurable - total_missing_only)

    by_urgency = [
        SLAUrgencyBreakdownItem(
            urgency=urg,
            label=URGENCY_LABELS[urg],
            total=vals["total"],
            eligible=vals["met"] + vals["breached"],
            met=vals["met"],
            breached=vals["breached"],
            not_measurable=max(0, vals["total"] - (vals["met"] + vals["breached"])),
            compliance_rate=_compute_rate(vals["met"], vals["met"] + vals["breached"]),
        )
        for urg, vals in sorted(
            urgency_agg.items(),
            key=lambda item: URGENCY_ORDER.get(item[0], 99),
        )
    ]

    return SLAPerformanceResponse(
        period=filters.to_period_schema(),
        filters=filters.to_applied_filters_schema(),
        total_tickets=total_tickets,
        eligible_count=eligible,
        met_count=total_met,
        breached_count=total_breached,
        not_measurable_count=not_measurable,
        in_progress_count=in_progress,
        missing_or_invalid_count=total_missing_only,
        compliance_rate=_compute_rate(total_met, eligible),
        first_response=SLATargetBreakdown(**fr_counts),
        resolution=SLATargetBreakdown(**res_counts),
        by_urgency=by_urgency,
    )
