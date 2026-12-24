"""Phase 8 backend orchestration service connecting Neon profile/RAG/recommendations to Playwright."""

from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
import tempfile
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security_logging import record_monitoring_event
from app.models.application import Application
from app.models.application_automation import (
    ApplicationAuditLog,
    ApplicationRun,
    ApplicationScreenshot,
)
from app.models.discovered_job import DiscoveredJob
from app.models.education import Education
from app.models.ml_recommendation import ResumeRecommendation
from app.models.preference import ApplicationPreference
from app.models.profile import UserProfile
from app.models.rag_assistant import ApplicationQuestion, GeneratedAnswer
from app.models.resume import Resume
from app.models.user import User
from app.services.gmail_service import send_application_notification
from app.services.storage import ResumeStorageBackend, StorageError, sanitize_filename
from applypilot_automation.apply_engine.models import (
    ApplicationExecutionPayload,
    ApplicationExecutionResult,
    ApplicationMode,
)
from applypilot_automation.apply_engine.workflow import ApplicationEngineWorkflow

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_SCREENSHOTS_ROOT = _BACKEND_ROOT / "artifacts" / "application_screenshots"


def _resolve_recommended_resume(
    db: Session,
    *,
    user_id: UUID,
    job_id: UUID,
    explicit_resume_id: UUID | None,
) -> Resume:
    """Resolve the recommended (or explicitly chosen) eligible resume."""
    if explicit_resume_id is not None:
        res = db.scalar(
            select(Resume).where(
                Resume.id == explicit_resume_id,
                Resume.user_id == user_id,
                Resume.is_active.is_(True),
            )
        )
        if res is None:
            raise ValueError("Specified resume not found among active user resumes.")
        return res

    rec = db.scalar(
        select(ResumeRecommendation).where(
            ResumeRecommendation.user_id == user_id,
            ResumeRecommendation.discovered_job_id == job_id,
        )
    )
    if rec is not None:
        if rec.recommendation_status == "INELIGIBLE_ALL" or rec.recommended_resume_id is None:
            raise ValueError(
                "Hard eligibility override blocked this application: no eligible resume was recommended."
            )
        res = db.scalar(
            select(Resume).where(
                Resume.id == rec.recommended_resume_id,
                Resume.user_id == user_id,
                Resume.is_active.is_(True),
            )
        )
        if res is not None:
            return res

    primary = db.scalar(
        select(Resume).where(
            Resume.user_id == user_id,
            Resume.is_active.is_(True),
            Resume.is_primary.is_(True),
        )
    )
    if primary is not None:
        return primary

    fallback = db.scalar(
        select(Resume).where(Resume.user_id == user_id, Resume.is_active.is_(True))
    )
    if fallback is None:
        raise ValueError("No active resume uploaded. Upload your resumes before preparing applications.")
    return fallback


def _collect_verified_profile_map(db: Session, user: User) -> dict[str, Any]:
    """Collect ONLY verified profile & education fields for form filling."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    verified_edu = db.scalar(
        select(Education).where(Education.user_id == user.id, Education.is_verified.is_(True))
    )

    data: dict[str, Any] = {
        "full_name": user.full_name,
        "email": user.email,
    }
    if profile is not None and profile.is_verified:
        data.update(
            {
                "phone": profile.phone,
                "location": profile.location,
                "linkedin_url": profile.linkedin_url,
                "github_url": profile.github_url,
                "portfolio_url": profile.portfolio_url,
                "university": profile.university,
                "degree": profile.degree,
                "branch": profile.branch,
                "graduation_year": profile.graduation_year,
                "cgpa": float(profile.cgpa) if profile.cgpa is not None else None,
                "work_authorization": profile.work_authorization,
            }
        )
    if verified_edu is not None:
        data.setdefault("university", verified_edu.institution)
        if verified_edu.degree:
            data["degree"] = verified_edu.degree
        if verified_edu.branch:
            data["branch"] = verified_edu.branch
        if verified_edu.graduation_year is not None:
            data["graduation_year"] = verified_edu.graduation_year
        if verified_edu.cgpa is not None:
            data["cgpa"] = float(verified_edu.cgpa)
    return data


def _collect_approved_rag_answers(db: Session, user_id: UUID) -> dict[str, str]:
    """Return ONLY answers explicitly APPROVED by the user (`approval_status == 'APPROVED'`)."""
    answers = list(
        db.scalars(
            select(GeneratedAnswer).where(
                GeneratedAnswer.user_id == user_id,
                GeneratedAnswer.approval_status == "APPROVED",
            )
        )
    )
    if not answers:
        return {}
    questions = {
        q.id: q.question_text
        for q in db.scalars(select(ApplicationQuestion).where(ApplicationQuestion.user_id == user_id))
    }
    approved_map: dict[str, str] = {}
    for ans in answers:
        q_text = questions.get(ans.question_id)
        if q_text:
            approved_map[q_text] = ans.edited_answer_text or ans.answer_text
    return approved_map


def _map_run_status_to_lifecycle(run_status: str) -> str:
    """Map Playwright technical status onto canonical 10-state Phase 9 lifecycle."""
    mapping = {
        "VERIFIED": "APPLIED",
        "AWAITING_USER_APPROVAL": "AWAITING_APPROVAL",
        "SUBMISSION_UNKNOWN": "SUBMISSION_UNKNOWN",
        "BLOCKED_SAFETY": "ACTION_REQUIRED",
        "NEEDS_HUMAN_INPUT": "ACTION_REQUIRED",
        "VALIDATION_FAILED": "FAILED",
        "FAILED": "FAILED",
        "CANCELLED": "READY",
    }
    return mapping.get(run_status, "IN_PROGRESS")


def _upsert_application_record(
    db: Session,
    *,
    user_id: UUID,
    job: DiscoveredJob,
    resume: Resume,
    app_url: str,
    run_status: str,
    failure_reason: str | None = None,
    last_completed_step: str | None = None,
) -> Application:
    app_row = db.scalar(
        select(Application).where(
            Application.user_id == user_id,
            Application.discovered_job_id == job.id,
        )
    )
    if app_row is None:
        app_row = db.scalar(
            select(Application).where(
                Application.user_id == user_id,
                Application.canonical_job_key == job.canonical_key,
            )
        )
    if app_row is None:
        app_row = db.scalar(
            select(Application).where(
                Application.user_id == user_id,
                Application.job_url == app_url,
            )
        )

    lifecycle_status = _map_run_status_to_lifecycle(run_status)
    now = datetime.now(UTC)

    if app_row is None:
        app_row = Application(
            id=uuid4(),
            user_id=user_id,
            discovered_job_id=job.id,
            canonical_job_key=job.canonical_key,
            resume_id=resume.id,
            job_title=job.title,
            company_name=job.company_name,
            original_job_url=job.original_job_url,
            job_url=app_url,
            source_platform=job.primary_source_platform,
            location=job.location,
            status=lifecycle_status,
            failure_reason=failure_reason,
            last_completed_step=last_completed_step,
            discovered_at=job.first_discovered_at,
            applied_at=now if lifecycle_status == "APPLIED" else None,
            metadata_json={"discovered_job_id": str(job.id)},
        )
        db.add(app_row)
        db.flush()
    else:
        app_row.discovered_job_id = job.id
        app_row.canonical_job_key = job.canonical_key
        app_row.original_job_url = job.original_job_url
        app_row.resume_id = resume.id
        app_row.status = lifecycle_status
        app_row.failure_reason = failure_reason
        app_row.last_completed_step = last_completed_step
        if app_row.discovered_at is None:
            app_row.discovered_at = job.first_discovered_at
        if lifecycle_status == "APPLIED" and app_row.applied_at is None:
            app_row.applied_at = now
        db.add(app_row)
    return app_row


def _execute_workflow_with_temp_resume(
    *,
    storage: ResumeStorageBackend,
    resume: Resume,
    payload_kwargs: dict[str, Any],
) -> ApplicationExecutionResult:
    workflow = ApplicationEngineWorkflow()
    if resume.r2_object_key:
        try:
            file_bytes = storage.download_object(key=resume.r2_object_key)
        except StorageError as exc:
            raise ValueError(f"Could not retrieve resume binary for upload: {exc}") from exc

        safe_name = sanitize_filename(resume.file_name or "resume.pdf")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir) / safe_name
            tmp_path.write_bytes(file_bytes)
            payload = ApplicationExecutionPayload(
                resume_file_path=str(tmp_path),
                resume_file_name=safe_name,
                **payload_kwargs,
            )
            return workflow.execute(payload)

    payload = ApplicationExecutionPayload(
        resume_file_path=None,
        resume_file_name=resume.file_name,
        **payload_kwargs,
    )
    return workflow.execute(payload)


def _persist_execution_artifacts(
    db: Session,
    *,
    user_id: UUID,
    run: ApplicationRun,
    result: ApplicationExecutionResult,
    storage: ResumeStorageBackend,
) -> tuple[list[ApplicationScreenshot], list[ApplicationAuditLog]]:
    now = datetime.now(UTC)
    run.platform_detected = result.platform
    run.final_url = result.final_url
    run.status = result.status
    run.safety_block_type = result.safety_check.block_type if result.safety_check.is_blocked else None
    run.safety_block_reason = result.safety_check.details
    run.detected_fields = [asdict(f) for f in result.detected_fields]
    run.field_mappings = [asdict(m) for m in result.mapped_fields]
    run.unresolved_questions = result.unresolved_questions
    run.validation_errors = result.validation_errors
    run.submission_verified = result.submission_verified
    run.submission_confirmation_text = result.confirmation_text
    if result.status in {"SUBMITTED", "VERIFIED", "SUBMISSION_UNKNOWN"}:
        run.submitted_at = now
    if result.status == "VERIFIED":
        run.verified_at = now
    db.add(run)

    shots: list[ApplicationScreenshot] = []
    for s in result.screenshots:
        r2_key: str | None = None
        shot_path = Path(s.file_path)
        if shot_path.exists():
            candidate_key = storage.build_screenshot_object_key(
                user_id=user_id,
                run_id=run.id,
                stage=s.stage,
            )
            try:
                storage.upload_object(
                    key=candidate_key,
                    data=shot_path.read_bytes(),
                    content_type="image/png",
                )
                r2_key = candidate_key
            except StorageError:
                r2_key = None

        shot_row = ApplicationScreenshot(
            id=uuid4(),
            user_id=user_id,
            application_run_id=run.id,
            stage=s.stage,
            r2_object_key=r2_key,
            file_path=s.file_path,
            page_url=s.page_url,
            captured_at=now,
        )
        db.add(shot_row)
        shots.append(shot_row)

    logs: list[ApplicationAuditLog] = []
    for ev in result.audit_events:
        log_row = ApplicationAuditLog(
            id=uuid4(),
            user_id=user_id,
            application_run_id=run.id,
            step_name=str(ev["step"]),
            step_status=str(ev["status"]),
            details=dict(ev.get("details") or {}),
            logged_at=now,
        )
        db.add(log_row)
        logs.append(log_row)

    return shots, logs


def _extract_outcome_details(
    result: ApplicationExecutionResult,
) -> tuple[str | None, str | None]:
    last_step = result.audit_events[-1]["step"] if result.audit_events else None
    reasons: list[str] = []
    if result.safety_check.is_blocked and result.safety_check.details:
        reasons.append(result.safety_check.details)
    if result.unresolved_questions:
        labels = ", ".join(q.get("label", "question") for q in result.unresolved_questions)
        reasons.append(f"Requires human input for: {labels}")
    if result.validation_errors:
        reasons.extend(result.validation_errors)
    return ("; ".join(reasons) if reasons else None), last_step


def _dispatch_outcome_telemetry_and_notification(
    db: Session,
    *,
    user: User,
    job: DiscoveredJob,
    resume: Resume,
    app_row: Application,
    run: ApplicationRun,
    result: ApplicationExecutionResult,
    shots: list[ApplicationScreenshot],
) -> None:
    lifecycle = _map_run_status_to_lifecycle(result.status)
    failure_reason, last_step = _extract_outcome_details(result)

    if lifecycle in {"FAILED", "ACTION_REQUIRED", "SUBMISSION_UNKNOWN"}:
        record_monitoring_event(
            db,
            category="automation_failure",
            severity="warning" if lifecycle == "ACTION_REQUIRED" else "error",
            component=f"apply_engine.{result.platform}",
            message=failure_reason or f"Application run ended in {lifecycle}",
            user_id=user.id,
            metadata={"run_id": str(run.id), "lifecycle_status": lifecycle},
            commit=False,
        )

    if lifecycle in {"APPLIED", "FAILED", "ACTION_REQUIRED", "SUBMISSION_UNKNOWN"}:
        shot_ref = None
        if shots:
            last_shot = shots[-1]
            shot_ref = last_shot.r2_object_key or last_shot.file_path

        send_application_notification(
            db,
            user=user,
            event_type=lifecycle,
            company_name=job.company_name,
            job_title=job.title,
            original_job_url=job.original_job_url,
            direct_application_url=job.direct_apply_url or job.original_job_url,
            resume_used=f"Slot {resume.slot_number}: {resume.title} ({resume.file_name or 'N/A'})",
            application_status=lifecycle,
            failure_reason=failure_reason,
            last_completed_step=last_step,
            screenshot_reference=shot_ref,
            application_id=app_row.id,
            application_run_id=run.id,
        )


def _check_duplicate_or_ambiguous_before_run(
    db: Session,
    *,
    user_id: UUID,
    job: DiscoveredJob,
    app_url: str,
) -> None:
    """Lock user row and prevent duplicate or blind retry on APPLIED / SUBMISSION_UNKNOWN."""
    db.scalar(select(User).where(User.id == user_id).with_for_update())

    existing = db.scalar(
        select(Application).where(
            Application.user_id == user_id,
            Application.discovered_job_id == job.id,
        )
    )
    if existing is None:
        existing = db.scalar(
            select(Application).where(
                Application.user_id == user_id,
                Application.canonical_job_key == job.canonical_key,
            )
        )
    if existing is None:
        existing = db.scalar(
            select(Application).where(
                Application.user_id == user_id,
                Application.job_url == app_url,
            )
        )

    if existing is None:
        return
    if existing.status == "APPLIED":
        raise ValueError(
            "Duplicate application blocked: you have already applied to this canonical job."
        )
    if existing.status == "SUBMISSION_UNKNOWN":
        raise ValueError(
            "Existing application is SUBMISSION_UNKNOWN. Inspect screenshot evidence and resolve status before retrying."
        )


def prepare_or_run_application(
    db: Session,
    *,
    user: User,
    job: DiscoveredJob,
    storage: ResumeStorageBackend,
    mode: ApplicationMode = "assisted",
    explicit_resume_id: UUID | None = None,
    authorize_auto_submit: bool = False,
) -> ApplicationRun:
    """Prepare (Assisted) or execute (Authorized Automatic) a job application with full Neon auditability."""
    app_url = (job.direct_apply_url or job.original_job_url or "").strip()
    if not app_url:
        raise ValueError("Discovered job has no application URL.")

    _check_duplicate_or_ambiguous_before_run(db, user_id=user.id, job=job, app_url=app_url)

    if mode == "automatic":
        prefs = db.scalar(select(ApplicationPreference).where(ApplicationPreference.user_id == user.id))
        if not authorize_auto_submit or not (prefs and prefs.auto_apply_enabled):
            raise ValueError(
                "Automatic mode requires both `auto_apply_enabled=True` in Preferences and explicit `authorize_auto_submit=True`."
            )

    resume = _resolve_recommended_resume(
        db,
        user_id=user.id,
        job_id=job.id,
        explicit_resume_id=explicit_resume_id,
    )
    verified_profile = _collect_verified_profile_map(db, user)
    approved_answers = _collect_approved_rag_answers(db, user.id)

    run_id = uuid4()
    result = _execute_workflow_with_temp_resume(
        storage=storage,
        resume=resume,
        payload_kwargs={
            "run_id": str(run_id),
            "user_id": str(user.id),
            "job_title": job.title,
            "company_name": job.company_name,
            "application_url": app_url,
            "mode": mode,
            "user_authorized_auto_submit": bool(mode == "automatic" and authorize_auto_submit),
            "explicit_approval_granted": False,
            "verified_profile": verified_profile,
            "approved_rag_answers": approved_answers,
            "screenshot_dir": str(_SCREENSHOTS_ROOT),
            "headless": True,
        },
    )

    failure_reason, last_step = _extract_outcome_details(result)
    app_row = _upsert_application_record(
        db,
        user_id=user.id,
        job=job,
        resume=resume,
        app_url=app_url,
        run_status=result.status,
        failure_reason=failure_reason,
        last_completed_step=last_step,
    )
    run = ApplicationRun(
        id=run_id,
        user_id=user.id,
        application_id=app_row.id,
        discovered_job_id=job.id,
        resume_id=resume.id,
        mode=mode,
        application_url=app_url,
        status=result.status,
        is_authorized=bool(mode == "automatic" and authorize_auto_submit),
        user_approved_submission=False,
    )
    db.add(run)
    shots, logs = _persist_execution_artifacts(
        db, user_id=user.id, run=run, result=result, storage=storage
    )
    db.commit()
    db.refresh(run)
    run.screenshots = shots
    run.audit_logs = logs
    _dispatch_outcome_telemetry_and_notification(
        db,
        user=user,
        job=job,
        resume=resume,
        app_row=app_row,
        run=run,
        result=result,
        shots=shots,
    )
    return run


def approve_and_submit_run(
    db: Session,
    *,
    user: User,
    run: ApplicationRun,
    storage: ResumeStorageBackend,
) -> ApplicationRun:
    """Explicitly approve and submit an Assisted-mode prepared run."""
    if run.status in {"VERIFIED", "SUBMITTED", "CANCELLED", "SUBMISSION_UNKNOWN"}:
        raise ValueError(f"Application run cannot be submitted from status '{run.status}'.")
    if run.status == "BLOCKED_SAFETY":
        raise ValueError("Cannot auto-submit a run blocked by CAPTCHA, OTP, login, or anti-bot gate.")
    if run.status == "NEEDS_HUMAN_INPUT":
        raise ValueError("Resolve missing/sensitive application questions before submitting.")

    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == run.discovered_job_id))
    if job is None:
        raise ValueError("Target discovered job no longer exists.")

    resume = _resolve_recommended_resume(
        db,
        user_id=user.id,
        job_id=job.id,
        explicit_resume_id=run.resume_id,
    )
    verified_profile = _collect_verified_profile_map(db, user)
    approved_answers = _collect_approved_rag_answers(db, user.id)

    result = _execute_workflow_with_temp_resume(
        storage=storage,
        resume=resume,
        payload_kwargs={
            "run_id": str(run.id),
            "user_id": str(user.id),
            "job_title": job.title,
            "company_name": job.company_name,
            "application_url": run.application_url,
            "mode": "assisted",
            "user_authorized_auto_submit": False,
            "explicit_approval_granted": True,
            "verified_profile": verified_profile,
            "approved_rag_answers": approved_answers,
            "screenshot_dir": str(_SCREENSHOTS_ROOT),
            "headless": True,
        },
    )

    run.user_approved_submission = True
    run.approved_at = datetime.now(UTC)
    new_shots, new_logs = _persist_execution_artifacts(
        db, user_id=user.id, run=run, result=result, storage=storage
    )
    failure_reason, last_step = _extract_outcome_details(result)
    app_row = _upsert_application_record(
        db,
        user_id=user.id,
        job=job,
        resume=resume,
        app_url=run.application_url,
        run_status=result.status,
        failure_reason=failure_reason,
        last_completed_step=last_step,
    )
    db.commit()
    db.refresh(run)
    run.screenshots = list(run.screenshots or []) + new_shots
    run.audit_logs = list(run.audit_logs or []) + new_logs
    _dispatch_outcome_telemetry_and_notification(
        db,
        user=user,
        job=job,
        resume=resume,
        app_row=app_row,
        run=run,
        result=result,
        shots=new_shots,
    )
    return run


def build_application_tracker(
    db: Session,
    *,
    user_id: UUID,
    search: str | None = None,
    status_filter: str | None = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """Build paginated, searchable, filterable application tracking view across all 10 lifecycle states."""
    apps = list(db.scalars(select(Application).where(Application.user_id == user_id)))
    runs = list(db.scalars(select(ApplicationRun).where(ApplicationRun.user_id == user_id)))
    resumes = {r.id: r for r in db.scalars(select(Resume).where(Resume.user_id == user_id))}

    runs_by_app: dict[UUID, list[ApplicationRun]] = {}
    for run in runs:
        if run.application_id is not None:
            runs_by_app.setdefault(run.application_id, []).append(run)

    status_counts: dict[str, int] = {}
    for app in apps:
        status_counts[app.status] = status_counts.get(app.status, 0) + 1

    filtered = apps
    if status_filter:
        filtered = [a for a in filtered if a.status == status_filter]
    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            a
            for a in filtered
            if q in a.company_name.lower() or q in a.job_title.lower()
        ]

    reverse = sort_dir.lower() != "asc"
    if sort_by == "company_name":
        filtered.sort(key=lambda a: a.company_name.lower(), reverse=reverse)
    elif sort_by == "status":
        filtered.sort(key=lambda a: a.status, reverse=reverse)
    elif sort_by == "applied_at":
        filtered.sort(key=lambda a: a.applied_at or a.created_at, reverse=reverse)
    else:
        filtered.sort(key=lambda a: a.created_at, reverse=reverse)

    total = len(filtered)
    total_pages = max(1, (total + page_size - 1) // page_size)
    start = (page - 1) * page_size
    page_items = filtered[start : start + page_size]

    items: list[dict[str, Any]] = []
    for app in page_items:
        app_runs = sorted(runs_by_app.get(app.id, []), key=lambda r: r.created_at, reverse=True)
        latest_run = app_runs[0] if app_runs else None
        res_obj = resumes.get(app.resume_id) if app.resume_id else None
        shots = list(latest_run.screenshots or []) if latest_run else []

        items.append(
            {
                "application_id": app.id,
                "discovered_job_id": app.discovered_job_id,
                "canonical_job_key": app.canonical_job_key,
                "company_name": app.company_name,
                "job_title": app.job_title,
                "status": app.status,
                "original_job_url": app.original_job_url,
                "direct_apply_url": app.job_url,
                "resume_id": app.resume_id,
                "resume_title": res_obj.title if res_obj else None,
                "discovered_at": app.discovered_at,
                "applied_at": app.applied_at,
                "last_completed_step": app.last_completed_step,
                "failure_reason": app.failure_reason,
                "latest_run_id": latest_run.id if latest_run else None,
                "platform_detected": latest_run.platform_detected if latest_run else app.source_platform,
                "unresolved_questions": list(latest_run.unresolved_questions or []) if latest_run else [],
                "safety_block_reason": latest_run.safety_block_reason if latest_run else None,
                "confirmation_text": latest_run.submission_confirmation_text if latest_run else None,
                "screenshots": [
                    {
                        "id": s.id,
                        "stage": s.stage,
                        "r2_object_key": s.r2_object_key,
                        "file_path": s.file_path,
                        "page_url": s.page_url,
                        "captured_at": s.captured_at,
                    }
                    for s in shots
                ],
            }
        )

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "status_counts": status_counts,
    }


def resolve_unknown_application(
    db: Session,
    *,
    user: User,
    application: Application,
    resolution: str,
    notes: str | None = None,
) -> Application:
    """Resolve a SUBMISSION_UNKNOWN application after manual screenshot/inbox verification."""
    if application.status != "SUBMISSION_UNKNOWN":
        raise ValueError("Only SUBMISSION_UNKNOWN applications require manual resolution.")

    now = datetime.now(UTC)
    application.status = resolution
    if resolution == "APPLIED":
        application.applied_at = application.applied_at or now
        application.failure_reason = None
    elif notes:
        application.failure_reason = notes
    if notes:
        application.notes = notes
    db.add(application)

    latest_run = db.scalar(
        select(ApplicationRun).where(
            ApplicationRun.user_id == user.id,
            ApplicationRun.application_id == application.id,
        )
    )
    if latest_run is not None:
        latest_run.status = "VERIFIED" if resolution == "APPLIED" else "FAILED"
        latest_run.submission_verified = resolution == "APPLIED"
        if resolution == "APPLIED":
            latest_run.verified_at = now
        db.add(latest_run)

    db.commit()
    db.refresh(application)
    return application
