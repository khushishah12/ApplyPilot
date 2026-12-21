"""Autonomous job discovery orchestration, deduplication persistence, lifecycle, and personalization."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.discovered_job import DiscoveredJob
from app.models.education import Education
from app.models.job_scan_run import JobScanRun
from app.models.job_source import JobSource
from app.models.job_source_record import JobSourceRecord
from app.models.job_status_history import JobStatusHistory
from app.models.preference import ApplicationPreference
from app.models.profile import UserProfile
from app.models.skill import UserSkill
from app.models.user_job_match import UserJobMatch
from app.services.job_nlp_service import process_discovered_job
from applypilot_automation.discovery.connectors import get_connector_for_platform
from applypilot_automation.discovery.deduplicator import (
    build_canonical_key,
    is_likely_duplicate,
)
from applypilot_automation.discovery.extractor import extract_job_fields
from applypilot_automation.discovery.types import (
    ConnectorBlockedError,
    ExtractedJobFields,
    PermanentSourceError,
    TemporarySourceError,
)

ACTIVE_JOB_STATUSES = {"DISCOVERED", "ACTIVE", "UPDATED"}
INACTIVE_JOB_STATUSES = {"EXPIRED", "CLOSED", "REMOVED"}

_ROLE_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "ai_ml_internship": ("ai", "ml", "machine learning", "deep learning", "nlp", "llm", "artificial intelligence"),
    "data_science_internship": ("data science", "data scientist", "analytics"),
    "data_engineering_internship": ("data engineer", "data engineering", "etl", "data platform"),
    "software_engineering_internship": ("software", "backend", "frontend", "full-stack", "fullstack", "sde", "swe", "developer"),
    "ai_ml": ("ai", "ml", "machine learning", "deep learning", "nlp", "llm"),
    "data_science": ("data science", "data scientist", "analytics"),
    "data_engineering": ("data engineer", "data engineering", "etl", "data platform"),
    "software_engineering": ("software", "backend", "frontend", "full-stack", "fullstack", "sde", "swe", "platform"),
}


def ensure_default_public_sources(db: Session) -> list[JobSource]:
    """Seed default documented public API job sources if none exist yet."""
    existing = list(db.scalars(select(JobSource)))
    if existing:
        return existing

    defaults = [
        JobSource(
            name="Remotive Public Remote Jobs API",
            platform="public_api",
            board_identifier="remotive",
            base_url="https://remotive.com/api/remote-jobs?limit=50",
            is_enabled=True,
            respect_robots_txt=False,
            rate_limit_rpm=20,
            scan_frequency_minutes=1440,
            config_json={"provider_name": "remotive"},
        ),
        JobSource(
            name="Arbeitnow Public Job Board API",
            platform="public_api",
            board_identifier="arbeitnow",
            base_url="https://www.arbeitnow.com/api/job-board-api",
            is_enabled=True,
            respect_robots_txt=False,
            rate_limit_rpm=20,
            scan_frequency_minutes=1440,
            config_json={"provider_name": "arbeitnow"},
        ),
    ]
    for src in defaults:
        db.add(src)
    db.commit()
    for src in defaults:
        db.refresh(src)
    return defaults


def _record_status_transition(
    db: Session,
    job: DiscoveredJob,
    new_status: str,
    reason: str,
    now: datetime,
) -> bool:
    if job.status == new_status:
        return False
    prev = job.status
    job.status = new_status
    if new_status in INACTIVE_JOB_STATUSES and job.closed_at is None:
        job.closed_at = now
    elif new_status in ACTIVE_JOB_STATUSES:
        job.closed_at = None
    db.add(job)
    db.add(
        JobStatusHistory(
            discovered_job_id=job.id,
            previous_status=prev,
            new_status=new_status,
            reason=reason[:255],
            changed_at=now,
        )
    )
    return True


def expire_past_deadline_jobs(db: Session, *, now: datetime | None = None) -> int:
    """Transition active jobs past their application deadline to EXPIRED."""
    current = now or datetime.now(UTC)
    candidates = list(
        db.scalars(
            select(DiscoveredJob).where(
                DiscoveredJob.status.in_(ACTIVE_JOB_STATUSES),
                DiscoveredJob.deadline.is_not(None),
                DiscoveredJob.deadline < current,
            )
        )
    )
    expired = 0
    for job in candidates:
        if _record_status_transition(
            db,
            job,
            "EXPIRED",
            "Application deadline passed",
            current,
        ):
            expired += 1
    if expired:
        db.commit()
    return expired


def _find_matching_canonical_job(
    db: Session,
    *,
    fields: ExtractedJobFields,
    canonical_key: str,
) -> DiscoveredJob | None:
    if fields.canonical_url:
        by_url = db.scalar(
            select(DiscoveredJob).where(DiscoveredJob.canonical_url == fields.canonical_url)
        )
        if by_url is not None:
            return by_url

    by_key = db.scalar(
        select(DiscoveredJob).where(DiscoveredJob.canonical_key == canonical_key)
    )
    if by_key is not None:
        return by_key

    candidates = list(
        db.scalars(
            select(DiscoveredJob).where(
                DiscoveredJob.normalized_company == fields.normalized_company,
                DiscoveredJob.employment_type == fields.employment_type,
            )
        )
    )
    for cand in candidates:
        if is_likely_duplicate(
            incoming=fields,
            existing_norm_company=cand.normalized_company,
            existing_norm_title=cand.normalized_title,
            existing_employment_type=cand.employment_type,
            existing_location=cand.location,
            existing_work_mode=cand.work_mode,
            existing_description=cand.description,
        ):
            return cand
    return None


def _apply_job_fields(job: DiscoveredJob, fields: ExtractedJobFields) -> None:
    job.title = fields.title
    job.normalized_title = fields.normalized_title
    job.company_name = fields.company_name
    job.normalized_company = fields.normalized_company
    job.description = fields.description
    job.location = fields.location
    job.work_mode = fields.work_mode
    job.employment_type = fields.employment_type
    job.role_category = fields.role_category
    job.required_skills = fields.required_skills
    job.preferred_skills = fields.preferred_skills
    job.education_requirements = fields.education_requirements
    job.graduation_year_min = fields.graduation_year_min
    job.graduation_year_max = fields.graduation_year_max
    job.min_cgpa = fields.min_cgpa
    job.min_experience_years = fields.min_experience_years
    job.max_experience_years = fields.max_experience_years
    job.internship_duration_months = fields.internship_duration_months
    job.compensation_min = fields.compensation_min
    job.compensation_max = fields.compensation_max
    job.compensation_currency = fields.compensation_currency
    job.compensation_period = fields.compensation_period
    job.posting_date = fields.posting_date
    job.deadline = fields.deadline
    job.original_job_url = fields.original_job_url
    job.direct_apply_url = fields.direct_apply_url
    job.content_fingerprint = fields.content_fingerprint


def scan_single_source(
    db: Session,
    source: JobSource,
    *,
    trigger_type: str = "scheduled",
    user_id: UUID | None = None,
    celery_task_id: str | None = None,
    http_client: httpx.Client | None = None,
    raise_on_temporary: bool = False,
) -> JobScanRun:
    """Fetch, extract, deduplicate, and track lifecycle updates for one JobSource."""
    settings = get_settings()
    now = datetime.now(UTC)

    scan_run = JobScanRun(
        job_source_id=source.id,
        user_id=user_id,
        trigger_type=trigger_type,
        status="running",
        celery_task_id=celery_task_id,
        started_at=now,
    )
    db.add(scan_run)
    db.commit()
    db.refresh(scan_run)

    try:
        connector = get_connector_for_platform(source.platform)
        fetch_result = connector.fetch_listings(
            base_url=source.base_url,
            board_identifier=source.board_identifier,
            config=source.config_json or {},
            respect_robots_txt=source.respect_robots_txt,
            rate_limit_rpm=source.rate_limit_rpm,
            etag=source.etag,
            last_modified=source.last_modified,
            previous_content_hash=source.content_hash,
            user_agent=settings.DISCOVERY_USER_AGENT,
            timeout=float(settings.DISCOVERY_HTTP_TIMEOUT_SECONDS),
            http_client=http_client,
        )
    except TemporarySourceError as exc:
        source.consecutive_failures += 1
        source.health_status = "failing" if source.consecutive_failures >= 3 else "degraded"
        source.last_error = str(exc)
        source.last_scanned_at = now
        source.next_scan_at = now + timedelta(minutes=min(60, source.scan_frequency_minutes))
        scan_run.status = "failed"
        scan_run.error_message = str(exc)
        scan_run.completed_at = datetime.now(UTC)
        db.add(source)
        db.add(scan_run)
        db.commit()
        db.refresh(scan_run)
        if raise_on_temporary:
            raise
        return scan_run
    except (PermanentSourceError, ConnectorBlockedError, Exception) as exc:
        source.consecutive_failures += 1
        source.health_status = "paused" if isinstance(exc, ConnectorBlockedError) else "failing"
        source.last_error = str(exc)
        source.last_scanned_at = now
        source.next_scan_at = now + timedelta(minutes=source.scan_frequency_minutes)
        scan_run.status = "failed"
        scan_run.error_message = str(exc)
        scan_run.completed_at = datetime.now(UTC)
        db.add(source)
        db.add(scan_run)
        db.commit()
        db.refresh(scan_run)
        return scan_run

    # Source responded cleanly
    source.consecutive_failures = 0
    source.health_status = "healthy"
    source.last_error = None
    source.last_scanned_at = now
    source.next_scan_at = now + timedelta(minutes=source.scan_frequency_minutes)
    if fetch_result.etag:
        source.etag = fetch_result.etag
    if fetch_result.last_modified:
        source.last_modified = fetch_result.last_modified
    if fetch_result.content_hash:
        source.content_hash = fetch_result.content_hash

    if fetch_result.unchanged:
        scan_run.status = "skipped_unchanged"
        scan_run.completed_at = datetime.now(UTC)
        db.add(source)
        db.add(scan_run)
        db.commit()
        db.refresh(scan_run)
        return scan_run

    # Mark existing source records as unseen prior to incremental reconciliation
    existing_source_records = list(
        db.scalars(
            select(JobSourceRecord).where(JobSourceRecord.job_source_id == source.id)
        )
    )
    record_by_ext_id: dict[str, JobSourceRecord] = {
        rec.source_identifier: rec for rec in existing_source_records
    }
    for rec in existing_source_records:
        rec.is_present_in_last_scan = False
        db.add(rec)

    scan_run.jobs_fetched = len(fetch_result.listings)
    jobs_to_nlp_process: list[DiscoveredJob] = []

    for raw in fetch_result.listings:
        fields = extract_job_fields(raw)
        canon_key = build_canonical_key(fields)
        existing_rec = record_by_ext_id.get(raw.source_identifier)
        is_past_deadline = bool(fields.deadline and fields.deadline < now)

        if existing_rec is not None:
            job = db.scalar(
                select(DiscoveredJob).where(DiscoveredJob.id == existing_rec.discovered_job_id)
            )
            if job is not None:
                existing_rec.is_present_in_last_scan = True
                existing_rec.last_seen_at = now
                job.last_seen_at = now
                if is_past_deadline:
                    if _record_status_transition(db, job, "EXPIRED", "Deadline passed", now):
                        scan_run.jobs_expired_or_closed += 1
                elif job.content_fingerprint != fields.content_fingerprint:
                    _apply_job_fields(job, fields)
                    _record_status_transition(db, job, "UPDATED", f"Updated by {source.name}", now)
                    scan_run.jobs_updated += 1
                    jobs_to_nlp_process.append(job)
                elif job.status == "DISCOVERED":
                    _record_status_transition(db, job, "ACTIVE", "Confirmed active in subsequent scan", now)
                elif job.status in {"CLOSED", "REMOVED"}:
                    _record_status_transition(db, job, "ACTIVE", "Reopened in source scan", now)
                existing_rec.payload_hash = fields.content_fingerprint
                db.add(existing_rec)
                db.add(job)
                continue

        matched_job = _find_matching_canonical_job(
            db,
            fields=fields,
            canonical_key=canon_key,
        )
        if matched_job is not None:
            scan_run.jobs_deduplicated += 1
            matched_job.last_seen_at = now
            if is_past_deadline:
                if _record_status_transition(db, matched_job, "EXPIRED", "Deadline passed", now):
                    scan_run.jobs_expired_or_closed += 1
            elif matched_job.status == "DISCOVERED":
                _record_status_transition(db, matched_job, "ACTIVE", "Confirmed active via cross-source match", now)

            new_rec = JobSourceRecord(
                discovered_job_id=matched_job.id,
                job_source_id=source.id,
                source_platform=raw.source_platform,
                source_identifier=raw.source_identifier,
                original_job_url=raw.original_job_url,
                canonical_url=fields.canonical_url,
                direct_apply_url=fields.direct_apply_url,
                payload_hash=fields.content_fingerprint,
                last_seen_at=now,
                is_present_in_last_scan=True,
            )
            record_by_ext_id[raw.source_identifier] = new_rec
            db.add(matched_job)
            db.add(new_rec)
            continue

        # New canonical job discovered
        initial_status = "EXPIRED" if is_past_deadline else "DISCOVERED"
        if is_past_deadline:
            scan_run.jobs_expired_or_closed += 1
        else:
            scan_run.jobs_created += 1

        new_job = DiscoveredJob(
            canonical_key=canon_key,
            canonical_url=fields.canonical_url,
            primary_source_platform=raw.source_platform,
            primary_source_id=source.id,
            source_identifier=raw.source_identifier,
            status=initial_status,
            first_discovered_at=now,
            last_seen_at=now,
            closed_at=now if is_past_deadline else None,
            title=fields.title,
            normalized_title=fields.normalized_title,
            company_name=fields.company_name,
            normalized_company=fields.normalized_company,
            description=fields.description,
            location=fields.location,
            work_mode=fields.work_mode,
            employment_type=fields.employment_type,
            role_category=fields.role_category,
            required_skills=fields.required_skills,
            preferred_skills=fields.preferred_skills,
            education_requirements=fields.education_requirements,
            graduation_year_min=fields.graduation_year_min,
            graduation_year_max=fields.graduation_year_max,
            min_cgpa=fields.min_cgpa,
            min_experience_years=fields.min_experience_years,
            max_experience_years=fields.max_experience_years,
            internship_duration_months=fields.internship_duration_months,
            compensation_min=fields.compensation_min,
            compensation_max=fields.compensation_max,
            compensation_currency=fields.compensation_currency,
            compensation_period=fields.compensation_period,
            posting_date=fields.posting_date,
            deadline=fields.deadline,
            original_job_url=fields.original_job_url,
            direct_apply_url=fields.direct_apply_url,
            content_fingerprint=fields.content_fingerprint,
        )
        db.add(new_job)
        db.flush()

        new_rec = JobSourceRecord(
            discovered_job_id=new_job.id,
            job_source_id=source.id,
            source_platform=raw.source_platform,
            source_identifier=raw.source_identifier,
            original_job_url=raw.original_job_url,
            canonical_url=fields.canonical_url,
            direct_apply_url=fields.direct_apply_url,
            payload_hash=fields.content_fingerprint,
            last_seen_at=now,
            is_present_in_last_scan=True,
        )
        record_by_ext_id[raw.source_identifier] = new_rec
        db.add(new_rec)
        db.add(
            JobStatusHistory(
                discovered_job_id=new_job.id,
                previous_status=None,
                new_status=initial_status,
                reason=f"Discovered via {source.name}",
                changed_at=now,
            )
        )
        jobs_to_nlp_process.append(new_job)

    db.flush()

    # Detect listings removed/closed from this source since previous scan
    for rec in existing_source_records:
        if rec.is_present_in_last_scan:
            continue
        other_active = db.scalar(
            select(JobSourceRecord).where(
                JobSourceRecord.discovered_job_id == rec.discovered_job_id,
                JobSourceRecord.is_present_in_last_scan.is_(True),
            )
        )
        if other_active is None:
            job = db.scalar(
                select(DiscoveredJob).where(DiscoveredJob.id == rec.discovered_job_id)
            )
            if job is not None and job.status in ACTIVE_JOB_STATUSES:
                if _record_status_transition(
                    db,
                    job,
                    "CLOSED",
                    f"Listing no longer present on {source.name}",
                    now,
                ):
                    scan_run.jobs_expired_or_closed += 1

    scan_run.status = "completed"
    scan_run.completed_at = datetime.now(UTC)
    db.add(source)
    db.add(scan_run)
    db.commit()
    db.refresh(scan_run)

    expire_past_deadline_jobs(db, now=now)
    for nlp_job in jobs_to_nlp_process:
        process_discovered_job(db, nlp_job)
    return scan_run


def scan_single_source_by_id(
    db: Session,
    *,
    source_id: UUID,
    trigger_type: str = "scheduled",
    user_id: UUID | None = None,
    celery_task_id: str | None = None,
) -> dict[str, Any]:
    source = db.scalar(select(JobSource).where(JobSource.id == source_id))
    if source is None or not source.is_enabled:
        return {"status": "skipped", "reason": "source_missing_or_disabled"}

    run = scan_single_source(
        db,
        source,
        trigger_type=trigger_type,
        user_id=user_id,
        celery_task_id=celery_task_id,
        raise_on_temporary=True,
    )
    return {
        "scan_run_id": str(run.id),
        "status": run.status,
        "jobs_created": run.jobs_created,
        "jobs_updated": run.jobs_updated,
        "jobs_deduplicated": run.jobs_deduplicated,
    }


def run_due_source_scans(db: Session, *, celery_task_id: str | None = None) -> dict[str, Any]:
    """Scan all enabled sources where next_scan_at is null or due."""
    now = datetime.now(UTC)
    sources = list(
        db.scalars(select(JobSource).where(JobSource.is_enabled.is_(True)))
    )
    due = [s for s in sources if s.next_scan_at is None or s.next_scan_at <= now]
    runs: list[JobScanRun] = []
    for src in due:
        runs.append(
            scan_single_source(
                db,
                src,
                trigger_type="scheduled",
                celery_task_id=celery_task_id,
            )
        )
    return {
        "sources_scanned": len(runs),
        "jobs_created": sum(r.jobs_created for r in runs),
        "jobs_updated": sum(r.jobs_updated for r in runs),
    }


def match_jobs_for_user(db: Session, user_id: UUID) -> int:
    """Link active discovered jobs to a user using profile & preference rules (no ML prediction yet)."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    prefs = db.scalar(
        select(ApplicationPreference).where(ApplicationPreference.user_id == user_id)
    )
    skills_rows = list(db.scalars(select(UserSkill).where(UserSkill.user_id == user_id)))
    edu_rows = list(db.scalars(select(Education).where(Education.user_id == user_id)))

    user_skill_set = {s.normalized_name.lower() for s in skills_rows}
    if profile and profile.skills:
        user_skill_set.update(s.strip().lower() for s in profile.skills if s.strip())

    target_roles = [r.strip().lower() for r in (prefs.target_roles if prefs else []) if r.strip()]
    pref_locations = [loc.strip().lower() for loc in (prefs.preferred_locations if prefs else []) if loc.strip()]
    remote_pref = (prefs.remote_preference if prefs else "any").lower()
    emp_types = {e.strip().lower() for e in (prefs.employment_types if prefs else []) if e.strip()}
    excluded = {c.strip().lower() for c in (prefs.excluded_companies if prefs else []) if c.strip()}
    user_grad_year = profile.graduation_year if profile else None
    if user_grad_year is None and edu_rows:
        user_grad_year = next((e.graduation_year for e in edu_rows if e.graduation_year), None)
    user_cgpa = profile.cgpa if profile else None
    if user_cgpa is None and edu_rows:
        user_cgpa = next((e.cgpa for e in edu_rows if e.cgpa is not None), None)

    active_jobs = list(
        db.scalars(
            select(DiscoveredJob).where(DiscoveredJob.status.in_(ACTIVE_JOB_STATUSES))
        )
    )

    existing_matches = {
        m.discovered_job_id: m
        for m in db.scalars(select(UserJobMatch).where(UserJobMatch.user_id == user_id))
    }

    matched_count = 0
    for job in active_jobs:
        if job.normalized_company in excluded or job.company_name.lower() in excluded:
            continue

        # Enforce hard eligibility filters when explicitly specified
        if user_grad_year is not None:
            if job.graduation_year_min and user_grad_year < job.graduation_year_min:
                continue
            if job.graduation_year_max and user_grad_year > job.graduation_year_max:
                continue
        if user_cgpa is not None and job.min_cgpa is not None and user_cgpa < job.min_cgpa:
            continue
        if emp_types and job.employment_type not in emp_types:
            continue
        if remote_pref != "any" and job.work_mode != "unknown" and job.work_mode != remote_pref:
            # Remote preference still admits remote roles when user wants hybrid, or exact match
            if not (remote_pref == "hybrid" and job.work_mode == "remote"):
                continue
        if (
            prefs
            and prefs.internship_duration_months is not None
            and job.internship_duration_months is not None
            and job.internship_duration_months > prefs.internship_duration_months
        ):
            continue

        reasons: list[str] = []
        criteria: dict[str, Any] = {}

        # Role / category check
        job_title_l = job.title.lower()
        cat_keywords = _ROLE_CATEGORY_KEYWORDS.get(job.role_category or "", ())
        role_matched = False
        if not target_roles:
            role_matched = True
        else:
            for tr in target_roles:
                if "intern" in tr and job.employment_type != "internship":
                    continue
                tr_words = [w for w in tr.split() if len(w) >= 2 and w not in {"intern", "internship"}]
                if tr in job_title_l or (tr_words and any(w in job_title_l for w in tr_words)) or any(w in cat_keywords for w in tr_words):
                    role_matched = True
                    reasons.append(f"Role match: {tr}")
                    criteria["matched_role"] = tr
                    break

        if not role_matched:
            continue

        # Skill overlap
        job_skills = {s.lower() for s in (job.required_skills + job.preferred_skills)}
        overlap = sorted(user_skill_set & job_skills)
        if overlap:
            reasons.append(f"Skills: {', '.join(overlap[:5])}")
            criteria["matched_skills"] = overlap

        # Location overlap
        if pref_locations and job.location:
            loc_l = job.location.lower()
            if any(pl in loc_l or ("remote" in pl and job.work_mode == "remote") for pl in pref_locations):
                reasons.append(f"Location: {job.location}")
                criteria["location_matched"] = True

        if job.work_mode != "unknown":
            criteria["work_mode"] = job.work_mode
        if job.role_category:
            criteria["role_category"] = job.role_category

        reason_str = "; ".join(reasons) if reasons else f"Matches {job.employment_type} preferences"

        match_row = existing_matches.get(job.id)
        if match_row is None:
            match_row = UserJobMatch(
                user_id=user_id,
                discovered_job_id=job.id,
                discovery_reason=reason_str[:255],
                matched_criteria=criteria,
            )
            db.add(match_row)
        else:
            match_row.discovery_reason = reason_str[:255]
            match_row.matched_criteria = criteria
            db.add(match_row)
        matched_count += 1

    db.commit()
    return matched_count


def run_personalized_discovery_for_user(
    db: Session,
    *,
    user_id: UUID,
    source_id: UUID | None = None,
    trigger_type: str = "manual",
    celery_task_id: str | None = None,
    seed_defaults_if_empty: bool = False,
) -> dict[str, Any]:
    """Scan enabled job sources and personalize discovered jobs for the user."""
    if source_id is not None:
        sources = list(
            db.scalars(
                select(JobSource).where(
                    JobSource.id == source_id,
                    JobSource.is_enabled.is_(True),
                )
            )
        )
    else:
        sources = list(
            db.scalars(select(JobSource).where(JobSource.is_enabled.is_(True)))
        )
        if not sources and seed_defaults_if_empty:
            sources = ensure_default_public_sources(db)

    runs: list[JobScanRun] = []
    for src in sources:
        runs.append(
            scan_single_source(
                db,
                src,
                trigger_type=trigger_type,
                user_id=user_id,
                celery_task_id=celery_task_id,
            )
        )

    matched = match_jobs_for_user(db, user_id)
    return {
        "sources_scanned": len(runs),
        "jobs_created": sum(r.jobs_created for r in runs),
        "jobs_updated": sum(r.jobs_updated for r in runs),
        "jobs_deduplicated": sum(r.jobs_deduplicated for r in runs),
        "jobs_expired_or_closed": sum(r.jobs_expired_or_closed for r in runs),
        "personalized_matches": matched,
        "scan_runs": runs,
    }
