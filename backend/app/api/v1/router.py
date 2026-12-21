"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    health,
    jobs,
    preferences,
    profile,
    profile_entities,
    resumes,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(profile_entities.router)
api_router.include_router(preferences.router)
api_router.include_router(resumes.router)
api_router.include_router(jobs.router)
