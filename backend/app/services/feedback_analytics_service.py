from typing import Any

from sqlalchemy import and_, case, distinct, func, select
from sqlalchemy.orm import Session

from app.models.ai_output import AIOutput
from app.models.ai_output_review import AIOutputReview
from app.models.customer_ticket_feedback import CustomerTicketFeedback
from app.models.ticket import Ticket
from app.models.ticket_feedback_token import TicketFeedbackToken
from app.schemas.analytics import (
    AIQualityMetrics,
    CustomerSatisfactionMetrics,
    DimensionRubricAverage,
    FeedbackQualityAnalyticsResponse,
    FeedbackQualityAppliedFilters,
    RatingBucketItem,
)
from app.schemas.feedback import (
    CorrectnessAssessment,
    QualityDecision,
    RATING_LABELS,
    ReviewType,
    UsageOutcome,
)
from app.schemas.triage import TicketStatus
from app.services.analytics_service import (
    ResolvedAnalyticsFilters,
    _compute_rate,
    build_ticket_attribute_conditions,
)


def _round_avg(value: Any) -> float | None:
    if value is None:
        return None
    return round(float(value), 2)


def get_feedback_quality_analytics(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
    language: str | None = None,
    provider: str | None = None,
    review_type: ReviewType | None = None,
) -> FeedbackQualityAnalyticsResponse:
    """Compute separate SQL-aggregated customer satisfaction and internal AI quality metrics."""
    cleaned_language = language.strip().lower() if language and language.strip() else None
    cleaned_provider = provider.strip().lower() if provider and provider.strip() else None

    ticket_conditions = build_ticket_attribute_conditions(
        filters, scope_agent_id=scope_agent_id
    )
    if cleaned_language is not None:
        ticket_conditions.append(func.lower(Ticket.detected_language_code) == cleaned_language)
    if cleaned_provider is not None:
        ticket_conditions.append(func.lower(Ticket.provider) == cleaned_provider)

    # 1. Customer Satisfaction Aggregates (submitted_at within window)
    feedback_where = [
        CustomerTicketFeedback.submitted_at >= filters.start,
        CustomerTicketFeedback.submitted_at < filters.end,
        *ticket_conditions,
    ]
    fb_summary_stmt = (
        select(
            func.count(CustomerTicketFeedback.id).label("submission_count"),
            func.avg(CustomerTicketFeedback.rating).label("avg_rating"),
            func.coalesce(func.sum(case((CustomerTicketFeedback.rating == 1, 1), else_=0)), 0).label("r1"),
            func.coalesce(func.sum(case((CustomerTicketFeedback.rating == 2, 1), else_=0)), 0).label("r2"),
            func.coalesce(func.sum(case((CustomerTicketFeedback.rating == 3, 1), else_=0)), 0).label("r3"),
            func.coalesce(func.sum(case((CustomerTicketFeedback.rating == 4, 1), else_=0)), 0).label("r4"),
            func.coalesce(func.sum(case((CustomerTicketFeedback.rating == 5, 1), else_=0)), 0).label("r5"),
        )
        .select_from(CustomerTicketFeedback)
        .join(Ticket, CustomerTicketFeedback.ticket_id == Ticket.id)
        .where(*feedback_where)
    )
    fb_row = db.execute(fb_summary_stmt).one()
    submission_count = int(fb_row.submission_count or 0)
    rating_counts = {
        1: int(fb_row.r1 or 0),
        2: int(fb_row.r2 or 0),
        3: int(fb_row.r3 or 0),
        4: int(fb_row.r4 or 0),
        5: int(fb_row.r5 or 0),
    }
    rating_distribution = [
        RatingBucketItem(
            rating=score,
            label=RATING_LABELS[score],
            count=rating_counts[score],
            percentage=_compute_rate(rating_counts[score], submission_count) or 0.0,
        )
        for score in (5, 4, 3, 2, 1)
    ]

    # Response rate denominator: distinct eligible resolved/closed tickets that received a feedback link opportunity in window
    opp_where = [
        TicketFeedbackToken.created_at >= filters.start,
        TicketFeedbackToken.created_at < filters.end,
        Ticket.status.in_((TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value)),
        *ticket_conditions,
    ]
    opp_stmt = (
        select(
            func.count(distinct(TicketFeedbackToken.ticket_id)).label("opp_count"),
            func.count(distinct(CustomerTicketFeedback.ticket_id)).label("resp_count"),
        )
        .select_from(TicketFeedbackToken)
        .join(Ticket, TicketFeedbackToken.ticket_id == Ticket.id)
        .outerjoin(
            CustomerTicketFeedback,
            CustomerTicketFeedback.ticket_id == TicketFeedbackToken.ticket_id,
        )
        .where(*opp_where)
    )
    opp_row = db.execute(opp_stmt).one()
    eligible_opportunity_count = int(opp_row.opp_count or 0)
    responded_opportunity_count = int(opp_row.resp_count or 0)

    customer_satisfaction = CustomerSatisfactionMetrics(
        submission_count=submission_count,
        average_rating=_round_avg(fb_row.avg_rating),
        rating_distribution=rating_distribution,
        eligible_opportunity_count=eligible_opportunity_count,
        responded_opportunity_count=responded_opportunity_count,
        response_rate=_compute_rate(
            responded_opportunity_count, eligible_opportunity_count
        ),
    )

    ai_quality = compute_ai_quality_metrics(
        db,
        filters=filters,
        scope_agent_id=scope_agent_id,
        language=cleaned_language,
        provider=cleaned_provider,
        review_type=review_type,
    )

    return FeedbackQualityAnalyticsResponse(
        period=filters.to_period_schema(),
        scope="agent" if scope_agent_id is not None else "organization",
        filters=FeedbackQualityAppliedFilters(
            category=filters.category,
            urgency=filters.urgency,
            status=filters.status,
            agent_id=filters.agent_id,
            language=cleaned_language,
            provider=cleaned_provider,
            review_type=review_type.value if review_type else None,
        ),
        customer_satisfaction=customer_satisfaction,
        ai_quality=ai_quality,
        metric_notes=[
            "Customer satisfaction and internal AI quality are separate metrics; positive customer ratings do not validate AI accuracy.",
            "Feedback response rate divides submitted feedback on eligible resolved/closed tickets with a link opportunity by total eligible tickets with a link opportunity in the period.",
            "Triage category and urgency correctness rates divide Yes by (Yes + No), excluding Unsure and unanswered reviews while reporting their counts separately.",
            "Edited or rejected AI reply outcomes reflect workflow choices and style adjustments, not automatic model defects.",
        ],
    )


def compute_ai_quality_metrics(
    db: Session,
    *,
    filters: ResolvedAnalyticsFilters,
    scope_agent_id: str | None = None,
    language: str | None = None,
    provider: str | None = None,
    review_type: ReviewType | None = None,
    output_type: str | None = None,
) -> AIQualityMetrics:
    """Compute internal Day 11 AI quality review aggregates cleanly via SQL."""
    cleaned_language = language.strip().lower() if language and language.strip() else None
    cleaned_provider = provider.strip().lower() if provider and provider.strip() else None

    ai_conditions: list[Any] = [
        AIOutputReview.created_at >= filters.start,
        AIOutputReview.created_at < filters.end,
    ]
    if scope_agent_id is not None:
        ai_conditions.append(AIOutputReview.reviewer_user_id == scope_agent_id)
        ai_conditions.append(Ticket.assigned_to_id == scope_agent_id)
    elif filters.agent_id is not None:
        ai_conditions.append(Ticket.assigned_to_id == filters.agent_id)

    if filters.category is not None:
        ai_conditions.append(Ticket.topic == filters.category.value)
    if filters.urgency is not None:
        ai_conditions.append(Ticket.urgency == filters.urgency.value)
    if filters.status is not None:
        ai_conditions.append(Ticket.status == filters.status.value)
    if cleaned_language is not None:
        ai_conditions.append(
            func.lower(func.coalesce(AIOutput.language_code, Ticket.detected_language_code))
            == cleaned_language
        )
    if cleaned_provider is not None:
        ai_conditions.append(func.lower(AIOutput.provider) == cleaned_provider)
    if review_type is not None:
        ai_conditions.append(AIOutputReview.review_type == review_type.value)
    if output_type is not None:
        ai_conditions.append(AIOutput.output_type == output_type)

    is_usage = AIOutputReview.review_type == ReviewType.AGENT_USAGE.value
    is_triage = AIOutputReview.review_type == ReviewType.TRIAGE_REVIEW.value
    is_human = AIOutputReview.review_type == ReviewType.HUMAN_QUALITY_REVIEW.value

    ai_stmt = (
        select(
            func.coalesce(func.sum(case((is_usage, 1), else_=0)), 0).label("total_usage"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                is_usage,
                                AIOutputReview.usage_outcome == UsageOutcome.USED_AS_GENERATED.value,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("used_as_gen"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                is_usage,
                                AIOutputReview.usage_outcome == UsageOutcome.EDITED.value,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("edited"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                is_usage,
                                AIOutputReview.usage_outcome == UsageOutcome.REJECTED.value,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("rejected"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_usage, AIOutputReview.usefulness_rating.is_not(None)), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("usefulness_cnt"),
            func.avg(
                case((is_usage, AIOutputReview.usefulness_rating), else_=None)
            ).label("avg_usefulness"),
            func.coalesce(func.sum(case((is_triage, 1), else_=0)), 0).label("total_triage"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.category_correct == CorrectnessAssessment.YES.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("cat_yes"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.category_correct == CorrectnessAssessment.NO.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("cat_no"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.category_correct == CorrectnessAssessment.UNSURE.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("cat_unsure"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.category_correct.is_(None)), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("cat_missing"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.urgency_correct == CorrectnessAssessment.YES.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("urg_yes"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.urgency_correct == CorrectnessAssessment.NO.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("urg_no"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.urgency_correct == CorrectnessAssessment.UNSURE.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("urg_unsure"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_triage, AIOutputReview.urgency_correct.is_(None)), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("urg_missing"),
            func.coalesce(func.sum(case((is_human, 1), else_=0)), 0).label("total_quality"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_human, AIOutputReview.overall_decision == QualityDecision.PASS.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("q_pass"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_human, AIOutputReview.overall_decision == QualityDecision.NEEDS_IMPROVEMENT.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("q_needs"),
            func.coalesce(
                func.sum(
                    case(
                        (and_(is_human, AIOutputReview.overall_decision == QualityDecision.FAIL.value), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("q_fail"),
            func.avg(case((is_human, AIOutputReview.relevance_rating), else_=None)).label("avg_rel"),
            func.coalesce(func.sum(case((and_(is_human, AIOutputReview.relevance_rating.is_not(None)), 1), else_=0)), 0).label("cnt_rel"),
            func.avg(case((is_human, AIOutputReview.factual_correctness_rating), else_=None)).label("avg_fact"),
            func.coalesce(func.sum(case((and_(is_human, AIOutputReview.factual_correctness_rating.is_not(None)), 1), else_=0)), 0).label("cnt_fact"),
            func.avg(case((is_human, AIOutputReview.grounding_rating), else_=None)).label("avg_ground"),
            func.coalesce(func.sum(case((and_(is_human, AIOutputReview.grounding_rating.is_not(None)), 1), else_=0)), 0).label("cnt_ground"),
            func.avg(case((is_human, AIOutputReview.tone_clarity_rating), else_=None)).label("avg_tone"),
            func.coalesce(func.sum(case((and_(is_human, AIOutputReview.tone_clarity_rating.is_not(None)), 1), else_=0)), 0).label("cnt_tone"),
            func.avg(case((is_human, AIOutputReview.policy_safety_rating), else_=None)).label("avg_safety"),
            func.coalesce(func.sum(case((and_(is_human, AIOutputReview.policy_safety_rating.is_not(None)), 1), else_=0)), 0).label("cnt_safety"),
        )
        .select_from(AIOutputReview)
        .join(AIOutput, AIOutputReview.ai_output_id == AIOutput.id)
        .join(Ticket, AIOutputReview.ticket_id == Ticket.id)
        .where(*ai_conditions)
    )
    ai_row = db.execute(ai_stmt).one()

    total_usage = int(ai_row.total_usage or 0)
    used_as_gen = int(ai_row.used_as_gen or 0)
    edited = int(ai_row.edited or 0)
    rejected = int(ai_row.rejected or 0)

    cat_yes = int(ai_row.cat_yes or 0)
    cat_no = int(ai_row.cat_no or 0)
    cat_decided = cat_yes + cat_no

    urg_yes = int(ai_row.urg_yes or 0)
    urg_no = int(ai_row.urg_no or 0)
    urg_decided = urg_yes + urg_no

    rubric_dimensions = [
        DimensionRubricAverage(
            dimension="relevance",
            label="Relevance",
            average=_round_avg(ai_row.avg_rel),
            count=int(ai_row.cnt_rel or 0),
        ),
        DimensionRubricAverage(
            dimension="factual_correctness",
            label="Factual correctness",
            average=_round_avg(ai_row.avg_fact),
            count=int(ai_row.cnt_fact or 0),
        ),
        DimensionRubricAverage(
            dimension="grounding",
            label="Knowledge-base grounding",
            average=_round_avg(ai_row.avg_ground),
            count=int(ai_row.cnt_ground or 0),
        ),
        DimensionRubricAverage(
            dimension="tone_clarity",
            label="Tone and clarity",
            average=_round_avg(ai_row.avg_tone),
            count=int(ai_row.cnt_tone or 0),
        ),
        DimensionRubricAverage(
            dimension="policy_safety",
            label="Policy and safety",
            average=_round_avg(ai_row.avg_safety),
            count=int(ai_row.cnt_safety or 0),
        ),
    ]

    return AIQualityMetrics(
        total_usage_reviews=total_usage,
        used_as_generated_count=used_as_gen,
        edited_count=edited,
        rejected_count=rejected,
        used_as_generated_rate=_compute_rate(used_as_gen, total_usage),
        edited_rate=_compute_rate(edited, total_usage),
        rejected_rate=_compute_rate(rejected, total_usage),
        usefulness_rating_count=int(ai_row.usefulness_cnt or 0),
        average_usefulness_rating=_round_avg(ai_row.avg_usefulness),
        total_triage_reviews=int(ai_row.total_triage or 0),
        category_yes_count=cat_yes,
        category_no_count=cat_no,
        category_unsure_count=int(ai_row.cat_unsure or 0),
        category_missing_count=int(ai_row.cat_missing or 0),
        category_decided_count=cat_decided,
        category_correctness_rate=_compute_rate(cat_yes, cat_decided),
        urgency_yes_count=urg_yes,
        urgency_no_count=urg_no,
        urgency_unsure_count=int(ai_row.urg_unsure or 0),
        urgency_missing_count=int(ai_row.urg_missing or 0),
        urgency_decided_count=urg_decided,
        urgency_correctness_rate=_compute_rate(urg_yes, urg_decided),
        total_quality_reviews=int(ai_row.total_quality or 0),
        pass_count=int(ai_row.q_pass or 0),
        needs_improvement_count=int(ai_row.q_needs or 0),
        fail_count=int(ai_row.q_fail or 0),
        rubric_dimensions=rubric_dimensions,
    )
