"""Phase 2: comprehensive user profile, 3-slot R2 resumes, extraction, and verified entities.

Revision ID: 0002_phase2_profile_resumes
Revises: 0001_initial_schema
Create Date: 2026-12-21 10:05:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_phase2_profile_resumes"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply Phase 2 schema additions via Alembic."""
    # 1. Extend user_profiles
    op.add_column("user_profiles", sa.Column("university", sa.String(length=255), nullable=True))
    op.add_column("user_profiles", sa.Column("degree", sa.String(length=150), nullable=True))
    op.add_column("user_profiles", sa.Column("branch", sa.String(length=150), nullable=True))
    op.add_column("user_profiles", sa.Column("graduation_year", sa.Integer(), nullable=True))
    op.add_column("user_profiles", sa.Column("cgpa", sa.Numeric(precision=4, scale=2), nullable=True))
    op.add_column(
        "user_profiles",
        sa.Column(
            "achievements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column(
        "user_profiles",
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "user_profiles",
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 2. Extend application_preferences
    op.add_column("application_preferences", sa.Column("expected_stipend", sa.Integer(), nullable=True))
    op.add_column(
        "application_preferences",
        sa.Column("internship_availability", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "application_preferences",
        sa.Column("internship_duration_months", sa.Integer(), nullable=True),
    )

    # 3. Extend resumes for 3-slot R2 management and versioning
    op.add_column(
        "resumes",
        sa.Column("slot_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )
    op.add_column("resumes", sa.Column("r2_object_key", sa.String(length=1024), nullable=True))
    op.add_column("resumes", sa.Column("checksum_sha256", sa.String(length=64), nullable=True))
    op.add_column(
        "resumes",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "resumes",
        sa.Column("current_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )
    op.create_check_constraint(
        "ck_resumes_slot_range",
        "resumes",
        "slot_number >= 1 AND slot_number <= 3",
    )
    op.create_index("ix_resumes_r2_object_key", "resumes", ["r2_object_key"], unique=False)
    op.create_index("ix_resumes_user_active", "resumes", ["user_id", "is_active"], unique=False)
    op.drop_index("uq_resumes_one_primary_per_user", table_name="resumes")
    op.create_index(
        "uq_resumes_one_primary_per_user",
        "resumes",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_primary IS TRUE AND is_active IS TRUE"),
    )
    op.create_index(
        "uq_resumes_active_slot_per_user",
        "resumes",
        ["user_id", "slot_number"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )

    # 4. Create resume_versions
    op.create_table(
        "resume_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("r2_object_key", sa.String(length=1024), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=True),
        sa.Column(
            "parse_status",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'pending'"),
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
            ["resume_id"],
            ["resumes.id"],
            name="fk_resume_versions_resume_id_resumes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_resume_versions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_resume_versions"),
        sa.UniqueConstraint(
            "resume_id",
            "version_number",
            name="uq_resume_versions_resume_version",
        ),
    )
    op.create_index("ix_resume_versions_resume_id", "resume_versions", ["resume_id"], unique=False)
    op.create_index("ix_resume_versions_user_id", "resume_versions", ["user_id"], unique=False)

    # 5. Create extracted_resume_data
    op.create_table(
        "extracted_resume_data",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "extraction_status",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            "parser_engine",
            sa.String(length=100),
            nullable=False,
            server_default=sa.text("'pymupdf+spacy'"),
        ),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column(
            "extracted_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "review_status",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'pending_review'"),
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["resume_id"],
            ["resumes.id"],
            name="fk_extracted_resume_data_resume_id_resumes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resume_version_id"],
            ["resume_versions.id"],
            name="fk_extracted_resume_data_resume_version_id_resume_versions",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_extracted_resume_data_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_extracted_resume_data"),
        sa.UniqueConstraint("resume_id", name="uq_extracted_resume_data_resume_id"),
    )
    op.create_index(
        "ix_extracted_resume_data_resume_id",
        "extracted_resume_data",
        ["resume_id"],
        unique=False,
    )
    op.create_index(
        "ix_extracted_resume_data_resume_version_id",
        "extracted_resume_data",
        ["resume_version_id"],
        unique=False,
    )
    op.create_index(
        "ix_extracted_resume_data_user_id",
        "extracted_resume_data",
        ["user_id"],
        unique=False,
    )

    # 6. Create user_skills
    op.create_table(
        "user_skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("normalized_name", sa.String(length=120), nullable=False),
        sa.Column(
            "category",
            sa.String(length=80),
            nullable=False,
            server_default=sa.text("'skill'"),
        ),
        sa.Column("proficiency", sa.String(length=50), nullable=True),
        sa.Column(
            "source",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
        sa.Column("source_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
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
            ["user_id"],
            ["users.id"],
            name="fk_user_skills_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_resume_id"],
            ["resumes.id"],
            name="fk_user_skills_source_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_skills"),
        sa.UniqueConstraint(
            "user_id",
            "normalized_name",
            name="uq_user_skills_user_normalized",
        ),
    )
    op.create_index("ix_user_skills_user_id", "user_skills", ["user_id"], unique=False)
    op.create_index(
        "ix_user_skills_normalized_name",
        "user_skills",
        ["normalized_name"],
        unique=False,
    )
    op.create_index(
        "ix_user_skills_source_resume_id",
        "user_skills",
        ["source_resume_id"],
        unique=False,
    )

    # 7. Create education
    op.create_table(
        "education",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution", sa.String(length=255), nullable=False),
        sa.Column("degree", sa.String(length=150), nullable=True),
        sa.Column("branch", sa.String(length=150), nullable=True),
        sa.Column("start_year", sa.Integer(), nullable=True),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("cgpa", sa.Numeric(precision=4, scale=2), nullable=True),
        sa.Column("grade_scale", sa.String(length=30), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "source",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
        sa.Column("source_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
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
            ["user_id"],
            ["users.id"],
            name="fk_education_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_resume_id"],
            ["resumes.id"],
            name="fk_education_source_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_education"),
    )
    op.create_index("ix_education_user_id", "education", ["user_id"], unique=False)
    op.create_index(
        "ix_education_source_resume_id",
        "education",
        ["source_resume_id"],
        unique=False,
    )

    # 8. Create projects
    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=150), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "tech_stack",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("project_url", sa.String(length=500), nullable=True),
        sa.Column("repo_url", sa.String(length=500), nullable=True),
        sa.Column(
            "highlights",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "source",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
        sa.Column("source_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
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
            ["user_id"],
            ["users.id"],
            name="fk_projects_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_resume_id"],
            ["resumes.id"],
            name="fk_projects_source_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_projects"),
    )
    op.create_index("ix_projects_user_id", "projects", ["user_id"], unique=False)
    op.create_index(
        "ix_projects_source_resume_id",
        "projects",
        ["source_resume_id"],
        unique=False,
    )

    # 9. Create experience
    op.create_table(
        "experience",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column(
            "experience_type",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'full_time'"),
        ),
        sa.Column(
            "is_internship",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column("start_date", sa.String(length=50), nullable=True),
        sa.Column("end_date", sa.String(length=50), nullable=True),
        sa.Column(
            "is_current",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "achievements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "source",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
        sa.Column("source_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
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
            ["user_id"],
            ["users.id"],
            name="fk_experience_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_resume_id"],
            ["resumes.id"],
            name="fk_experience_source_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_experience"),
    )
    op.create_index("ix_experience_user_id", "experience", ["user_id"], unique=False)
    op.create_index(
        "ix_experience_source_resume_id",
        "experience",
        ["source_resume_id"],
        unique=False,
    )

    # 10. Create certifications
    op.create_table(
        "certifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("issuer", sa.String(length=255), nullable=True),
        sa.Column("issue_date", sa.String(length=50), nullable=True),
        sa.Column("expiry_date", sa.String(length=50), nullable=True),
        sa.Column("credential_id", sa.String(length=150), nullable=True),
        sa.Column("credential_url", sa.String(length=500), nullable=True),
        sa.Column(
            "source",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
        sa.Column("source_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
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
            ["user_id"],
            ["users.id"],
            name="fk_certifications_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_resume_id"],
            ["resumes.id"],
            name="fk_certifications_source_resume_id_resumes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_certifications"),
    )
    op.create_index("ix_certifications_user_id", "certifications", ["user_id"], unique=False)
    op.create_index(
        "ix_certifications_source_resume_id",
        "certifications",
        ["source_resume_id"],
        unique=False,
    )


def downgrade() -> None:
    """Revert Phase 2 schema additions."""
    op.drop_index("ix_certifications_source_resume_id", table_name="certifications")
    op.drop_index("ix_certifications_user_id", table_name="certifications")
    op.drop_table("certifications")

    op.drop_index("ix_experience_source_resume_id", table_name="experience")
    op.drop_index("ix_experience_user_id", table_name="experience")
    op.drop_table("experience")

    op.drop_index("ix_projects_source_resume_id", table_name="projects")
    op.drop_index("ix_projects_user_id", table_name="projects")
    op.drop_table("projects")

    op.drop_index("ix_education_source_resume_id", table_name="education")
    op.drop_index("ix_education_user_id", table_name="education")
    op.drop_table("education")

    op.drop_index("ix_user_skills_source_resume_id", table_name="user_skills")
    op.drop_index("ix_user_skills_normalized_name", table_name="user_skills")
    op.drop_index("ix_user_skills_user_id", table_name="user_skills")
    op.drop_table("user_skills")

    op.drop_index("ix_extracted_resume_data_user_id", table_name="extracted_resume_data")
    op.drop_index("ix_extracted_resume_data_resume_version_id", table_name="extracted_resume_data")
    op.drop_index("ix_extracted_resume_data_resume_id", table_name="extracted_resume_data")
    op.drop_table("extracted_resume_data")

    op.drop_index("ix_resume_versions_user_id", table_name="resume_versions")
    op.drop_index("ix_resume_versions_resume_id", table_name="resume_versions")
    op.drop_table("resume_versions")

    op.drop_index("uq_resumes_active_slot_per_user", table_name="resumes")
    op.drop_index("uq_resumes_one_primary_per_user", table_name="resumes")
    op.create_index(
        "uq_resumes_one_primary_per_user",
        "resumes",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_primary IS TRUE"),
    )
    op.drop_index("ix_resumes_user_active", table_name="resumes")
    op.drop_index("ix_resumes_r2_object_key", table_name="resumes")
    op.drop_constraint("ck_resumes_slot_range", "resumes", type_="check")
    op.drop_column("resumes", "current_version")
    op.drop_column("resumes", "is_active")
    op.drop_column("resumes", "checksum_sha256")
    op.drop_column("resumes", "r2_object_key")
    op.drop_column("resumes", "slot_number")

    op.drop_column("application_preferences", "internship_duration_months")
    op.drop_column("application_preferences", "internship_availability")
    op.drop_column("application_preferences", "expected_stipend")

    op.drop_column("user_profiles", "verified_at")
    op.drop_column("user_profiles", "is_verified")
    op.drop_column("user_profiles", "achievements")
    op.drop_column("user_profiles", "cgpa")
    op.drop_column("user_profiles", "graduation_year")
    op.drop_column("user_profiles", "branch")
    op.drop_column("user_profiles", "degree")
    op.drop_column("user_profiles", "university")
