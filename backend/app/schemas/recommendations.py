"""Pydantic schemas for Phase 6 ML suitability predictions, eligibility, recommendations, and feedback."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EligibilityRuleCheckResponse(BaseModel):
    criterion: str
    status: str
    required_value: str
    candidate_value: str
    reason: str


class EligibilityResponse(BaseModel):
    status: str
    passed_rules: list[str]
    failed_rules: list[str]
    unknown_rules: list[str]
    checks: list[EligibilityRuleCheckResponse]


class ResumeSuitabilityItemResponse(BaseModel):
    resume_id: str
    slot_number: int
    resume_title: str
    rank: int
    predicted_class: int
    predicted_label: str
    effective_label: str
    is_overridden_by_eligibility: bool
    eligibility: EligibilityResponse
    calibrated_probabilities: dict[str, float]
    confidence_score: float
    suitability_score_pct: float
    features: dict[str, float]
    matched_required_skills: list[str]
    missing_required_skills: list[str]
    matched_preferred_skills: list[str]
    strengths: list[str]
    weaknesses: list[str]
    model_version: str


class JobRecommendationResponse(BaseModel):
    recommendation_id: UUID
    discovered_job_id: UUID
    job_title: str
    company_name: str
    recommended_resume_id: UUID | None
    recommended_slot_number: int | None
    recommended_resume_title: str | None
    recommendation_status: str
    eligibility_status: str
    suitability_label: str
    suitability_score_pct: float
    calibrated_probability: float
    explanation_summary: str
    strengths: list[str]
    weaknesses: list[str]
    missing_skills: list[str]
    model_version_id: UUID
    model_version: str
    calibration_method: str
    recommended_at: datetime
    evaluations: list[ResumeSuitabilityItemResponse]


class RecommendationListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    discovered_job_id: UUID
    recommended_resume_id: UUID | None
    model_version_id: UUID
    model_version: str
    recommendation_status: str
    eligibility_status: str
    suitability_label: str
    suitability_score_pct: float
    calibrated_probability: float
    explanation_summary: str
    strengths: list[str]
    weaknesses: list[str]
    missing_skills: list[str]
    recommended_at: datetime


class ModelVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    model_name: str
    model_family: str
    version: str
    artifact_uri: str
    calibration_method: str
    feature_schema_version: str
    mlflow_run_id: str | None
    hyperparameters: dict[str, Any]
    metrics_summary: dict[str, Any]
    is_active: bool
    created_at: datetime


class RecommendationFeedbackCreate(BaseModel):
    is_useful: bool
    selected_resume_id: UUID | None = None
    corrected_suitability_label: int | None = Field(default=None, ge=0, le=3)
    feedback_comment: str | None = Field(default=None, max_length=2000)


class RecommendationFeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    recommendation_id: UUID | None
    discovered_job_id: UUID
    recommended_resume_id: UUID | None
    selected_resume_id: UUID | None
    model_version_id: UUID | None
    is_useful: bool
    corrected_suitability_label: int | None
    feedback_comment: str | None
    is_verified: bool
    verification_status: str
    created_at: datetime
