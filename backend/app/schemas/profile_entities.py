"""Schemas for verified candidate profile entities (skills, education, projects, experience, certifications)."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.auth import UserResponse
from app.schemas.preference import ApplicationPreferenceResponse
from app.schemas.profile import (
    UserProfileResponse,
    _clean_string_list,
    _normalize_optional_str,
    _validate_optional_http_url,
)

ProficiencyLevel = Literal["beginner", "intermediate", "advanced", "expert"]
ExperienceType = Literal["full_time", "internship", "part_time", "contract", "freelance"]


class UserSkillCreate(BaseModel):
    """Create or confirm a candidate skill or technical tool."""

    name: str = Field(min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    proficiency: ProficiencyLevel | None = None
    is_verified: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Skill name cannot be blank.")
        return cleaned


class UserSkillUpdate(BaseModel):
    """Update skill display/proficiency or mark verified."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    proficiency: ProficiencyLevel | None = None
    is_verified: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)


class UserSkillResponse(BaseModel):
    """Serialized skill record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    name: str
    normalized_name: str
    category: str
    proficiency: str | None
    source: str
    source_resume_id: UUID | None
    is_verified: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class EducationCreate(BaseModel):
    """Create an education entry."""

    institution: str = Field(min_length=1, max_length=255)
    degree: str | None = Field(default=None, max_length=150)
    branch: str | None = Field(default=None, max_length=150)
    start_year: int | None = Field(default=None, ge=1950, le=2040)
    graduation_year: int | None = Field(default=None, ge=1950, le=2040)
    cgpa: Decimal | None = Field(default=None, ge=0, le=100)
    grade_scale: str | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=2000)
    is_verified: bool = True

    @field_validator("institution", "degree", "branch", "grade_scale", "description")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)


class EducationUpdate(BaseModel):
    """Update an education entry."""

    institution: str | None = Field(default=None, min_length=1, max_length=255)
    degree: str | None = Field(default=None, max_length=150)
    branch: str | None = Field(default=None, max_length=150)
    start_year: int | None = Field(default=None, ge=1950, le=2040)
    graduation_year: int | None = Field(default=None, ge=1950, le=2040)
    cgpa: Decimal | None = Field(default=None, ge=0, le=100)
    grade_scale: str | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=2000)
    is_verified: bool | None = None

    @field_validator("institution", "degree", "branch", "grade_scale", "description")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)


class EducationResponse(BaseModel):
    """Serialized education record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    institution: str
    degree: str | None
    branch: str | None
    start_year: int | None
    graduation_year: int | None
    cgpa: Decimal | None
    grade_scale: str | None
    description: str | None
    source: str
    source_resume_id: UUID | None
    is_verified: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ProjectCreate(BaseModel):
    """Create a candidate project entry."""

    title: str = Field(min_length=1, max_length=255)
    role: str | None = Field(default=None, max_length=150)
    description: str | None = Field(default=None, max_length=4000)
    tech_stack: list[str] = Field(default_factory=list, max_length=50)
    project_url: str | None = Field(default=None, max_length=500)
    repo_url: str | None = Field(default=None, max_length=500)
    highlights: list[str] = Field(default_factory=list, max_length=20)
    is_verified: bool = True

    @field_validator("title", "role", "description")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("project_url", "repo_url")
    @classmethod
    def clean_urls(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)

    @field_validator("tech_stack", "highlights")
    @classmethod
    def clean_lists(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value)


class ProjectUpdate(BaseModel):
    """Update a candidate project entry."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    role: str | None = Field(default=None, max_length=150)
    description: str | None = Field(default=None, max_length=4000)
    tech_stack: list[str] | None = Field(default=None, max_length=50)
    project_url: str | None = Field(default=None, max_length=500)
    repo_url: str | None = Field(default=None, max_length=500)
    highlights: list[str] | None = Field(default=None, max_length=20)
    is_verified: bool | None = None

    @field_validator("title", "role", "description")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("project_url", "repo_url")
    @classmethod
    def clean_urls(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)

    @field_validator("tech_stack", "highlights")
    @classmethod
    def clean_lists(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_string_list(value)


class ProjectResponse(BaseModel):
    """Serialized project record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    role: str | None
    description: str | None
    tech_stack: list[str]
    project_url: str | None
    repo_url: str | None
    highlights: list[str]
    source: str
    source_resume_id: UUID | None
    is_verified: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ExperienceCreate(BaseModel):
    """Create a work experience or internship entry."""

    company: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=1, max_length=255)
    experience_type: ExperienceType = "full_time"
    is_internship: bool = False
    location: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    is_current: bool = False
    description: str | None = Field(default=None, max_length=4000)
    achievements: list[str] = Field(default_factory=list, max_length=20)
    is_verified: bool = True

    @field_validator("company", "title", "location", "start_date", "end_date", "description")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("achievements")
    @classmethod
    def clean_lists(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value)


class ExperienceUpdate(BaseModel):
    """Update a work experience or internship entry."""

    company: str | None = Field(default=None, min_length=1, max_length=255)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    experience_type: ExperienceType | None = None
    is_internship: bool | None = None
    location: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    is_current: bool | None = None
    description: str | None = Field(default=None, max_length=4000)
    achievements: list[str] | None = Field(default=None, max_length=20)
    is_verified: bool | None = None

    @field_validator("company", "title", "location", "start_date", "end_date", "description")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("achievements")
    @classmethod
    def clean_lists(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_string_list(value)


class ExperienceResponse(BaseModel):
    """Serialized work experience / internship record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    company: str
    title: str
    experience_type: str
    is_internship: bool
    location: str | None
    start_date: str | None
    end_date: str | None
    is_current: bool
    description: str | None
    achievements: list[str]
    source: str
    source_resume_id: UUID | None
    is_verified: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class CertificationCreate(BaseModel):
    """Create a certification entry."""

    name: str = Field(min_length=1, max_length=255)
    issuer: str | None = Field(default=None, max_length=255)
    issue_date: str | None = Field(default=None, max_length=50)
    expiry_date: str | None = Field(default=None, max_length=50)
    credential_id: str | None = Field(default=None, max_length=150)
    credential_url: str | None = Field(default=None, max_length=500)
    is_verified: bool = True

    @field_validator("name", "issuer", "issue_date", "expiry_date", "credential_id")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("credential_url")
    @classmethod
    def clean_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)


class CertificationUpdate(BaseModel):
    """Update a certification entry."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    issuer: str | None = Field(default=None, max_length=255)
    issue_date: str | None = Field(default=None, max_length=50)
    expiry_date: str | None = Field(default=None, max_length=50)
    credential_id: str | None = Field(default=None, max_length=150)
    credential_url: str | None = Field(default=None, max_length=500)
    is_verified: bool | None = None

    @field_validator("name", "issuer", "issue_date", "expiry_date", "credential_id")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("credential_url")
    @classmethod
    def clean_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)


class CertificationResponse(BaseModel):
    """Serialized certification record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    name: str
    issuer: str | None
    issue_date: str | None
    expiry_date: str | None
    credential_id: str | None
    credential_url: str | None
    source: str
    source_resume_id: UUID | None
    is_verified: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ComprehensiveProfileResponse(BaseModel):
    """Aggregated Phase 2 candidate profile, preferences, entities, and resume readiness."""

    user: UserResponse
    profile: UserProfileResponse
    preferences: ApplicationPreferenceResponse
    skills: list[UserSkillResponse]
    education: list[EducationResponse]
    projects: list[ProjectResponse]
    experience: list[ExperienceResponse]
    certifications: list[CertificationResponse]
    active_resume_count: int
    required_resume_count: int = 3
    resumes_complete: bool
