"""add sla policies, ticket sla fields, sla events, and notifications

Revision ID: 0007_sla_tracking_notifications
Revises: 0006_ticket_status_lifecycle
Create Date: 2026-12-12 20:30:00.000000

"""
from datetime import datetime, timezone
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0007_sla_tracking_notifications"
down_revision: Union[str, Sequence[str], None] = "0006_ticket_status_lifecycle"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_POLICIES = [
    ("critical", 15, 240, 20),
    ("high", 60, 480, 20),
    ("medium", 240, 1440, 20),
    ("low", 480, 4320, 20),
]


def upgrade() -> None:
    sla_policies_table = op.create_table(
        "sla_policies",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("urgency", sa.String(length=20), nullable=False),
        sa.Column("first_response_minutes", sa.Integer(), nullable=False),
        sa.Column("resolution_minutes", sa.Integer(), nullable=False),
        sa.Column(
            "warning_threshold_percent",
            sa.Integer(),
            nullable=False,
            server_default="20",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "urgency IN ('critical', 'high', 'medium', 'low')",
            name="sla_policies_urgency_check",
        ),
        sa.CheckConstraint(
            "first_response_minutes > 0 AND resolution_minutes > 0",
            name="sla_policies_positive_durations_check",
        ),
        sa.CheckConstraint(
            "warning_threshold_percent >= 1 AND warning_threshold_percent <= 90",
            name="sla_policies_warning_percent_check",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("urgency", name="uq_sla_policies_urgency"),
    )
    op.create_index("ix_sla_policies_urgency", "sla_policies", ["urgency"], unique=True)

    now = datetime.now(timezone.utc)
    op.bulk_insert(
        sla_policies_table,
        [
            {
                "id": str(uuid.uuid4()),
                "urgency": urgency,
                "first_response_minutes": resp_min,
                "resolution_minutes": res_min,
                "warning_threshold_percent": warn_pct,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
            for urgency, resp_min, res_min, warn_pct in DEFAULT_POLICIES
        ],
    )

    op.add_column(
        "tickets",
        sa.Column("first_response_due_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tickets",
        sa.Column("resolution_due_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tickets",
        sa.Column(
            "sla_warning_threshold_percent",
            sa.Integer(),
            nullable=False,
            server_default="20",
        ),
    )
    op.add_column(
        "tickets",
        sa.Column("first_responded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tickets",
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_tickets_first_response_due_at",
        "tickets",
        ["first_response_due_at"],
        unique=False,
    )
    op.create_index(
        "ix_tickets_resolution_due_at",
        "tickets",
        ["resolution_due_at"],
        unique=False,
    )

    # Non-destructive backfill for existing tickets using their original created_at + default policy targets
    for urgency, resp_min, res_min, warn_pct in DEFAULT_POLICIES:
        op.execute(
            sa.text(
                "UPDATE tickets "
                "SET first_response_due_at = created_at + make_interval(mins => :resp_min), "
                "    resolution_due_at = created_at + make_interval(mins => :res_min), "
                "    sla_warning_threshold_percent = :warn_pct "
                "WHERE urgency = :urgency AND first_response_due_at IS NULL"
            ).bindparams(
                resp_min=resp_min,
                res_min=res_min,
                warn_pct=warn_pct,
                urgency=urgency,
            )
        )

    op.create_table(
        "ticket_sla_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("target_type", sa.String(length=24), nullable=False),
        sa.Column("old_state", sa.String(length=24), nullable=True),
        sa.Column("new_state", sa.String(length=24), nullable=False),
        sa.Column("dedupe_key", sa.String(length=128), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "target_type IN ('FIRST_RESPONSE', 'RESOLUTION')",
            name="ticket_sla_events_target_type_check",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ticket_sla_events_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key", name="uq_ticket_sla_events_dedupe_key"),
    )
    op.create_index(
        "ix_ticket_sla_events_ticket_id",
        "ticket_sla_events",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_sla_events_occurred_at",
        "ticket_sla_events",
        ["occurred_at"],
        unique=False,
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("recipient_user_id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("dedupe_key", sa.String(length=160), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "is_read",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["recipient_user_id"],
            ["users.id"],
            name="fk_notifications_recipient_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_notifications_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key", name="uq_notifications_dedupe_key"),
    )
    op.create_index(
        "ix_notifications_recipient_user_id",
        "notifications",
        ["recipient_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_notifications_recipient_unread",
        "notifications",
        ["recipient_user_id", "is_read"],
        unique=False,
    )
    op.create_index(
        "ix_notifications_ticket_id",
        "notifications",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        "ix_notifications_created_at",
        "notifications",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_created_at", table_name="notifications")
    op.drop_index("ix_notifications_ticket_id", table_name="notifications")
    op.drop_index("ix_notifications_recipient_unread", table_name="notifications")
    op.drop_index("ix_notifications_recipient_user_id", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_ticket_sla_events_occurred_at", table_name="ticket_sla_events")
    op.drop_index("ix_ticket_sla_events_ticket_id", table_name="ticket_sla_events")
    op.drop_table("ticket_sla_events")

    op.drop_index("ix_tickets_resolution_due_at", table_name="tickets")
    op.drop_index("ix_tickets_first_response_due_at", table_name="tickets")
    op.drop_column("tickets", "resolved_at")
    op.drop_column("tickets", "first_responded_at")
    op.drop_column("tickets", "sla_warning_threshold_percent")
    op.drop_column("tickets", "resolution_due_at")
    op.drop_column("tickets", "first_response_due_at")

    op.drop_index("ix_sla_policies_urgency", table_name="sla_policies")
    op.drop_table("sla_policies")
