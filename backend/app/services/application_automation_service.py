"""Phase 8 backend orchestration service connecting Neon profile/RAG/recommendations to Playwright."""

from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
import tempfile
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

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


def _upsert_application_record(
    db: Session,
    *,
    user_id: UUID,
    job: DiscoveredJob,
    resume: Resume,
    app_url: str,
    run_status: str,
) -> Application:
    app_row = db.scalar(
        select(Application).where(
            Application.user_id == user_id,
            Application.job_url == app_url,
        )
    )
    mapped_app_status = "applied" if run_status in {"SUBMITTED", "VERIFIED"} else "prepared"
    now = datetime.now(UTC)

    if app_row is None:
        app_row = Application(
            id=uuid4(),
            user_id=user_id,
            resume_id=resume.id,
            job_title=job.title,
            company_name=job.company_name,
            job_url=app_url,
            source_platform=job.primary_source_platform,
            location=job.location,
            status=mapped_app_status,
            applied_at=now if mapped_app_status == "applied" else None,
            metadata_json={"discovered_job_id": str(job.id)},
        )
        db.add(app_row)
        db.flush()
    else:
        app_row.resume_id = resume.id
        app_row.status = mapped_app_status
        if mapped_app_status == "applied" and app_row.applied_at is None:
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
    if result.status in {"SUBMITTED", "VERIFIED"}:
        run.submitted_at = now
    if result.status == "VERIFIED":
        run.verified_at = now
    db.add(run)

    shots: list[ApplicationScreenshot] = []
    for s in result.screenshots:
        shot_row = ApplicationScreenshot(
            id=uuid4(),
            user_id=user_id,
            application_run_id=run.id,
            stage=s.stage,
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

    app_row = _upsert_application_record(
        db,
        user_id=user.id,
        job=job,
        resume=resume,
        app_url=app_url,
        run_status=result.status,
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
    shots, logs = _persist_execution_artifacts(db, user_id=user.id, run=run, result=result)
    db.commit()
    db.refresh(run)
    run.screenshots = shots
    run.audit_logs = logs
    return run


def approve_and_submit_run(
    db: Session,
    *,
    user: User,
    run: ApplicationRun,
    storage: ResumeStorageBackend,
) -> ApplicationRun:
    """Explicitly approve and submit an Assisted-mode prepared run."""
    if run.status in {"VERIFIED", "SUBMITTED", "CANCELLED"}:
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
    new_shots, new_logs = _persist_execution_artifacts(db, user_id=user.id, run=run, result=result)
    _upsert_application_record(
        db,
        user_id=user.id,
        job=job,
        resume=resume,
        app_url=run.application_url,
        run_status=result.status,
    )
    db.commit()
    db.refresh(run)
    run.screenshots = list(run.screenshots or []) + new_shots
    run.audit_logs = list(run.audit_logs or []) + new_logs
    return run
