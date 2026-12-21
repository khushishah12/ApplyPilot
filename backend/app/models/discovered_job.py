"""Canonical discovered job posting model with lifecycle and structured requirements."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.job_extraction_result import JobExtractionResult
    from app.models.job_source_record import JobSourceRecord
    from app.models.job_status_history import JobStatusHistory
    from app.models.user_job_match import UserJobMatch


class DiscoveredJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Canonical deduplicated job or internship opportunity stored in Neon."""

    __tablename__ = "discovered_jobs"
    __table_args__ = (
        Index("ix_discovered_jobs_status_posting", "status", "posting_date"),
        Index(
            "ix_discovered_jobs_company_title_norm",
            "normalized_company",
            "normalized_title",
        ),
        Index(
            "uq_discovered_jobs_canonical_url",
            "canonical_url",
            unique=True,
            postgresql_where=text("canonical_url IS NOT NULL"),
        ),
    )

    canonical_key: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    normalized_title: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_company: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    work_mode: Mapped[str] = mapped_column(String(50), nullable=False, default="unknown", index=True)
    employment_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="full_time",
        index=True,
    )
    role_category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)

    required_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    preferred_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    education_requirements: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    graduation_year_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    graduation_year_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    min_experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    internship_duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)

    compensation_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compensation_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compensation_currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    compensation_period: Mapped[str | None] = mapped_column(String(30), nullable=True)

    posting_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )

    canonical_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    original_job_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    direct_apply_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    primary_source_platform: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    primary_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_sources.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    source_identifier: Mapped[str | None] = mapped_column(String(255), nullable=True)

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="DISCOVERED",
        index=True,
    )
    content_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    first_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    source_records: Mapped[list["JobSourceRecord"]] = relationship(
        back_populates="discovered_job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    status_history: Mapped[list["JobStatusHistory"]] = relationship(
        back_populates="discovered_job",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="JobStatusHistory.changed_at.desc()",
    )
    user_matches: Mapped[list["UserJobMatch"]] = relationship(
        back_populates="discovered_job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    extraction_results: Mapped[list["JobExtractionResult"]] = relationship(
        back_populates="discovered_job",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="JobExtractionResult.processed_at.desc()",
    )
