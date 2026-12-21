"""NLP job processing, structured inspection, skill taxonomy, reprocessing, and evaluation endpoints."""

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.discovered_job import DiscoveredJob
from app.models.job_extraction_result import JobExtractionResult
from app.models.skill_taxonomy import SkillTaxonomyEntry
from app.models.user import User
from app.schemas.nlp_jobs import (
    NlpEvaluationResponse,
    ReprocessRequest,
    ReprocessResponse,
    SkillTaxonomyCreate,
    SkillTaxonomyResponse,
    StructuredJobResponse,
    TaskEvaluationMetricsResponse,
)
from app.services.job_nlp_service import (
    build_taxonomy_matcher_from_db,
    ensure_default_skill_taxonomy,
    process_discovered_job,
    reprocess_jobs,
)
from applypilot_ml.nlp.evaluator import evaluate_nlp_pipeline

router = APIRouter(prefix="/jobs", tags=["NLP Job Processing"])


@router.get(
    "/nlp/taxonomy",
    response_model=list[SkillTaxonomyResponse],
    summary="List configurable skill taxonomy entries",
)
def list_skill_taxonomy(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SkillTaxonomyResponse]:
    rows = ensure_default_skill_taxonomy(db)
    rows.sort(key=lambda r: r.canonical_name.lower())
    return [SkillTaxonomyResponse.model_validate(r) for r in rows]


@router.post(
    "/nlp/taxonomy",
    response_model=SkillTaxonomyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add or update a skill taxonomy entry",
)
def upsert_skill_taxonomy(
    payload: SkillTaxonomyCreate,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SkillTaxonomyResponse:
    ensure_default_skill_taxonomy(db)
    existing = db.scalar(
        select(SkillTaxonomyEntry).where(
            SkillTaxonomyEntry.canonical_name == payload.canonical_name
        )
    )
    if existing is not None:
        existing.category = payload.category
        existing.skill_type = payload.skill_type
        existing.aliases = list(
            dict.fromkeys([*(existing.aliases or []), *payload.aliases])
        )
        existing.taxonomy_version = payload.taxonomy_version
        existing.is_active = True
        db.add(existing)
        db.commit()
        db.refresh(existing)
        return SkillTaxonomyResponse.model_validate(existing)

    entry = SkillTaxonomyEntry(
        id=uuid4(),
        canonical_name=payload.canonical_name,
        category=payload.category,
        skill_type=payload.skill_type,
        aliases=payload.aliases,
        taxonomy_version=payload.taxonomy_version,
        is_active=True,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return SkillTaxonomyResponse.model_validate(entry)


@router.post(
    "/nlp/reprocess",
    response_model=ReprocessResponse,
    summary="Reprocess discovered jobs for updated model or taxonomy versions",
)
def trigger_reprocessing(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: ReprocessRequest | None = None,
) -> ReprocessResponse:
    req = payload or ReprocessRequest()
    summary = reprocess_jobs(db, force=req.force)
    return ReprocessResponse(**summary)


@router.get(
    "/nlp/evaluate",
    response_model=NlpEvaluationResponse,
    summary="Evaluate NLP extraction Precision, Recall, and F1 on the golden dataset",
)
def evaluate_nlp_extraction(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NlpEvaluationResponse:
    matcher, _, _ = build_taxonomy_matcher_from_db(db)
    report = evaluate_nlp_pipeline(taxonomy=matcher)
    return NlpEvaluationResponse(
        dataset_size=report.dataset_size,
        macro_f1=report.macro_f1,
        metrics=[
            TaskEvaluationMetricsResponse(
                task=m.task,
                true_positives=m.true_positives,
                false_positives=m.false_positives,
                false_negatives=m.false_negatives,
                precision=m.precision,
                recall=m.recall,
                f1=m.f1,
            )
            for m in report.metrics
        ],
    )


@router.post(
    "/{job_id}/process",
    response_model=StructuredJobResponse,
    summary="Run or re-run NLP extraction for a single discovered job",
)
def process_single_job_nlp(
    job_id: UUID,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    force: bool = Query(default=True),
) -> StructuredJobResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    extraction = process_discovered_job(db, job, force=force)
    return StructuredJobResponse.model_validate(extraction)


@router.get(
    "/{job_id}/structured",
    response_model=StructuredJobResponse,
    summary="Get structured NLP job representation",
)
def get_structured_job(
    job_id: UUID,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> StructuredJobResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    extraction = db.scalar(
        select(JobExtractionResult).where(
            JobExtractionResult.discovered_job_id == job.id,
            JobExtractionResult.is_latest.is_(True),
        )
    )
    if extraction is None:
        extraction = process_discovered_job(db, job)

    return StructuredJobResponse.model_validate(extraction)
