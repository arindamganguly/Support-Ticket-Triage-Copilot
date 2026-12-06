"""add users table and ticket user_id foreign key

Revision ID: 0002_add_users_and_ticket_owner
Revises: 0001_create_tickets
Create Date: 2026-12-06 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0002_add_users_and_ticket_owner"
down_revision: Union[str, Sequence[str], None] = "0001_create_tickets"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.add_column(
        "tickets",
        sa.Column("user_id", sa.String(length=36), nullable=True),
    )
    op.create_index("ix_tickets_user_id", "tickets", ["user_id"], unique=False)
    op.create_foreign_key(
        "fk_tickets_user_id_users",
        "tickets",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("fk_tickets_user_id_users", "tickets", type_="foreignkey")
    op.drop_index("ix_tickets_user_id", table_name="tickets")
    op.drop_column("tickets", "user_id")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
