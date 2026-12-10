"""update ticket status enum to waiting_for_customer and add ticket_status_history table

Revision ID: 0006_ticket_status_lifecycle
Revises: 0005_ticket_assignment_status
Create Date: 2026-12-10 19:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0006_ticket_status_lifecycle"
down_revision: Union[str, Sequence[str], None] = "0005_ticket_assignment_status"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("tickets_status_check", "tickets", type_="check")
    op.alter_column(
        "tickets",
        "status",
        existing_type=sa.String(length=20),
        type_=sa.String(length=32),
        existing_nullable=False,
        existing_server_default="open",
    )
    op.execute(
        "UPDATE tickets SET status = 'waiting_for_customer' WHERE status = 'pending'"
    )
    op.create_check_constraint(
        "tickets_status_check",
        "tickets",
        "status IN ('open', 'in_progress', 'waiting_for_customer', 'resolved', 'closed')",
    )
    op.add_column(
        "tickets",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "ticket_status_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("old_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("changed_by_id", sa.String(length=36), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "old_status IS NULL OR old_status IN ('open', 'in_progress', 'waiting_for_customer', 'resolved', 'closed')",
            name="ticket_status_history_old_status_check",
        ),
        sa.CheckConstraint(
            "new_status IN ('open', 'in_progress', 'waiting_for_customer', 'resolved', 'closed')",
            name="ticket_status_history_new_status_check",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ticket_status_history_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"],
            ["users.id"],
            name="fk_ticket_status_history_changed_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ticket_status_history_ticket_id",
        "ticket_status_history",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_status_history_changed_by_id",
        "ticket_status_history",
        ["changed_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_status_history_created_at",
        "ticket_status_history",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ticket_status_history_created_at", table_name="ticket_status_history")
    op.drop_index("ix_ticket_status_history_changed_by_id", table_name="ticket_status_history")
    op.drop_index("ix_ticket_status_history_ticket_id", table_name="ticket_status_history")
    op.drop_table("ticket_status_history")

    op.drop_column("tickets", "updated_at")
    op.drop_constraint("tickets_status_check", "tickets", type_="check")
    op.execute(
        "UPDATE tickets SET status = 'pending' WHERE status = 'waiting_for_customer'"
    )
    op.alter_column(
        "tickets",
        "status",
        existing_type=sa.String(length=32),
        type_=sa.String(length=20),
        existing_nullable=False,
        existing_server_default="open",
    )
    op.create_check_constraint(
        "tickets_status_check",
        "tickets",
        "status IN ('open', 'in_progress', 'pending', 'resolved', 'closed')",
    )
