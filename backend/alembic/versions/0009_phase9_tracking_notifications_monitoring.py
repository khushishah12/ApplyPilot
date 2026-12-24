"""Phase 9: Application lifecycle tracking, duplicate constraints, R2 screenshot keys, Gmail OAuth notifications, and monitoring.

Revision ID: 0009_phase9_ops
Revises: 0008_phase8_automation_engine
Create Date: 2026-12-24 11:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0009_phase9_ops"
down_revision: Union[str, Sequence[str], None] = "0008_phase8_automation_engine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Extend applications/screenshots and add Phase 9 notification & monitoring tables."""
    op.add_column("applications", sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("applications", sa.Column("canonical_job_key", sa.String(length=255), nullable=True))
    op.add_column("applications", sa.Column("original_job_url", sa.String(length=1000), nullable=True))
    op.add_column("applications", sa.Column("failure_reason", sa.Text(), nullable=True))
    op.add_column("applications", sa.Column("last_completed_step", sa.String(length=100), nullable=True))
    op.add_column("applications", sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=True))

    op.create_foreign_key(
        "fk_applications_discovered_job_id",
        "applications",
        "discovered_jobs",
        ["discovered_job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_applications_discovered_job_id", "applications", ["discovered_job_id"])
    op.create_index("ix_applications_canonical_job_key", "applications", ["canonical_job_key"])
    op.create_index(
        "uq_applications_user_discovered_job",
        "applications",
        ["user_id", "discovered_job_id"],
        unique=True,
        postgresql_where=sa.text("discovered_job_id IS NOT NULL"),
    )
    op.create_index(
        "uq_applications_user_canonical_key",
        "applications",
        ["user_id", "canonical_job_key"],
        unique=True,
        postgresql_where=sa.text("canonical_job_key IS NOT NULL"),
    )

    op.add_column(
        "application_screenshots",
        sa.Column("r2_object_key", sa.String(length=1024), nullable=True),
    )
    op.create_index(
        "ix_application_screenshots_r2_key",
        "application_screenshots",
        ["r2_object_key"],
    )

    op.create_table(
        "oauth_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("account_email", sa.String(length=255), nullable=True),
        sa.Column("encrypted_access_token", sa.Text(), nullable=False),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
        sa.Column("scopes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("token_expiry", sa.DateTime(timezone=True), nullable=True),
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
            ["user_id"], ["users.id"], name="fk_oauth_conn_user_id", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_oauth_connections"),
        sa.UniqueConstraint("user_id", "provider", name="uq_oauth_connections_user_provider"),
    )
    op.create_index("ix_oauth_connections_user_id", "oauth_connections", ["user_id"])

    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("application_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False),
        sa.Column("delivery_status", sa.String(length=40), nullable=False),
        sa.Column("gmail_message_id", sa.String(length=200), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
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
            ["user_id"], ["users.id"], name="fk_notifications_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name="fk_notifications_app_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["application_run_id"],
            ["application_runs.id"],
            name="fk_notifications_run_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_application_id", "notifications", ["application_id"])
    op.create_index("ix_notifications_application_run_id", "notifications", ["application_run_id"])
    op.create_index("ix_notifications_event_type", "notifications", ["event_type"])
    op.create_index("ix_notifications_delivery_status", "notifications", ["delivery_status"])
    op.create_index("ix_notifications_user_created", "notifications", ["user_id", "created_at"])

    op.create_table(
        "system_monitoring_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("component", sa.String(length=100), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("event_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "occurred_at",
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
            ["user_id"], ["users.id"], name="fk_monitoring_user_id", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_system_monitoring_events"),
    )
    op.create_index("ix_system_monitoring_events_user_id", "system_monitoring_events", ["user_id"])
    op.create_index("ix_system_monitoring_events_category", "system_monitoring_events", ["category"])
    op.create_index("ix_system_monitoring_events_severity", "system_monitoring_events", ["severity"])
    op.create_index(
        "ix_monitoring_cat_sev_time",
        "system_monitoring_events",
        ["category", "severity", "occurred_at"],
    )

    op.create_table(
        "worker_heartbeats",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("worker_name", sa.String(length=150), nullable=False),
        sa.Column("task_name", sa.String(length=150), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("processed_count", sa.Integer(), nullable=False),
        sa.Column("failure_count", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "last_heartbeat_at",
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
        sa.PrimaryKeyConstraint("id", name="pk_worker_heartbeats"),
        sa.UniqueConstraint("worker_name", name="uq_worker_heartbeats_name"),
    )
    op.create_index("ix_worker_heartbeats_worker_name", "worker_heartbeats", ["worker_name"])


def downgrade() -> None:
    """Revert Phase 9 schema additions."""
    op.drop_table("worker_heartbeats")
    op.drop_table("system_monitoring_events")
    op.drop_table("notifications")
    op.drop_table("oauth_connections")

    op.drop_index("ix_application_screenshots_r2_key", table_name="application_screenshots")
    op.drop_column("application_screenshots", "r2_object_key")

    op.drop_index("uq_applications_user_canonical_key", table_name="applications")
    op.drop_index("uq_applications_user_discovered_job", table_name="applications")
    op.drop_index("ix_applications_canonical_job_key", table_name="applications")
    op.drop_index("ix_applications_discovered_job_id", table_name="applications")
    op.drop_constraint("fk_applications_discovered_job_id", "applications", type_="foreignkey")
    op.drop_column("applications", "discovered_at")
    op.drop_column("applications", "last_completed_step")
    op.drop_column("applications", "failure_reason")
    op.drop_column("applications", "original_job_url")
    op.drop_column("applications", "canonical_job_key")
    op.drop_column("applications", "discovered_job_id")
