"""Candidate profile schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_optional_http_url(value: str | None) -> str | None:
    cleaned = _normalize_optional_str(value)
    if cleaned is None:
        return None
    lowered = cleaned.lower()
    if not (lowered.startswith("http://") or lowered.startswith("https://")):
        raise ValueError("URL must start with http:// or https://")
    return cleaned


def _clean_string_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in values:
        stripped = item.strip()
        if not stripped:
            continue
        key = stripped.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(stripped)
    return cleaned


class UserProfileUpdate(BaseModel):
    """Full replacement/update payload for user profile."""

    headline: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=200)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    summary: str | None = Field(default=None, max_length=5000)
    years_of_experience: int | None = Field(default=None, ge=0, le=70)
    skills: list[str] = Field(default_factory=list, max_length=100)
    work_authorization: str | None = Field(default=None, max_length=120)
    requires_sponsorship: bool = False

    # Phase 2 academic & verification fields
    university: str | None = Field(default=None, max_length=255)
    degree: str | None = Field(default=None, max_length=150)
    branch: str | None = Field(default=None, max_length=150)
    graduation_year: int | None = Field(default=None, ge=1950, le=2040)
    cgpa: Decimal | None = Field(default=None, ge=0, le=100)
    achievements: list[str] = Field(default_factory=list, max_length=100)
    is_verified: bool | None = None

    @field_validator(
        "headline",
        "phone",
        "location",
        "summary",
        "work_authorization",
        "university",
        "degree",
        "branch",
    )
    @classmethod
    def clean_optional_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("linkedin_url", "github_url", "portfolio_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)

    @field_validator("skills", "achievements")
    @classmethod
    def clean_lists(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value)


class UserProfilePatch(BaseModel):
    """Partial update payload for user profile."""

    headline: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=200)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    summary: str | None = Field(default=None, max_length=5000)
    years_of_experience: int | None = Field(default=None, ge=0, le=70)
    skills: list[str] | None = Field(default=None, max_length=100)
    work_authorization: str | None = Field(default=None, max_length=120)
    requires_sponsorship: bool | None = None

    # Phase 2 academic & verification fields
    university: str | None = Field(default=None, max_length=255)
    degree: str | None = Field(default=None, max_length=150)
    branch: str | None = Field(default=None, max_length=150)
    graduation_year: int | None = Field(default=None, ge=1950, le=2040)
    cgpa: Decimal | None = Field(default=None, ge=0, le=100)
    achievements: list[str] | None = Field(default=None, max_length=100)
    is_verified: bool | None = None

    @field_validator(
        "headline",
        "phone",
        "location",
        "summary",
        "work_authorization",
        "university",
        "degree",
        "branch",
    )
    @classmethod
    def clean_optional_strings(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @field_validator("linkedin_url", "github_url", "portfolio_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)

    @field_validator("skills", "achievements")
    @classmethod
    def clean_lists(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_string_list(value)


class ProfileVerifyRequest(BaseModel):
    """Explicit user confirmation toggling profile verification state."""

    is_verified: bool = True


class UserProfileResponse(BaseModel):
    """Serialized user profile response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    headline: str | None
    phone: str | None
    location: str | None
    linkedin_url: str | None
    github_url: str | None
    portfolio_url: str | None
    summary: str | None
    years_of_experience: int | None
    skills: list[str]
    work_authorization: str | None
    requires_sponsorship: bool
    university: str | None = None
    degree: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    cgpa: Decimal | None = None
    achievements: list[str] = Field(default_factory=list)
    is_verified: bool = False
    verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
