"""add ai_outputs, feedback tokens, customer feedback, ai_output_reviews, and ticket_audit_events

Revision ID: 0011_feedback_ai_quality
Revises: 0010_multilingual_ticket_fields
Create Date: 2026-12-23 01:00:00.000000
"""

from collections.abc import Sequence
import uuid

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0011_feedback_ai_quality"
down_revision: str | Sequence[str] | None = "0010_multilingual_ticket_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_outputs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("output_type", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("predicted_topic", sa.String(length=50), nullable=True),
        sa.Column("predicted_urgency", sa.String(length=20), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("suggested_next_step", sa.Text(), nullable=True),
        sa.Column("language_code", sa.String(length=16), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("used_fallback", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("grounded", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("sources_json", sa.Text(), nullable=True),
        sa.Column("prompt_version", sa.String(length=32), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "output_type IN ('TRIAGE_ANALYSIS', 'REPLY_DRAFT')",
            name="ai_outputs_output_type_check",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_ai_outputs_created_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ai_outputs_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_outputs_ticket_id", "ai_outputs", ["ticket_id"], unique=False)
    op.create_index("ix_ai_outputs_output_type", "ai_outputs", ["output_type"], unique=False)
    op.create_index("ix_ai_outputs_created_at", "ai_outputs", ["created_at"], unique=False)

    op.create_table(
        "ticket_feedback_tokens",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_ticket_feedback_tokens_created_by_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ticket_feedback_tokens_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_ticket_feedback_tokens_token_hash"),
    )
    op.create_index(
        "ix_ticket_feedback_tokens_ticket_id",
        "ticket_feedback_tokens",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_feedback_tokens_token_hash",
        "ticket_feedback_tokens",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "uq_ticket_feedback_active_token",
        "ticket_feedback_tokens",
        ["ticket_id"],
        unique=True,
        sqlite_where=sa.text("used_at IS NULL AND revoked_at IS NULL"),
        postgresql_where=sa.text("used_at IS NULL AND revoked_at IS NULL"),
    )

    op.create_table(
        "customer_ticket_feedback",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("token_id", sa.String(length=36), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "rating >= 1 AND rating <= 5",
            name="customer_ticket_feedback_rating_check",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_customer_ticket_feedback_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["token_id"],
            ["ticket_feedback_tokens.id"],
            name="fk_customer_ticket_feedback_token_id_ticket_feedback_tokens",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticket_id", name="uq_customer_ticket_feedback_ticket_id"),
        sa.UniqueConstraint("token_id", name="uq_customer_ticket_feedback_token_id"),
    )
    op.create_index(
        "ix_customer_ticket_feedback_ticket_id",
        "customer_ticket_feedback",
        ["ticket_id"],
        unique=True,
    )
    op.create_index(
        "ix_customer_ticket_feedback_submitted_at",
        "customer_ticket_feedback",
        ["submitted_at"],
        unique=False,
    )

    op.create_table(
        "ai_output_reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("ai_output_id", sa.String(length=36), nullable=False),
        sa.Column("reviewer_user_id", sa.String(length=36), nullable=False),
        sa.Column("review_type", sa.String(length=32), nullable=False),
        sa.Column("usage_outcome", sa.String(length=32), nullable=True),
        sa.Column("usefulness_rating", sa.Integer(), nullable=True),
        sa.Column("category_correct", sa.String(length=16), nullable=True),
        sa.Column("urgency_correct", sa.String(length=16), nullable=True),
        sa.Column("relevance_rating", sa.Integer(), nullable=True),
        sa.Column("factual_correctness_rating", sa.Integer(), nullable=True),
        sa.Column("grounding_rating", sa.Integer(), nullable=True),
        sa.Column("tone_clarity_rating", sa.Integer(), nullable=True),
        sa.Column("policy_safety_rating", sa.Integer(), nullable=True),
        sa.Column("overall_decision", sa.String(length=32), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "review_type IN ('AGENT_USAGE', 'TRIAGE_REVIEW', 'HUMAN_QUALITY_REVIEW')",
            name="ai_output_reviews_type_check",
        ),
        sa.CheckConstraint(
            "usage_outcome IS NULL OR usage_outcome IN ('USED_AS_GENERATED', 'EDITED', 'REJECTED')",
            name="ai_output_reviews_usage_outcome_check",
        ),
        sa.CheckConstraint(
            "usefulness_rating IS NULL OR (usefulness_rating >= 1 AND usefulness_rating <= 5)",
            name="ai_output_reviews_usefulness_rating_check",
        ),
        sa.CheckConstraint(
            "category_correct IS NULL OR category_correct IN ('YES', 'NO', 'UNSURE')",
            name="ai_output_reviews_category_correct_check",
        ),
        sa.CheckConstraint(
            "urgency_correct IS NULL OR urgency_correct IN ('YES', 'NO', 'UNSURE')",
            name="ai_output_reviews_urgency_correct_check",
        ),
        sa.CheckConstraint(
            "relevance_rating IS NULL OR (relevance_rating >= 1 AND relevance_rating <= 5)",
            name="ai_output_reviews_relevance_rating_check",
        ),
        sa.CheckConstraint(
            "factual_correctness_rating IS NULL OR (factual_correctness_rating >= 1 AND factual_correctness_rating <= 5)",
            name="ai_output_reviews_factual_rating_check",
        ),
        sa.CheckConstraint(
            "grounding_rating IS NULL OR (grounding_rating >= 1 AND grounding_rating <= 5)",
            name="ai_output_reviews_grounding_rating_check",
        ),
        sa.CheckConstraint(
            "tone_clarity_rating IS NULL OR (tone_clarity_rating >= 1 AND tone_clarity_rating <= 5)",
            name="ai_output_reviews_tone_rating_check",
        ),
        sa.CheckConstraint(
            "policy_safety_rating IS NULL OR (policy_safety_rating >= 1 AND policy_safety_rating <= 5)",
            name="ai_output_reviews_policy_rating_check",
        ),
        sa.CheckConstraint(
            "overall_decision IS NULL OR overall_decision IN ('PASS', 'NEEDS_IMPROVEMENT', 'FAIL')",
            name="ai_output_reviews_decision_check",
        ),
        sa.ForeignKeyConstraint(
            ["ai_output_id"],
            ["ai_outputs.id"],
            name="fk_ai_output_reviews_ai_output_id_ai_outputs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_ai_output_reviews_reviewer_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ai_output_reviews_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "ai_output_id",
            "reviewer_user_id",
            "review_type",
            name="uq_ai_output_reviews_output_reviewer_type",
        ),
    )
    op.create_index("ix_ai_output_reviews_ticket_id", "ai_output_reviews", ["ticket_id"], unique=False)
    op.create_index("ix_ai_output_reviews_ai_output_id", "ai_output_reviews", ["ai_output_id"], unique=False)
    op.create_index("ix_ai_output_reviews_reviewer_user_id", "ai_output_reviews", ["reviewer_user_id"], unique=False)
    op.create_index("ix_ai_output_reviews_review_type", "ai_output_reviews", ["review_type"], unique=False)
    op.create_index("ix_ai_output_reviews_created_at", "ai_output_reviews", ["created_at"], unique=False)

    op.create_table(
        "ticket_audit_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("details", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_ticket_audit_events_actor_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ticket_audit_events_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ticket_audit_events_ticket_id", "ticket_audit_events", ["ticket_id"], unique=False)
    op.create_index("ix_ticket_audit_events_actor_user_id", "ticket_audit_events", ["actor_user_id"], unique=False)
    op.create_index("ix_ticket_audit_events_event_type", "ticket_audit_events", ["event_type"], unique=False)
    op.create_index("ix_ticket_audit_events_created_at", "ticket_audit_events", ["created_at"], unique=False)

    # Backfill immutable initial AIOutput snapshots for pre-existing tickets safely
    conn = op.get_bind()
    existing_tickets = conn.execute(
        sa.text(
            "SELECT id, user_id, topic, urgency, confidence, reason, suggested_next_step, "
            "draft_reply, provider, used_fallback, detected_language_code, created_at "
            "FROM tickets"
        )
    ).mappings().all()

    for row in existing_tickets:
        conn.execute(
            sa.text(
                "INSERT INTO ai_outputs "
                "(id, ticket_id, output_type, version, content, predicted_topic, predicted_urgency, "
                "confidence, suggested_next_step, language_code, provider, used_fallback, grounded, "
                "created_by_user_id, created_at) "
                "VALUES (:id, :ticket_id, 'TRIAGE_ANALYSIS', 1, :reason, :topic, :urgency, "
                ":confidence, :suggested_next_step, :language_code, :provider, :used_fallback, false, "
                ":created_by_user_id, :created_at)"
            ),
            {
                "id": str(uuid.uuid4()),
                "ticket_id": row["id"],
                "reason": row["reason"],
                "topic": row["topic"],
                "urgency": row["urgency"],
                "confidence": row["confidence"],
                "suggested_next_step": row["suggested_next_step"],
                "language_code": row["detected_language_code"],
                "provider": row["provider"],
                "used_fallback": bool(row["used_fallback"]),
                "created_by_user_id": row["user_id"],
                "created_at": row["created_at"],
            },
        )
        conn.execute(
            sa.text(
                "INSERT INTO ai_outputs "
                "(id, ticket_id, output_type, version, content, predicted_topic, predicted_urgency, "
                "language_code, provider, used_fallback, grounded, created_by_user_id, created_at) "
                "VALUES (:id, :ticket_id, 'REPLY_DRAFT', 1, :draft_reply, :topic, :urgency, "
                ":language_code, :provider, :used_fallback, false, :created_by_user_id, :created_at)"
            ),
            {
                "id": str(uuid.uuid4()),
                "ticket_id": row["id"],
                "draft_reply": row["draft_reply"],
                "topic": row["topic"],
                "urgency": row["urgency"],
                "language_code": row["detected_language_code"],
                "provider": row["provider"],
                "used_fallback": bool(row["used_fallback"]),
                "created_by_user_id": row["user_id"],
                "created_at": row["created_at"],
            },
        )


def downgrade() -> None:
    op.drop_index("ix_ticket_audit_events_created_at", table_name="ticket_audit_events")
    op.drop_index("ix_ticket_audit_events_event_type", table_name="ticket_audit_events")
    op.drop_index("ix_ticket_audit_events_actor_user_id", table_name="ticket_audit_events")
    op.drop_index("ix_ticket_audit_events_ticket_id", table_name="ticket_audit_events")
    op.drop_table("ticket_audit_events")

    op.drop_index("ix_ai_output_reviews_created_at", table_name="ai_output_reviews")
    op.drop_index("ix_ai_output_reviews_review_type", table_name="ai_output_reviews")
    op.drop_index("ix_ai_output_reviews_reviewer_user_id", table_name="ai_output_reviews")
    op.drop_index("ix_ai_output_reviews_ai_output_id", table_name="ai_output_reviews")
    op.drop_index("ix_ai_output_reviews_ticket_id", table_name="ai_output_reviews")
    op.drop_table("ai_output_reviews")

    op.drop_index("ix_customer_ticket_feedback_submitted_at", table_name="customer_ticket_feedback")
    op.drop_index("ix_customer_ticket_feedback_ticket_id", table_name="customer_ticket_feedback")
    op.drop_table("customer_ticket_feedback")

    op.drop_index("uq_ticket_feedback_active_token", table_name="ticket_feedback_tokens")
    op.drop_index("ix_ticket_feedback_tokens_token_hash", table_name="ticket_feedback_tokens")
    op.drop_index("ix_ticket_feedback_tokens_ticket_id", table_name="ticket_feedback_tokens")
    op.drop_table("ticket_feedback_tokens")

    op.drop_index("ix_ai_outputs_created_at", table_name="ai_outputs")
    op.drop_index("ix_ai_outputs_output_type", table_name="ai_outputs")
    op.drop_index("ix_ai_outputs_ticket_id", table_name="ai_outputs")
    op.drop_table("ai_outputs")
