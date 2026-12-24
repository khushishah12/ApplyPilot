"""Typed models for the Phase 8 Playwright automated job application engine."""

from dataclasses import dataclass, field
from typing import Any, Literal

ApplicationMode = Literal["assisted", "automatic"]
SupportedPlatform = Literal["greenhouse", "lever", "generic_html", "unsupported"]
BlockType = Literal["none", "captcha", "otp", "login_required", "antibot"]
WorkflowStatus = Literal[
    "AWAITING_USER_APPROVAL",
    "NEEDS_HUMAN_INPUT",
    "BLOCKED_SAFETY",
    "VALIDATION_FAILED",
    "SUBMISSION_UNKNOWN",
    "SUBMITTED",
    "VERIFIED",
    "FAILED",
    "CANCELLED",
]


@dataclass(frozen=True)
class DetectedFormField:
    """Single input, select, textarea, checkbox, radio, or file element discovered on a form."""

    field_id: str
    name: str
    label: str
    field_type: str  # text | email | tel | url | number | select | checkbox | radio | textarea | file
    required: bool
    selector: str
    placeholder: str = ""
    options: list[str] = field(default_factory=list)
    is_sensitive: bool = False


@dataclass(frozen=True)
class FieldMappingResult:
    """Result of mapping a DetectedFormField to verified user data or approved RAG answers."""

    field_id: str
    label: str
    field_type: str
    selector: str
    required: bool
    mapped_value: str | bool | None
    source_kind: str  # verified_profile | approved_rag | resume_file | consent_verified | sensitive_blocked | missing
    reason: str


@dataclass(frozen=True)
class SafetyCheckResult:
    """Result of inspecting the page for CAPTCHA, OTP, login walls, or anti-bot protections."""

    is_blocked: bool
    block_type: BlockType
    details: str | None = None


@dataclass(frozen=True)
class ScreenshotArtifact:
    """Captured screenshot file metadata (stored on disk/artifact storage, never inside Neon)."""

    stage: str  # pre_submit | post_submit | blocked_safety | validation_error
    file_path: str
    page_url: str


@dataclass(frozen=True)
class ApplicationExecutionPayload:
    """Inputs required to execute an Assisted or Authorized Automatic application workflow."""

    run_id: str
    user_id: str
    job_title: str
    company_name: str
    application_url: str
    mode: ApplicationMode
    user_authorized_auto_submit: bool
    explicit_approval_granted: bool
    verified_profile: dict[str, Any]
    approved_rag_answers: dict[str, str]
    resume_file_path: str | None = None
    resume_file_name: str | None = None
    screenshot_dir: str = "artifacts/application_screenshots"
    headless: bool = True


@dataclass(frozen=True)
class ApplicationExecutionResult:
    """End-to-end outcome and audit trail returned by ApplicationEngineWorkflow."""

    status: WorkflowStatus
    platform: SupportedPlatform
    application_url: str
    final_url: str
    detected_fields: list[DetectedFormField]
    mapped_fields: list[FieldMappingResult]
    unresolved_questions: list[dict[str, Any]]
    validation_errors: list[str]
    safety_check: SafetyCheckResult
    screenshots: list[ScreenshotArtifact]
    submission_verified: bool
    confirmation_text: str | None
    audit_events: list[dict[str, Any]]
