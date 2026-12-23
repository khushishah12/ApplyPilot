"""FastAPI endpoints for Phase 6 ML suitability predictions, hard eligibility, recommendations, and feedback."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.discovered_job import DiscoveredJob
from app.models.ml_recommendation import (
    ModelVersion,
    ResumeRecommendation,
)
from app.models.resume import Resume
from app.models.user import User
from app.schemas.recommendations import (
    JobRecommendationResponse,
    ModelVersionResponse,
    RecommendationFeedbackCreate,
    RecommendationFeedbackResponse,
    RecommendationListItemResponse,
    ResumeSuitabilityItemResponse,
)
from app.services.recommendation_service import (
    recommend_resume_for_job,
    record_recommendation_feedback,
    sync_phase6_models_to_neon,
)

router = APIRouter(prefix="/recommendations", tags=["ML Recommendations & Eligibility"])


@router.get(
    "",
    response_model=list[RecommendationListItemResponse],
    summary="List stored job recommendations for current user",
)
def list_user_recommendations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[RecommendationListItemResponse]:
    rows = list(
        db.scalars(
            select(ResumeRecommendation)
            .where(ResumeRecommendation.user_id == current_user.id)
            .order_by(ResumeRecommendation.recommended_at.desc())
            .limit(limit)
        )
    )
    return [RecommendationListItemResponse.model_validate(r) for r in rows]


@router.get(
    "/models",
    response_model=list[ModelVersionResponse],
    summary="List registered Phase 6 suitability model versions and calibration metrics",
)
def list_recommendation_models(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ModelVersionResponse]:
    sync_phase6_models_to_neon(db)
    rows = list(db.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc())))
    return [ModelVersionResponse.model_validate(r) for r in rows]


@router.post(
    "/jobs/{job_id}",
    response_model=JobRecommendationResponse,
    summary="Predict calibrated job suitability, evaluate hard eligibility, and recommend best eligible resume",
)
def compute_job_recommendation(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobRecommendationResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    return recommend_resume_for_job(db, user_id=current_user.id, job=job)


@router.get(
    "/jobs/{job_id}",
    response_model=JobRecommendationResponse,
    summary="Fetch stored recommendation for a job (computing on demand if absent)",
)
def get_job_recommendation(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobRecommendationResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    rec = db.scalar(
        select(ResumeRecommendation).where(
            ResumeRecommendation.user_id == current_user.id,
            ResumeRecommendation.discovered_job_id == job.id,
        )
    )
    if rec is None:
        return recommend_resume_for_job(db, user_id=current_user.id, job=job)

    evals = [ResumeSuitabilityItemResponse(**item) for item in (rec.all_resume_rankings or [])]
    chosen = next(
        (e for e in evals if rec.recommended_resume_id and e.resume_id == str(rec.recommended_resume_id)),
        None,
    )
    return JobRecommendationResponse(
        recommendation_id=rec.id,
        discovered_job_id=job.id,
        job_title=job.title,
        company_name=job.company_name,
        recommended_resume_id=rec.recommended_resume_id,
        recommended_slot_number=chosen.slot_number if chosen else None,
        recommended_resume_title=chosen.resume_title if chosen else None,
        recommendation_status=rec.recommendation_status,
        eligibility_status=rec.eligibility_status,
        suitability_label=rec.suitability_label,
        suitability_score_pct=float(rec.suitability_score_pct),
        calibrated_probability=float(rec.calibrated_probability),
        explanation_summary=rec.explanation_summary,
        strengths=list(rec.strengths or []),
        weaknesses=list(rec.weaknesses or []),
        missing_skills=list(rec.missing_skills or []),
        model_version_id=rec.model_version_id,
        model_version=rec.model_version,
        calibration_method="temperature_scaling_val",
        recommended_at=rec.recommended_at,
        evaluations=evals,
    )


@router.post(
    "/jobs/{job_id}/feedback",
    response_model=RecommendationFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit recommendation feedback (unverified; stored for offline review)",
)
def submit_recommendation_feedback(
    job_id: UUID,
    payload: RecommendationFeedbackCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RecommendationFeedbackResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    if payload.selected_resume_id is not None:
        selected = db.scalar(
            select(Resume).where(
                Resume.id == payload.selected_resume_id,
                Resume.user_id == current_user.id,
                Resume.is_active.is_(True),
            )
        )
        if selected is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected resume not found for current user.",
            )

    rec = db.scalar(
        select(ResumeRecommendation).where(
            ResumeRecommendation.user_id == current_user.id,
            ResumeRecommendation.discovered_job_id == job.id,
        )
    )
    fb = record_recommendation_feedback(
        db,
        user_id=current_user.id,
        discovered_job_id=job.id,
        recommendation_id=rec.id if rec else None,
        recommended_resume_id=rec.recommended_resume_id if rec else None,
        selected_resume_id=payload.selected_resume_id,
        model_version_id=rec.model_version_id if rec else None,
        is_useful=payload.is_useful,
        corrected_suitability_label=payload.corrected_suitability_label,
        feedback_comment=payload.feedback_comment,
    )
    return RecommendationFeedbackResponse.model_validate(fb)
