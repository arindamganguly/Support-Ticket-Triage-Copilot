from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AIGeneration(Base):
    """Operational audit record for every AI generation attempt on a ticket."""

    __tablename__ = "ai_generations"
    __table_args__ = (
        CheckConstraint(
            "output_type IN ('TRIAGE_ANALYSIS', 'REPLY_DRAFT', 'TRANSLATION', 'LANGUAGE_DETECTION')",
            name="ai_generations_output_type_check",
        ),
        CheckConstraint(
            "status IN ('STARTED', 'SUCCEEDED', 'FAILED', 'CANCELLED')",
            name="ai_generations_status_check",
        ),
        Index("ix_ai_generations_ticket_started", "ticket_id", "started_at"),
        Index("ix_ai_generations_status_started", "status", "started_at"),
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
    initiated_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ai_output_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("ai_outputs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    output_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    template_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    input_language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    output_language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    translation_applied: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    rag_enabled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    used_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="STARTED",
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        index=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    safe_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evidence_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
