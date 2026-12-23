"""Phase 7: RAG knowledge base, application QA, source citations, and answer approvals.

Revision ID: 0007_phase7_rag_assistant
Revises: 0006_phase6_ml_recommendations
Create Date: 2026-12-23 13:25:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0007_phase7_rag_assistant"
down_revision: Union[str, Sequence[str], None] = "0006_phase6_ml_recommendations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 7 RAG tables (knowledge_documents, knowledge_chunks, application_questions, generated_answers, answer_sources, answer_approvals)."""
    op.create_table(
        "knowledge_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("source_ref_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("r2_object_key", sa.String(length=1024), nullable=True),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("index_version", sa.Integer(), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("doc_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_knowledge_docs_user_id", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_documents"),
    )
    op.create_index("ix_knowledge_documents_user_id", "knowledge_documents", ["user_id"])
    op.create_index("ix_knowledge_documents_namespace", "knowledge_documents", ["namespace"])
    op.create_index("ix_knowledge_documents_source_type", "knowledge_documents", ["source_type"])
    op.create_index("ix_knowledge_documents_is_verified", "knowledge_documents", ["is_verified"])

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("faiss_vector_id", sa.Integer(), nullable=False),
        sa.Column("index_version", sa.Integer(), nullable=False),
        sa.Column("faiss_artifact_uri", sa.String(length=1000), nullable=False),
        sa.Column("embedding_model", sa.String(length=150), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("chunk_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_knowledge_chunks_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="fk_knowledge_chunks_doc_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_chunks"),
        sa.UniqueConstraint(
            "document_id",
            "chunk_index",
            "index_version",
            name="uq_knowledge_chunks_doc_idx_ver",
        ),
    )
    op.create_index("ix_knowledge_chunks_user_id", "knowledge_chunks", ["user_id"])
    op.create_index("ix_knowledge_chunks_document_id", "knowledge_chunks", ["document_id"])
    op.create_index("ix_knowledge_chunks_namespace", "knowledge_chunks", ["namespace"])
    op.create_index("ix_knowledge_chunks_index_version", "knowledge_chunks", ["index_version"])

    op.create_table(
        "application_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("question_category", sa.String(length=50), nullable=False),
        sa.Column("requires_confirmation", sa.Boolean(), nullable=False),
        sa.Column("confirmation_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_app_questions_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_app_questions_job_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_application_questions"),
    )
    op.create_index("ix_application_questions_user_id", "application_questions", ["user_id"])
    op.create_index(
        "ix_application_questions_discovered_job_id",
        "application_questions",
        ["discovered_job_id"],
    )
    op.create_index(
        "ix_application_questions_question_category",
        "application_questions",
        ["question_category"],
    )

    op.create_table(
        "generated_answers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("edited_answer_text", sa.Text(), nullable=True),
        sa.Column("approval_status", sa.String(length=40), nullable=False),
        sa.Column("needs_user_input", sa.Boolean(), nullable=False),
        sa.Column("missing_info_prompt", sa.Text(), nullable=True),
        sa.Column("requires_confirmation", sa.Boolean(), nullable=False),
        sa.Column("confirmation_reason", sa.Text(), nullable=True),
        sa.Column("model_identifier", sa.String(length=150), nullable=False),
        sa.Column(
            "generation_timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_edited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_gen_answers_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["application_questions.id"],
            name="fk_gen_answers_question_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_gen_answers_job_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_generated_answers"),
    )
    op.create_index("ix_generated_answers_user_id", "generated_answers", ["user_id"])
    op.create_index("ix_generated_answers_question_id", "generated_answers", ["question_id"])
    op.create_index(
        "ix_generated_answers_discovered_job_id", "generated_answers", ["discovered_job_id"]
    )
    op.create_index(
        "ix_generated_answers_approval_status", "generated_answers", ["approval_status"]
    )

    op.create_table(
        "answer_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("generated_answer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("knowledge_document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("knowledge_chunk_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("source_title", sa.String(length=300), nullable=False),
        sa.Column("source_snippet", sa.Text(), nullable=False),
        sa.Column("similarity_score", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("rank_order", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_answer_sources_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["generated_answer_id"],
            ["generated_answers.id"],
            name="fk_answer_sources_answer_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_document_id"],
            ["knowledge_documents.id"],
            name="fk_answer_sources_doc_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_chunk_id"],
            ["knowledge_chunks.id"],
            name="fk_answer_sources_chunk_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_answer_sources"),
    )
    op.create_index("ix_answer_sources_user_id", "answer_sources", ["user_id"])
    op.create_index(
        "ix_answer_sources_generated_answer_id", "answer_sources", ["generated_answer_id"]
    )
    op.create_index(
        "ix_answer_sources_knowledge_document_id", "answer_sources", ["knowledge_document_id"]
    )
    op.create_index(
        "ix_answer_sources_knowledge_chunk_id", "answer_sources", ["knowledge_chunk_id"]
    )

    op.create_table(
        "answer_approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("generated_answer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.String(length=30), nullable=False),
        sa.Column("edited_text", sa.Text(), nullable=True),
        sa.Column("reviewer_note", sa.Text(), nullable=True),
        sa.Column("confirmed_sensitive", sa.Boolean(), nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_answer_approvals_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["generated_answer_id"],
            ["generated_answers.id"],
            name="fk_answer_approvals_answer_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_answer_approvals"),
    )
    op.create_index("ix_answer_approvals_user_id", "answer_approvals", ["user_id"])
    op.create_index(
        "ix_answer_approvals_generated_answer_id", "answer_approvals", ["generated_answer_id"]
    )
    op.create_index("ix_answer_approvals_decision", "answer_approvals", ["decision"])


def downgrade() -> None:
    """Drop Phase 7 RAG tables in reverse dependency order."""
    op.drop_table("answer_approvals")
    op.drop_table("answer_sources")
    op.drop_table("generated_answers")
    op.drop_table("application_questions")
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_documents")
