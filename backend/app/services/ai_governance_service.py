from collections.abc import Iterator
import csv
from datetime import datetime, timezone
import io
import math
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.ai_generation import AIGeneration
from app.models.ai_output_review import AIOutputReview
from app.models.ticket import Ticket
from app.schemas.audit import (
    AIGenerationOutputType,
    AIGenerationStatus,
    AIGovernanceAppliedFilters,
    AIGovernanceBreakdownItem,
    AIGovernanceDatePoint,
    AIGovernanceLatencyStats,
    AIGovernanceResponse,
)
from app.schemas.feedback import ReviewType
from app.services.analytics_service import (
    ResolvedAnalyticsFilters,
    _compute_rate,
    build_ticket_attribute_conditions,
)
from app.services.csv_export_service import (
    MAX_CSV_EXPORT_ROWS,
    _csv_row_bytes,
    _format_iso_utc,
)
from app.services.feedback_analytics_service import compute_ai_quality_metrics

_OUTPUT_TYPE_LABELS: dict[str, str] = {
    "TRIAGE_ANALYSIS": "Triage Analysis",
    "REPLY_DRAFT": "Reply Draft",
    "TRANSLATION": "Translation",
    "LANGUAGE_DETECTION": "Language Detection",
}


def _percentile(sorted_values: list[int], pct: float) -> float | None:
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return round(float(sorted_values[0]), 2)
    rank = (len(sorted_values) - 1) * pct
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(float(sorted_values[low]), 2)
    interpolated = sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (rank - low)
    return round(interpolated, 2)


def _build_generation_conditions(
    filters: ResolvedAnalyticsFilters,
    *,
    scope_agent_id: str | None = None,
    output_type: AIGenerationOutputType | None = None,
    provider: str | None = None,
    language: str | None = None,
    rag_enabled: bool | None = None,
    status: AIGenerationStatus | None = None,
) -> tuple[list[Any], str | None, str | None]:
    cleaned_provider = provider.strip().lower() if provider and provider.strip() else None
    cleaned_language = language.strip().lower() if language and language.strip() else None

    ticket_conditions = build_ticket_attribute_conditions(
        filters, scope_agent_id=scope_agent_id
    )
    conditions: list[Any] = [
        AIGeneration.started_at >= filters.start,
        AIGeneration.started_at < filters.end,
        *ticket_conditions,
    ]
    if output_type is not None:
        conditions.append(AIGeneration.output_type == output_type.value)
    if cleaned_provider is not None:
        conditions.append(func.lower(AIGeneration.provider) == cleaned_provider)
    if cleaned_language is not None:
        conditions.append(
            func.lower(
                func.coalesce(
                    AIGeneration.output_language,
                    AIGeneration.input_language,
                )
            )
            == cleaned_language
        )
    if rag_enabled is not None:
        conditions.append(AIGeneration.rag_enabled.is_(rag_enabled))
    if status is not None:
        conditions.append(AIGeneration.status == status.value)

    return conditions, cleaned_provider, cleaned_language


def get_ai_governance_analytics(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
    output_type: AIGenerationOutputType | None = None,
    provider: str | None = None,
    language: str | None = None,
    rag_enabled: bool | None = None,
    status: AIGenerationStatus | None = None,
) -> AIGovernanceResponse:
    """Compute database-aggregated AI operational & Day 11 quality governance metrics."""
    conditions, cleaned_provider, cleaned_language = _build_generation_conditions(
        filters,
        scope_agent_id=scope_agent_id,
        output_type=output_type,
        provider=provider,
        language=language,
        rag_enabled=rag_enabled,
        status=status,
    )

    summary_stmt = (
        select(
            func.count(AIGeneration.id).label("total_attempts"),
            func.coalesce(
                func.sum(
                    case((AIGeneration.status == AIGenerationStatus.SUCCEEDED.value, 1), else_=0)
                ),
                0,
            ).label("succeeded"),
            func.coalesce(
                func.sum(
                    case((AIGeneration.status == AIGenerationStatus.FAILED.value, 1), else_=0)
                ),
                0,
            ).label("failed"),
            func.coalesce(
                func.sum(
                    case((AIGeneration.status == AIGenerationStatus.STARTED.value, 1), else_=0)
                ),
                0,
            ).label("in_progress"),
            func.coalesce(
                func.sum(
                    case((AIGeneration.status == AIGenerationStatus.CANCELLED.value, 1), else_=0)
                ),
                0,
            ).label("cancelled"),
            func.coalesce(
                func.sum(case((AIGeneration.rag_enabled.is_not(None), 1), else_=0)),
                0,
            ).label("rag_eligible"),
            func.coalesce(
                func.sum(case((AIGeneration.rag_enabled.is_(True), 1), else_=0)),
                0,
            ).label("rag_enabled_cnt"),
        )
        .select_from(AIGeneration)
        .join(Ticket, AIGeneration.ticket_id == Ticket.id)
        .where(*conditions)
    )
    summary = db.execute(summary_stmt).one()

    total_attempts = int(summary.total_attempts or 0)
    succeeded_count = int(summary.succeeded or 0)
    failed_count = int(summary.failed or 0)
    in_progress_count = int(summary.in_progress or 0)
    cancelled_count = int(summary.cancelled or 0)
    completed_attempts = succeeded_count + failed_count
    rag_eligible_count = int(summary.rag_eligible or 0)
    rag_enabled_count = int(summary.rag_enabled_cnt or 0)

    # Latency distribution across valid SUCCEEDED durations only
    durations = [
        int(d)
        for d in db.scalars(
            select(AIGeneration.duration_ms)
            .select_from(AIGeneration)
            .join(Ticket, AIGeneration.ticket_id == Ticket.id)
            .where(
                *conditions,
                AIGeneration.status == AIGenerationStatus.SUCCEEDED.value,
                AIGeneration.duration_ms.is_not(None),
                AIGeneration.duration_ms >= 0,
            )
            .order_by(AIGeneration.duration_ms.asc())
        ).all()
    ]
    sample_count = len(durations)
    latency = AIGovernanceLatencyStats(
        sample_count=sample_count,
        average_ms=(
            round(sum(durations) / sample_count, 2) if sample_count > 0 else None
        ),
        min_ms=durations[0] if sample_count > 0 else None,
        max_ms=durations[-1] if sample_count > 0 else None,
        p50_ms=_percentile(durations, 0.50),
        p95_ms=_percentile(durations, 0.95),
    )

    # Generations by date
    day_expr = func.date(AIGeneration.started_at)
    date_rows = db.execute(
        select(
            day_expr.label("day"),
            func.count(AIGeneration.id).label("total"),
            func.coalesce(
                func.sum(
                    case((AIGeneration.status == AIGenerationStatus.SUCCEEDED.value, 1), else_=0)
                ),
                0,
            ).label("succeeded"),
            func.coalesce(
                func.sum(
                    case((AIGeneration.status == AIGenerationStatus.FAILED.value, 1), else_=0)
                ),
                0,
            ).label("failed"),
        )
        .select_from(AIGeneration)
        .join(Ticket, AIGeneration.ticket_id == Ticket.id)
        .where(*conditions)
        .group_by(day_expr)
        .order_by(day_expr.asc())
    ).all()
    by_date = [
        AIGovernanceDatePoint(
            date=str(row.day),
            total=int(row.total or 0),
            succeeded=int(row.succeeded or 0),
            failed=int(row.failed or 0),
        )
        for row in date_rows
    ]

    # Generations by output type
    type_rows = db.execute(
        select(AIGeneration.output_type, func.count(AIGeneration.id).label("cnt"))
        .select_from(AIGeneration)
        .join(Ticket, AIGeneration.ticket_id == Ticket.id)
        .where(*conditions)
        .group_by(AIGeneration.output_type)
        .order_by(func.count(AIGeneration.id).desc())
    ).all()
    by_output_type = [
        AIGovernanceBreakdownItem(
            key=str(row.output_type),
            label=_OUTPUT_TYPE_LABELS.get(str(row.output_type), str(row.output_type)),
            count=int(row.cnt or 0),
            percentage=_compute_rate(int(row.cnt or 0), total_attempts) or 0.0,
        )
        for row in type_rows
    ]

    # Generations by provider
    provider_rows = db.execute(
        select(AIGeneration.provider, func.count(AIGeneration.id).label("cnt"))
        .select_from(AIGeneration)
        .join(Ticket, AIGeneration.ticket_id == Ticket.id)
        .where(*conditions)
        .group_by(AIGeneration.provider)
        .order_by(func.count(AIGeneration.id).desc())
    ).all()
    by_provider = [
        AIGovernanceBreakdownItem(
            key=str(row.provider),
            label=str(row.provider),
            count=int(row.cnt or 0),
            percentage=_compute_rate(int(row.cnt or 0), total_attempts) or 0.0,
        )
        for row in provider_rows
    ]

    # Generations by language
    lang_col = func.coalesce(
        AIGeneration.output_language,
        AIGeneration.input_language,
        "unspecified",
    )
    lang_rows = db.execute(
        select(lang_col.label("lang"), func.count(AIGeneration.id).label("cnt"))
        .select_from(AIGeneration)
        .join(Ticket, AIGeneration.ticket_id == Ticket.id)
        .where(*conditions)
        .group_by(lang_col)
        .order_by(func.count(AIGeneration.id).desc())
    ).all()
    by_language = [
        AIGovernanceBreakdownItem(
            key=str(row.lang),
            label="Not recorded" if row.lang == "unspecified" else str(row.lang).upper(),
            count=int(row.cnt or 0),
            percentage=_compute_rate(int(row.cnt or 0), total_attempts) or 0.0,
        )
        for row in lang_rows
    ]

    ai_quality = compute_ai_quality_metrics(
        db,
        filters=filters,
        scope_agent_id=scope_agent_id,
        language=cleaned_language,
        provider=cleaned_provider,
        output_type=(
            output_type.value
            if output_type in (AIGenerationOutputType.TRIAGE_ANALYSIS, AIGenerationOutputType.REPLY_DRAFT)
            else None
        ),
    )

    return AIGovernanceResponse(
        period=filters.to_period_schema(),
        scope="agent" if scope_agent_id is not None else "organization",
        filters=AIGovernanceAppliedFilters(
            start_date=filters.start_date,
            end_date=filters.end_date,
            output_type=output_type,
            provider=cleaned_provider,
            language=cleaned_language,
            rag_enabled=rag_enabled,
            status=status,
        ),
        total_attempts=total_attempts,
        completed_attempts=completed_attempts,
        in_progress_count=in_progress_count,
        cancelled_count=cancelled_count,
        succeeded_count=succeeded_count,
        failed_count=failed_count,
        success_rate=_compute_rate(succeeded_count, completed_attempts),
        failure_rate=_compute_rate(failed_count, completed_attempts),
        latency=latency,
        rag_eligible_count=rag_eligible_count,
        rag_enabled_count=rag_enabled_count,
        rag_usage_share=_compute_rate(rag_enabled_count, rag_eligible_count),
        by_date=by_date,
        by_output_type=by_output_type,
        by_provider=by_provider,
        by_language=by_language,
        ai_quality=ai_quality,
        metric_notes=[
            "Generation success rate = succeeded / (succeeded + failed); in-progress and cancelled attempts are excluded from completed attempts and reported separately.",
            "Average and percentile latency include only successful generations with a recorded positive duration.",
            "RAG usage share divides RAG-enabled generations by generations where RAG applicability was recorded (rag_enabled is known).",
            "Customer satisfaction metrics are excluded from AI governance metrics and reported separately.",
        ],
    )


def stream_ai_governance_csv(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    output_type: AIGenerationOutputType | None = None,
    provider: str | None = None,
    language: str | None = None,
    rag_enabled: bool | None = None,
    status: AIGenerationStatus | None = None,
    generated_at: datetime | None = None,
) -> Iterator[bytes]:
    """Stream operational AI generation metadata CSV (excludes prompts, customer text, replies, secrets)."""
    effective_now = generated_at or datetime.now(timezone.utc)
    period_start_iso = filters.start.strftime("%Y-%m-%dT%H:%M:%SZ")
    period_end_iso = filters.end.strftime("%Y-%m-%dT%H:%M:%SZ")
    generated_iso = effective_now.strftime("%Y-%m-%dT%H:%M:%SZ")

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")

    yield _csv_row_bytes(
        writer,
        buf,
        [
            "generation_id",
            "ticket_id",
            "output_type",
            "status",
            "provider",
            "model_name",
            "template_version",
            "input_language",
            "output_language",
            "translation_applied",
            "rag_enabled",
            "used_fallback",
            "started_at_utc",
            "completed_at_utc",
            "duration_ms",
            "safe_error_code",
            "initiated_by_user_id",
            "ai_output_id",
            "latest_usage_outcome",
            "latest_quality_decision",
            "report_period_start_utc",
            "report_period_end_utc",
            "generated_at_utc",
        ],
    )

    conditions, _, _ = _build_generation_conditions(
        filters,
        scope_agent_id=None,
        output_type=output_type,
        provider=provider,
        language=language,
        rag_enabled=rag_enabled,
        status=status,
    )

    gens = db.scalars(
        select(AIGeneration)
        .select_from(AIGeneration)
        .join(Ticket, AIGeneration.ticket_id == Ticket.id)
        .where(*conditions)
        .order_by(AIGeneration.started_at.desc(), AIGeneration.id.desc())
        .limit(MAX_CSV_EXPORT_ROWS)
    ).all()

    output_ids = [g.ai_output_id for g in gens if g.ai_output_id]
    usage_by_out: dict[str, str] = {}
    quality_by_out: dict[str, str] = {}
    if output_ids:
        revs = db.scalars(
            select(AIOutputReview)
            .where(AIOutputReview.ai_output_id.in_(output_ids))
            .order_by(AIOutputReview.updated_at.asc())
        ).all()
        for rev in revs:
            if rev.review_type == ReviewType.AGENT_USAGE.value and rev.usage_outcome:
                usage_by_out[rev.ai_output_id] = rev.usage_outcome
            elif rev.review_type == ReviewType.HUMAN_QUALITY_REVIEW.value and rev.overall_decision:
                quality_by_out[rev.ai_output_id] = rev.overall_decision

    for gen in gens:
        yield _csv_row_bytes(
            writer,
            buf,
            [
                gen.id,
                gen.ticket_id,
                gen.output_type,
                gen.status,
                gen.provider,
                gen.model_name or "",
                gen.template_version or "",
                gen.input_language or "",
                gen.output_language or "",
                "" if gen.translation_applied is None else str(gen.translation_applied).lower(),
                "" if gen.rag_enabled is None else str(gen.rag_enabled).lower(),
                str(gen.used_fallback).lower(),
                _format_iso_utc(gen.started_at),
                _format_iso_utc(gen.completed_at),
                "" if gen.duration_ms is None else str(gen.duration_ms),
                gen.safe_error_code or "",
                gen.initiated_by_user_id or "",
                gen.ai_output_id or "",
                usage_by_out.get(gen.ai_output_id or "", ""),
                quality_by_out.get(gen.ai_output_id or "", ""),
                period_start_iso,
                period_end_iso,
                generated_iso,
            ],
        )
