"""Authenticated user profile CRUD and verification endpoints."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.certification import Certification
from app.models.education import Education
from app.models.experience import Experience
from app.models.preference import ApplicationPreference
from app.models.profile import UserProfile
from app.models.project import Project
from app.models.resume import Resume
from app.models.skill import UserSkill
from app.models.user import User
from app.schemas.auth import UserResponse
from app.schemas.preference import ApplicationPreferenceResponse
from app.schemas.profile import (
    ProfileVerifyRequest,
    UserProfilePatch,
    UserProfileResponse,
    UserProfileUpdate,
)
from app.schemas.profile_entities import (
    CertificationResponse,
    ComprehensiveProfileResponse,
    EducationResponse,
    ExperienceResponse,
    ProjectResponse,
    UserSkillResponse,
)

router = APIRouter(prefix="/profile", tags=["Profile"])


def _get_or_create_profile(db: Session, user: User) -> UserProfile:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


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


def _apply_verification_timestamp(profile: UserProfile, is_verified: bool | None) -> None:
    if is_verified is None:
        return
    profile.is_verified = is_verified
    profile.verified_at = datetime.now(UTC) if is_verified else None


@router.get("", response_model=UserProfileResponse, summary="Get current user profile")
def get_profile(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserProfileResponse:
    """Return the authenticated user's candidate profile."""
    profile = _get_or_create_profile(db, current_user)
    return UserProfileResponse.model_validate(profile)


@router.put("", response_model=UserProfileResponse, summary="Replace current user profile")
def replace_profile(
    payload: UserProfileUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserProfileResponse:
    """Update all candidate profile fields for the authenticated user."""
    profile = _get_or_create_profile(db, current_user)
    data = payload.model_dump()
    is_verified = data.pop("is_verified", None)
    for field, value in data.items():
        setattr(profile, field, value)
    _apply_verification_timestamp(profile, is_verified)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return UserProfileResponse.model_validate(profile)


@router.patch("", response_model=UserProfileResponse, summary="Partially update user profile")
def patch_profile(
    payload: UserProfilePatch,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserProfileResponse:
    """Partially update candidate profile fields for the authenticated user."""
    profile = _get_or_create_profile(db, current_user)
    data = payload.model_dump(exclude_unset=True)
    is_verified = data.pop("is_verified", None) if "is_verified" in data else None
    for field, value in data.items():
        setattr(profile, field, value)
    if "is_verified" in payload.model_fields_set:
        _apply_verification_timestamp(profile, is_verified)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return UserProfileResponse.model_validate(profile)


@router.post("/verify", response_model=UserProfileResponse, summary="Verify or unverify profile")
def verify_profile(
    payload: ProfileVerifyRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserProfileResponse:
    """Explicitly mark the candidate's core profile as verified or unverified."""
    profile = _get_or_create_profile(db, current_user)
    _apply_verification_timestamp(profile, payload.is_verified)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return UserProfileResponse.model_validate(profile)


@router.get(
    "/complete",
    response_model=ComprehensiveProfileResponse,
    summary="Get complete verified candidate profile and 3-resume readiness",
)
def get_complete_profile(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ComprehensiveProfileResponse:
    """Return aggregated profile, preferences, structured entities, and resume slot status."""
    profile = _get_or_create_profile(db, current_user)
    prefs = _get_or_create_preferences(db, current_user)

    skills = list(
        db.scalars(
            select(UserSkill)
            .where(UserSkill.user_id == current_user.id)
            .order_by(UserSkill.created_at.asc())
        )
    )
    education = list(
        db.scalars(
            select(Education)
            .where(Education.user_id == current_user.id)
            .order_by(Education.graduation_year.desc().nullslast(), Education.created_at.asc())
        )
    )
    projects = list(
        db.scalars(
            select(Project)
            .where(Project.user_id == current_user.id)
            .order_by(Project.created_at.desc())
        )
    )
    experience = list(
        db.scalars(
            select(Experience)
            .where(Experience.user_id == current_user.id)
            .order_by(Experience.is_current.desc(), Experience.created_at.desc())
        )
    )
    certifications = list(
        db.scalars(
            select(Certification)
            .where(Certification.user_id == current_user.id)
            .order_by(Certification.created_at.desc())
        )
    )
    active_resume_count = (
        db.scalar(
            select(func.count(Resume.id)).where(
                Resume.user_id == current_user.id,
                Resume.is_active.is_(True),
            )
        )
        or 0
    )

    return ComprehensiveProfileResponse(
        user=UserResponse.model_validate(current_user),
        profile=UserProfileResponse.model_validate(profile),
        preferences=ApplicationPreferenceResponse.model_validate(prefs),
        skills=[UserSkillResponse.model_validate(s) for s in skills],
        education=[EducationResponse.model_validate(e) for e in education],
        projects=[ProjectResponse.model_validate(p) for p in projects],
        experience=[ExperienceResponse.model_validate(x) for x in experience],
        certifications=[CertificationResponse.model_validate(c) for c in certifications],
        active_resume_count=active_resume_count,
        required_resume_count=3,
        resumes_complete=active_resume_count == 3,
    )
