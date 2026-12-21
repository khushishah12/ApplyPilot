"""Configured public job discovery sources and health/cache state."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.job_scan_run import JobScanRun
    from app.models.job_source_record import JobSourceRecord


class JobSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a permitted job board, API, feed, or company career page."""

    __tablename__ = "job_sources"
    __table_args__ = (
        UniqueConstraint("platform", "base_url", name="uq_job_sources_platform_base_url"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    platform: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    board_identifier: Mapped[str | None] = mapped_column(String(255), nullable=True)
    base_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    respect_robots_txt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    scan_frequency_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=1440)

    # Conditional HTTP & content-hash caching to avoid re-downloading unchanged listings
    etag: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_modified: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Source health monitoring
    health_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="healthy",
        index=True,
    )
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_scanned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    next_scan_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    source_records: Mapped[list["JobSourceRecord"]] = relationship(
        back_populates="job_source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    scan_runs: Mapped[list["JobScanRun"]] = relationship(back_populates="job_source")
