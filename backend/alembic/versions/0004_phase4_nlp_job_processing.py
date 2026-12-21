"""Phase 4: NLP job processing tables (skill_taxonomy, extraction results, requirements, skills, responsibilities, qualifications).

Revision ID: 0004_phase4_nlp_processing
Revises: 0003_phase3_job_discovery
Create Date: 2026-12-21 10:50:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_phase4_nlp_processing"
down_revision: Union[str, Sequence[str], None] = "0003_phase3_job_discovery"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 4 NLP structured job representation tables."""
    op.create_table(
        "skill_taxonomy",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("canonical_name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column(
            "skill_type",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'technical'"),
        ),
        sa.Column(
            "aliases",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "taxonomy_version",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'2026.12.v1'"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
        sa.PrimaryKeyConstraint("id", name="pk_skill_taxonomy"),
        sa.UniqueConstraint("canonical_name", name="uq_skill_taxonomy_canonical_name"),
    )
    op.create_index(
        "ix_skill_taxonomy_canonical_name",
        "skill_taxonomy",
        ["canonical_name"],
        unique=True,
    )
    op.create_index("ix_skill_taxonomy_category", "skill_taxonomy", ["category"], unique=False)
    op.create_index("ix_skill_taxonomy_is_active", "skill_taxonomy", ["is_active"], unique=False)

    op.create_table(
        "job_extraction_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version", sa.String(length=80), nullable=False),
        sa.Column("taxonomy_version", sa.String(length=50), nullable=False),
        sa.Column(
            "extraction_status",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'completed'"),
        ),
        sa.Column("is_latest", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("cleaned_description", sa.Text(), nullable=False),
        sa.Column("original_description", sa.Text(), nullable=False),
        sa.Column("normalized_title", sa.String(length=300), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column(
            "location_extracted",
            sa.String(length=255),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column(
            "work_mode_extracted",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column("overall_confidence", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column(
            "structured_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "processed_at",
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
            name="fk_job_extraction_results_discovered_job_id_discovered_jobs",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_extraction_results"),
    )
    op.create_index(
        "ix_job_extraction_results_discovered_job_id",
        "job_extraction_results",
        ["discovered_job_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_extraction_results_model_version",
        "job_extraction_results",
        ["model_version"],
        unique=False,
    )
    op.create_index(
        "ix_job_extraction_results_taxonomy_version",
        "job_extraction_results",
        ["taxonomy_version"],
        unique=False,
    )
    op.create_index(
        "ix_job_extraction_results_is_latest",
        "job_extraction_results",
        ["is_latest"],
        unique=False,
    )
    op.create_index(
        "uq_job_extraction_latest_per_job",
        "job_extraction_results",
        ["discovered_job_id"],
        unique=True,
        postgresql_where=sa.text("is_latest IS TRUE"),
    )

    op.create_table(
        "job_requirements",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("extraction_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "degree_requirements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "degree_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column("graduation_year_min", sa.Integer(), nullable=True),
        sa.Column("graduation_year_max", sa.Integer(), nullable=True),
        sa.Column(
            "graduation_year_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column("min_cgpa", sa.Numeric(precision=4, scale=2), nullable=True),
        sa.Column(
            "cgpa_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column("min_experience_years", sa.Integer(), nullable=True),
        sa.Column("max_experience_years", sa.Integer(), nullable=True),
        sa.Column(
            "experience_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column(
            "location_restrictions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "location_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column(
            "work_mode",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column("internship_duration_months", sa.Integer(), nullable=True),
        sa.Column(
            "internship_duration_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column(
            "hard_requirements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "preferred_summary",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("confidence", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("model_version", sa.String(length=80), nullable=False),
        sa.Column("taxonomy_version", sa.String(length=50), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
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
            name="fk_job_requirements_discovered_job_id_discovered_jobs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["extraction_result_id"],
            ["job_extraction_results.id"],
            name="fk_job_reqs_extraction_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_requirements"),
        sa.UniqueConstraint("discovered_job_id", name="uq_job_requirements_discovered_job_id"),
    )
    op.create_index(
        "ix_job_requirements_discovered_job_id",
        "job_requirements",
        ["discovered_job_id"],
        unique=True,
    )
    op.create_index(
        "ix_job_requirements_extraction_result_id",
        "job_requirements",
        ["extraction_result_id"],
        unique=False,
    )

    op.create_table(
        "job_skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("extraction_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("taxonomy_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("raw_mention", sa.String(length=120), nullable=False),
        sa.Column("normalized_name", sa.String(length=120), nullable=False),
        sa.Column(
            "skill_type",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'technical'"),
        ),
        sa.Column(
            "category",
            sa.String(length=80),
            nullable=False,
            server_default=sa.text("'skill'"),
        ),
        sa.Column(
            "requirement_type",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'required'"),
        ),
        sa.Column("confidence", sa.Numeric(precision=4, scale=3), nullable=False),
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
            name="fk_job_skills_discovered_job_id_discovered_jobs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["extraction_result_id"],
            ["job_extraction_results.id"],
            name="fk_job_skills_extraction_result_id_job_extraction_results",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["taxonomy_id"],
            ["skill_taxonomy.id"],
            name="fk_job_skills_taxonomy_id_skill_taxonomy",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_skills"),
        sa.UniqueConstraint(
            "extraction_result_id",
            "normalized_name",
            name="uq_job_skills_extraction_norm",
        ),
    )
    op.create_index("ix_job_skills_discovered_job_id", "job_skills", ["discovered_job_id"], unique=False)
    op.create_index("ix_job_skills_extraction_result_id", "job_skills", ["extraction_result_id"], unique=False)
    op.create_index("ix_job_skills_taxonomy_id", "job_skills", ["taxonomy_id"], unique=False)
    op.create_index("ix_job_skills_normalized_name", "job_skills", ["normalized_name"], unique=False)
    op.create_index("ix_job_skills_requirement_type", "job_skills", ["requirement_type"], unique=False)

    op.create_table(
        "job_responsibilities",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("extraction_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(precision=4, scale=3), nullable=False),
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
            name="fk_job_resp_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["extraction_result_id"],
            ["job_extraction_results.id"],
            name="fk_job_resp_extraction_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_responsibilities"),
    )
    op.create_index(
        "ix_job_responsibilities_discovered_job_id",
        "job_responsibilities",
        ["discovered_job_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_responsibilities_extraction_result_id",
        "job_responsibilities",
        ["extraction_result_id"],
        unique=False,
    )

    op.create_table(
        "job_qualifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("extraction_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "qualification_type",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'required'"),
        ),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(precision=4, scale=3), nullable=False),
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
            name="fk_job_qual_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["extraction_result_id"],
            ["job_extraction_results.id"],
            name="fk_job_qual_extraction_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_qualifications"),
    )
    op.create_index(
        "ix_job_qualifications_discovered_job_id",
        "job_qualifications",
        ["discovered_job_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_qualifications_extraction_result_id",
        "job_qualifications",
        ["extraction_result_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_qualifications_qualification_type",
        "job_qualifications",
        ["qualification_type"],
        unique=False,
    )


def downgrade() -> None:
    """Revert Phase 4 NLP job processing tables."""
    op.drop_index("ix_job_qualifications_qualification_type", table_name="job_qualifications")
    op.drop_index("ix_job_qualifications_extraction_result_id", table_name="job_qualifications")
    op.drop_index("ix_job_qualifications_discovered_job_id", table_name="job_qualifications")
    op.drop_table("job_qualifications")

    op.drop_index("ix_job_responsibilities_extraction_result_id", table_name="job_responsibilities")
    op.drop_index("ix_job_responsibilities_discovered_job_id", table_name="job_responsibilities")
    op.drop_table("job_responsibilities")

    op.drop_index("ix_job_skills_requirement_type", table_name="job_skills")
    op.drop_index("ix_job_skills_normalized_name", table_name="job_skills")
    op.drop_index("ix_job_skills_taxonomy_id", table_name="job_skills")
    op.drop_index("ix_job_skills_extraction_result_id", table_name="job_skills")
    op.drop_index("ix_job_skills_discovered_job_id", table_name="job_skills")
    op.drop_table("job_skills")

    op.drop_index("ix_job_requirements_extraction_result_id", table_name="job_requirements")
    op.drop_index("ix_job_requirements_discovered_job_id", table_name="job_requirements")
    op.drop_table("job_requirements")

    op.drop_index("uq_job_extraction_latest_per_job", table_name="job_extraction_results")
    op.drop_index("ix_job_extraction_results_is_latest", table_name="job_extraction_results")
    op.drop_index("ix_job_extraction_results_taxonomy_version", table_name="job_extraction_results")
    op.drop_index("ix_job_extraction_results_model_version", table_name="job_extraction_results")
    op.drop_index("ix_job_extraction_results_discovered_job_id", table_name="job_extraction_results")
    op.drop_table("job_extraction_results")

    op.drop_index("ix_skill_taxonomy_is_active", table_name="skill_taxonomy")
    op.drop_index("ix_skill_taxonomy_category", table_name="skill_taxonomy")
    op.drop_index("ix_skill_taxonomy_canonical_name", table_name="skill_taxonomy")
    op.drop_table("skill_taxonomy")
