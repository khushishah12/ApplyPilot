"""Autonomous job discovery feed, source management, scan trigger, and lifecycle endpoints."""

from datetime import datetime
import math
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.discovered_job import DiscoveredJob
from app.models.job_scan_run import JobScanRun
from app.models.job_source import JobSource
from app.models.user import User
from app.models.user_job_match import UserJobMatch
from app.schemas.jobs import (
    DiscoveredJobDetailResponse,
    DiscoveredJobResponse,
    JobListResponse,
    JobScanRunResponse,
    JobSourceCreate,
    JobSourceRecordResponse,
    JobSourceResponse,
    JobSourceUpdate,
    JobStatusHistoryResponse,
    ManualScanRequest,
    ManualScanResponse,
)
from app.services.job_discovery_service import (
    ACTIVE_JOB_STATUSES,
    run_personalized_discovery_for_user,
)

router = APIRouter(prefix="/jobs", tags=["Job Discovery"])


def _serialize_job(job: DiscoveredJob, match: UserJobMatch | None) -> DiscoveredJobResponse:
    return DiscoveredJobResponse(
        id=job.id,
        title=job.title,
        company_name=job.company_name,
        description=job.description,
        location=job.location,
        work_mode=job.work_mode,
        employment_type=job.employment_type,
        role_category=job.role_category,
        required_skills=job.required_skills,
        preferred_skills=job.preferred_skills,
        education_requirements=job.education_requirements,
        graduation_year_min=job.graduation_year_min,
        graduation_year_max=job.graduation_year_max,
        min_cgpa=job.min_cgpa,
        min_experience_years=job.min_experience_years,
        max_experience_years=job.max_experience_years,
        internship_duration_months=job.internship_duration_months,
        compensation_min=job.compensation_min,
        compensation_max=job.compensation_max,
        compensation_currency=job.compensation_currency,
        compensation_period=job.compensation_period,
        posting_date=job.posting_date,
        deadline=job.deadline,
        original_job_url=job.original_job_url,
        direct_apply_url=job.direct_apply_url,
        primary_source_platform=job.primary_source_platform,
        source_identifier=job.source_identifier,
        status=job.status,
        first_discovered_at=job.first_discovered_at,
        last_seen_at=job.last_seen_at,
        discovery_reason=match.discovery_reason if match else None,
        matched_criteria=match.matched_criteria if match else None,
        is_saved=match.is_saved if match else False,
        is_dismissed=match.is_dismissed if match else False,
    )


@router.get("", response_model=JobListResponse, summary="List discovered jobs with filtering, sorting, and pagination")
def list_discovered_jobs(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=150),
    company: str | None = Query(default=None, max_length=150),
    location: str | None = Query(default=None, max_length=150),
    work_mode: str | None = Query(default=None),
    employment_type: str | None = Query(default=None),
    role_category: str | None = Query(default=None),
    source_platform: str | None = Query(default=None),
    job_status: str | None = Query(default=None, alias="status"),
    personalized: bool = Query(default=False),
    saved_only: bool = Query(default=False),
    include_inactive: bool = Query(default=False),
    sort_by: str = Query(default="posting_date"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
) -> JobListResponse:
    """Return filtered, sorted, paginated jobs while excluding expired/closed jobs by default."""
    all_jobs = list(db.scalars(select(DiscoveredJob)))
    matches = {
        m.discovered_job_id: m
        for m in db.scalars(
            select(UserJobMatch).where(UserJobMatch.user_id == current_user.id)
        )
    }

    filtered: list[tuple[DiscoveredJob, UserJobMatch | None]] = []
    search_q = search.strip().lower() if search and search.strip() else None
    company_q = company.strip().lower() if company and company.strip() else None
    location_q = location.strip().lower() if location and location.strip() else None

    for job in all_jobs:
        match = matches.get(job.id)
        if job_status:
            if job.status != job_status:
                continue
        elif not include_inactive and job.status not in ACTIVE_JOB_STATUSES:
            continue

        if personalized and (match is None or match.is_dismissed):
            continue
        if saved_only and (match is None or not match.is_saved):
            continue
        if match and match.is_dismissed and not include_inactive:
            continue

        if search_q:
            haystack = " ".join(
                [job.title, job.company_name, job.description[:500], " ".join(job.required_skills)]
            ).lower()
            if search_q not in haystack:
                continue
        if company_q and company_q not in job.company_name.lower():
            continue
        if location_q and location_q not in (job.location or "").lower():
            continue
        if work_mode and job.work_mode != work_mode:
            continue
        if employment_type and job.employment_type != employment_type:
            continue
        if role_category and job.role_category != role_category:
            continue
        if source_platform and job.primary_source_platform != source_platform:
            continue

        filtered.append((job, match))

    reverse = sort_dir.lower() != "asc"

    def _sort_key(pair: tuple[DiscoveredJob, UserJobMatch | None]):
        j = pair[0]
        if sort_by == "company_name":
            return j.company_name.lower()
        if sort_by == "first_discovered_at":
            return j.first_discovered_at.timestamp() if j.first_discovered_at else 0.0
        dt: datetime | None = j.posting_date or j.first_discovered_at
        return dt.timestamp() if dt else 0.0

    filtered.sort(key=_sort_key, reverse=reverse)

    total = len(filtered)
    total_pages = max(1, math.ceil(total / page_size))
    start = (page - 1) * page_size
    page_items = filtered[start : start + page_size]

    return JobListResponse(
        items=[_serialize_job(job, match) for job, match in page_items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/sources", response_model=list[JobSourceResponse], summary="List configured job discovery sources")
def list_job_sources(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[JobSourceResponse]:
    rows = list(db.scalars(select(JobSource).order_by(JobSource.created_at.desc())))
    return [JobSourceResponse.model_validate(r) for r in rows]


@router.post(
    "/sources",
    response_model=JobSourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a permitted public job board, API, or feed source",
)
def create_job_source(
    payload: JobSourceCreate,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobSourceResponse:
    src = JobSource(**payload.model_dump())
    db.add(src)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A job source with this platform and base_url already exists.",
        )
    db.refresh(src)
    return JobSourceResponse.model_validate(src)


@router.patch("/sources/{source_id}", response_model=JobSourceResponse, summary="Update source schedule or status")
def update_job_source(
    source_id: UUID,
    payload: JobSourceUpdate,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobSourceResponse:
    src = db.scalar(select(JobSource).where(JobSource.id == source_id))
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job source not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(src, field, val)
    db.add(src)
    db.commit()
    db.refresh(src)
    return JobSourceResponse.model_validate(src)


@router.get("/scans", response_model=list[JobScanRunResponse], summary="List recent discovery scan runs")
def list_scan_runs(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=25, ge=1, le=100),
) -> list[JobScanRunResponse]:
    rows = list(
        db.scalars(
            select(JobScanRun).order_by(JobScanRun.started_at.desc()).limit(limit)
        )
    )
    return [JobScanRunResponse.model_validate(r) for r in rows]


@router.post("/discover/scan", response_model=ManualScanResponse, summary="Trigger autonomous job discovery scan")
def trigger_autonomous_scan(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: ManualScanRequest | None = None,
) -> ManualScanResponse:
    """Trigger autonomous discovery across permitted sources using user profile & preferences."""
    req = payload or ManualScanRequest()
    if req.use_async_worker:
        from applypilot_automation.workers.tasks import run_personalized_scan_task

        task = run_personalized_scan_task.delay(str(current_user.id))
        return ManualScanResponse(mode="celery_queued", celery_task_id=task.id)

    summary = run_personalized_discovery_for_user(
        db,
        user_id=current_user.id,
        source_id=req.source_id,
        trigger_type="manual",
        seed_defaults_if_empty=True,
    )
    return ManualScanResponse(
        mode="direct_sync",
        sources_scanned=summary["sources_scanned"],
        jobs_created=summary["jobs_created"],
        jobs_updated=summary["jobs_updated"],
        jobs_deduplicated=summary["jobs_deduplicated"],
        jobs_expired_or_closed=summary["jobs_expired_or_closed"],
        personalized_matches=summary["personalized_matches"],
        scan_runs=[JobScanRunResponse.model_validate(r) for r in summary["scan_runs"]],
    )


@router.get("/{job_id}", response_model=DiscoveredJobDetailResponse, summary="Get discovered job details")
def get_discovered_job(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DiscoveredJobDetailResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    match = db.scalar(
        select(UserJobMatch).where(
            UserJobMatch.user_id == current_user.id,
            UserJobMatch.discovered_job_id == job.id,
        )
    )
    base = _serialize_job(job, match).model_dump()
    return DiscoveredJobDetailResponse(
        **base,
        source_records=[JobSourceRecordResponse.model_validate(r) for r in job.source_records],
        status_history=[JobStatusHistoryResponse.model_validate(h) for h in job.status_history],
    )


@router.post("/{job_id}/save", response_model=DiscoveredJobResponse, summary="Bookmark a discovered job")
def save_discovered_job(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DiscoveredJobResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    match = db.scalar(
        select(UserJobMatch).where(
            UserJobMatch.user_id == current_user.id,
            UserJobMatch.discovered_job_id == job.id,
        )
    )
    if match is None:
        match = UserJobMatch(
            user_id=current_user.id,
            discovered_job_id=job.id,
            discovery_reason="Saved by user",
            is_saved=True,
        )
    else:
        match.is_saved = not match.is_saved
        match.is_dismissed = False
    db.add(match)
    db.commit()
    db.refresh(match)
    return _serialize_job(job, match)


@router.post("/{job_id}/dismiss", response_model=DiscoveredJobResponse, summary="Dismiss a discovered job")
def dismiss_discovered_job(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DiscoveredJobResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    match = db.scalar(
        select(UserJobMatch).where(
            UserJobMatch.user_id == current_user.id,
            UserJobMatch.discovered_job_id == job.id,
        )
    )
    if match is None:
        match = UserJobMatch(
            user_id=current_user.id,
            discovered_job_id=job.id,
            is_dismissed=True,
        )
    else:
        match.is_dismissed = True
        match.is_saved = False
    db.add(match)
    db.commit()
    db.refresh(match)
    return _serialize_job(job, match)
