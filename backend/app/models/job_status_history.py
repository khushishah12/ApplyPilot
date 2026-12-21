"""Job lifecycle status transition history model."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.discovered_job import DiscoveredJob


class JobStatusHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks job lifecycle transitions (DISCOVERED -> ACTIVE -> UPDATED -> EXPIRED/CLOSED/REMOVED)."""

    __tablename__ = "job_status_history"

    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    new_status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    discovered_job: Mapped["DiscoveredJob"] = relationship(back_populates="status_history")
