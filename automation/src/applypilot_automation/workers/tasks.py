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
