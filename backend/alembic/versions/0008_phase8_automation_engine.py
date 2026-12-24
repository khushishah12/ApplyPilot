"""Phase 8: Automated Playwright application runs, screenshot metadata, and audit logs.

Revision ID: 0008_phase8_automation_engine
Revises: 0007_phase7_rag_assistant
Create Date: 2026-12-24 11:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0008_phase8_automation_engine"
down_revision: Union[str, Sequence[str], None] = "0007_phase7_rag_assistant"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 8 application automation tables."""
    op.create_table(
        "application_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mode", sa.String(length=30), nullable=False),
        sa.Column("platform_detected", sa.String(length=50), nullable=False),
        sa.Column("application_url", sa.String(length=1000), nullable=False),
        sa.Column("final_url", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("is_authorized", sa.Boolean(), nullable=False),
        sa.Column("user_approved_submission", sa.Boolean(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("safety_block_type", sa.String(length=50), nullable=True),
        sa.Column("safety_block_reason", sa.Text(), nullable=True),
        sa.Column("detected_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("field_mappings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("unresolved_questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("validation_errors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("submission_verified", sa.Boolean(), nullable=False),
        sa.Column("submission_confirmation_text", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_app_runs_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], name="fk_app_runs_app_id", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_app_runs_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"], ["resumes.id"], name="fk_app_runs_resume_id", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_application_runs"),
    )
    op.create_index("ix_application_runs_user_id", "application_runs", ["user_id"])
    op.create_index("ix_application_runs_application_id", "application_runs", ["application_id"])
    op.create_index("ix_application_runs_discovered_job_id", "application_runs", ["discovered_job_id"])
    op.create_index("ix_application_runs_resume_id", "application_runs", ["resume_id"])
    op.create_index("ix_application_runs_status", "application_runs", ["status"])

    op.create_table(
        "application_screenshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stage", sa.String(length=50), nullable=False),
        sa.Column("file_path", sa.String(length=1000), nullable=False),
        sa.Column("page_url", sa.String(length=1000), nullable=False),
        sa.Column(
            "captured_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_app_shots_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["application_run_id"],
            ["application_runs.id"],
            name="fk_app_shots_run_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_application_screenshots"),
    )
    op.create_index("ix_application_screenshots_user_id", "application_screenshots", ["user_id"])
    op.create_index(
        "ix_application_screenshots_application_run_id",
        "application_screenshots",
        ["application_run_id"],
    )

    op.create_table(
        "application_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_name", sa.String(length=80), nullable=False),
        sa.Column("step_status", sa.String(length=40), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "logged_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_app_audit_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["application_run_id"],
            ["application_runs.id"],
            name="fk_app_audit_run_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_application_audit_logs"),
    )
    op.create_index("ix_application_audit_logs_user_id", "application_audit_logs", ["user_id"])
    op.create_index(
        "ix_application_audit_logs_application_run_id",
        "application_audit_logs",
        ["application_run_id"],
    )


def downgrade() -> None:
    """Drop Phase 8 automation tables."""
    op.drop_table("application_audit_logs")
    op.drop_table("application_screenshots")
    op.drop_table("application_runs")
