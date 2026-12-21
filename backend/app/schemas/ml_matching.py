"""Pydantic schemas for ML embeddings, semantic matching, 3-resume ranking, evaluation, and feedback."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ResumeEmbeddingRequest(BaseModel):
    """Generate a semantic embedding for an owned resume ID or raw resume text."""

    resume_id: UUID | None = None
    text: str | None = Field(default=None, min_length=1, max_length=25000)


class JobEmbeddingRequest(BaseModel):
    """Generate a semantic embedding for a discovered job ID or raw job text."""

    job_id: UUID | None = None
    text: str | None = Field(default=None, min_length=1, max_length=25000)


class EmbeddingResponse(BaseModel):
    """Normalized dense vector embedding response."""

    model_version: str
    embedding_dim: int
    embedding: list[float]


class CompareResumeJobRequest(BaseModel):
    """Compare one resume against one job using bi-encoder and optional cross-encoder reranking."""

    resume_id: UUID | None = None
    job_id: UUID | None = None
    resume_text: str | None = Field(default=None, max_length=25000)
    job_text: str | None = Field(default=None, max_length=25000)
    use_reranker: bool = True


class CompareResumeJobResponse(BaseModel):
    """Semantic relevance score comparing one resume and one job."""

    bi_encoder_score: float
    cross_encoder_score: float | None
    final_score_pct: float
    model_version: str


class RankThreeResumesRequest(BaseModel):
    """Options for ranking all active user resumes against a discovered job."""

    use_reranker: bool = True


class RankedResumeItemResponse(BaseModel):
    """Single resume's rank and relevance scores for a job."""

    resume_id: UUID
    slot_number: int
    title: str
    rank: int
    bi_encoder_score: float
    cross_encoder_score: float | None
    final_score_pct: float
    model_version: str


class RankThreeResumesResponse(BaseModel):
    """Ranked comparison across all active resumes (up to 3) for a job."""

    job_id: UUID
    job_title: str
    company_name: str
    active_resumes_evaluated: int
    best_resume_id: UUID | None
    best_score_pct: float | None
    rankings: list[RankedResumeItemResponse]


class MLEvaluationSummaryResponse(BaseModel):
    """Persisted benchmark metrics from Neon."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    split_name: str
    num_queries: int
    num_pairs: int
    recall_at_1: Decimal
    recall_at_3: Decimal
    recall_at_5: Decimal
    precision_at_1: Decimal
    precision_at_3: Decimal
    precision_at_5: Decimal
    mrr: Decimal
    ndcg_at_3: Decimal
    ndcg_at_5: Decimal
    precision: Decimal
    recall: Decimal
    f1: Decimal
    threshold: Decimal


class MLModelVersionResponse(BaseModel):
    """Registered ML model version metadata (artifact URI only, no weights in Neon)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: str
    artifact_uri: str
    embedding_dim: int | None
    is_active: bool
    metrics_summary: dict[str, Any]
    created_at: datetime


class MLModelResponse(BaseModel):
    """Registered ML model family with versions."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    model_type: str
    base_architecture: str
    description: str | None
    versions: list[MLModelVersionResponse] = Field(default_factory=list)


class MLRegistryResponse(BaseModel):
    """Combined model registry and latest evaluation summaries."""

    models: list[MLModelResponse]
    evaluations: list[MLEvaluationSummaryResponse]


class MLFeedbackCreate(BaseModel):
    """Submit user relevance feedback (0-3) on a resume-job pair."""

    resume_id: UUID
    discovered_job_id: UUID
    relevance_label: int = Field(ge=0, le=3)
    feedback_note: str | None = Field(default=None, max_length=1000)


class MLFeedbackResponse(BaseModel):
    """Persisted relevance feedback confirmation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    resume_id: UUID
    discovered_job_id: UUID
    relevance_label: int
    feedback_note: str | None
    model_version: str | None
    created_at: datetime
