"""add multilingual language detection fields to tickets

Revision ID: 0010_multilingual_ticket_fields
Revises: 0009_knowledge_base_rag
Create Date: 2026-12-18 00:15:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0010_multilingual_ticket_fields"
down_revision: str | Sequence[str] | None = "0009_knowledge_base_rag"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tickets",
        sa.Column("detected_language_code", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "tickets",
        sa.Column("detected_language_name", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "tickets",
        sa.Column("language_detected_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_tickets_detected_language_code"),
        "tickets",
        ["detected_language_code"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_tickets_detected_language_code"), table_name="tickets")
    op.drop_column("tickets", "language_detected_at")
    op.drop_column("tickets", "detected_language_name")
    op.drop_column("tickets", "detected_language_code")
