"""Pydantic schemas for NLP structured job extraction, skill taxonomy, reprocessing, and evaluation."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SkillTaxonomyCreate(BaseModel):
    """Create or update an entry in the configurable skill taxonomy."""

    canonical_name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="technical_tool", min_length=1, max_length=80)
    skill_type: Literal["technical", "non_technical"] = "technical"
    aliases: list[str] = Field(default_factory=list, max_length=50)
    taxonomy_version: str = Field(default="2026.12.v2", min_length=1, max_length=50)

    @field_validator("canonical_name")
    @classmethod
    def clean_canonical(cls, value: str) -> str:
        return value.strip()

    @field_validator("aliases")
    @classmethod
    def clean_aliases(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(a.strip().lower() for a in value if a.strip()))


class SkillTaxonomyResponse(BaseModel):
    """Serialized skill taxonomy entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    canonical_name: str
    category: str
    skill_type: str
    aliases: list[str]
    taxonomy_version: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class JobSkillExtractedResponse(BaseModel):
    """Normalized skill extracted from a job description."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    raw_mention: str
    normalized_name: str
    skill_type: str
    category: str
    requirement_type: str
    confidence: Decimal


class JobResponsibilityResponse(BaseModel):
    """Extracted job responsibility item."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_index: int
    description: str
    confidence: Decimal


class JobQualificationResponse(BaseModel):
    """Extracted required, preferred, or optional qualification item."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    qualification_type: str
    order_index: int
    description: str
    confidence: Decimal


class JobRequirementResponse(BaseModel):
    """Structured eligibility constraints with explicit UNKNOWN states."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    degree_requirements: list[str]
    degree_status: str
    graduation_year_min: int | None
    graduation_year_max: int | None
    graduation_year_status: str
    min_cgpa: Decimal | None
    cgpa_status: str
    min_experience_years: int | None
    max_experience_years: int | None
    experience_status: str
    location_restrictions: list[str]
    location_status: str
    work_mode: str
    internship_duration_months: int | None
    internship_duration_status: str
    hard_requirements: list[str]
    preferred_summary: list[str]
    confidence: Decimal
    model_version: str
    taxonomy_version: str
    processed_at: datetime


class StructuredJobResponse(BaseModel):
    """Complete structured NLP representation for a discovered job."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    discovered_job_id: UUID
    model_version: str
    taxonomy_version: str
    extraction_status: str
    is_latest: bool
    normalized_title: str
    company_name: str
    location_extracted: str
    work_mode_extracted: str
    overall_confidence: Decimal
    cleaned_description: str
    original_description: str
    structured_payload: dict[str, Any]
    processed_at: datetime
    requirements: JobRequirementResponse | None = None
    skills: list[JobSkillExtractedResponse] = Field(default_factory=list)
    responsibilities: list[JobResponsibilityResponse] = Field(default_factory=list)
    qualifications: list[JobQualificationResponse] = Field(default_factory=list)


class ReprocessRequest(BaseModel):
    """Options for bulk NLP job reprocessing."""

    force: bool = False


class ReprocessResponse(BaseModel):
    """Summary of an NLP reprocessing run."""

    total_jobs: int
    processed_count: int
    skipped_up_to_date: int
    model_version: str
    taxonomy_version: str


class TaskEvaluationMetricsResponse(BaseModel):
    """Precision, Recall, and F1 metrics for one extraction task."""

    task: str
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1: float


class NlpEvaluationResponse(BaseModel):
    """Evaluation report against manually reviewed golden job descriptions."""

    dataset_size: int
    macro_f1: float
    metrics: list[TaskEvaluationMetricsResponse]
