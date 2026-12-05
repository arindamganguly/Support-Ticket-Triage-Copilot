import json
from pathlib import Path

from app.core.config import Settings, get_settings
from app.schemas.evaluation import EvaluationSummaryResponse, TicketEvaluationResult
from app.schemas.ticket import SampleTicket
from app.services.triage_service import TriageService

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SAMPLE_TICKETS_PATH = DATA_DIR / "sample_tickets.json"
EVALUATION_TICKETS_PATH = DATA_DIR / "evaluation_tickets.json"

DATASET_NOTE = (
    "Evaluated on 30 synthetic labeled tickets. Metrics are calculated from actual predictions "
    "and are not sufficient to establish production-level performance. Time saved is an estimate "
    "based on the configured handling-time assumptions."
)

_latest_evaluation_cache: EvaluationSummaryResponse | None = None


def load_sample_tickets() -> list[SampleTicket]:
    """Load synthetic sample tickets from disk."""
    raw = json.loads(SAMPLE_TICKETS_PATH.read_text(encoding="utf-8"))
    return [SampleTicket.model_validate(item) for item in raw]


def load_evaluation_tickets() -> list[SampleTicket]:
    """Load labeled evaluation tickets from disk."""
    raw = json.loads(EVALUATION_TICKETS_PATH.read_text(encoding="utf-8"))
    return [SampleTicket.model_validate(item) for item in raw]


def _recalculate_time_saved(
    summary: EvaluationSummaryResponse,
    manual_minutes_per_ticket: float,
    assisted_minutes_per_ticket: float,
) -> EvaluationSummaryResponse:
    """Return a copy of the summary with updated time-saved assumptions."""
    minutes_saved = round(
        (manual_minutes_per_ticket - assisted_minutes_per_ticket) * summary.total_tickets,
        2,
    )
    return summary.model_copy(
        update={
            "manual_minutes_per_ticket": manual_minutes_per_ticket,
            "assisted_minutes_per_ticket": assisted_minutes_per_ticket,
            "estimated_minutes_saved": minutes_saved,
        }
    )


async def run_evaluation(
    triage_service: TriageService | None = None,
    settings: Settings | None = None,
    manual_minutes_per_ticket: float = 4.0,
    assisted_minutes_per_ticket: float = 1.5,
) -> EvaluationSummaryResponse:
    """Run triage predictions across the labeled evaluation dataset and compute metrics."""
    global _latest_evaluation_cache

    resolved_settings = settings or get_settings()
    service = triage_service or TriageService(settings=resolved_settings)
    tickets = load_evaluation_tickets()

    results: list[TicketEvaluationResult] = []
    topic_correct_count = 0
    urgency_correct_count = 0
    exact_match_count = 0
    fallback_count = 0
    providers_seen: set[str] = set()

    for ticket in tickets:
        prediction = await service.triage_ticket(ticket.ticket_text)
        topic_ok = prediction.topic == ticket.expected_topic
        urgency_ok = prediction.urgency == ticket.expected_urgency
        exact_ok = topic_ok and urgency_ok

        if topic_ok:
            topic_correct_count += 1
        if urgency_ok:
            urgency_correct_count += 1
        if exact_ok:
            exact_match_count += 1
        if prediction.used_fallback:
            fallback_count += 1
        providers_seen.add(prediction.provider)

        results.append(
            TicketEvaluationResult(
                id=ticket.id,
                ticket_text=ticket.ticket_text,
                expected_topic=ticket.expected_topic,
                expected_urgency=ticket.expected_urgency,
                predicted_topic=prediction.topic,
                predicted_urgency=prediction.urgency,
                priority_score=prediction.priority_score,
                confidence=prediction.confidence,
                topic_correct=topic_ok,
                urgency_correct=urgency_ok,
                exact_match=exact_ok,
                human_review_required=prediction.human_review_required,
                reason=prediction.reason,
                used_fallback=prediction.used_fallback,
                provider=prediction.provider,
                error=prediction.fallback_reason,
            )
        )

    total = len(tickets)
    topic_accuracy = round(topic_correct_count / total, 4) if total else 0.0
    urgency_accuracy = round(urgency_correct_count / total, 4) if total else 0.0
    exact_match_accuracy = round(exact_match_count / total, 4) if total else 0.0
    fallback_rate = round(fallback_count / total, 4) if total else 0.0
    estimated_minutes_saved = round(
        (manual_minutes_per_ticket - assisted_minutes_per_ticket) * total, 2
    )

    if len(providers_seen) == 1:
        summary_provider = next(iter(providers_seen))
    elif providers_seen:
        summary_provider = ", ".join(sorted(providers_seen))
    else:
        summary_provider = resolved_settings.llm_provider

    summary = EvaluationSummaryResponse(
        total_tickets=total,
        topic_correct=topic_correct_count,
        topic_accuracy=topic_accuracy,
        urgency_correct=urgency_correct_count,
        urgency_accuracy=urgency_accuracy,
        exact_match_correct=exact_match_count,
        exact_match_accuracy=exact_match_accuracy,
        fallback_count=fallback_count,
        fallback_rate=fallback_rate,
        manual_minutes_per_ticket=manual_minutes_per_ticket,
        assisted_minutes_per_ticket=assisted_minutes_per_ticket,
        estimated_minutes_saved=estimated_minutes_saved,
        provider=summary_provider,
        used_fallback_any=fallback_count > 0,
        dataset_note=DATASET_NOTE,
        results=results,
    )

    _latest_evaluation_cache = summary
    return summary


async def get_latest_or_run_evaluation(
    triage_service: TriageService | None = None,
    settings: Settings | None = None,
    manual_minutes_per_ticket: float | None = None,
    assisted_minutes_per_ticket: float | None = None,
) -> EvaluationSummaryResponse:
    """Return cached evaluation results or calculate them on first request."""
    if _latest_evaluation_cache is not None:
        if manual_minutes_per_ticket is not None or assisted_minutes_per_ticket is not None:
            return _recalculate_time_saved(
                _latest_evaluation_cache,
                manual_minutes_per_ticket=(
                    manual_minutes_per_ticket
                    if manual_minutes_per_ticket is not None
                    else _latest_evaluation_cache.manual_minutes_per_ticket
                ),
                assisted_minutes_per_ticket=(
                    assisted_minutes_per_ticket
                    if assisted_minutes_per_ticket is not None
                    else _latest_evaluation_cache.assisted_minutes_per_ticket
                ),
            )
        return _latest_evaluation_cache

    return await run_evaluation(
        triage_service=triage_service,
        settings=settings,
        manual_minutes_per_ticket=manual_minutes_per_ticket if manual_minutes_per_ticket is not None else 4.0,
        assisted_minutes_per_ticket=assisted_minutes_per_ticket if assisted_minutes_per_ticket is not None else 1.5,
    )


def clear_evaluation_cache() -> None:
    """Clear the cached evaluation summary (used in tests)."""
    global _latest_evaluation_cache
    _latest_evaluation_cache = None
