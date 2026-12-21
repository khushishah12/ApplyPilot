"""Configurable skill taxonomy model stored in Neon PostgreSQL."""

from sqlalchemy import Boolean, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SkillTaxonomyEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Canonical skill definition with aliases, category, and technical/non-technical type."""

    __tablename__ = "skill_taxonomy"

    canonical_name: Mapped[str] = mapped_column(
        String(120),
        unique=True,
        index=True,
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    skill_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="technical",
    )
    aliases: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    taxonomy_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="2026.12.v1",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
