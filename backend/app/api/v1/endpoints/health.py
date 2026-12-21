"""Health check endpoint verifying live Neon PostgreSQL connectivity."""

from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.core.database import check_database_health
from app.schemas.health import HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse, summary="Check API and Neon DB health")
def health_check(response: Response) -> HealthResponse:
    """Verify API readiness and live Neon PostgreSQL connectivity."""
    settings = get_settings()
    db_ok, latency_ms, db_error = check_database_health()

    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.APP_NAME,
        environment=settings.ENVIRONMENT,
        database="connected" if db_ok else "disconnected",
        database_latency_ms=latency_ms,
        database_error=db_error,
    )
