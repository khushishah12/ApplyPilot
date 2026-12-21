"""Personalized job discovery relevance link (prepared for future ML scoring integration)."""

from decimal import Decimal
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import Boolean, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.discovered_job import DiscoveredJob
    from app.models.user import User


class UserJobMatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Links a user to discovered jobs matching their profile and preferences."""

    __tablename__ = "user_job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "discovered_job_id", name="uq_user_job_matches_user_job"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    discovery_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    matched_criteria: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # Reserved for future ML suitability prediction phase (Phase 4/ML)
    match_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    is_saved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_dismissed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user: Mapped["User"] = relationship(back_populates="job_matches")
    discovered_job: Mapped["DiscoveredJob"] = relationship(back_populates="user_matches")
