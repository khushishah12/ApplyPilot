"""Phase 8 Neon PostgreSQL models for automated application runs, screenshots, and audit trails."""

from datetime import datetime
from typing import Any
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ApplicationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks one Assisted or Authorized Automatic Playwright execution for a user & job."""

    __tablename__ = "application_runs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    mode: Mapped[str] = mapped_column(String(30), nullable=False, default="assisted")
    platform_detected: Mapped[str] = mapped_column(String(50), nullable=False, default="generic_html")
    application_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    final_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    is_authorized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    user_approved_submission: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    safety_block_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    safety_block_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_fields: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    field_mappings: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    unresolved_questions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    validation_errors: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    submission_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    submission_confirmation_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    screenshots: Mapped[list["ApplicationScreenshot"]] = relationship(
        back_populates="application_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ApplicationScreenshot.captured_at.asc()",
    )
    audit_logs: Mapped[list["ApplicationAuditLog"]] = relationship(
        back_populates="application_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ApplicationAuditLog.logged_at.asc()",
    )


class ApplicationScreenshot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores metadata and artifact path/URI for pre-submit, blocked, and confirmation screenshots."""

    __tablename__ = "application_screenshots"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    application_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("application_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage: Mapped[str] = mapped_column(String(50), nullable=False)
    r2_object_key: Mapped[str | None] = mapped_column(String(1024), nullable=True, index=True)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    page_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    application_run: Mapped["ApplicationRun"] = relationship(back_populates="screenshots")


class ApplicationAuditLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable step-by-step audit trail for browser automation actions."""

    __tablename__ = "application_audit_logs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    application_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("application_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    step_name: Mapped[str] = mapped_column(String(80), nullable=False)
    step_status: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    application_run: Mapped["ApplicationRun"] = relationship(back_populates="audit_logs")
