"""Neon PostgreSQL models for ML model registry, training runs, evaluation summaries, matching, and feedback."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    pass


class MLModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered ML model family (TF-IDF baseline, Bi-Encoder, Cross-Encoder)."""

    __tablename__ = "ml_models"

    name: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    model_type: Mapped[str] = mapped_column(String(80), nullable=False)
    base_architecture: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    versions: Mapped[list["MLModelVersion"]] = relationship(
        back_populates="model",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class MLModelVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versioned model metadata pointing to external artifact storage (no blobs in Neon)."""

    __tablename__ = "ml_model_versions"
    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_ml_model_versions_model_version"),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ml_models.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    artifact_uri: Mapped[str] = mapped_column(String(1000), nullable=False)
    embedding_dim: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    metrics_summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    model: Mapped["MLModel"] = relationship(back_populates="versions")


class MLTrainingRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Training and fine-tuning run metadata linked to MLflow run IDs."""

    __tablename__ = "ml_training_runs"

    model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ml_model_versions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    mlflow_run_id: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    experiment_name: Mapped[str] = mapped_column(String(150), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(80), nullable=False)
    hyperparameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="completed")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MLEvaluationSummary(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted ranking and classification evaluation metrics per model version."""

    __tablename__ = "ml_evaluation_summaries"

    model_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ml_model_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    training_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ml_training_runs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    split_name: Mapped[str] = mapped_column(String(50), nullable=False)
    num_queries: Mapped[int] = mapped_column(Integer, nullable=False)
    num_pairs: Mapped[int] = mapped_column(Integer, nullable=False)
    recall_at_1: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    recall_at_3: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    recall_at_5: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    precision_at_1: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    precision_at_3: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    precision_at_5: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    mrr: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    ndcg_at_3: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    ndcg_at_5: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    precision: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    recall: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    f1: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    threshold: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)


class ResumeJobMatchScore(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores deep learning relevance scores and 3-resume rank per (resume, job)."""

    __tablename__ = "resume_job_match_scores"
    __table_args__ = (
        UniqueConstraint(
            "resume_id",
            "discovered_job_id",
            name="uq_resume_job_match_scores_resume_job",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)
    bi_encoder_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    cross_encoder_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    final_score_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, index=True)
    rank_for_job: Mapped[int] = mapped_column(Integer, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class MLModelFeedback(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Human-in-the-loop relevance feedback (0-3) collected for future model retraining."""

    __tablename__ = "ml_model_feedback"
    __table_args__ = (
        CheckConstraint(
            "relevance_label >= 0 AND relevance_label <= 3",
            name="ck_ml_feedback_label_range",
        ),
        UniqueConstraint(
            "user_id",
            "resume_id",
            "discovered_job_id",
            name="uq_ml_model_feedback_user_res_job",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    relevance_label: Mapped[int] = mapped_column(Integer, nullable=False)
    feedback_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(120), nullable=True)
