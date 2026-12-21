"""CRUD and verification endpoints for skills, education, projects, experience, and certifications."""

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.certification import Certification
from app.models.education import Education
from app.models.experience import Experience
from app.models.project import Project
from app.models.skill import UserSkill
from app.models.user import User
from app.schemas.profile_entities import (
    CertificationCreate,
    CertificationResponse,
    CertificationUpdate,
    EducationCreate,
    EducationResponse,
    EducationUpdate,
    ExperienceCreate,
    ExperienceResponse,
    ExperienceUpdate,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
    UserSkillCreate,
    UserSkillResponse,
    UserSkillUpdate,
)
from app.services.skill_taxonomy import normalize_skill

router = APIRouter(prefix="/profile", tags=["Profile Entities"])


def _get_owned_entity(db: Session, model: type[Any], entity_id: UUID, user_id: UUID) -> Any:
    obj = db.scalar(
        select(model).where(model.id == entity_id, model.user_id == user_id)
    )
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{model.__name__} record not found.",
        )
    return obj


def _set_verified_fields(obj: Any, is_verified: bool | None) -> None:
    if is_verified is None:
        return
    obj.is_verified = is_verified
    obj.verified_at = datetime.now(UTC) if is_verified else None


# ---------------------------------------------------------------------------
# User Skills
# ---------------------------------------------------------------------------
@router.get("/skills", response_model=list[UserSkillResponse])
def list_skills(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[UserSkillResponse]:
    rows = list(
        db.scalars(
            select(UserSkill)
            .where(UserSkill.user_id == current_user.id)
            .order_by(UserSkill.created_at.asc())
        )
    )
    return [UserSkillResponse.model_validate(r) for r in rows]


@router.post("/skills", response_model=UserSkillResponse, status_code=status.HTTP_201_CREATED)
def upsert_skill(
    payload: UserSkillCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserSkillResponse:
    canonical = normalize_skill(payload.name)
    existing = db.scalar(
        select(UserSkill).where(
            UserSkill.user_id == current_user.id,
            UserSkill.normalized_name == canonical.canonical_name,
        )
    )
    if existing is not None:
        existing.name = payload.name
        existing.category = payload.category or canonical.category
        if payload.proficiency is not None:
            existing.proficiency = payload.proficiency
        _set_verified_fields(existing, payload.is_verified)
        db.add(existing)
        db.commit()
        db.refresh(existing)
        return UserSkillResponse.model_validate(existing)

    skill = UserSkill(
        user_id=current_user.id,
        name=payload.name,
        normalized_name=canonical.canonical_name,
        category=payload.category or canonical.category,
        proficiency=payload.proficiency,
        source="manual",
    )
    _set_verified_fields(skill, payload.is_verified)
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return UserSkillResponse.model_validate(skill)


@router.patch("/skills/{skill_id}", response_model=UserSkillResponse)
def update_skill(
    skill_id: UUID,
    payload: UserSkillUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserSkillResponse:
    skill = _get_owned_entity(db, UserSkill, skill_id, current_user.id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        canonical = normalize_skill(data["name"])
        conflict = db.scalar(
            select(UserSkill).where(
                UserSkill.user_id == current_user.id,
                UserSkill.normalized_name == canonical.canonical_name,
                UserSkill.id != skill.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Skill '{canonical.canonical_name}' already exists in your profile.",
            )
        skill.name = data["name"]
        skill.normalized_name = canonical.canonical_name
        if "category" not in data:
            skill.category = canonical.category
    if "category" in data and data["category"]:
        skill.category = data["category"]
    if "proficiency" in data:
        skill.proficiency = data["proficiency"]
    if "is_verified" in data:
        _set_verified_fields(skill, data["is_verified"])

    db.add(skill)
    db.commit()
    db.refresh(skill)
    return UserSkillResponse.model_validate(skill)


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(
    skill_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    skill = _get_owned_entity(db, UserSkill, skill_id, current_user.id)
    db.delete(skill)
    db.commit()


# ---------------------------------------------------------------------------
# Education
# ---------------------------------------------------------------------------
@router.get("/education", response_model=list[EducationResponse])
def list_education(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[EducationResponse]:
    rows = list(
        db.scalars(
            select(Education)
            .where(Education.user_id == current_user.id)
            .order_by(Education.graduation_year.desc().nullslast(), Education.created_at.asc())
        )
    )
    return [EducationResponse.model_validate(r) for r in rows]


@router.post("/education", response_model=EducationResponse, status_code=status.HTTP_201_CREATED)
def create_education(
    payload: EducationCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> EducationResponse:
    data = payload.model_dump()
    is_verified = data.pop("is_verified", True)
    entry = Education(user_id=current_user.id, source="manual", **data)
    _set_verified_fields(entry, is_verified)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return EducationResponse.model_validate(entry)


@router.patch("/education/{item_id}", response_model=EducationResponse)
def update_education(
    item_id: UUID,
    payload: EducationUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> EducationResponse:
    entry = _get_owned_entity(db, Education, item_id, current_user.id)
    data = payload.model_dump(exclude_unset=True)
    is_verified = data.pop("is_verified", None) if "is_verified" in data else None
    for field, value in data.items():
        setattr(entry, field, value)
    if "is_verified" in payload.model_fields_set:
        _set_verified_fields(entry, is_verified)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return EducationResponse.model_validate(entry)


@router.delete("/education/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_education(
    item_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    entry = _get_owned_entity(db, Education, item_id, current_user.id)
    db.delete(entry)
    db.commit()


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------
@router.get("/projects", response_model=list[ProjectResponse])
def list_projects(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ProjectResponse]:
    rows = list(
        db.scalars(
            select(Project)
            .where(Project.user_id == current_user.id)
            .order_by(Project.created_at.desc())
        )
    )
    return [ProjectResponse.model_validate(r) for r in rows]


@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectResponse:
    data = payload.model_dump()
    is_verified = data.pop("is_verified", True)
    project = Project(user_id=current_user.id, source="manual", **data)
    _set_verified_fields(project, is_verified)
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.patch("/projects/{item_id}", response_model=ProjectResponse)
def update_project(
    item_id: UUID,
    payload: ProjectUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectResponse:
    project = _get_owned_entity(db, Project, item_id, current_user.id)
    data = payload.model_dump(exclude_unset=True)
    is_verified = data.pop("is_verified", None) if "is_verified" in data else None
    for field, value in data.items():
        setattr(project, field, value)
    if "is_verified" in payload.model_fields_set:
        _set_verified_fields(project, is_verified)
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete("/projects/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    item_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    project = _get_owned_entity(db, Project, item_id, current_user.id)
    db.delete(project)
    db.commit()


# ---------------------------------------------------------------------------
# Experience & Internships
# ---------------------------------------------------------------------------
@router.get("/experience", response_model=list[ExperienceResponse])
def list_experience(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ExperienceResponse]:
    rows = list(
        db.scalars(
            select(Experience)
            .where(Experience.user_id == current_user.id)
            .order_by(Experience.is_current.desc(), Experience.created_at.desc())
        )
    )
    return [ExperienceResponse.model_validate(r) for r in rows]


@router.post("/experience", response_model=ExperienceResponse, status_code=status.HTTP_201_CREATED)
def create_experience(
    payload: ExperienceCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ExperienceResponse:
    data = payload.model_dump()
    is_verified = data.pop("is_verified", True)
    if data.get("experience_type") == "internship":
        data["is_internship"] = True
    exp = Experience(user_id=current_user.id, source="manual", **data)
    _set_verified_fields(exp, is_verified)
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return ExperienceResponse.model_validate(exp)


@router.patch("/experience/{item_id}", response_model=ExperienceResponse)
def update_experience(
    item_id: UUID,
    payload: ExperienceUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ExperienceResponse:
    exp = _get_owned_entity(db, Experience, item_id, current_user.id)
    data = payload.model_dump(exclude_unset=True)
    is_verified = data.pop("is_verified", None) if "is_verified" in data else None
    for field, value in data.items():
        setattr(exp, field, value)
    if exp.experience_type == "internship":
        exp.is_internship = True
    if "is_verified" in payload.model_fields_set:
        _set_verified_fields(exp, is_verified)
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return ExperienceResponse.model_validate(exp)


@router.delete("/experience/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experience(
    item_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    exp = _get_owned_entity(db, Experience, item_id, current_user.id)
    db.delete(exp)
    db.commit()


# ---------------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------------
@router.get("/certifications", response_model=list[CertificationResponse])
def list_certifications(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CertificationResponse]:
    rows = list(
        db.scalars(
            select(Certification)
            .where(Certification.user_id == current_user.id)
            .order_by(Certification.created_at.desc())
        )
    )
    return [CertificationResponse.model_validate(r) for r in rows]


@router.post("/certifications", response_model=CertificationResponse, status_code=status.HTTP_201_CREATED)
def create_certification(
    payload: CertificationCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CertificationResponse:
    data = payload.model_dump()
    is_verified = data.pop("is_verified", True)
    cert = Certification(user_id=current_user.id, source="manual", **data)
    _set_verified_fields(cert, is_verified)
    db.add(cert)
    db.commit()
    db.refresh(cert)
    return CertificationResponse.model_validate(cert)


@router.patch("/certifications/{item_id}", response_model=CertificationResponse)
def update_certification(
    item_id: UUID,
    payload: CertificationUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CertificationResponse:
    cert = _get_owned_entity(db, Certification, item_id, current_user.id)
    data = payload.model_dump(exclude_unset=True)
    is_verified = data.pop("is_verified", None) if "is_verified" in data else None
    for field, value in data.items():
        setattr(cert, field, value)
    if "is_verified" in payload.model_fields_set:
        _set_verified_fields(cert, is_verified)
    db.add(cert)
    db.commit()
    db.refresh(cert)
    return CertificationResponse.model_validate(cert)


@router.delete("/certifications/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certification(
    item_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    cert = _get_owned_entity(db, Certification, item_id, current_user.id)
    db.delete(cert)
    db.commit()
