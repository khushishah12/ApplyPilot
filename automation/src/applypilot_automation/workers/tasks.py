"""Celery background tasks for scheduled and manual job discovery scans."""

from uuid import UUID

from applypilot_automation.discovery.types import TemporarySourceError
from applypilot_automation.workers.celery_app import celery_app


@celery_app.task(
    name="applypilot.discovery.scan_source",
    bind=True,
    autoretry_for=(TemporarySourceError,),
    retry_backoff=True,
    retry_backoff_max=600,
    max_retries=3,
)
def scan_source_task(self, source_id: str, trigger_type: str = "scheduled", user_id: str | None = None) -> dict:
    """Scan a single configured job source with retry backoff on temporary outages."""
    from app.core.database import get_session_factory
    from app.services.job_discovery_service import scan_single_source_by_id

    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        return scan_single_source_by_id(
            db,
            source_id=UUID(source_id),
            trigger_type=trigger_type,
            user_id=UUID(user_id) if user_id else None,
            celery_task_id=self.request.id,
        )
    finally:
        db.close()


@celery_app.task(name="applypilot.discovery.run_due_scans", bind=True)
def run_due_scans_task(self) -> dict:
    """Run scheduled discovery scans for all enabled sources whose next_scan_at is due."""
    from app.core.database import get_session_factory
    from app.services.job_discovery_service import run_due_source_scans

    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        return run_due_source_scans(db, celery_task_id=self.request.id)
    finally:
        db.close()


@celery_app.task(name="applypilot.discovery.run_personalized_scan", bind=True)
def run_personalized_scan_task(self, user_id: str) -> dict:
    """Trigger an autonomous personalized discovery scan for a specific user."""
    from app.core.database import get_session_factory
    from app.services.job_discovery_service import run_personalized_discovery_for_user

    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        return run_personalized_discovery_for_user(
            db,
            user_id=UUID(user_id),
            trigger_type="manual",
            celery_task_id=self.request.id,
        )
    finally:
        db.close()


@celery_app.task(name="applypilot.discovery.expire_past_deadline_jobs")
def expire_past_deadline_jobs_task() -> dict:
    """Daily maintenance sweep transitioning past-deadline jobs to EXPIRED."""
    from app.core.database import get_session_factory
    from app.services.job_discovery_service import expire_past_deadline_jobs

    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        count = expire_past_deadline_jobs(db)
        return {"expired_count": count}
    finally:
        db.close()


@celery_app.task(name="applypilot.nlp.process_unprocessed_jobs", bind=True)
def process_unprocessed_jobs_task(self, limit: int = 25) -> dict:
    """Process newly discovered jobs with Phase 4 spaCy NLP pipeline."""
    from sqlalchemy import select
    from app.core.database import get_session_factory
    from app.core.security_logging import record_worker_heartbeat
    from app.models.discovered_job import DiscoveredJob
    from app.services.job_nlp_service import process_discovered_job

    SessionLocal = get_session_factory()
    db = SessionLocal()
    processed = 0
    try:
        jobs = list(db.scalars(select(DiscoveredJob).limit(limit)))
        for job in jobs:
            if not getattr(job, "extraction_results", None):
                process_discovered_job(db, job)
                processed += 1
        record_worker_heartbeat(
            db,
            worker_name="nlp-worker",
            task_name="applypilot.nlp.process_unprocessed_jobs",
            success=True,
        )
        return {"processed_count": processed}
    except Exception as exc:
        record_worker_heartbeat(
            db,
            worker_name="nlp-worker",
            task_name="applypilot.nlp.process_unprocessed_jobs",
            success=False,
            error_message=str(exc),
        )
        raise
    finally:
        db.close()


@celery_app.task(name="applypilot.ml.refresh_recommendations_for_user", bind=True)
def refresh_recommendations_for_user_task(self, user_id: str, limit: int = 10) -> dict:
    """Run Phase 5/6 ML suitability recommendations in background for a user."""
    from uuid import UUID as _UUID
    from sqlalchemy import select
    from app.core.database import get_session_factory
    from app.core.security_logging import record_worker_heartbeat
    from app.models.discovered_job import DiscoveredJob
    from app.services.recommendation_service import recommend_resume_for_job

    SessionLocal = get_session_factory()
    db = SessionLocal()
    uid = _UUID(user_id)
    count = 0
    try:
        for job in db.scalars(select(DiscoveredJob).where(DiscoveredJob.status == "ACTIVE").limit(limit)):
            recommend_resume_for_job(db, user_id=uid, job=job)
            count += 1
        record_worker_heartbeat(
            db,
            worker_name="ml-inference-worker",
            task_name="applypilot.ml.refresh_recommendations_for_user",
            success=True,
        )
        return {"recommended_jobs": count}
    except Exception as exc:
        record_worker_heartbeat(
            db,
            worker_name="ml-inference-worker",
            task_name="applypilot.ml.refresh_recommendations_for_user",
            success=False,
            error_message=str(exc),
        )
        raise
    finally:
        db.close()


@celery_app.task(name="applypilot.rag.rebuild_user_kb", bind=True)
def rebuild_user_kb_task(self, user_id: str) -> dict:
    """Rebuild a user's isolated FAISS knowledge base from verified Neon records."""
    from uuid import UUID as _UUID
    from sqlalchemy import select
    from app.core.database import get_session_factory
    from app.core.security_logging import record_worker_heartbeat
    from app.models.user import User
    from app.services.rag_service import rebuild_user_knowledge_base
    from app.services.storage import get_resume_storage

    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.id == _UUID(user_id)))
        if user is None:
            return {"status": "user_not_found"}
        res = rebuild_user_knowledge_base(db, user=user, storage=get_resume_storage())
        record_worker_heartbeat(
            db,
            worker_name="rag-worker",
            task_name="applypilot.rag.rebuild_user_kb",
            success=True,
        )
        return {"index_version": res.active_index_version, "chunks": res.total_chunks}
    except Exception as exc:
        record_worker_heartbeat(
            db,
            worker_name="rag-worker",
            task_name="applypilot.rag.rebuild_user_kb",
            success=False,
            error_message=str(exc),
        )
        raise
    finally:
        db.close()


@celery_app.task(name="applypilot.automation.execute_application_run", bind=True, max_retries=0)
def execute_application_run_task(
    self,
    user_id: str,
    discovered_job_id: str,
    mode: str = "assisted",
    authorize_auto_submit: bool = False,
) -> dict:
    """Execute Playwright application preparation/submission (never blindly auto-retried)."""
    from uuid import UUID as _UUID
    from sqlalchemy import select
    from app.core.database import get_session_factory
    from app.core.security_logging import record_worker_heartbeat
    from app.models.discovered_job import DiscoveredJob
    from app.models.user import User
    from app.services.application_automation_service import prepare_or_run_application
    from app.services.storage import get_resume_storage

    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.id == _UUID(user_id)))
        job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == _UUID(discovered_job_id)))
        if user is None or job is None:
            return {"status": "not_found"}
        run = prepare_or_run_application(
            db,
            user=user,
            job=job,
            storage=get_resume_storage(),
            mode="automatic" if mode == "automatic" else "assisted",
            authorize_auto_submit=authorize_auto_submit,
        )
        record_worker_heartbeat(
            db,
            worker_name="playwright-worker",
            task_name="applypilot.automation.execute_application_run",
            success=True,
        )
        return {"run_id": str(run.id), "status": run.status}
    except Exception as exc:
        record_worker_heartbeat(
            db,
            worker_name="playwright-worker",
            task_name="applypilot.automation.execute_application_run",
            success=False,
            error_message=str(exc),
        )
        raise
    finally:
        db.close()
