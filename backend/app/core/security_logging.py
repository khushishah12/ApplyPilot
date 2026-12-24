"""Security-hardened monitoring & secret-redacted event logging utilities."""

from datetime import UTC, datetime
import re
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.phase9_models import SystemMonitoringEvent, WorkerHeartbeat

_SECRET_PATTERNS = (
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-\._~\+\/]+=*", re.I),
    re.compile(r"(postgresql(?:\+psycopg)?://[^:]+:)[^@]+(@)", re.I),
    re.compile(r"(ya29\.[A-Za-z0-9_\-]+|1//[A-Za-z0-9_\-]+|AIza[0-9A-Za-z\-_]{20,})"),
)
_REDACTED_KEYS = frozenset(
    {
        "password",
        "hashed_password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "jwt_secret_key",
        "gemini_api_key",
        "r2_secret_access_key",
        "google_client_secret",
        "authorization",
    }
)


def redact_sensitive_text(text: str) -> str:
    """Scrub Bearer tokens, database passwords, OAuth tokens, and Google API keys from logs."""
    cleaned = text
    for idx, pat in enumerate(_SECRET_PATTERNS):
        if idx in (0, 1):
            cleaned = pat.sub(r"\1[REDACTED]\2" if idx == 1 else r"\1[REDACTED]", cleaned)
        else:
            cleaned = pat.sub("[REDACTED_TOKEN]", cleaned)
    return cleaned


def sanitize_metadata(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Strip secret/PII keys before storing operational telemetry in Neon."""
    if not payload:
        return {}
    safe: dict[str, Any] = {}
    for k, v in payload.items():
        if k.lower() in _REDACTED_KEYS:
            safe[k] = "[REDACTED]"
        elif isinstance(v, str):
            safe[k] = redact_sensitive_text(v)[:500]
        elif isinstance(v, dict):
            safe[k] = sanitize_metadata(v)
        else:
            safe[k] = v
    return safe


def record_monitoring_event(
    db: Session,
    *,
    category: str,  # "api_error" | "ml_inference" | "automation_failure" | "discovery" | "worker"
    severity: str,  # "info" | "warning" | "error"
    component: str,
    message: str,
    user_id: UUID | None = None,
    latency_ms: int | None = None,
    metadata: dict[str, Any] | None = None,
    commit: bool = True,
) -> SystemMonitoringEvent:
    """Persist a secret-redacted monitoring event in Neon."""
    row = SystemMonitoringEvent(
        id=uuid4(),
        user_id=user_id,
        category=category,
        severity=severity,
        component=component,
        message=redact_sensitive_text(message)[:2000],
        latency_ms=latency_ms,
        event_metadata=sanitize_metadata(metadata),
        occurred_at=datetime.now(UTC),
    )
    db.add(row)
    if commit:
        db.commit()
    return row


def record_worker_heartbeat(
    db: Session,
    *,
    worker_name: str,
    task_name: str,
    success: bool,
    error_message: str | None = None,
) -> WorkerHeartbeat:
    """Upsert Celery worker execution health without storing any credentials."""
    hb = db.scalar(select(WorkerHeartbeat).where(WorkerHeartbeat.worker_name == worker_name))
    now = datetime.now(UTC)
    if hb is None:
        hb = WorkerHeartbeat(
            id=uuid4(),
            worker_name=worker_name,
            task_name=task_name,
            status="healthy" if success else "degraded",
            processed_count=1 if success else 0,
            failure_count=0 if success else 1,
            last_error=redact_sensitive_text(error_message)[:1000] if error_message else None,
            last_heartbeat_at=now,
        )
        db.add(hb)
    else:
        hb.task_name = task_name
        hb.status = "healthy" if success else "degraded"
        if success:
            hb.processed_count += 1
            hb.last_error = None
        else:
            hb.failure_count += 1
            hb.last_error = redact_sensitive_text(error_message)[:1000] if error_message else None
        hb.last_heartbeat_at = now
        db.add(hb)
    db.commit()
    return hb
