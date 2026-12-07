"""add email verification fields and otp table

Revision ID: 0003_add_email_verification_otps
Revises: 0002_add_users_and_ticket_owner
Create Date: 2026-12-07 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0003_add_email_verification_otps"
down_revision: Union[str, Sequence[str], None] = "0002_add_users_and_ticket_owner"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "users",
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "email_verification_otps",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("code_hash", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_email_verification_otps_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_email_verification_otps_user_id",
        "email_verification_otps",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_email_verification_otps_expires_at",
        "email_verification_otps",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_email_verification_otps_created_at",
        "email_verification_otps",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_email_verification_otps_created_at", table_name="email_verification_otps")
    op.drop_index("ix_email_verification_otps_expires_at", table_name="email_verification_otps")
    op.drop_index("ix_email_verification_otps_user_id", table_name="email_verification_otps")
    op.drop_table("email_verification_otps")

    op.drop_column("users", "verified_at")
    op.drop_column("users", "is_verified")
