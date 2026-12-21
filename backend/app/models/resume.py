"""Resume metadata model with 3-slot active constraint and R2 storage keys."""

from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.extracted_resume_data import ExtractedResumeData
    from app.models.resume_version import ResumeVersion
    from app.models.user import User


class Resume(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores resume slot metadata, R2 object key, version pointer, and parse status."""

    __tablename__ = "resumes"
    __table_args__ = (
        CheckConstraint("slot_number >= 1 AND slot_number <= 3", name="ck_resumes_slot_range"),
        Index("ix_resumes_user_primary", "user_id", "is_primary"),
        Index("ix_resumes_user_active", "user_id", "is_active"),
        Index(
            "uq_resumes_one_primary_per_user",
            "user_id",
            unique=True,
            postgresql_where=text("is_primary IS TRUE AND is_active IS TRUE"),
        ),
        Index(
            "uq_resumes_active_slot_per_user",
            "user_id",
            "slot_number",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    slot_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    r2_object_key: Mapped[str | None] = mapped_column(String(1024), nullable=True, index=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    parse_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending",
    )
    parsed_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    user: Mapped["User"] = relationship(back_populates="resumes")
    versions: Mapped[list["ResumeVersion"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResumeVersion.version_number.desc()",
    )
    extracted_data: Mapped["ExtractedResumeData | None"] = relationship(
        back_populates="resume",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    applications: Mapped[list["Application"]] = relationship(back_populates="resume")
