"""Extracted job responsibilities linked to a job extraction result."""

from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import ForeignKey, Integer, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.job_extraction_result import JobExtractionResult


class JobResponsibility(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual responsibility statement extracted from a job description."""

    __tablename__ = "job_responsibilities"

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
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)

    extraction_result: Mapped["JobExtractionResult"] = relationship(
        back_populates="responsibilities"
    )
