"""Pydantic schemas for autonomous job discovery sources, jobs, scans, and matches."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

JobPlatform = Literal["greenhouse", "lever", "public_api", "rss_feed", "career_page", "mock"]
JobLifecycleStatus = Literal["DISCOVERED", "ACTIVE", "UPDATED", "EXPIRED", "CLOSED", "REMOVED"]


class JobSourceCreate(BaseModel):
    """Register a permitted job discovery source."""

    name: str = Field(min_length=1, max_length=200)
    platform: JobPlatform
    board_identifier: str | None = Field(default=None, max_length=255)
    base_url: str = Field(min_length=1, max_length=1000)
    is_enabled: bool = True
    respect_robots_txt: bool = True
    rate_limit_rpm: int = Field(default=30, ge=1, le=300)
    scan_frequency_minutes: int = Field(default=1440, ge=15, le=10080)
    config_json: dict[str, Any] = Field(default_factory=dict)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        cleaned = value.strip()
        lowered = cleaned.lower()
        if not (lowered.startswith("http://") or lowered.startswith("https://") or lowered.startswith("mock://")):
            raise ValueError("Source base_url must start with http://, https://, or mock://")
        return cleaned


class JobSourceUpdate(BaseModel):
    """Update scan frequency, enabled state, or config for a discovery source."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_enabled: bool | None = None
    respect_robots_txt: bool | None = None
    rate_limit_rpm: int | None = Field(default=None, ge=1, le=300)
    scan_frequency_minutes: int | None = Field(default=None, ge=15, le=10080)
    config_json: dict[str, Any] | None = None


class JobSourceResponse(BaseModel):
    """Serialized job source with health monitoring telemetry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    platform: str
    board_identifier: str | None
    base_url: str
    is_enabled: bool
    respect_robots_txt: bool
    rate_limit_rpm: int
    scan_frequency_minutes: int
    health_status: str
    consecutive_failures: int
    last_scanned_at: datetime | None
    next_scan_at: datetime | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class JobSourceRecordResponse(BaseModel):
    """Source sighting attached to a canonical discovered job."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_source_id: UUID
    source_platform: str
    source_identifier: str
    original_job_url: str
    direct_apply_url: str | None
    last_seen_at: datetime
    is_present_in_last_scan: bool


class JobStatusHistoryResponse(BaseModel):
    """Lifecycle status transition entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    previous_status: str | None
    new_status: str
    reason: str | None
    changed_at: datetime


class DiscoveredJobResponse(BaseModel):
    """Canonical job opportunity card for the discovery feed."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    company_name: str
    description: str
    location: str | None
    work_mode: str
    employment_type: str
    role_category: str | None
    required_skills: list[str]
    preferred_skills: list[str]
    education_requirements: list[str]
    graduation_year_min: int | None
    graduation_year_max: int | None
    min_cgpa: Decimal | None
    min_experience_years: int | None
    max_experience_years: int | None
    internship_duration_months: int | None
    compensation_min: int | None
    compensation_max: int | None
    compensation_currency: str | None
    compensation_period: str | None
    posting_date: datetime | None
    deadline: datetime | None
    original_job_url: str
    direct_apply_url: str | None
    primary_source_platform: str
    source_identifier: str | None
    status: str
    first_discovered_at: datetime
    last_seen_at: datetime

    # Personalized match metadata populated when user context is present
    discovery_reason: str | None = None
    matched_criteria: dict[str, Any] | None = None
    is_saved: bool = False
    is_dismissed: bool = False


class DiscoveredJobDetailResponse(DiscoveredJobResponse):
    """Detailed job view including source records and lifecycle history."""

    source_records: list[JobSourceRecordResponse] = Field(default_factory=list)
    status_history: list[JobStatusHistoryResponse] = Field(default_factory=list)


class JobListResponse(BaseModel):
    """Paginated job discovery response."""

    items: list[DiscoveredJobResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class JobScanRunResponse(BaseModel):
    """Scan execution history record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_source_id: UUID | None
    user_id: UUID | None
    trigger_type: str
    status: str
    celery_task_id: str | None
    jobs_fetched: int
    jobs_created: int
    jobs_updated: int
    jobs_deduplicated: int
    jobs_expired_or_closed: int
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


class ManualScanRequest(BaseModel):
    """Optional parameters for triggering a manual autonomous discovery scan."""

    source_id: UUID | None = None
    use_async_worker: bool = False


class ManualScanResponse(BaseModel):
    """Outcome of a manual discovery scan trigger."""

    mode: Literal["celery_queued", "direct_sync"]
    celery_task_id: str | None = None
    sources_scanned: int = 0
    jobs_created: int = 0
    jobs_updated: int = 0
    jobs_deduplicated: int = 0
    jobs_expired_or_closed: int = 0
    personalized_matches: int = 0
    scan_runs: list[JobScanRunResponse] = Field(default_factory=list)
