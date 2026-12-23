from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_active_user, require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.analytics import (
    AdminAnalyticsOverviewResponse,
    AgentAnalyticsOverviewResponse,
    AgentPerformanceResponse,
    AnalyticsGroupBy,
    CategoryDistributionResponse,
    FeedbackQualityAnalyticsResponse,
    SLAPerformanceResponse,
    StatusDistributionResponse,
    TicketTrendsResponse,
    UrgencyDistributionResponse,
)
from app.schemas.audit import (
    AIGenerationOutputType,
    AIGenerationStatus,
    AIGovernanceResponse,
)
from app.schemas.feedback import ReviewType
from app.schemas.triage import TicketStatus, TicketTopic, TicketUrgency
from app.services.ai_governance_service import (
    get_ai_governance_analytics,
    stream_ai_governance_csv,
)
from app.services.feedback_analytics_service import get_feedback_quality_analytics
from app.services.analytics_service import (
    AnalyticsPermissionError,
    AnalyticsValidationError,
    ResolvedAnalyticsFilters,
    get_admin_analytics_overview,
    get_agent_analytics_overview,
    get_agent_performance,
    get_category_distribution,
    get_sla_performance,
    get_status_distribution,
    get_ticket_trends,
    get_urgency_distribution,
    resolve_analytics_filters,
)
from app.services.csv_export_service import (
    build_export_headers,
    stream_agent_performance_csv,
    stream_distributions_csv,
    stream_sla_performance_csv,
    stream_tickets_csv,
)

router = APIRouter(tags=["analytics"])

_DB_UNAVAILABLE_DETAIL = (
    "Database unavailable. Confirm PostgreSQL is running and migrations are applied."
)


def _resolve_filters_or_http(
    *,
    start_date: date | None,
    end_date: date | None,
    category: TicketTopic | None,
    urgency: TicketUrgency | None,
    status: TicketStatus | None,
    agent_id: str | None,
    group_by: AnalyticsGroupBy | None,
    is_admin: bool,
    current_user_id: str,
) -> ResolvedAnalyticsFilters:
    try:
        return resolve_analytics_filters(
            start_date=start_date,
            end_date=end_date,
            category=category,
            urgency=urgency,
            status=status,
            agent_id=agent_id,
            group_by=group_by,
            is_admin=is_admin,
            current_user_id=current_user_id,
        )
    except AnalyticsPermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail={"code": "INSUFFICIENT_PERMISSIONS", "message": str(exc)},
        ) from exc
    except AnalyticsValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def get_admin_analytics_filters(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: TicketTopic | None = Query(default=None),
    urgency: TicketUrgency | None = Query(default=None),
    status: TicketStatus | None = Query(default=None),
    agent_id: str | None = Query(default=None, max_length=36),
    group_by: AnalyticsGroupBy | None = Query(default=None),
    current_admin: User = Depends(require_admin),
) -> ResolvedAnalyticsFilters:
    """Shared Pydantic-validated filter dependency for Admin analytics and CSV exports."""
    return _resolve_filters_or_http(
        start_date=start_date,
        end_date=end_date,
        category=category,
        urgency=urgency,
        status=status,
        agent_id=agent_id,
        group_by=group_by,
        is_admin=True,
        current_user_id=current_admin.id,
    )


def get_agent_analytics_filters(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: TicketTopic | None = Query(default=None),
    urgency: TicketUrgency | None = Query(default=None),
    status: TicketStatus | None = Query(default=None),
    agent_id: str | None = Query(default=None, max_length=36),
    group_by: AnalyticsGroupBy | None = Query(default=None),
    current_user: User = Depends(require_active_user),
) -> ResolvedAnalyticsFilters:
    """Shared Pydantic-validated filter dependency enforcing Agent scope."""
    return _resolve_filters_or_http(
        start_date=start_date,
        end_date=end_date,
        category=category,
        urgency=urgency,
        status=status,
        agent_id=agent_id,
        group_by=group_by,
        is_admin=False,
        current_user_id=current_user.id,
    )


@router.get("/admin/analytics/overview", response_model=AdminAnalyticsOverviewResponse)
def admin_analytics_overview(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminAnalyticsOverviewResponse:
    """Return organization-wide analytics overview KPIs (Admin only)."""
    try:
        return get_admin_analytics_overview(db=db, filters=filters)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/admin/analytics/ticket-trends", response_model=TicketTrendsResponse)
def admin_ticket_trends(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TicketTrendsResponse:
    """Return time-series ticket volume and SLA breach trends (Admin only)."""
    try:
        return get_ticket_trends(db=db, filters=filters)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/admin/analytics/category-distribution",
    response_model=CategoryDistributionResponse,
)
def admin_category_distribution(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryDistributionResponse:
    """Return ticket counts by category (Admin only)."""
    try:
        return get_category_distribution(db=db, filters=filters)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/admin/analytics/urgency-distribution",
    response_model=UrgencyDistributionResponse,
)
def admin_urgency_distribution(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UrgencyDistributionResponse:
    """Return ticket counts by urgency tier (Admin only)."""
    try:
        return get_urgency_distribution(db=db, filters=filters)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/admin/analytics/status-distribution",
    response_model=StatusDistributionResponse,
)
def admin_status_distribution(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StatusDistributionResponse:
    """Return ticket counts by lifecycle status (Admin only)."""
    try:
        return get_status_distribution(db=db, filters=filters)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/admin/analytics/agent-performance",
    response_model=AgentPerformanceResponse,
)
def admin_agent_performance(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AgentPerformanceResponse:
    """Return per-agent workload and performance metrics (Admin only)."""
    try:
        return get_agent_performance(db=db, filters=filters)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/admin/analytics/sla-performance", response_model=SLAPerformanceResponse)
def admin_sla_performance(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SLAPerformanceResponse:
    """Return organization-wide SLA compliance and breach analytics (Admin only)."""
    try:
        return get_sla_performance(db=db, filters=filters)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/admin/reports/tickets.csv")
def export_admin_tickets_csv(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export filtered organization-wide ticket summary as UTF-8 CSV (Admin only)."""
    now = datetime.now(timezone.utc)
    filename = f"ticket-summary-{now.strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        stream_tickets_csv(db=db, filters=filters, generated_at=now),
        media_type="text/csv; charset=utf-8",
        headers=build_export_headers(filename=filename, filters=filters, generated_at=now),
    )


@router.get("/admin/reports/distributions.csv")
def export_admin_distributions_csv(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export category and urgency distribution report as UTF-8 CSV (Admin only)."""
    now = datetime.now(timezone.utc)
    filename = f"category-urgency-distribution-{now.strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        stream_distributions_csv(db=db, filters=filters, generated_at=now),
        media_type="text/csv; charset=utf-8",
        headers=build_export_headers(filename=filename, filters=filters, generated_at=now),
    )


@router.get("/admin/reports/agents.csv")
def export_admin_agents_csv(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export agent workload and performance report as UTF-8 CSV (Admin only)."""
    now = datetime.now(timezone.utc)
    filename = f"agent-workload-performance-{now.strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        stream_agent_performance_csv(db=db, filters=filters, generated_at=now),
        media_type="text/csv; charset=utf-8",
        headers=build_export_headers(filename=filename, filters=filters, generated_at=now),
    )


@router.get("/admin/reports/sla.csv")
def export_admin_sla_csv(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export SLA performance and urgency breakdown report as UTF-8 CSV (Admin only)."""
    now = datetime.now(timezone.utc)
    filename = f"sla-performance-{now.strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        stream_sla_performance_csv(db=db, filters=filters, generated_at=now),
        media_type="text/csv; charset=utf-8",
        headers=build_export_headers(filename=filename, filters=filters, generated_at=now),
    )


@router.get("/agent/analytics/overview", response_model=AgentAnalyticsOverviewResponse)
def agent_analytics_overview(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AgentAnalyticsOverviewResponse:
    """Return performance overview KPIs strictly scoped to the authenticated Agent."""
    try:
        return get_agent_analytics_overview(
            db=db,
            current_user=current_user,
            filters=filters,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/agent/analytics/ticket-trends", response_model=TicketTrendsResponse)
def agent_ticket_trends(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> TicketTrendsResponse:
    """Return ticket volume trends strictly scoped to the authenticated Agent."""
    try:
        return get_ticket_trends(
            db=db,
            filters=filters,
            scope_agent_id=current_user.id,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/agent/analytics/category-distribution",
    response_model=CategoryDistributionResponse,
)
def agent_category_distribution(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> CategoryDistributionResponse:
    """Return category distribution strictly scoped to the authenticated Agent."""
    try:
        return get_category_distribution(
            db=db,
            filters=filters,
            scope_agent_id=current_user.id,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/agent/analytics/urgency-distribution",
    response_model=UrgencyDistributionResponse,
)
def agent_urgency_distribution(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> UrgencyDistributionResponse:
    """Return urgency distribution strictly scoped to the authenticated Agent."""
    try:
        return get_urgency_distribution(
            db=db,
            filters=filters,
            scope_agent_id=current_user.id,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/agent/analytics/status-distribution",
    response_model=StatusDistributionResponse,
)
def agent_status_distribution(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> StatusDistributionResponse:
    """Return lifecycle status distribution strictly scoped to the authenticated Agent."""
    try:
        return get_status_distribution(
            db=db,
            filters=filters,
            scope_agent_id=current_user.id,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/agent/analytics/sla-performance", response_model=SLAPerformanceResponse)
def agent_sla_performance(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> SLAPerformanceResponse:
    """Return SLA compliance and breach analytics strictly scoped to the authenticated Agent."""
    try:
        return get_sla_performance(
            db=db,
            filters=filters,
            scope_agent_id=current_user.id,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/agent/reports/tickets.csv")
def export_agent_tickets_csv(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export filtered tickets assigned to the authenticated Agent as UTF-8 CSV."""
    now = datetime.now(timezone.utc)
    filename = f"my-tickets-summary-{now.strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        stream_tickets_csv(
            db=db,
            filters=filters,
            scope_agent_id=current_user.id,
            generated_at=now,
        ),
        media_type="text/csv; charset=utf-8",
        headers=build_export_headers(filename=filename, filters=filters, generated_at=now),
    )


@router.get(
    "/admin/analytics/feedback-quality",
    response_model=FeedbackQualityAnalyticsResponse,
)
def admin_feedback_quality_analytics(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    language: str | None = Query(default=None, max_length=16),
    provider: str | None = Query(default=None, max_length=64),
    review_type: ReviewType | None = Query(default=None),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FeedbackQualityAnalyticsResponse:
    """Return separated customer satisfaction and internal AI quality metrics across the organization (Admin only)."""
    try:
        return get_feedback_quality_analytics(
            db=db,
            filters=filters,
            scope_agent_id=None,
            language=language,
            provider=provider,
            review_type=review_type,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/agent/analytics/feedback-quality",
    response_model=FeedbackQualityAnalyticsResponse,
)
def agent_feedback_quality_analytics(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    language: str | None = Query(default=None, max_length=16),
    provider: str | None = Query(default=None, max_length=64),
    review_type: ReviewType | None = Query(default=None),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> FeedbackQualityAnalyticsResponse:
    """Return customer feedback and personal AI review metrics scoped to the authenticated Agent."""
    try:
        return get_feedback_quality_analytics(
            db=db,
            filters=filters,
            scope_agent_id=current_user.id,
            language=language,
            provider=provider,
            review_type=review_type,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/admin/analytics/ai-governance",
    response_model=AIGovernanceResponse,
)
def admin_ai_governance_analytics(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    output_type: AIGenerationOutputType | None = Query(default=None),
    provider: str | None = Query(default=None, max_length=64),
    language: str | None = Query(default=None, max_length=16),
    rag_enabled: bool | None = Query(default=None),
    generation_status: AIGenerationStatus | None = Query(default=None),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AIGovernanceResponse:
    """Return organization-wide AI operational governance & quality aggregates (Admin only)."""
    try:
        return get_ai_governance_analytics(
            db,
            filters=filters,
            scope_agent_id=None,
            output_type=output_type,
            provider=provider,
            language=language,
            rag_enabled=rag_enabled,
            status=generation_status,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/admin/analytics/ai-governance/export")
def export_admin_ai_governance_csv(
    filters: ResolvedAnalyticsFilters = Depends(get_admin_analytics_filters),
    output_type: AIGenerationOutputType | None = Query(default=None),
    provider: str | None = Query(default=None, max_length=64),
    language: str | None = Query(default=None, max_length=16),
    rag_enabled: bool | None = Query(default=None),
    generation_status: AIGenerationStatus | None = Query(default=None),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export safe AI generation operational metadata as UTF-8 CSV (Admin only)."""
    now = datetime.now(timezone.utc)
    filename = f"ai-governance-audit-{now.strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        stream_ai_governance_csv(
            db,
            filters=filters,
            output_type=output_type,
            provider=provider,
            language=language,
            rag_enabled=rag_enabled,
            status=generation_status,
            generated_at=now,
        ),
        media_type="text/csv; charset=utf-8",
        headers=build_export_headers(filename=filename, filters=filters, generated_at=now),
    )


@router.get(
    "/agent/analytics/ai-governance",
    response_model=AIGovernanceResponse,
)
def agent_ai_governance_analytics(
    filters: ResolvedAnalyticsFilters = Depends(get_agent_analytics_filters),
    output_type: AIGenerationOutputType | None = Query(default=None),
    provider: str | None = Query(default=None, max_length=64),
    language: str | None = Query(default=None, max_length=16),
    rag_enabled: bool | None = Query(default=None),
    generation_status: AIGenerationStatus | None = Query(default=None),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> AIGovernanceResponse:
    """Return AI governance metrics strictly scoped to the authenticated Agent's assigned tickets."""
    try:
        return get_ai_governance_analytics(
            db,
            filters=filters,
            scope_agent_id=current_user.id,
            output_type=output_type,
            provider=provider,
            language=language,
            rag_enabled=rag_enabled,
            status=generation_status,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc
