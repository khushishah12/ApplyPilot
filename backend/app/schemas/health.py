"""Health check response schema."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """API and Neon database connectivity status."""

    status: str
    service: str
    environment: str
    database: str
    database_latency_ms: float | None = None
    database_error: str | None = None
