"""Phase 6: ML suitability predictions, eligibility, resume recommendations, and feedback.

Revision ID: 0006_phase6_ml_recommendations
Revises: 0005_phase5_ml_matching
Create Date: 2026-12-22 12:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0006_phase6_ml_recommendations"
down_revision: Union[str, Sequence[str], None] = "0005_phase5_ml_matching"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 6 recommendation, eligibility, prediction, score, and feedback tables."""
    op.create_table(
        "model_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_name", sa.String(length=150), nullable=False),
        sa.Column("model_family", sa.String(length=80), nullable=False),
        sa.Column("version", sa.String(length=120), nullable=False),
        sa.Column("artifact_uri", sa.String(length=1000), nullable=False),
        sa.Column("calibration_method", sa.String(length=80), nullable=False),
        sa.Column("feature_schema_version", sa.String(length=80), nullable=False),
        sa.Column("mlflow_run_id", sa.String(length=150), nullable=True),
        sa.Column("hyperparameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metrics_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_model_versions"),
        sa.UniqueConstraint("model_name", "version", name="uq_model_versions_name_version"),
    )
    op.create_index("ix_model_versions_model_name", "model_versions", ["model_name"])
    op.create_index("ix_model_versions_mlflow_run_id", "model_versions", ["mlflow_run_id"])
    op.create_index("ix_model_versions_is_active", "model_versions", ["is_active"])

    op.create_table(
        "eligibility_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("passed_rules", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("failed_rules", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("unknown_rules", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rule_details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "evaluated_at",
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
            ["user_id"], ["users.id"], name="fk_eligibility_results_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name="fk_eligibility_results_resume_id_resumes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_eligibility_results_job_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_eligibility_results"),
        sa.UniqueConstraint(
            "resume_id", "discovered_job_id", name="uq_eligibility_results_resume_job"
        ),
    )
    op.create_index("ix_eligibility_results_user_id", "eligibility_results", ["user_id"])
    op.create_index("ix_eligibility_results_resume_id", "eligibility_results", ["resume_id"])
    op.create_index(
        "ix_eligibility_results_discovered_job_id", "eligibility_results", ["discovered_job_id"]
    )
    op.create_index("ix_eligibility_results_status", "eligibility_results", ["status"])

    op.create_table(
        "resume_job_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version", sa.String(length=120), nullable=False),
        sa.Column("transformer_similarity", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("cross_encoder_score", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("required_skill_coverage", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("preferred_skill_coverage", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("project_relevance", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("experience_relevance", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("education_compatibility", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("graduation_year_compatibility", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("role_relevance", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("missing_skills_count", sa.Integer(), nullable=False),
        sa.Column("missing_skills", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("feature_vector", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("suitability_score_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("rank_among_resumes", sa.Integer(), nullable=False),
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
            ["user_id"], ["users.id"], name="fk_resume_job_scores_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name="fk_resume_job_scores_resume_id_resumes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_resume_job_scores_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_resume_job_scores_model_ver_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_resume_job_scores"),
        sa.UniqueConstraint("resume_id", "discovered_job_id", name="uq_resume_job_scores_resume_job"),
    )
    op.create_index("ix_resume_job_scores_user_id", "resume_job_scores", ["user_id"])
    op.create_index("ix_resume_job_scores_resume_id", "resume_job_scores", ["resume_id"])
    op.create_index(
        "ix_resume_job_scores_discovered_job_id", "resume_job_scores", ["discovered_job_id"]
    )
    op.create_index(
        "ix_resume_job_scores_model_version_id", "resume_job_scores", ["model_version_id"]
    )
    op.create_index(
        "ix_resume_job_scores_suitability_score_pct", "resume_job_scores", ["suitability_score_pct"]
    )

    op.create_table(
        "job_suitability_predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version", sa.String(length=120), nullable=False),
        sa.Column("predicted_class", sa.Integer(), nullable=False),
        sa.Column("predicted_label", sa.String(length=60), nullable=False),
        sa.Column("effective_label", sa.String(length=80), nullable=False),
        sa.Column("eligibility_status", sa.String(length=30), nullable=False),
        sa.Column("is_overridden_by_eligibility", sa.Boolean(), nullable=False),
        sa.Column("calibrated_probabilities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("confidence_score", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("calibration_method", sa.String(length=80), nullable=False),
        sa.Column(
            "predicted_at",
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
            ["user_id"],
            ["users.id"],
            name="fk_job_suitability_predictions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name="fk_job_suitability_predictions_resume_id_resumes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_job_suit_pred_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_job_suit_pred_model_ver_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_suitability_predictions"),
        sa.UniqueConstraint(
            "resume_id",
            "discovered_job_id",
            name="uq_job_suitability_predictions_resume_job",
        ),
    )
    op.create_index(
        "ix_job_suitability_predictions_user_id", "job_suitability_predictions", ["user_id"]
    )
    op.create_index(
        "ix_job_suitability_predictions_resume_id", "job_suitability_predictions", ["resume_id"]
    )
    op.create_index(
        "ix_job_suitability_predictions_discovered_job_id",
        "job_suitability_predictions",
        ["discovered_job_id"],
    )
    op.create_index(
        "ix_job_suitability_predictions_model_version_id",
        "job_suitability_predictions",
        ["model_version_id"],
    )
    op.create_index(
        "ix_job_suitability_predictions_eligibility_status",
        "job_suitability_predictions",
        ["eligibility_status"],
    )

    op.create_table(
        "resume_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recommended_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("eligibility_result_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version", sa.String(length=120), nullable=False),
        sa.Column("recommendation_status", sa.String(length=50), nullable=False),
        sa.Column("eligibility_status", sa.String(length=30), nullable=False),
        sa.Column("suitability_label", sa.String(length=80), nullable=False),
        sa.Column("suitability_score_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("calibrated_probability", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("explanation_summary", sa.Text(), nullable=False),
        sa.Column("strengths", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("weaknesses", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("missing_skills", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("all_resume_rankings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "recommended_at",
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
            ["user_id"],
            ["users.id"],
            name="fk_resume_recommendations_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_resume_rec_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recommended_resume_id"],
            ["resumes.id"],
            name="fk_resume_rec_resume_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["eligibility_result_id"],
            ["eligibility_results.id"],
            name="fk_resume_rec_elig_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_resume_rec_model_ver_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_resume_recommendations"),
        sa.UniqueConstraint(
            "user_id", "discovered_job_id", name="uq_resume_recommendations_user_job"
        ),
    )
    op.create_index("ix_resume_recommendations_user_id", "resume_recommendations", ["user_id"])
    op.create_index(
        "ix_resume_recommendations_discovered_job_id",
        "resume_recommendations",
        ["discovered_job_id"],
    )
    op.create_index(
        "ix_resume_recommendations_recommended_resume_id",
        "resume_recommendations",
        ["recommended_resume_id"],
    )
    op.create_index(
        "ix_resume_recommendations_model_version_id",
        "resume_recommendations",
        ["model_version_id"],
    )
    op.create_index(
        "ix_resume_recommendations_recommendation_status",
        "resume_recommendations",
        ["recommendation_status"],
    )
    op.create_index(
        "ix_resume_recommendations_eligibility_status",
        "resume_recommendations",
        ["eligibility_status"],
    )
    op.create_index(
        "ix_resume_recommendations_suitability_score_pct",
        "resume_recommendations",
        ["suitability_score_pct"],
    )

    op.create_table(
        "recommendation_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recommended_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("selected_resume_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_useful", sa.Boolean(), nullable=False),
        sa.Column("corrected_suitability_label", sa.Integer(), nullable=True),
        sa.Column("feedback_comment", sa.Text(), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("verification_status", sa.String(length=30), nullable=False),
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
        sa.CheckConstraint(
            "corrected_suitability_label IS NULL OR "
            "(corrected_suitability_label >= 0 AND corrected_suitability_label <= 3)",
            name="ck_recommendation_feedback_label_range",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_recommendation_feedback_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recommendation_id"],
            ["resume_recommendations.id"],
            name="fk_rec_fb_rec_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_rec_fb_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recommended_resume_id"],
            ["resumes.id"],
            name="fk_rec_fb_rec_resume_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["selected_resume_id"],
            ["resumes.id"],
            name="fk_rec_fb_sel_resume_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_rec_fb_model_ver_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recommendation_feedback"),
    )
    op.create_index("ix_recommendation_feedback_user_id", "recommendation_feedback", ["user_id"])
    op.create_index(
        "ix_recommendation_feedback_recommendation_id",
        "recommendation_feedback",
        ["recommendation_id"],
    )
    op.create_index(
        "ix_recommendation_feedback_discovered_job_id",
        "recommendation_feedback",
        ["discovered_job_id"],
    )
    op.create_index(
        "ix_recommendation_feedback_model_version_id",
        "recommendation_feedback",
        ["model_version_id"],
    )


def downgrade() -> None:
    """Drop Phase 6 tables in reverse dependency order."""
    op.drop_table("recommendation_feedback")
    op.drop_table("resume_recommendations")
    op.drop_table("job_suitability_predictions")
    op.drop_table("resume_job_scores")
    op.drop_table("eligibility_results")
    op.drop_table("model_versions")
