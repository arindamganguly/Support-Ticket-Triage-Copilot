"""add user role and is_active columns

Revision ID: 0004_add_user_role_and_status
Revises: 0003_add_email_verification_otps
Create Date: 2026-12-08 19:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0004_add_user_role_and_status"
down_revision: Union[str, Sequence[str], None] = "0003_add_email_verification_otps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=20), nullable=False, server_default="agent"),
    )
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_users_role", "users", ["role"], unique=False)
    op.create_check_constraint(
        "users_role_check",
        "users",
        "role IN ('admin', 'agent')",
    )


def downgrade() -> None:
    op.drop_constraint("users_role_check", "users", type_="check")
    op.drop_index("ix_users_role", table_name="users")
    op.drop_column("users", "is_active")
    op.drop_column("users", "role")
