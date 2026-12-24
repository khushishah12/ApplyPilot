"""FastAPI endpoints for Phase 8 Assisted & Authorized Automatic Job Applications."""

from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.application_automation import ApplicationRun, ApplicationScreenshot
from app.models.discovered_job import DiscoveredJob
from app.models.user import User
from app.schemas.applications import (
    ApplicationRunResponse,
    ApproveSubmitRequest,
    PrepareApplicationRequest,
)
from app.services.application_automation_service import (
    approve_and_submit_run,
    prepare_or_run_application,
)
from app.services.storage import ResumeStorageBackend, get_resume_storage

router = APIRouter(prefix="/applications", tags=["Automated Applications"])


@router.post(
    "/prepare",
    response_model=ApplicationRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Prepare (Assisted) or execute (Authorized Automatic) a Playwright job application",
)
def prepare_application(
    payload: PrepareApplicationRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
) -> ApplicationRunResponse:
    job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == payload.discovered_job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    try:
        run = prepare_or_run_application(
            db,
            user=current_user,
            job=job,
            storage=storage,
            mode=payload.mode,
            explicit_resume_id=payload.resume_id,
            authorize_auto_submit=payload.authorize_auto_submit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    return ApplicationRunResponse.model_validate(run)


@router.get(
    "/runs",
    response_model=list[ApplicationRunResponse],
    summary="List current user's automated application runs, screenshots, and audit trails",
)
def list_application_runs(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=30, ge=1, le=100),
) -> list[ApplicationRunResponse]:
    runs = list(
        db.scalars(
            select(ApplicationRun)
            .where(ApplicationRun.user_id == current_user.id)
            .order_by(ApplicationRun.created_at.desc())
            .limit(limit)
        )
    )
    return [ApplicationRunResponse.model_validate(r) for r in runs]


@router.get(
    "/runs/{run_id}",
    response_model=ApplicationRunResponse,
    summary="Get details for one automated application run",
)
def get_application_run(
    run_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApplicationRunResponse:
    run = db.scalar(
        select(ApplicationRun).where(
            ApplicationRun.id == run_id,
            ApplicationRun.user_id == current_user.id,
        )
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application run not found.")
    return ApplicationRunResponse.model_validate(run)


@router.post(
    "/runs/{run_id}/approve-submit",
    response_model=ApplicationRunResponse,
    summary="Explicitly approve and submit a prepared Assisted-mode job application",
)
def approve_submit_application_run(
    run_id: UUID,
    payload: ApproveSubmitRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
) -> ApplicationRunResponse:
    if not payload.confirmed_approval:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Explicit `confirmed_approval=true` is required to submit.",
        )
    run = db.scalar(
        select(ApplicationRun).where(
            ApplicationRun.id == run_id,
            ApplicationRun.user_id == current_user.id,
        )
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application run not found.")

    try:
        updated = approve_and_submit_run(db, user=current_user, run=run, storage=storage)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return ApplicationRunResponse.model_validate(updated)


@router.post(
    "/runs/{run_id}/cancel",
    response_model=ApplicationRunResponse,
    summary="Cancel a prepared application run before submission",
)
def cancel_application_run(
    run_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApplicationRunResponse:
    run = db.scalar(
        select(ApplicationRun).where(
            ApplicationRun.id == run_id,
            ApplicationRun.user_id == current_user.id,
        )
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application run not found.")
    if run.status in {"SUBMITTED", "VERIFIED"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cannot cancel an already submitted application.",
        )
    run.status = "CANCELLED"
    db.add(run)
    db.commit()
    db.refresh(run)
    return ApplicationRunResponse.model_validate(run)


@router.get(
    "/runs/{run_id}/screenshots/{screenshot_id}",
    summary="Serve a captured PNG screenshot belonging to current user's run",
)
def get_run_screenshot_image(
    run_id: UUID,
    screenshot_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    shot = db.scalar(
        select(ApplicationScreenshot).where(
            ApplicationScreenshot.id == screenshot_id,
            ApplicationScreenshot.application_run_id == run_id,
            ApplicationScreenshot.user_id == current_user.id,
        )
    )
    if shot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screenshot not found.")
    path = Path(shot.file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screenshot file missing on disk.")
    return FileResponse(path, media_type="image/png")
