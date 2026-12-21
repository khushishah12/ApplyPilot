"""Extracted job qualifications (required, preferred, optional) linked to a job extraction."""

from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.job_extraction_result import JobExtractionResult


class JobQualification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Qualification statement classified as required, preferred, or optional."""

    __tablename__ = "job_qualifications"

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
    qualification_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="required",
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)

    extraction_result: Mapped["JobExtractionResult"] = relationship(
        back_populates="qualifications"
    )
