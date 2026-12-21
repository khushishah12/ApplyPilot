"""Phase 5: ML model registry, training runs, evaluation summaries, resume-job matching, and feedback.

Revision ID: 0005_phase5_ml_matching
Revises: 0004_phase4_nlp_processing
Create Date: 2026-12-21 11:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005_phase5_ml_matching"
down_revision: Union[str, Sequence[str], None] = "0004_phase4_nlp_processing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 5 ML metadata, evaluation, match score, and feedback tables."""
    op.create_table(
        "ml_models",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("model_type", sa.String(length=80), nullable=False),
        sa.Column("base_architecture", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_ml_models"),
        sa.UniqueConstraint("name", name="uq_ml_models_name"),
    )
    op.create_index("ix_ml_models_name", "ml_models", ["name"], unique=True)

    op.create_table(
        "ml_model_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.String(length=80), nullable=False),
        sa.Column("artifact_uri", sa.String(length=1000), nullable=False),
        sa.Column("embedding_dim", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "metrics_summary",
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
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["ml_models.id"],
            name="fk_ml_ver_model_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ml_model_versions"),
        sa.UniqueConstraint("model_id", "version", name="uq_ml_model_versions_model_version"),
    )
    op.create_index("ix_ml_model_versions_model_id", "ml_model_versions", ["model_id"], unique=False)
    op.create_index("ix_ml_model_versions_is_active", "ml_model_versions", ["is_active"], unique=False)

    op.create_table(
        "ml_training_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mlflow_run_id", sa.String(length=150), nullable=True),
        sa.Column("experiment_name", sa.String(length=150), nullable=False),
        sa.Column("dataset_version", sa.String(length=80), nullable=False),
        sa.Column(
            "hyperparameters",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "status",
            sa.String(length=50),
            nullable=False,
            server_default=sa.text("'completed'"),
        ),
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
            ["model_version_id"],
            ["ml_model_versions.id"],
            name="fk_ml_runs_ver_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ml_training_runs"),
    )
    op.create_index(
        "ix_ml_training_runs_model_version_id",
        "ml_training_runs",
        ["model_version_id"],
        unique=False,
    )
    op.create_index(
        "ix_ml_training_runs_mlflow_run_id",
        "ml_training_runs",
        ["mlflow_run_id"],
        unique=False,
    )

    op.create_table(
        "ml_evaluation_summaries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("training_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("split_name", sa.String(length=50), nullable=False),
        sa.Column("num_queries", sa.Integer(), nullable=False),
        sa.Column("num_pairs", sa.Integer(), nullable=False),
        sa.Column("recall_at_1", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("recall_at_3", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("recall_at_5", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("precision_at_1", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("precision_at_3", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("precision_at_5", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("mrr", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("ndcg_at_3", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("ndcg_at_5", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("precision", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("recall", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("f1", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("threshold", sa.Numeric(precision=4, scale=3), nullable=False),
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
            ["model_version_id"],
            ["ml_model_versions.id"],
            name="fk_ml_eval_ver_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["training_run_id"],
            ["ml_training_runs.id"],
            name="fk_ml_eval_run_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ml_evaluation_summaries"),
    )
    op.create_index(
        "ix_ml_evaluation_summaries_model_version_id",
        "ml_evaluation_summaries",
        ["model_version_id"],
        unique=False,
    )
    op.create_index(
        "ix_ml_evaluation_summaries_training_run_id",
        "ml_evaluation_summaries",
        ["training_run_id"],
        unique=False,
    )

    op.create_table(
        "resume_job_match_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_version", sa.String(length=120), nullable=False),
        sa.Column("bi_encoder_score", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("cross_encoder_score", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("final_score_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("rank_for_job", sa.Integer(), nullable=False),
        sa.Column(
            "computed_at",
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
            name="fk_rj_match_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name="fk_rj_match_resume_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_rj_match_job_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_resume_job_match_scores"),
        sa.UniqueConstraint(
            "resume_id",
            "discovered_job_id",
            name="uq_resume_job_match_scores_resume_job",
        ),
    )
    op.create_index(
        "ix_resume_job_match_scores_user_id",
        "resume_job_match_scores",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_resume_job_match_scores_resume_id",
        "resume_job_match_scores",
        ["resume_id"],
        unique=False,
    )
    op.create_index(
        "ix_resume_job_match_scores_discovered_job_id",
        "resume_job_match_scores",
        ["discovered_job_id"],
        unique=False,
    )
    op.create_index(
        "ix_resume_job_match_scores_final_score_pct",
        "resume_job_match_scores",
        ["final_score_pct"],
        unique=False,
    )

    op.create_table(
        "ml_model_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discovered_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relevance_label", sa.Integer(), nullable=False),
        sa.Column("feedback_note", sa.Text(), nullable=True),
        sa.Column("model_version", sa.String(length=120), nullable=True),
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
            "relevance_label >= 0 AND relevance_label <= 3",
            name="ck_ml_feedback_label_range",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_ml_fb_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name="fk_ml_fb_resume_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discovered_job_id"],
            ["discovered_jobs.id"],
            name="fk_ml_fb_job_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ml_model_feedback"),
        sa.UniqueConstraint(
            "user_id",
            "resume_id",
            "discovered_job_id",
            name="uq_ml_model_feedback_user_res_job",
        ),
    )
    op.create_index("ix_ml_model_feedback_user_id", "ml_model_feedback", ["user_id"], unique=False)
    op.create_index(
        "ix_ml_model_feedback_resume_id",
        "ml_model_feedback",
        ["resume_id"],
        unique=False,
    )
    op.create_index(
        "ix_ml_model_feedback_discovered_job_id",
        "ml_model_feedback",
        ["discovered_job_id"],
        unique=False,
    )


def downgrade() -> None:
    """Revert Phase 5 ML tables."""
    op.drop_index("ix_ml_model_feedback_discovered_job_id", table_name="ml_model_feedback")
    op.drop_index("ix_ml_model_feedback_resume_id", table_name="ml_model_feedback")
    op.drop_index("ix_ml_model_feedback_user_id", table_name="ml_model_feedback")
    op.drop_table("ml_model_feedback")

    op.drop_index("ix_resume_job_match_scores_final_score_pct", table_name="resume_job_match_scores")
    op.drop_index("ix_resume_job_match_scores_discovered_job_id", table_name="resume_job_match_scores")
    op.drop_index("ix_resume_job_match_scores_resume_id", table_name="resume_job_match_scores")
    op.drop_index("ix_resume_job_match_scores_user_id", table_name="resume_job_match_scores")
    op.drop_table("resume_job_match_scores")

    op.drop_index("ix_ml_evaluation_summaries_training_run_id", table_name="ml_evaluation_summaries")
    op.drop_index("ix_ml_evaluation_summaries_model_version_id", table_name="ml_evaluation_summaries")
    op.drop_table("ml_evaluation_summaries")

    op.drop_index("ix_ml_training_runs_mlflow_run_id", table_name="ml_training_runs")
    op.drop_index("ix_ml_training_runs_model_version_id", table_name="ml_training_runs")
    op.drop_table("ml_training_runs")

    op.drop_index("ix_ml_model_versions_is_active", table_name="ml_model_versions")
    op.drop_index("ix_ml_model_versions_model_id", table_name="ml_model_versions")
    op.drop_table("ml_model_versions")

    op.drop_index("ix_ml_models_name", table_name="ml_models")
    op.drop_table("ml_models")
