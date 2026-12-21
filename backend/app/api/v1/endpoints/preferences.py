"""Authenticated application preferences CRUD endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.preference import ApplicationPreference
from app.models.user import User
from app.schemas.preference import (
    ApplicationPreferencePatch,
    ApplicationPreferenceResponse,
    ApplicationPreferenceUpdate,
)

router = APIRouter(prefix="/preferences", tags=["Preferences"])


def _get_or_create_preferences(db: Session, user: User) -> ApplicationPreference:
    prefs = db.scalar(
        select(ApplicationPreference).where(ApplicationPreference.user_id == user.id)
    )
    if prefs is None:
        prefs = ApplicationPreference(user_id=user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


@router.get(
    "",
    response_model=ApplicationPreferenceResponse,
    summary="Get application preferences",
)
def get_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApplicationPreferenceResponse:
    """Return the authenticated user's job targeting and automation preferences."""
    prefs = _get_or_create_preferences(db, current_user)
    return ApplicationPreferenceResponse.model_validate(prefs)


@router.put(
    "",
    response_model=ApplicationPreferenceResponse,
    summary="Replace application preferences",
)
def replace_preferences(
    payload: ApplicationPreferenceUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApplicationPreferenceResponse:
    """Update all application preference fields for the authenticated user."""
    prefs = _get_or_create_preferences(db, current_user)
    for field, value in payload.model_dump().items():
        setattr(prefs, field, value)
    db.add(prefs)
    db.commit()
    db.refresh(prefs)
    return ApplicationPreferenceResponse.model_validate(prefs)


@router.patch(
    "",
    response_model=ApplicationPreferenceResponse,
    summary="Partially update application preferences",
)
def patch_preferences(
    payload: ApplicationPreferencePatch,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApplicationPreferenceResponse:
    """Partially update application preference fields for the authenticated user."""
    prefs = _get_or_create_preferences(db, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(prefs, field, value)
    db.add(prefs)
    db.commit()
    db.refresh(prefs)
    return ApplicationPreferenceResponse.model_validate(prefs)
