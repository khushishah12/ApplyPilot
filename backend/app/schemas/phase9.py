"""Pydantic schemas for Phase 9 Application Tracker, Notifications, Gmail OAuth, and Monitoring."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class TrackerScreenshotEvidence(BaseModel):
    id: UUID
    stage: str
    r2_object_key: str | None
    file_path: str
    page_url: str
    captured_at: datetime


class ApplicationTrackerItem(BaseModel):
    application_id: UUID
    discovered_job_id: UUID | None
    canonical_job_key: str | None
    company_name: str
    job_title: str
    status: str
    original_job_url: str | None
    direct_apply_url: str | None
    resume_id: UUID | None
    resume_title: str | None
    discovered_at: datetime | None
    applied_at: datetime | None
    last_completed_step: str | None
    failure_reason: str | None
    latest_run_id: UUID | None
    platform_detected: str | None
    unresolved_questions: list[dict[str, Any]]
    safety_block_reason: str | None
    confirmation_text: str | None
    screenshots: list[TrackerScreenshotEvidence]


class ApplicationTrackerResponse(BaseModel):
    items: list[ApplicationTrackerItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    status_counts: dict[str, int]


class ResolveUnknownRequest(BaseModel):
    resolution: Literal["APPLIED", "FAILED"]
    notes: str | None = None


class GmailStatusResponse(BaseModel):
    connected: bool
    account_email: str | None
    scopes: list[str]
    oauth_configured: bool


class NotificationLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID | None
    application_run_id: UUID | None
    event_type: str
    recipient_email: str
    subject: str
    body_text: str
    channel: str
    delivery_status: str
    gmail_message_id: str | None
    error_message: str | None
    sent_at: datetime | None
    created_at: datetime


class WorkerHeartbeatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    worker_name: str
    task_name: str
    status: str
    processed_count: int
    failure_count: int
    last_error: str | None
    last_heartbeat_at: datetime


class MonitoringEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category: str
    severity: str
    component: str
    message: str
    latency_ms: int | None
    occurred_at: datetime


class MonitoringOverviewResponse(BaseModel):
    api_error_count: int
    ml_inference_count: int
    automation_failure_count: int
    discovery_sources_total: int
    discovery_sources_healthy: int
    active_recommendation_model: str | None
    workers: list[WorkerHeartbeatResponse]
    recent_events: list[MonitoringEventResponse]
