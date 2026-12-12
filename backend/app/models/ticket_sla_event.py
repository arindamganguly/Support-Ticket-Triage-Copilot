from datetime import datetime, timezone
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TicketSLAEvent(Base):
    """Immutable audit log of ticket SLA milestones, warnings, and breaches."""

    __tablename__ = "ticket_sla_events"
    __table_args__ = (
        CheckConstraint(
            "target_type IN ('FIRST_RESPONSE', 'RESOLUTION')",
            name="ticket_sla_events_target_type_check",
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
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_type: Mapped[str] = mapped_column(String(24), nullable=False)
    old_state: Mapped[str | None] = mapped_column(String(24), nullable=True)
    new_state: Mapped[str] = mapped_column(String(24), nullable=False)
    dedupe_key: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        unique=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        index=True,
    )
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
