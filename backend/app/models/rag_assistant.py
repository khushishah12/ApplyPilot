"""Phase 7 Neon PostgreSQL models for RAG knowledge base, QA, source citations, and approvals."""

from datetime import datetime
from decimal import Decimal
from typing import Any
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class KnowledgeDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Verified user knowledge source metadata pointing to R2 object keys (never large blobs in Neon)."""

    __tablename__ = "knowledge_documents"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    namespace: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source_ref_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    r2_object_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    index_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    doc_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    chunks: Mapped[list["KnowledgeChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class KnowledgeChunk(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Chunk metadata linked to a user's versioned FAISS index artifact (no FAISS binary in Neon)."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "chunk_index",
            "index_version",
            name="uq_knowledge_chunks_doc_idx_ver",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    namespace: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    faiss_vector_id: Mapped[int] = mapped_column(Integer, nullable=False)
    index_version: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    faiss_artifact_uri: Mapped[str] = mapped_column(String(1000), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(150), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    document: Mapped["KnowledgeDocument"] = relationship(back_populates="chunks")


class ApplicationQuestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Application form question asked by a user (optionally scoped to a discovered job)."""

    __tablename__ = "application_questions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    discovered_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confirmation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class GeneratedAnswer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Grounded RAG answer, model identifier, edits, and confirmation/approval state."""

    __tablename__ = "generated_answers"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("application_questions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    discovered_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    namespace: Mapped[str] = mapped_column(String(120), nullable=False)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    edited_answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="PENDING_REVIEW",
        index=True,
    )
    needs_user_input: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    missing_info_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confirmation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_identifier: Mapped[str] = mapped_column(String(150), nullable=False)
    generation_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    user_edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sources: Mapped[list["AnswerSource"]] = relationship(
        back_populates="generated_answer",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AnswerSource.rank_order.asc()",
    )
    approvals: Mapped[list["AnswerApproval"]] = relationship(
        back_populates="generated_answer",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AnswerApproval.decided_at.desc()",
    )


class AnswerSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Exact retrieved source snippet and similarity score supporting a generated answer."""

    __tablename__ = "answer_sources"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    generated_answer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("generated_answers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    knowledge_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    knowledge_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_chunks.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    source_title: Mapped[str] = mapped_column(String(300), nullable=False)
    source_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    similarity_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    rank_order: Mapped[int] = mapped_column(Integer, nullable=False)

    generated_answer: Mapped["GeneratedAnswer"] = relationship(back_populates="sources")


class AnswerApproval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Audit trail of user edits, sensitive confirmations, approvals, and rejections."""

    __tablename__ = "answer_approvals"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    generated_answer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("generated_answers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    decision: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    edited_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    generated_answer: Mapped["GeneratedAnswer"] = relationship(back_populates="approvals")
