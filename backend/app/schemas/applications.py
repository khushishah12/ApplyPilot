"""Pydantic schemas for Phase 8 automated job application engine."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PrepareApplicationRequest(BaseModel):
    discovered_job_id: UUID
    resume_id: UUID | None = None
    mode: Literal["assisted", "automatic"] = "assisted"
    authorize_auto_submit: bool = False


class ApproveSubmitRequest(BaseModel):
    confirmed_approval: bool = True


class ApplicationScreenshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    stage: str
    r2_object_key: str | None = None
    file_path: str
    page_url: str
    captured_at: datetime


class ApplicationAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    step_name: str
    step_status: str
    details: dict[str, Any]
    logged_at: datetime


class ApplicationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID | None
    discovered_job_id: UUID
    resume_id: UUID | None
    mode: str
    platform_detected: str
    application_url: str
    final_url: str | None
    status: str
    is_authorized: bool
    user_approved_submission: bool
    approved_at: datetime | None
    safety_block_type: str | None
    safety_block_reason: str | None
    detected_fields: list[dict[str, Any]]
    field_mappings: list[dict[str, Any]]
    unresolved_questions: list[dict[str, Any]]
    validation_errors: list[str]
    submission_verified: bool
    submission_confirmation_text: str | None
    submitted_at: datetime | None
    verified_at: datetime | None
    created_at: datetime
    screenshots: list[ApplicationScreenshotResponse]
    audit_logs: list[ApplicationAuditLogResponse]
