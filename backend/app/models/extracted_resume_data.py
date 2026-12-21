"""Extracted resume data staging table for human-in-the-loop verification."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.resume import Resume


class ExtractedResumeData(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores raw text and structured NLP extraction awaiting user review."""

    __tablename__ = "extracted_resume_data"
    __table_args__ = (
        UniqueConstraint("resume_id", name="uq_extracted_resume_data_resume_id"),
    )

    resume_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resume_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resume_versions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    extraction_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending",
    )
    parser_engine: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="pymupdf+spacy",
    )
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    review_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending_review",
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resume: Mapped["Resume"] = relationship(back_populates="extracted_data")
