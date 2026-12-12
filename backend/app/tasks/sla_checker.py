import asyncio
from datetime import datetime
import logging

from sqlalchemy.orm import Session, sessionmaker

from app.services.escalation_service import (
    EscalationRunSummary,
    evaluate_and_escalate_tickets,
)

logger = logging.getLogger("app.sla_checker")


def run_sla_check_once(
    session_factory: sessionmaker[Session],
    *,
    now: datetime | None = None,
) -> EscalationRunSummary:
    """Execute one database-backed SLA check cycle safely inside a fresh session."""
    with session_factory() as db:
        summary = evaluate_and_escalate_tickets(db, now=now)
        if summary.events_created > 0 or summary.notifications_created > 0:
            logger.info(
                "SLA checker cycle complete: evaluated=%s events=%s notifications=%s failed=%s",
                summary.evaluated_tickets,
                summary.events_created,
                summary.notifications_created,
                summary.failed_tickets,
            )
        return summary


async def sla_checker_loop(
    session_factory: sessionmaker[Session],
    *,
    interval_seconds: int,
    stop_event: asyncio.Event,
) -> None:
    """Lightweight in-process periodic SLA checker for single-instance deployments."""
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(run_sla_check_once, session_factory)
        except Exception as exc:
            logger.exception("SLA checker background cycle error: %s", type(exc).__name__)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except asyncio.TimeoutError:
            continue
