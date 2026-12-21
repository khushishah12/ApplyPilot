"""Typed contracts and exceptions for job discovery connectors and pipelines."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


class SourceError(RuntimeError):
    """Base exception for job discovery source errors."""


class TemporarySourceError(SourceError):
    """Transient network/5xx/rate-limit error eligible for Celery retry."""


class PermanentSourceError(SourceError):
    """Configuration or 404/410 error that should not be retried blindly."""


class ConnectorBlockedError(PermanentSourceError):
    """Raised when robots.txt, auth, CAPTCHA, or anti-bot gate disallows access."""


@dataclass(frozen=True)
class RawJobListing:
    """Raw normalized job record emitted by a source connector."""

    source_identifier: str
    source_platform: str
    title: str
    company_name: str
    description_raw: str
    original_job_url: str
    direct_apply_url: str | None = None
    location: str | None = None
    work_mode_hint: str | None = None
    employment_type_hint: str | None = None
    posting_date: datetime | None = None
    deadline: datetime | None = None
    compensation_min: int | None = None
    compensation_max: int | None = None
    compensation_currency: str | None = None
    compensation_period: str | None = None
    departments: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ConnectorFetchResult:
    """Result returned by a connector fetch, supporting 304/unchanged skipping."""

    listings: list[RawJobListing]
    unchanged: bool = False
    etag: str | None = None
    last_modified: str | None = None
    content_hash: str | None = None


@dataclass(frozen=True)
class ExtractedJobFields:
    """Clean structured fields extracted from a raw job listing."""

    title: str
    normalized_title: str
    company_name: str
    normalized_company: str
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
    canonical_url: str | None
    original_job_url: str
    direct_apply_url: str | None
    content_fingerprint: str
    metadata: dict[str, Any] = field(default_factory=dict)
