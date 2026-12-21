"""Application preferences schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.profile import _clean_string_list, _normalize_optional_str

RemotePreference = Literal["remote", "hybrid", "onsite", "any"]


class ApplicationPreferenceUpdate(BaseModel):
    """Full replacement/update payload for application preferences."""

    target_roles: list[str] = Field(default_factory=list, max_length=50)
    preferred_locations: list[str] = Field(default_factory=list, max_length=50)
    remote_preference: RemotePreference = "hybrid"
    employment_types: list[str] = Field(default_factory=lambda: ["full_time"], max_length=10)
    min_salary: int | None = Field(default=None, ge=0, le=10_000_000)
    expected_stipend: int | None = Field(default=None, ge=0, le=10_000_000)
    salary_currency: str = Field(default="USD", min_length=3, max_length=10)
    internship_availability: str | None = Field(default=None, max_length=120)
    internship_duration_months: int | None = Field(default=None, ge=1, le=36)
    experience_levels: list[str] = Field(default_factory=list, max_length=20)
    excluded_companies: list[str] = Field(default_factory=list, max_length=100)
    auto_apply_enabled: bool = False
    daily_application_limit: int = Field(default=10, ge=1, le=200)
    match_threshold: int = Field(default=75, ge=0, le=100)

    @field_validator(
        "target_roles",
        "preferred_locations",
        "employment_types",
        "experience_levels",
        "excluded_companies",
    )
    @classmethod
    def clean_lists(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value)

    @field_validator("salary_currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("internship_availability")
    @classmethod
    def clean_internship_availability(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)


class ApplicationPreferencePatch(BaseModel):
    """Partial update payload for application preferences."""

    target_roles: list[str] | None = Field(default=None, max_length=50)
    preferred_locations: list[str] | None = Field(default=None, max_length=50)
    remote_preference: RemotePreference | None = None
    employment_types: list[str] | None = Field(default=None, max_length=10)
    min_salary: int | None = Field(default=None, ge=0, le=10_000_000)
    expected_stipend: int | None = Field(default=None, ge=0, le=10_000_000)
    salary_currency: str | None = Field(default=None, min_length=3, max_length=10)
    internship_availability: str | None = Field(default=None, max_length=120)
    internship_duration_months: int | None = Field(default=None, ge=1, le=36)
    experience_levels: list[str] | None = Field(default=None, max_length=20)
    excluded_companies: list[str] | None = Field(default=None, max_length=100)
    auto_apply_enabled: bool | None = None
    daily_application_limit: int | None = Field(default=None, ge=1, le=200)
    match_threshold: int | None = Field(default=None, ge=0, le=100)

    @field_validator(
        "target_roles",
        "preferred_locations",
        "employment_types",
        "experience_levels",
        "excluded_companies",
    )
    @classmethod
    def clean_lists(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_string_list(value)

    @field_validator("salary_currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().upper()

    @field_validator("internship_availability")
    @classmethod
    def clean_internship_availability(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)


class ApplicationPreferenceResponse(BaseModel):
    """Serialized application preferences response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    target_roles: list[str]
    preferred_locations: list[str]
    remote_preference: str
    employment_types: list[str]
    min_salary: int | None
    expected_stipend: int | None = None
    salary_currency: str
    internship_availability: str | None = None
    internship_duration_months: int | None = None
    experience_levels: list[str]
    excluded_companies: list[str]
    auto_apply_enabled: bool
    daily_application_limit: int
    match_threshold: int
    created_at: datetime
    updated_at: datetime
