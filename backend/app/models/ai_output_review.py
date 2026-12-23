from datetime import datetime, timezone
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AIOutputReview(Base):
    """Internal agent usage, triage correctness, or human rubric quality review for an AI output."""

    __tablename__ = "ai_output_reviews"
    __table_args__ = (
        CheckConstraint(
            "review_type IN ('AGENT_USAGE', 'TRIAGE_REVIEW', 'HUMAN_QUALITY_REVIEW')",
            name="ai_output_reviews_type_check",
        ),
        CheckConstraint(
            "usage_outcome IS NULL OR usage_outcome IN ('USED_AS_GENERATED', 'EDITED', 'REJECTED')",
            name="ai_output_reviews_usage_outcome_check",
        ),
        CheckConstraint(
            "usefulness_rating IS NULL OR (usefulness_rating >= 1 AND usefulness_rating <= 5)",
            name="ai_output_reviews_usefulness_rating_check",
        ),
        CheckConstraint(
            "category_correct IS NULL OR category_correct IN ('YES', 'NO', 'UNSURE')",
            name="ai_output_reviews_category_correct_check",
        ),
        CheckConstraint(
            "urgency_correct IS NULL OR urgency_correct IN ('YES', 'NO', 'UNSURE')",
            name="ai_output_reviews_urgency_correct_check",
        ),
        CheckConstraint(
            "relevance_rating IS NULL OR (relevance_rating >= 1 AND relevance_rating <= 5)",
            name="ai_output_reviews_relevance_rating_check",
        ),
        CheckConstraint(
            "factual_correctness_rating IS NULL OR (factual_correctness_rating >= 1 AND factual_correctness_rating <= 5)",
            name="ai_output_reviews_factual_rating_check",
        ),
        CheckConstraint(
            "grounding_rating IS NULL OR (grounding_rating >= 1 AND grounding_rating <= 5)",
            name="ai_output_reviews_grounding_rating_check",
        ),
        CheckConstraint(
            "tone_clarity_rating IS NULL OR (tone_clarity_rating >= 1 AND tone_clarity_rating <= 5)",
            name="ai_output_reviews_tone_rating_check",
        ),
        CheckConstraint(
            "policy_safety_rating IS NULL OR (policy_safety_rating >= 1 AND policy_safety_rating <= 5)",
            name="ai_output_reviews_policy_rating_check",
        ),
        CheckConstraint(
            "overall_decision IS NULL OR overall_decision IN ('PASS', 'NEEDS_IMPROVEMENT', 'FAIL')",
            name="ai_output_reviews_decision_check",
        ),
        UniqueConstraint(
            "ai_output_id",
            "reviewer_user_id",
            "review_type",
            name="uq_ai_output_reviews_output_reviewer_type",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    ticket_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ai_output_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ai_outputs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    review_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
    )
    usage_outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    usefulness_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category_correct: Mapped[str | None] = mapped_column(String(16), nullable=True)
    urgency_correct: Mapped[str | None] = mapped_column(String(16), nullable=True)
    relevance_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    factual_correctness_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grounding_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tone_clarity_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    policy_safety_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    overall_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )
