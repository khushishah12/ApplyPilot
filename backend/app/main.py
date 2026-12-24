"""FastAPI application entrypoint with Neon PostgreSQL lifecycle and CORS."""

from contextlib import asynccontextmanager
import logging
import os

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import dispose_engine, get_engine
from app.core.security_logging import redact_sensitive_text

_logger = logging.getLogger("applypilot.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize settings and Neon engine on startup; dispose cleanly on shutdown."""
    get_settings()
    get_engine()
    try:
        yield
    finally:
        dispose_engine()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        description="ApplyPilot AI-powered autonomous job discovery & application platform API.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.effective_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    application.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        safe_msg = redact_sensitive_text(f"{type(exc).__name__} on {request.url.path}: {exc}")
        _logger.error("Unhandled API exception: %s", safe_msg)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error."},
        )

    @application.get("/", tags=["Root"])
    def root() -> dict[str, str]:
        return {
            "service": settings.APP_NAME,
            "status": "running",
            "docs": "/docs",
            "health": f"{settings.API_V1_PREFIX}/health",
        }

    return application


app = create_app()
