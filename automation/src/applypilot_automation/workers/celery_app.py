"""Celery application and Celery Beat schedule configured via environment variables."""

import os
from pathlib import Path
import sys

from celery import Celery
from celery.schedules import crontab

# Ensure backend package is importable when worker runs from repo root or automation/
_BACKEND_DIR = Path(__file__).resolve().parents[4] / "backend"
if _BACKEND_DIR.exists() and str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

BROKER_URL = os.getenv("CELERY_BROKER_URL") or os.getenv("REDIS_URL") or "redis://localhost:6379/0"
RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND") or os.getenv("REDIS_URL") or "redis://localhost:6379/1"

celery_app = Celery(
    "applypilot_workers",
    broker=BROKER_URL,
    backend=RESULT_BACKEND,
    include=["applypilot_automation.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        # Runs hourly and dispatches due sources based on each source's scan_frequency_minutes (default daily = 1440m)
        "run-due-job-discovery-scans": {
            "task": "applypilot.discovery.run_due_scans",
            "schedule": crontab(minute=0),
        },
        # Daily sweep marking past-deadline jobs as EXPIRED
        "expire-past-deadline-jobs-daily": {
            "task": "applypilot.discovery.expire_past_deadline_jobs",
            "schedule": crontab(hour=2, minute=0),
        },
        # Periodic NLP extraction over unprocessed discovered jobs
        "process-unprocessed-nlp-jobs": {
            "task": "applypilot.nlp.process_unprocessed_jobs",
            "schedule": crontab(minute=30),
        },
    },
)
