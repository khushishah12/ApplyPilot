"""Versioned NLP extraction result snapshot per discovered job."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.discovered_job import DiscoveredJob
    from app.models.job_qualification import JobQualification
    from app.models.job_requirement import JobRequirement
    from app.models.job_responsibility import JobResponsibility
    from app.models.job_skill import JobSkill


class JobExtractionResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores versioned NLP extraction output, cleaned text, original text, and confidence."""

    __tablename__ = "job_extraction_results"
    __table_args__ = (
        Index(
            "uq_job_extraction_latest_per_job",
            "discovered_job_id",
            unique=True,
            postgresql_where=text("is_latest IS TRUE"),
        ),
    )

    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    model_version: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    taxonomy_version: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    extraction_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="completed",
    )
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    cleaned_description: Mapped[str] = mapped_column(Text, nullable=False)
    original_description: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(300), nullable=False)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    location_extracted: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="UNKNOWN",
    )
    work_mode_extracted: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="UNKNOWN",
    )
    overall_confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    structured_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    discovered_job: Mapped["DiscoveredJob"] = relationship(back_populates="extraction_results")
    requirements: Mapped["JobRequirement | None"] = relationship(
        back_populates="extraction_result",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    skills: Mapped[list["JobSkill"]] = relationship(
        back_populates="extraction_result",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    responsibilities: Mapped[list["JobResponsibility"]] = relationship(
        back_populates="extraction_result",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="JobResponsibility.order_index.asc()",
    )
    qualifications: Mapped[list["JobQualification"]] = relationship(
        back_populates="extraction_result",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="JobQualification.order_index.asc()",
    )
