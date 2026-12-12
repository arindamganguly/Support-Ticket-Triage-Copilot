from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SLAPolicy(Base):
    """Admin-configurable SLA response and resolution targets keyed by urgency."""

    __tablename__ = "sla_policies"
    __table_args__ = (
        CheckConstraint(
            "urgency IN ('critical', 'high', 'medium', 'low')",
            name="sla_policies_urgency_check",
        ),
        CheckConstraint(
            "first_response_minutes > 0 AND resolution_minutes > 0",
            name="sla_policies_positive_durations_check",
        ),
        CheckConstraint(
            "warning_threshold_percent >= 1 AND warning_threshold_percent <= 90",
            name="sla_policies_warning_percent_check",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    urgency: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
        index=True,
    )
    first_response_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    warning_threshold_percent: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )
