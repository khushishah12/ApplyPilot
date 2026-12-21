"""Scheduled and manual job discovery scan execution history."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.job_source import JobSource


class JobScanRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Audit trail for scheduled Celery Beat and manual discovery runs."""

    __tablename__ = "job_scan_runs"

    job_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_sources.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    trigger_type: Mapped[str] = mapped_column(String(50), nullable=False, default="scheduled")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="running", index=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(150), nullable=True)

    jobs_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_deduplicated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_expired_or_closed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job_source: Mapped["JobSource | None"] = relationship(back_populates="scan_runs")
