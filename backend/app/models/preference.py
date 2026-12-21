"""Job search and autonomous application preferences model."""

from typing import TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.user import User


class ApplicationPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-user job targeting, internship availability, and automation safety preferences."""

    __tablename__ = "application_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    target_roles: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    preferred_locations: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    remote_preference: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="hybrid",
    )
    employment_types: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: ["full_time"],
    )
    min_salary: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expected_stipend: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="USD",
    )
    internship_availability: Mapped[str | None] = mapped_column(String(120), nullable=True)
    internship_duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    experience_levels: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    excluded_companies: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    auto_apply_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    daily_application_limit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=10,
    )
    match_threshold: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=75,
    )

    user: Mapped["User"] = relationship(back_populates="preferences")
