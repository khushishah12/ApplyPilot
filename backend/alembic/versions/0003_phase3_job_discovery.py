"""Phase 3: autonomous job discovery tables, indexes, and lifecycle history.

Revision ID: 0003_phase3_job_discovery
Revises: 0002_phase2_profile_resumes
Create Date: 2026-12-21 10:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase3_job_discovery"
down_revision: Union[str, Sequence[str], None] = "0002_phase2_profile_resumes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 3 job discovery, deduplication, scan run, and match tables."""
    op.create_table(
        "job_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("platform", sa.String(length=80), nullable=False),
        sa.Column("board_identifier", sa.String(length=255), nullable=True),
        sa.Column("base_url", sa.String(length=1000), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "respect_robots_txt",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("rate_limit_rpm", sa.Integer(), nullable=False, server_default=sa.text("30")),
        sa.Column(
            "scan_frequency_minutes",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1440"),
        ),
        sa.Column("etag", sa.String(length=255), nullable=True),
        sa.Column("last_modified", sa.String(length=255), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "health_status",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'healthy'"),
        ),
        sa.Column(
            "consecutive_failures",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("last_scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_scan_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "config_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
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
        sa.PrimaryKeyConstraint("id", name="pk_job_sources"),
        sa.UniqueConstraint("platform", "base_url", name="uq_job_sources_platform_base_url"),
    )
    op.create_index("ix_job_sources_platform", "job_sources", ["platform"], unique=False)
    op.create_index("ix_job_sources_is_enabled", "job_sources", ["is_enabled"], unique=False)
    op.create_index("ix_job_sources_health_status", "job_sources", ["health_status"], unique=False)
    op.create_index("ix_job_sources_next_scan_at", "job_sources", ["next_scan_at"], unique=False)

    op.create_table(
        "discovered_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("canonical_key", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("normalized_title", sa.String(length=300), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("normalized_company", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column(
            "work_mode",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'unknown'"),
        ),
        sa.Column(
            "employment_type",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'full_time'"),
        ),
        sa.Column("role_category", sa.String(length=100), nullable=True),
        sa.Column(
            "required_skills",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "preferred_skills",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "education_requirements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("graduation_year_min", sa.Integer(), nullable=True),
        sa.Column("graduation_year_max", sa.Integer(), nullable=True),
        sa.Column("min_cgpa", sa.Numeric(precision=4, scale=2), nullable=True),
        sa.Column("min_experience_years", sa.Integer(), nullable=True),
        sa.Column("max_experience_years", sa.Integer(), nullable=True),
        sa.Column("internship_duration_months", sa.Integer(), nullable=True),
        sa.Column("compensation_min", sa.Integer(), nullable=True),
        sa.Column("compensation_max", sa.Integer(), nullable=True),
        sa.Column("compensation_currency", sa.String(length=10), nullable=True),
        sa.Column("compensation_period", sa.String(length=30), nullable=True),
        sa.Column("posting_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("canonical_url", sa.String(length=1000), nullable=True),
        sa.Column("original_job_url", sa.String(length=1000), nullable=False),
        sa.Column("direct_apply_url", sa.String(length=1000), nullable=True),
        sa.Column("primary_source_platform", sa.String(length=80), nullable=False),
        sa.Column("primary_source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_identifier", sa.String(length=255), nullable=True),
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'DISCOVERED'"),
        ),
        sa.Column("content_fingerprint", sa.String(length=64), nullable=False),
        sa.Column(
            "first_discovered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["primary_source_id"],
            ["job_sources.id"],
            name="fk_discovered_jobs_primary_source_id_job_sources",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_discovered_jobs"),
        sa.UniqueConstraint("canonical_key", name="uq_discovered_jobs_canonical_key"),
    )
    op.create_index("ix_discovered_jobs_canonical_key", "discovered_jobs", ["canonical_key"], unique=True)
    op.create_index("ix_discovered_jobs_title", "discovered_jobs", ["title"], unique=False)
    op.create_index(
        "ix_discovered_jobs_normalized_title",
        "discovered_jobs",
        ["normalized_title"],
        unique=False,
    )
    op.create_index("ix_discovered_jobs_company_name", "discovered_jobs", ["company_name"], unique=False)
    op.create_index(
        "ix_discovered_jobs_normalized_company",
        "discovered_jobs",
        ["normalized_company"],
        unique=False,
    )
    op.create_index("ix_discovered_jobs_location", "discovered_jobs", ["location"], unique=False)
    op.create_index("ix_discovered_jobs_work_mode", "discovered_jobs", ["work_mode"], unique=False)
    op.create_index(
        "ix_discovered_jobs_employment_type",
        "discovered_jobs",
        ["employment_type"],
        unique=False,
    )
    op.create_index("ix_discovered_jobs_role_category", "discovered_jobs", ["role_category"], unique=False)
    op.create_index("ix_discovered_jobs_posting_date", "discovered_jobs", ["posting_date"], unique=False)
    op.create_index("ix_discovered_jobs_deadline", "discovered_jobs", ["deadline"], unique=False)
    op.create_index(
        "ix_discovered_jobs_primary_source_platform",
        "discovered_jobs",
        ["primary_source_platform"],
        unique=False,
    )
    op.create_index(
        "ix_discovered_jobs_primary_source_id",
        "discovered_jobs",
        ["primary_source_id"],
        unique=False,
    )
    op.create_index("ix_discovered_jobs_status", "discovered_jobs", ["status"], unique=False)
    op.create_index(
        "ix_discovered_jobs_status_posting",
        "discovered_jobs",
        ["status", "posting_date"],
        unique=False,
    )
    op.create_index(
        "ix_discovered_jobs_company_title_norm",
        "discovered_jobs",
        ["normalized_company", "normalized_title"],
        unique=False,
    )
    op.create_index(
        "uq_discovered_jobs_canonical_url",
        "discovered_jobs",
        ["canonical_url"],
        unique=True,
        postgresql_where=sa.text("canonical_url IS NOT NULL"),
    )

    op.create_table(
        "job_source_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_platform", sa.String(length=80), nullable=False),
        sa.Column("source_identifier", sa.String(length=255), nullable=False),
        sa.Column("original_job_url", sa.String(length=1000), nullable=False),
        sa.Column("canonical_url", sa.String(length=1000), nullable=True),
        sa.Column("direct_apply_url", sa.String(length=1000), nullable=True),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "is_present_in_last_scan",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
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
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_job_source_records_discovered_job_id_discovered_jobs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_source_id"],
            ["job_sources.id"],
            name="fk_job_source_records_job_source_id_job_sources",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_source_records"),
        sa.UniqueConstraint(
            "job_source_id",
            "source_identifier",
            name="uq_job_source_records_source_ext_id",
        ),
    )
    op.create_index(
        "ix_job_source_records_discovered_job_id",
        "job_source_records",
        ["discovered_job_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_source_records_job_source_id",
        "job_source_records",
        ["job_source_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_source_records_source_platform",
        "job_source_records",
        ["source_platform"],
        unique=False,
    )

    op.create_table(
        "job_scan_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "trigger_type",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'scheduled'"),
        ),
        sa.Column(
            "status",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'running'"),
        ),
        sa.Column("celery_task_id", sa.String(length=150), nullable=True),
        sa.Column("jobs_fetched", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("jobs_created", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("jobs_updated", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("jobs_deduplicated", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "jobs_expired_or_closed",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["job_source_id"],
            ["job_sources.id"],
            name="fk_job_scan_runs_job_source_id_job_sources",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_job_scan_runs_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_scan_runs"),
    )
    op.create_index("ix_job_scan_runs_job_source_id", "job_scan_runs", ["job_source_id"], unique=False)
    op.create_index("ix_job_scan_runs_user_id", "job_scan_runs", ["user_id"], unique=False)
    op.create_index("ix_job_scan_runs_status", "job_scan_runs", ["status"], unique=False)

    op.create_table(
        "job_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column(
            "changed_at",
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
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_job_status_history_discovered_job_id_discovered_jobs",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_status_history"),
    )
    op.create_index(
        "ix_job_status_history_discovered_job_id",
        "job_status_history",
        ["discovered_job_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_status_history_new_status",
        "job_status_history",
        ["new_status"],
        unique=False,
    )

    op.create_table(
        "user_job_matches",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovery_reason", sa.String(length=255), nullable=True),
        sa.Column(
            "matched_criteria",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("match_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("is_saved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_dismissed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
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
            ["user_id"],
            ["users.id"],
            name="fk_user_job_matches_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_user_job_matches_discovered_job_id_discovered_jobs",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_job_matches"),
        sa.UniqueConstraint("user_id", "discovered_job_id", name="uq_user_job_matches_user_job"),
    )
    op.create_index("ix_user_job_matches_user_id", "user_job_matches", ["user_id"], unique=False)
    op.create_index(
        "ix_user_job_matches_discovered_job_id",
        "user_job_matches",
        ["discovered_job_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop Phase 3 job discovery tables."""
    op.drop_index("ix_user_job_matches_discovered_job_id", table_name="user_job_matches")
    op.drop_index("ix_user_job_matches_user_id", table_name="user_job_matches")
    op.drop_table("user_job_matches")

    op.drop_index("ix_job_status_history_new_status", table_name="job_status_history")
    op.drop_index("ix_job_status_history_discovered_job_id", table_name="job_status_history")
    op.drop_table("job_status_history")

    op.drop_index("ix_job_scan_runs_status", table_name="job_scan_runs")
    op.drop_index("ix_job_scan_runs_user_id", table_name="job_scan_runs")
    op.drop_index("ix_job_scan_runs_job_source_id", table_name="job_scan_runs")
    op.drop_table("job_scan_runs")

    op.drop_index("ix_job_source_records_source_platform", table_name="job_source_records")
    op.drop_index("ix_job_source_records_job_source_id", table_name="job_source_records")
    op.drop_index("ix_job_source_records_discovered_job_id", table_name="job_source_records")
    op.drop_table("job_source_records")

    op.drop_index("uq_discovered_jobs_canonical_url", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_company_title_norm", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_status_posting", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_status", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_primary_source_id", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_primary_source_platform", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_deadline", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_posting_date", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_role_category", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_employment_type", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_work_mode", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_location", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_normalized_company", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_company_name", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_normalized_title", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_title", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_canonical_key", table_name="discovered_jobs")
    op.drop_table("discovered_jobs")

    op.drop_index("ix_job_sources_next_scan_at", table_name="job_sources")
    op.drop_index("ix_job_sources_health_status", table_name="job_sources")
    op.drop_index("ix_job_sources_is_enabled", table_name="job_sources")
    op.drop_index("ix_job_sources_platform", table_name="job_sources")
    op.drop_table("job_sources")
