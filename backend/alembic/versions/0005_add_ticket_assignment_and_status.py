"""add ticket status, assignment fields, and ticket assignment history table

Revision ID: 0005_ticket_assignment_status
Revises: 0004_add_user_role_and_status
Create Date: 2026-12-09 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0005_ticket_assignment_status"
down_revision: Union[str, Sequence[str], None] = "0004_add_user_role_and_status"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tickets",
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
    )
    op.add_column(
        "tickets",
        sa.Column("assigned_to_id", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "tickets",
        sa.Column("assigned_by_id", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "tickets",
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_index("ix_tickets_status", "tickets", ["status"], unique=False)
    op.create_index("ix_tickets_assigned_to_id", "tickets", ["assigned_to_id"], unique=False)
    op.create_check_constraint(
        "tickets_status_check",
        "tickets",
        "status IN ('open', 'in_progress', 'pending', 'resolved', 'closed')",
    )
    op.create_foreign_key(
        "fk_tickets_assigned_to_id_users",
        "tickets",
        "users",
        ["assigned_to_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_tickets_assigned_by_id_users",
        "tickets",
        "users",
        ["assigned_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "ticket_assignment_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("from_agent_id", sa.String(length=36), nullable=True),
        sa.Column("to_agent_id", sa.String(length=36), nullable=False),
        sa.Column("changed_by_id", sa.String(length=36), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ticket_assignment_history_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["from_agent_id"],
            ["users.id"],
            name="fk_ticket_assignment_history_from_agent_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["to_agent_id"],
            ["users.id"],
            name="fk_ticket_assignment_history_to_agent_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"],
            ["users.id"],
            name="fk_ticket_assignment_history_changed_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ticket_assignment_history_ticket_id",
        "ticket_assignment_history",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_assignment_history_to_agent_id",
        "ticket_assignment_history",
        ["to_agent_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_assignment_history_changed_at",
        "ticket_assignment_history",
        ["changed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ticket_assignment_history_changed_at", table_name="ticket_assignment_history")
    op.drop_index("ix_ticket_assignment_history_to_agent_id", table_name="ticket_assignment_history")
    op.drop_index("ix_ticket_assignment_history_ticket_id", table_name="ticket_assignment_history")
    op.drop_table("ticket_assignment_history")

    op.drop_constraint("fk_tickets_assigned_by_id_users", "tickets", type_="foreignkey")
    op.drop_constraint("fk_tickets_assigned_to_id_users", "tickets", type_="foreignkey")
    op.drop_constraint("tickets_status_check", "tickets", type_="check")
    op.drop_index("ix_tickets_assigned_to_id", table_name="tickets")
    op.drop_index("ix_tickets_status", table_name="tickets")

    op.drop_column("tickets", "assigned_at")
    op.drop_column("tickets", "assigned_by_id")
    op.drop_column("tickets", "assigned_to_id")
    op.drop_column("tickets", "status")
