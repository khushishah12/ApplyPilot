"""Extracted and normalized skills linked to a job extraction result."""

from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.job_extraction_result import JobExtractionResult


class JobSkill(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized skill extracted from a job description with required/preferred/optional tier."""

    __tablename__ = "job_skills"
    __table_args__ = (
        UniqueConstraint(
            "extraction_result_id",
            "normalized_name",
            name="uq_job_skills_extraction_norm",
        ),
    )

    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    extraction_result_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_extraction_results.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    taxonomy_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skill_taxonomy.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    raw_mention: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    skill_type: Mapped[str] = mapped_column(String(30), nullable=False, default="technical")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="skill")
    requirement_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="required",
        index=True,
    )
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)

    extraction_result: Mapped["JobExtractionResult"] = relationship(back_populates="skills")
