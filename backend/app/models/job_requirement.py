"""Structured hard eligibility vs preferred requirements extracted for a job."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.job_extraction_result import JobExtractionResult


class JobRequirement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores hard eligibility constraints with explicit UNKNOWN markers for missing data."""

    __tablename__ = "job_requirements"

    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    extraction_result_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_extraction_results.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    degree_requirements: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    degree_status: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")

    graduation_year_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    graduation_year_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    graduation_year_status: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")

    min_cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    cgpa_status: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")

    min_experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    experience_status: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")

    location_restrictions: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    location_status: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")
    work_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")

    internship_duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    internship_duration_status: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")

    hard_requirements: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    preferred_summary: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)

    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    model_version: Mapped[str] = mapped_column(String(80), nullable=False)
    taxonomy_version: Mapped[str] = mapped_column(String(50), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    extraction_result: Mapped["JobExtractionResult"] = relationship(back_populates="requirements")
