"""Resume management, versioning, R2 metadata, and parsed extraction review schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.profile_entities import (
    CertificationCreate,
    EducationCreate,
    ExperienceCreate,
    ProjectCreate,
    UserSkillCreate,
)


class ResumeVersionResponse(BaseModel):
    """Metadata for a stored resume file version in Cloudflare R2."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    resume_id: UUID
    version_number: int
    file_name: str
    mime_type: str
    file_size_bytes: int
    r2_object_key: str
    checksum_sha256: str | None
    parse_status: str
    created_at: datetime


class ExtractedResumeDataResponse(BaseModel):
    """Parsed resume extraction staged for human-in-the-loop review."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    resume_id: UUID
    resume_version_id: UUID | None
    extraction_status: str
    parser_engine: str
    raw_text: str | None
    extracted_json: dict[str, Any]
    review_status: str
    error_message: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ExtractedResumeReviewUpdate(BaseModel):
    """Allows users to edit/correct extracted resume JSON before confirming."""

    extracted_json: dict[str, Any]
    review_status: Literal["pending_review", "reviewed", "verified"] = "reviewed"


class ResumeConfirmRequest(BaseModel):
    """Imports reviewed/corrected parsed data into profile tables."""

    skills: list[UserSkillCreate] = Field(default_factory=list)
    education: list[EducationCreate] = Field(default_factory=list)
    projects: list[ProjectCreate] = Field(default_factory=list)
    experience: list[ExperienceCreate] = Field(default_factory=list)
    certifications: list[CertificationCreate] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    mark_verified: bool = False


class ResumeConfirmResponse(BaseModel):
    """Summary of records imported from a parsed resume."""

    resume_id: UUID
    review_status: str
    skills_imported: int
    education_imported: int
    projects_imported: int
    experience_imported: int
    certifications_imported: int
    achievements_imported: int


class ResumeResponse(BaseModel):
    """Active resume slot metadata, version history, and extraction status."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    slot_number: int
    title: str
    file_name: str | None
    mime_type: str | None
    file_size_bytes: int | None
    r2_object_key: str | None
    checksum_sha256: str | None
    is_active: bool
    is_primary: bool
    current_version: int
    parse_status: str
    created_at: datetime
    updated_at: datetime
    versions: list[ResumeVersionResponse] = Field(default_factory=list)
    extracted_data: ExtractedResumeDataResponse | None = None


class ResumeMetadataUpdate(BaseModel):
    """Update resume title or primary flag."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    is_primary: bool | None = None


class ResumePortfolioResponse(BaseModel):
    """User's 3-slot resume portfolio status."""

    resumes: list[ResumeResponse]
    active_count: int
    required_count: int = 3
    max_active_resumes: int = 3
    is_complete: bool


class ResumeDownloadUrlResponse(BaseModel):
    """Short-lived Cloudflare R2 presigned download link."""

    resume_id: UUID
    file_name: str
    download_url: str
    expires_in: int
