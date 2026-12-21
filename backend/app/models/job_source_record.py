"""Links external job source postings to canonical discovered_jobs records."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.discovered_job import DiscoveredJob
    from app.models.job_source import JobSource


class JobSourceRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-source job sighting enabling cross-source deduplication and upsert tracking."""

    __tablename__ = "job_source_records"
    __table_args__ = (
        UniqueConstraint(
            "job_source_id",
            "source_identifier",
            name="uq_job_source_records_source_ext_id",
        ),
    )

    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_sources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_platform: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    source_identifier: Mapped[str] = mapped_column(String(255), nullable=False)
    original_job_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    direct_apply_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    is_present_in_last_scan: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    discovered_job: Mapped["DiscoveredJob"] = relationship(back_populates="source_records")
    job_source: Mapped["JobSource"] = relationship(back_populates="source_records")
