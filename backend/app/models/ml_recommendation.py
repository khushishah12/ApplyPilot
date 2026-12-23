"""Phase 6 Neon PostgreSQL models for suitability predictions, eligibility, recommendations, and feedback."""

from datetime import datetime
from decimal import Decimal
from typing import Any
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
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ModelVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered Phase 6 suitability classifier version (traceable to MLflow + artifact)."""

    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("model_name", "version", name="uq_model_versions_name_version"),
    )

    model_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    model_family: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(120), nullable=False)
    artifact_uri: Mapped[str] = mapped_column(String(1000), nullable=False)
    calibration_method: Mapped[str] = mapped_column(String(80), nullable=False)
    feature_schema_version: Mapped[str] = mapped_column(String(80), nullable=False)
    mlflow_run_id: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    hyperparameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    metrics_summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)


class EligibilityResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Rule-based hard eligibility outcome (ELIGIBLE, INELIGIBLE, UNKNOWN) per (resume, job)."""

    __tablename__ = "eligibility_results"
    __table_args__ = (
        UniqueConstraint("resume_id", "discovered_job_id", name="uq_eligibility_results_resume_job"),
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
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    passed_rules: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    failed_rules: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    unknown_rules: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    rule_details: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class ResumeJobScore(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Engineered feature signals and suitability score per (resume, job)."""

    __tablename__ = "resume_job_scores"
    __table_args__ = (
        UniqueConstraint("resume_id", "discovered_job_id", name="uq_resume_job_scores_resume_job"),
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
    model_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_versions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)
    transformer_similarity: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    cross_encoder_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    required_skill_coverage: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    preferred_skill_coverage: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    project_relevance: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    experience_relevance: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    education_compatibility: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    graduation_year_compatibility: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    role_relevance: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    missing_skills_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    feature_vector: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    suitability_score_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, index=True)
    rank_among_resumes: Mapped[int] = mapped_column(Integer, nullable=False)


class JobSuitabilityPrediction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Calibrated 4-class suitability prediction + eligibility override status per (resume, job)."""

    __tablename__ = "job_suitability_predictions"
    __table_args__ = (
        UniqueConstraint(
            "resume_id",
            "discovered_job_id",
            name="uq_job_suitability_predictions_resume_job",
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
    model_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_versions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)
    predicted_class: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_label: Mapped[str] = mapped_column(String(60), nullable=False)
    effective_label: Mapped[str] = mapped_column(String(80), nullable=False)
    eligibility_status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    is_overridden_by_eligibility: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    calibrated_probabilities: Mapped[dict[str, float]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    calibration_method: Mapped[str] = mapped_column(String(80), nullable=False)
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class ResumeRecommendation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Best eligible resume recommendation + explanation for a (user, job)."""

    __tablename__ = "resume_recommendations"
    __table_args__ = (
        UniqueConstraint("user_id", "discovered_job_id", name="uq_resume_recommendations_user_job"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    recommended_resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    eligibility_result_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("eligibility_results.id", ondelete="SET NULL"),
        nullable=True,
    )
    model_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_versions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)
    recommendation_status: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    eligibility_status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    suitability_label: Mapped[str] = mapped_column(String(80), nullable=False)
    suitability_score_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, index=True)
    calibrated_probability: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    explanation_summary: Mapped[str] = mapped_column(Text, nullable=False)
    strengths: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    missing_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    all_resume_rankings: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    recommended_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class RecommendationFeedback(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User recommendation feedback stored for future offline verification (never auto-trained)."""

    __tablename__ = "recommendation_feedback"
    __table_args__ = (
        CheckConstraint(
            "corrected_suitability_label IS NULL OR "
            "(corrected_suitability_label >= 0 AND corrected_suitability_label <= 3)",
            name="ck_recommendation_feedback_label_range",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resume_recommendations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    discovered_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("discovered_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    recommended_resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    selected_resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_versions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_useful: Mapped[bool] = mapped_column(Boolean, nullable=False)
    corrected_suitability_label: Mapped[int | None] = mapped_column(Integer, nullable=True)
    feedback_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="UNVERIFIED",
    )
