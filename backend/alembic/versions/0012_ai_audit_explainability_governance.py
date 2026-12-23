"""add ai_generations and ai_generation_sources tables for Day 12 auditability

Revision ID: 0012_ai_audit_explainability_governance
Revises: 0011_feedback_ai_quality
Create Date: 2026-12-23 23:55:00.000000
"""

from collections.abc import Sequence
import json
import uuid

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0012_ai_audit_governance"
down_revision: str | Sequence[str] | None = "0011_feedback_ai_quality"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_generations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("initiated_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("ai_output_id", sa.String(length=36), nullable=True),
        sa.Column("output_type", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("model_version", sa.String(length=64), nullable=True),
        sa.Column("template_version", sa.String(length=32), nullable=True),
        sa.Column("input_language", sa.String(length=16), nullable=True),
        sa.Column("output_language", sa.String(length=16), nullable=True),
        sa.Column("translation_applied", sa.Boolean(), nullable=True),
        sa.Column("rag_enabled", sa.Boolean(), nullable=True),
        sa.Column(
            "used_fallback",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default="STARTED",
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("safe_error_code", sa.String(length=64), nullable=True),
        sa.Column("evidence_summary", sa.String(length=500), nullable=True),
        sa.CheckConstraint(
            "output_type IN ('TRIAGE_ANALYSIS', 'REPLY_DRAFT', 'TRANSLATION', 'LANGUAGE_DETECTION')",
            name="ai_generations_output_type_check",
        ),
        sa.CheckConstraint(
            "status IN ('STARTED', 'SUCCEEDED', 'FAILED', 'CANCELLED')",
            name="ai_generations_status_check",
        ),
        sa.ForeignKeyConstraint(
            ["ai_output_id"],
            ["ai_outputs.id"],
            name="fk_ai_generations_ai_output_id_ai_outputs",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_ai_generations_initiated_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ai_generations_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_generations_ticket_id", "ai_generations", ["ticket_id"], unique=False)
    op.create_index(
        "ix_ai_generations_initiated_by_user_id",
        "ai_generations",
        ["initiated_by_user_id"],
        unique=False,
    )
    op.create_index("ix_ai_generations_ai_output_id", "ai_generations", ["ai_output_id"], unique=False)
    op.create_index("ix_ai_generations_output_type", "ai_generations", ["output_type"], unique=False)
    op.create_index("ix_ai_generations_provider", "ai_generations", ["provider"], unique=False)
    op.create_index("ix_ai_generations_status", "ai_generations", ["status"], unique=False)
    op.create_index("ix_ai_generations_started_at", "ai_generations", ["started_at"], unique=False)
    op.create_index(
        "ix_ai_generations_ticket_started",
        "ai_generations",
        ["ticket_id", "started_at"],
        unique=False,
    )
    op.create_index(
        "ix_ai_generations_status_started",
        "ai_generations",
        ["status", "started_at"],
        unique=False,
    )

    op.create_table(
        "ai_generation_sources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("generation_id", sa.String(length=36), nullable=False),
        sa.Column("knowledge_document_id", sa.String(length=36), nullable=True),
        sa.Column("document_version", sa.Integer(), nullable=True),
        sa.Column("content_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("chunk_id", sa.String(length=36), nullable=True),
        sa.Column("source_title_snapshot", sa.String(length=200), nullable=False),
        sa.Column("source_section", sa.String(length=255), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("retrieval_rank", sa.Integer(), nullable=True),
        sa.Column("retrieval_score", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["generation_id"],
            ["ai_generations.id"],
            name="fk_ai_generation_sources_generation_id_ai_generations",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_document_id"],
            ["knowledge_documents.id"],
            name="fk_ai_generation_sources_doc_id_knowledge_documents",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ai_generation_sources_generation_id",
        "ai_generation_sources",
        ["generation_id"],
        unique=False,
    )
    op.create_index(
        "ix_ai_generation_sources_knowledge_document_id",
        "ai_generation_sources",
        ["knowledge_document_id"],
        unique=False,
    )

    # Backfill generation audit records safely from existing immutable ai_outputs rows
    conn = op.get_bind()
    existing_doc_ids = {
        row[0]
        for row in conn.execute(sa.text("SELECT id FROM knowledge_documents")).fetchall()
    }
    existing_outputs = conn.execute(
        sa.text(
            "SELECT id, ticket_id, output_type, provider, model_name, used_fallback, "
            "grounded, sources_json, prompt_version, language_code, created_by_user_id, created_at "
            "FROM ai_outputs"
        )
    ).mappings().all()

    for row in existing_outputs:
        gen_id = str(uuid.uuid4())
        rag_enabled = True if row["grounded"] else None
        conn.execute(
            sa.text(
                "INSERT INTO ai_generations "
                "(id, ticket_id, initiated_by_user_id, ai_output_id, output_type, provider, "
                "model_name, template_version, output_language, rag_enabled, used_fallback, "
                "status, started_at, completed_at, duration_ms) "
                "VALUES (:id, :ticket_id, :initiated_by_user_id, :ai_output_id, :output_type, :provider, "
                ":model_name, :template_version, :output_language, :rag_enabled, :used_fallback, "
                "'SUCCEEDED', :started_at, :completed_at, NULL)"
            ),
            {
                "id": gen_id,
                "ticket_id": row["ticket_id"],
                "initiated_by_user_id": row["created_by_user_id"],
                "ai_output_id": row["id"],
                "output_type": row["output_type"],
                "provider": row["provider"],
                "model_name": row["model_name"],
                "template_version": row["prompt_version"],
                "output_language": row["language_code"],
                "rag_enabled": rag_enabled,
                "used_fallback": bool(row["used_fallback"]),
                "started_at": row["created_at"],
                "completed_at": row["created_at"],
            },
        )

        if row["sources_json"]:
            try:
                sources = json.loads(row["sources_json"])
            except (ValueError, TypeError):
                sources = []
            if isinstance(sources, list):
                for idx, src in enumerate(sources, start=1):
                    if not isinstance(src, dict):
                        continue
                    doc_id = src.get("document_id")
                    safe_doc_id = doc_id if doc_id in existing_doc_ids else None
                    conn.execute(
                        sa.text(
                            "INSERT INTO ai_generation_sources "
                            "(id, generation_id, knowledge_document_id, document_version, "
                            "content_fingerprint, chunk_id, source_title_snapshot, source_section, "
                            "page_number, retrieval_rank, retrieval_score, created_at) "
                            "VALUES (:id, :generation_id, :knowledge_document_id, :document_version, "
                            ":content_fingerprint, :chunk_id, :source_title_snapshot, :source_section, "
                            ":page_number, :retrieval_rank, :retrieval_score, :created_at)"
                        ),
                        {
                            "id": str(uuid.uuid4()),
                            "generation_id": gen_id,
                            "knowledge_document_id": safe_doc_id,
                            "document_version": src.get("document_version"),
                            "content_fingerprint": src.get("content_fingerprint"),
                            "chunk_id": src.get("chunk_id"),
                            "source_title_snapshot": str(src.get("title") or "Document")[:200],
                            "source_section": (
                                str(src["section_title"])[:255]
                                if src.get("section_title")
                                else None
                            ),
                            "page_number": src.get("page_number"),
                            "retrieval_rank": idx,
                            "retrieval_score": src.get("score"),
                            "created_at": row["created_at"],
                        },
                    )


def downgrade() -> None:
    op.drop_index("ix_ai_generation_sources_knowledge_document_id", table_name="ai_generation_sources")
    op.drop_index("ix_ai_generation_sources_generation_id", table_name="ai_generation_sources")
    op.drop_table("ai_generation_sources")

    op.drop_index("ix_ai_generations_status_started", table_name="ai_generations")
    op.drop_index("ix_ai_generations_ticket_started", table_name="ai_generations")
    op.drop_index("ix_ai_generations_started_at", table_name="ai_generations")
    op.drop_index("ix_ai_generations_status", table_name="ai_generations")
    op.drop_index("ix_ai_generations_provider", table_name="ai_generations")
    op.drop_index("ix_ai_generations_output_type", table_name="ai_generations")
    op.drop_index("ix_ai_generations_ai_output_id", table_name="ai_generations")
    op.drop_index("ix_ai_generations_initiated_by_user_id", table_name="ai_generations")
    op.drop_index("ix_ai_generations_ticket_id", table_name="ai_generations")
    op.drop_table("ai_generations")
