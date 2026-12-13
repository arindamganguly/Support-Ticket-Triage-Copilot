"""add first_responded_by_id and analytics indexes

Revision ID: 0008_analytics_attribution
Revises: 0007_sla_tracking_notifications
Create Date: 2026-12-14 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0008_analytics_attribution"
down_revision: Union[str, Sequence[str], None] = "0007_sla_tracking_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tickets",
        sa.Column("first_responded_by_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "fk_tickets_first_responded_by_id_users",
        "tickets",
        "users",
        ["first_responded_by_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_tickets_first_responded_at",
        "tickets",
        ["first_responded_at"],
        unique=False,
    )
    op.create_index(
        "ix_tickets_first_responded_by_id",
        "tickets",
        ["first_responded_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_tickets_resolved_at",
        "tickets",
        ["resolved_at"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_status_history_new_status_created_at",
        "ticket_status_history",
        ["new_status", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ticket_status_history_new_status_created_at",
        table_name="ticket_status_history",
    )
    op.drop_index("ix_tickets_resolved_at", table_name="tickets")
    op.drop_index("ix_tickets_first_responded_by_id", table_name="tickets")
    op.drop_index("ix_tickets_first_responded_at", table_name="tickets")
    op.drop_constraint(
        "fk_tickets_first_responded_by_id_users",
        "tickets",
        type_="foreignkey",
    )
    op.drop_column("tickets", "first_responded_by_id")
