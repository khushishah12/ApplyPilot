"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    applications,
    auth,
    health,
    jobs,
    ml_matching,
    monitoring,
    nlp_jobs,
    notifications,
    preferences,
    profile,
    profile_entities,
    rag_assistant,
    recommendations,
    resumes,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(profile_entities.router)
api_router.include_router(preferences.router)
api_router.include_router(resumes.router)
# Register static /jobs/nlp/* routes before dynamic /jobs/{job_id}
api_router.include_router(nlp_jobs.router)
api_router.include_router(jobs.router)
api_router.include_router(ml_matching.router)
api_router.include_router(recommendations.router)
api_router.include_router(rag_assistant.router)
api_router.include_router(applications.router)
api_router.include_router(notifications.router)
api_router.include_router(monitoring.router)
