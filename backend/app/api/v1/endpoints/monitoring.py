"""FastAPI endpoint for Phase 9 system, ML model, source health, and worker monitoring."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.job_source import JobSource
from app.models.ml_recommendation import ModelVersion
from app.models.phase9_models import SystemMonitoringEvent, WorkerHeartbeat
from app.models.user import User
from app.schemas.phase9 import (
    MonitoringEventResponse,
    MonitoringOverviewResponse,
    WorkerHeartbeatResponse,
)

router = APIRouter(prefix="/monitoring", tags=["System & Model Monitoring"])


@router.get(
    "/overview",
    response_model=MonitoringOverviewResponse,
    summary="View worker health, source health, ML telemetry, API errors, and automation failures",
)
def get_monitoring_overview(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MonitoringOverviewResponse:
    events = list(
        db.scalars(
            select(SystemMonitoringEvent)
            .order_by(SystemMonitoringEvent.occurred_at.desc())
            .limit(50)
        )
    )
    workers = list(db.scalars(select(WorkerHeartbeat)))
    sources = list(db.scalars(select(JobSource)))
    active_model = db.scalar(
        select(ModelVersion).where(ModelVersion.is_active.is_(True))
    )

    api_errors = sum(1 for e in events if e.category == "api_error" and e.severity == "error")
    ml_infs = sum(1 for e in events if e.category == "ml_inference")
    auto_failures = sum(1 for e in events if e.category == "automation_failure")
    healthy_sources = sum(1 for s in sources if s.health_status == "healthy")

    return MonitoringOverviewResponse(
        api_error_count=api_errors,
        ml_inference_count=ml_infs,
        automation_failure_count=auto_failures,
        discovery_sources_total=len(sources),
        discovery_sources_healthy=healthy_sources,
        active_recommendation_model=active_model.version if active_model else None,
        workers=[WorkerHeartbeatResponse.model_validate(w) for w in workers],
        recent_events=[MonitoringEventResponse.model_validate(e) for e in events[:25]],
    )
