from collections.abc import Iterator
import csv
from datetime import datetime, timezone
import io

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.models.ticket import Ticket
from app.models.user import User
from app.services.analytics_service import (
    CATEGORY_LABELS,
    STATUS_LABELS,
    URGENCY_LABELS,
    ResolvedAnalyticsFilters,
    build_ticket_attribute_conditions,
    get_agent_performance,
    get_category_distribution,
    get_sla_performance,
    get_urgency_distribution,
)
from app.services.sla_service import evaluate_ticket_sla_snapshot
from app.services.ticket_history_service import (
    _ensure_utc,
    _ensure_utc_optional,
    build_ticket_preview,
)

MAX_CSV_EXPORT_ROWS = 10000
_FORMULA_TRIGGER_CHARS = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: object) -> str:
    """Escape untrusted cell values against spreadsheet formula injection (CWE-1236).

    Any string whose raw or left-trimmed text begins with '=', '+', '-', '@', '\\t',
    or '\\r' is prefixed with a single quote (') so spreadsheet applications treat it
    strictly as literal text.
    """
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    if text[0] in _FORMULA_TRIGGER_CHARS or text.lstrip()[:1] in _FORMULA_TRIGGER_CHARS:
        return "'" + text
    return text


def _format_iso_utc(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return _ensure_utc(dt).strftime("%Y-%m-%dT%H:%M:%SZ")


def _csv_row_bytes(writer: csv.writer, buf: io.StringIO, row: list[object]) -> bytes:
    buf.seek(0)
    buf.truncate(0)
    writer.writerow([sanitize_csv_cell(col) for col in row])
    return buf.getvalue().encode("utf-8")


def build_export_headers(
    *,
    filename: str,
    filters: ResolvedAnalyticsFilters,
    generated_at: datetime,
) -> dict[str, str]:
    """Build standard CSV download and report metadata headers."""
    return {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
        "X-Report-Generated-At": generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "X-Report-Period-Start": filters.start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "X-Report-Period-End": filters.end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "X-Report-Row-Limit": str(MAX_CSV_EXPORT_ROWS),
    }


def stream_tickets_csv(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
    generated_at: datetime | None = None,
) -> Iterator[bytes]:
    """Stream filtered ticket summary CSV rows safely up to MAX_CSV_EXPORT_ROWS."""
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
            "ticket_id",
            "created_at_utc",
            "category",
            "urgency",
            "status",
            "priority_score",
            "assigned_agent_id",
            "assigned_agent_name",
            "assigned_at_utc",
            "first_responded_at_utc",
            "first_response_sla_state",
            "resolved_at_utc",
            "resolution_sla_state",
            "ticket_preview",
            "report_period_start_utc",
            "report_period_end_utc",
            "generated_at_utc",
        ],
    )

    attr_conditions = build_ticket_attribute_conditions(
        filters,
        scope_agent_id=scope_agent_id,
    )
    assigned_agent = aliased(User)
    stmt = (
        select(Ticket, assigned_agent.name)
        .outerjoin(assigned_agent, Ticket.assigned_to_id == assigned_agent.id)
        .where(
            Ticket.created_at >= filters.start,
            Ticket.created_at < filters.end,
            *attr_conditions,
        )
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .limit(MAX_CSV_EXPORT_ROWS)
    )

    rows = db.execute(stmt).yield_per(500)
    for ticket, agent_name in rows:
        first_resp_sla, res_sla = evaluate_ticket_sla_snapshot(
            ticket, now=effective_now
        )
        topic_key = (ticket.topic or "").strip().lower() or "uncategorized"
        urgency_key = (ticket.urgency or "").strip().lower() or "unspecified"
        status_key = (ticket.status or "").strip().lower()

        yield _csv_row_bytes(
            writer,
            buf,
            [
                ticket.id,
                _format_iso_utc(_ensure_utc(ticket.created_at)),
                CATEGORY_LABELS.get(topic_key, topic_key),
                URGENCY_LABELS.get(urgency_key, urgency_key),
                STATUS_LABELS.get(status_key, status_key),
                ticket.priority_score,
                ticket.assigned_to_id or "",
                agent_name or "Unassigned",
                _format_iso_utc(_ensure_utc_optional(ticket.assigned_at)),
                _format_iso_utc(_ensure_utc_optional(ticket.first_responded_at)),
                first_resp_sla.state.value,
                _format_iso_utc(_ensure_utc_optional(ticket.resolved_at)),
                res_sla.state.value,
                build_ticket_preview(ticket.ticket_text, max_length=240),
                period_start_iso,
                period_end_iso,
                generated_iso,
            ],
        )


def stream_distributions_csv(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    generated_at: datetime | None = None,
) -> Iterator[bytes]:
    """Stream category and urgency distribution CSV report (Admin only)."""
    effective_now = generated_at or datetime.now(timezone.utc)
    period_start_iso = filters.start.strftime("%Y-%m-%dT%H:%M:%SZ")
    period_end_iso = filters.end.strftime("%Y-%m-%dT%H:%M:%SZ")
    generated_iso = effective_now.strftime("%Y-%m-%dT%H:%M:%SZ")

    category_dist = get_category_distribution(db, filters=filters)
    urgency_dist = get_urgency_distribution(db, filters=filters)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    yield _csv_row_bytes(
        writer,
        buf,
        [
            "dimension",
            "key",
            "label",
            "ticket_count",
            "percentage",
            "report_period_start_utc",
            "report_period_end_utc",
            "generated_at_utc",
        ],
    )

    for item in category_dist.items:
        yield _csv_row_bytes(
            writer,
            buf,
            [
                "category",
                item.category,
                item.label,
                item.count,
                item.percentage,
                period_start_iso,
                period_end_iso,
                generated_iso,
            ],
        )

    for item in urgency_dist.items:
        yield _csv_row_bytes(
            writer,
            buf,
            [
                "urgency",
                item.urgency,
                item.label,
                item.count,
                item.percentage,
                period_start_iso,
                period_end_iso,
                generated_iso,
            ],
        )


def stream_agent_performance_csv(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    generated_at: datetime | None = None,
) -> Iterator[bytes]:
    """Stream Admin-only agent workload & performance CSV report without personal emails."""
    effective_now = generated_at or datetime.now(timezone.utc)
    period_start_iso = filters.start.strftime("%Y-%m-%dT%H:%M:%SZ")
    period_end_iso = filters.end.strftime("%Y-%m-%dT%H:%M:%SZ")
    generated_iso = effective_now.strftime("%Y-%m-%dT%H:%M:%SZ")

    report = get_agent_performance(db, filters=filters, now=effective_now)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    yield _csv_row_bytes(
        writer,
        buf,
        [
            "agent_id",
            "agent_name",
            "is_active",
            "active_workload_snapshot",
            "tickets_assigned_in_period",
            "tickets_resolved_in_period",
            "avg_first_response_seconds",
            "first_response_eligible_count",
            "avg_resolution_seconds",
            "resolution_eligible_count",
            "sla_compliance_rate_percent",
            "sla_eligible_count",
            "sla_met_count",
            "sla_breached_count",
            "report_period_start_utc",
            "report_period_end_utc",
            "generated_at_utc",
        ],
    )

    for item in report.items:
        yield _csv_row_bytes(
            writer,
            buf,
            [
                item.agent_id,
                item.name,
                item.is_active,
                item.active_workload,
                item.tickets_assigned_in_period,
                item.tickets_resolved_in_period,
                "" if item.average_first_response_seconds is None else item.average_first_response_seconds,
                item.first_response_eligible_count,
                "" if item.average_resolution_seconds is None else item.average_resolution_seconds,
                item.resolution_eligible_count,
                "" if item.sla_compliance_rate is None else item.sla_compliance_rate,
                item.sla_eligible_count,
                item.sla_met_count,
                item.sla_breached_count,
                period_start_iso,
                period_end_iso,
                generated_iso,
            ],
        )


def stream_sla_performance_csv(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    generated_at: datetime | None = None,
) -> Iterator[bytes]:
    """Stream Admin-only SLA compliance and urgency breakdown CSV report."""
    effective_now = generated_at or datetime.now(timezone.utc)
    period_start_iso = filters.start.strftime("%Y-%m-%dT%H:%M:%SZ")
    period_end_iso = filters.end.strftime("%Y-%m-%dT%H:%M:%SZ")
    generated_iso = effective_now.strftime("%Y-%m-%dT%H:%M:%SZ")

    sla = get_sla_performance(db, filters=filters, now=effective_now)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    yield _csv_row_bytes(
        writer,
        buf,
        [
            "scope",
            "total_tickets",
            "eligible_tickets",
            "met_tickets",
            "breached_tickets",
            "not_measurable_tickets",
            "sla_compliance_rate_percent",
            "report_period_start_utc",
            "report_period_end_utc",
            "generated_at_utc",
        ],
    )

    yield _csv_row_bytes(
        writer,
        buf,
        [
            "overall",
            sla.total_tickets,
            sla.eligible_count,
            sla.met_count,
            sla.breached_count,
            sla.not_measurable_count,
            "" if sla.compliance_rate is None else sla.compliance_rate,
            period_start_iso,
            period_end_iso,
            generated_iso,
        ],
    )

    for item in sla.by_urgency:
        yield _csv_row_bytes(
            writer,
            buf,
            [
                f"urgency:{item.urgency}",
                item.total,
                item.eligible,
                item.met,
                item.breached,
                item.not_measurable,
                "" if item.compliance_rate is None else item.compliance_rate,
                period_start_iso,
                period_end_iso,
                generated_iso,
            ],
        )
