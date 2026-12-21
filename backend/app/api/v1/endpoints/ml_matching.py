"""FastAPI endpoints for DL resume/job embeddings, semantic comparison, 3-resume ranking, and ML registry."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.discovered_job import DiscoveredJob
from app.models.ml_models import MLEvaluationSummary, MLModel
from app.models.resume import Resume
from app.models.user import User
from app.schemas.ml_matching import (
    CompareResumeJobRequest,
    CompareResumeJobResponse,
    EmbeddingResponse,
    JobEmbeddingRequest,
    MLEvaluationSummaryResponse,
    MLFeedbackCreate,
    MLFeedbackResponse,
    MLModelResponse,
    MLRegistryResponse,
    RankThreeResumesRequest,
    RankThreeResumesResponse,
    RankedResumeItemResponse,
    ResumeEmbeddingRequest,
)
from app.services.ml_matching_service import (
    build_job_text_from_db,
    build_resume_text_from_db,
    get_matching_engine,
    rank_user_resumes_for_job,
    record_match_feedback,
    sync_experiment_report_to_neon,
)

router = APIRouter(prefix="/ml", tags=["ML Matching & Inference"])


@router.post("/embeddings/resume", response_model=EmbeddingResponse, summary="Generate resume semantic embedding")
def generate_resume_embedding(
    payload: ResumeEmbeddingRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> EmbeddingResponse:
    if payload.resume_id is not None:
        resume = db.scalar(
            select(Resume).where(
                Resume.id == payload.resume_id,
                Resume.user_id == current_user.id,
                Resume.is_active.is_(True),
            )
        )
        if resume is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
        text = build_resume_text_from_db(db, resume, current_user.id)
    elif payload.text:
        text = payload.text
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide either resume_id or text.",
        )

    engine = get_matching_engine()
    vec = engine.generate_resume_embedding(text)
    return EmbeddingResponse(
        model_version=engine.bi_encoder_version,
        embedding_dim=len(vec),
        embedding=vec,
    )


@router.post("/embeddings/job", response_model=EmbeddingResponse, summary="Generate job semantic embedding")
def generate_job_embedding(
    payload: JobEmbeddingRequest,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> EmbeddingResponse:
    if payload.job_id is not None:
        job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == payload.job_id))
        if job is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
        text = build_job_text_from_db(job)
    elif payload.text:
        text = payload.text
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide either job_id or text.",
        )

    engine = get_matching_engine()
    vec = engine.generate_job_embedding(text)
    return EmbeddingResponse(
        model_version=engine.bi_encoder_version,
        embedding_dim=len(vec),
        embedding=vec,
    )


@router.post("/compare", response_model=CompareResumeJobResponse, summary="Compare one resume with one job")
def compare_resume_and_job(
    payload: CompareResumeJobRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CompareResumeJobResponse:
    if payload.resume_id is not None:
        resume = db.scalar(
            select(Resume).where(
                Resume.id == payload.resume_id,
                Resume.user_id == current_user.id,
                Resume.is_active.is_(True),
            )
        )
        if resume is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
        resume_text = build_resume_text_from_db(db, resume, current_user.id)
    elif payload.resume_text:
        resume_text = payload.resume_text
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide resume_id or resume_text.",
        )

    if payload.job_id is not None:
        job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == payload.job_id))
        if job is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
        job_text = build_job_text_from_db(job)
    elif payload.job_text:
        job_text = payload.job_text
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide job_id or job_text.",
        )

    engine = get_matching_engine()
    result = engine.compare_resume_and_job(
        resume_text=resume_text,
        job_text=job_text,
        use_reranker=payload.use_reranker,
    )
    return CompareResumeJobResponse(**result)


@router.post(
    "/rank-resumes/{job_id}",
    response_model=RankThreeResumesResponse,
    summary="Rank all three active user resumes for a discovered job",
)
def rank_three_resumes(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: RankThreeResumesRequest | None = None,
) -> RankThreeResumesResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    req = payload or RankThreeResumesRequest()
    ranked = rank_user_resumes_for_job(
        db,
        user_id=current_user.id,
        job=job,
        use_reranker=req.use_reranker,
    )
    return RankThreeResumesResponse(
        job_id=job.id,
        job_title=job.title,
        company_name=job.company_name,
        active_resumes_evaluated=len(ranked),
        best_resume_id=ranked[0]["resume_id"] if ranked else None,
        best_score_pct=ranked[0]["final_score_pct"] if ranked else None,
        rankings=[RankedResumeItemResponse(**r) for r in ranked],
    )


@router.get("/models", response_model=MLRegistryResponse, summary="List ML models, versions, and evaluations")
def list_ml_registry(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MLRegistryResponse:
    models = sync_experiment_report_to_neon(db)
    evals = list(db.scalars(select(MLEvaluationSummary)))
    return MLRegistryResponse(
        models=[MLModelResponse.model_validate(m) for m in models],
        evaluations=[MLEvaluationSummaryResponse.model_validate(e) for e in evals],
    )


@router.post(
    "/feedback",
    response_model=MLFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit human relevance feedback (0-3) on a resume-job match",
)
def submit_ml_feedback(
    payload: MLFeedbackCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MLFeedbackResponse:
    resume = db.scalar(
        select(Resume).where(
            Resume.id == payload.resume_id,
            Resume.user_id == current_user.id,
            Resume.is_active.is_(True),
        )
    )
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == payload.discovered_job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    engine = get_matching_engine()
    fb = record_match_feedback(
        db,
        user_id=current_user.id,
        resume_id=resume.id,
        discovered_job_id=job.id,
        relevance_label=payload.relevance_label,
        feedback_note=payload.feedback_note,
        model_version=engine.bi_encoder_version,
    )
    return MLFeedbackResponse.model_validate(fb)
