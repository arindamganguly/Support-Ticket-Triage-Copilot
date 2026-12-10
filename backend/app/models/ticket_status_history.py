from datetime import datetime, timezone
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TicketStatusHistory(Base):
    """Chronological audit timeline of ticket status transitions."""

    __tablename__ = "ticket_status_history"
    __table_args__ = (
        CheckConstraint(
            "old_status IS NULL OR old_status IN ('open', 'in_progress', 'waiting_for_customer', 'resolved', 'closed')",
            name="ticket_status_history_old_status_check",
        ),
        CheckConstraint(
            "new_status IN ('open', 'in_progress', 'waiting_for_customer', 'resolved', 'closed')",
            name="ticket_status_history_new_status_check",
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
    old_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )
    new_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )
    changed_by_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        index=True,
    )
