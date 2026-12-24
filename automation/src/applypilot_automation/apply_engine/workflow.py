"""End-to-end 14-step Playwright job application workflow supporting Assisted and Authorized Automatic modes."""

from typing import Any

from applypilot_automation.apply_engine.adapters import get_platform_adapter
from applypilot_automation.apply_engine.browser_manager import BrowserManager
from applypilot_automation.apply_engine.field_mapper import map_form_fields
from applypilot_automation.apply_engine.form_detector import detect_form_fields
from applypilot_automation.apply_engine.models import (
    ApplicationExecutionPayload,
    ApplicationExecutionResult,
    SafetyCheckResult,
    ScreenshotArtifact,
)
from applypilot_automation.apply_engine.platform_detector import detect_application_platform
from applypilot_automation.apply_engine.safety import inspect_page_safety
from applypilot_automation.apply_engine.screenshot_manager import capture_stage_screenshot
from applypilot_automation.apply_engine.submission_and_verifier import submit_and_verify
from applypilot_automation.apply_engine.validator import validate_filled_form


class ApplicationEngineWorkflow:
    """Orchestrates steps 3-14 of the Phase 8 application automation workflow with strict safety gates."""

    def __init__(self, *, browser_manager: BrowserManager | None = None) -> None:
        self._browser_manager = browser_manager

    def execute(self, payload: ApplicationExecutionPayload) -> ApplicationExecutionResult:
        audit: list[dict[str, Any]] = []
        screenshots: list[ScreenshotArtifact] = []

        def log_step(step_name: str, step_status: str, details: dict[str, Any] | None = None) -> None:
            audit.append({"step": step_name, "status": step_status, "details": details or {}})

        # Authorization guard for automatic mode
        if payload.mode == "automatic" and not payload.user_authorized_auto_submit:
            log_step("authorization_check", "BLOCKED", {"reason": "Automatic mode requires explicit user authorization."})
            return ApplicationExecutionResult(
                status="AWAITING_USER_APPROVAL",
                platform="unsupported",
                application_url=payload.application_url,
                final_url=payload.application_url,
                detected_fields=[],
                mapped_fields=[],
                unresolved_questions=[],
                validation_errors=["Explicit user authorization is required before automatic submission."],
                safety_check=SafetyCheckResult(is_blocked=False, block_type="none"),
                screenshots=[],
                submission_verified=False,
                confirmation_text=None,
                audit_events=audit,
            )

        bm = self._browser_manager or BrowserManager(headless=payload.headless)

        with bm.open_page() as page:
            # Step 3: Open the application page
            page.goto(payload.application_url, wait_until="domcontentloaded")
            log_step("open_page", "COMPLETED", {"url": page.url})

            # Safety check BEFORE touching form: never bypass CAPTCHA, OTP, login, or anti-bot gates
            safety = inspect_page_safety(page)
            if safety.is_blocked:
                shot = capture_stage_screenshot(
                    page,
                    screenshot_dir=payload.screenshot_dir,
                    user_id=payload.user_id,
                    run_id=payload.run_id,
                    stage="blocked_safety",
                )
                screenshots.append(shot)
                log_step("safety_check", "BLOCKED", {"block_type": safety.block_type, "details": safety.details})
                return ApplicationExecutionResult(
                    status="BLOCKED_SAFETY",
                    platform=detect_application_platform(page, page.url),
                    application_url=payload.application_url,
                    final_url=page.url,
                    detected_fields=[],
                    mapped_fields=[],
                    unresolved_questions=[],
                    validation_errors=[safety.details or "Blocked by safety protection."],
                    safety_check=safety,
                    screenshots=screenshots,
                    submission_verified=False,
                    confirmation_text=None,
                    audit_events=audit,
                )

            # Step 4: Detect application platform
            platform = detect_application_platform(page, page.url)
            adapter = get_platform_adapter(platform)
            log_step("platform_detection", "COMPLETED" if adapter else "UNSUPPORTED", {"platform": platform})
            if adapter is None:
                shot = capture_stage_screenshot(
                    page,
                    screenshot_dir=payload.screenshot_dir,
                    user_id=payload.user_id,
                    run_id=payload.run_id,
                    stage="unsupported_platform",
                )
                screenshots.append(shot)
                return ApplicationExecutionResult(
                    status="FAILED",
                    platform=platform,
                    application_url=payload.application_url,
                    final_url=page.url,
                    detected_fields=[],
                    mapped_fields=[],
                    unresolved_questions=[],
                    validation_errors=["Unsupported application form platform (no <form> found)."],
                    safety_check=safety,
                    screenshots=screenshots,
                    submission_verified=False,
                    confirmation_text=None,
                    audit_events=audit,
                )

            # Step 5: Identify form fields
            detected_fields = detect_form_fields(page)
            log_step("form_detection", "COMPLETED", {"field_count": len(detected_fields)})

            # Steps 6 & 7: Map fields strictly to verified profile & approved RAG answers
            mappings, unresolved = map_form_fields(
                fields=detected_fields,
                verified_profile=payload.verified_profile,
                approved_rag_answers=payload.approved_rag_answers,
                has_resume_file=bool(payload.resume_file_path),
                resume_file_name=payload.resume_file_name,
            )
            log_step(
                "field_mapping",
                "COMPLETED" if not unresolved else "NEEDS_HUMAN_INPUT",
                {"mapped_count": sum(1 for m in mappings if m.mapped_value is not None), "unresolved_count": len(unresolved)},
            )

            # Steps 8 & 9: Fill supported fields & upload recommended resume
            fill_errors = adapter.fill_form(
                page,
                mappings=mappings,
                resume_file_path=payload.resume_file_path,
            )
            log_step("fill_and_upload", "COMPLETED" if not fill_errors else "FAILED", {"errors": fill_errors})

            # Step 10: Validate completed form
            val_errors = fill_errors + validate_filled_form(
                page,
                fields=detected_fields,
                mappings=mappings,
            )
            log_step("validation", "COMPLETED" if not val_errors else "FAILED", {"errors": val_errors})

            # Step 11: Capture pre-submit screenshot for audit / review screen
            pre_shot = capture_stage_screenshot(
                page,
                screenshot_dir=payload.screenshot_dir,
                user_id=payload.user_id,
                run_id=payload.run_id,
                stage="pre_submit",
            )
            screenshots.append(pre_shot)
            log_step("screenshot_pre_submit", "COMPLETED", {"path": pre_shot.file_path})

            # Stop when ANY unknown or sensitive question appears (in BOTH assisted & automatic modes)
            if unresolved:
                return ApplicationExecutionResult(
                    status="NEEDS_HUMAN_INPUT",
                    platform=platform,
                    application_url=payload.application_url,
                    final_url=page.url,
                    detected_fields=detected_fields,
                    mapped_fields=mappings,
                    unresolved_questions=unresolved,
                    validation_errors=val_errors,
                    safety_check=safety,
                    screenshots=screenshots,
                    submission_verified=False,
                    confirmation_text=None,
                    audit_events=audit,
                )

            if val_errors:
                return ApplicationExecutionResult(
                    status="VALIDATION_FAILED",
                    platform=platform,
                    application_url=payload.application_url,
                    final_url=page.url,
                    detected_fields=detected_fields,
                    mapped_fields=mappings,
                    unresolved_questions=[],
                    validation_errors=val_errors,
                    safety_check=safety,
                    screenshots=screenshots,
                    submission_verified=False,
                    confirmation_text=None,
                    audit_events=audit,
                )

            # Step 12: Assisted mode stops here for user approval unless explicit approval was granted
            should_submit = (
                (payload.mode == "assisted" and payload.explicit_approval_granted)
                or (payload.mode == "automatic" and payload.user_authorized_auto_submit)
            )
            if not should_submit:
                log_step("await_user_approval", "PAUSED", {"mode": payload.mode})
                return ApplicationExecutionResult(
                    status="AWAITING_USER_APPROVAL",
                    platform=platform,
                    application_url=payload.application_url,
                    final_url=page.url,
                    detected_fields=detected_fields,
                    mapped_fields=mappings,
                    unresolved_questions=[],
                    validation_errors=[],
                    safety_check=safety,
                    screenshots=screenshots,
                    submission_verified=False,
                    confirmation_text=None,
                    audit_events=audit,
                )

            # Step 13 & 14: Submit only when authorized and verify result
            submitted_ok, verified_ok, conf_text, submit_errs = submit_and_verify(
                page,
                adapter=adapter,
            )
            post_safety = inspect_page_safety(page)
            if post_safety.is_blocked:
                shot = capture_stage_screenshot(
                    page,
                    screenshot_dir=payload.screenshot_dir,
                    user_id=payload.user_id,
                    run_id=payload.run_id,
                    stage="blocked_safety",
                )
                screenshots.append(shot)
                log_step("post_submit_safety", "BLOCKED", {"block_type": post_safety.block_type})
                return ApplicationExecutionResult(
                    status="BLOCKED_SAFETY",
                    platform=platform,
                    application_url=payload.application_url,
                    final_url=page.url,
                    detected_fields=detected_fields,
                    mapped_fields=mappings,
                    unresolved_questions=[],
                    validation_errors=[post_safety.details or "Post-submit verification blocked."],
                    safety_check=post_safety,
                    screenshots=screenshots,
                    submission_verified=False,
                    confirmation_text=None,
                    audit_events=audit,
                )

            post_shot = capture_stage_screenshot(
                page,
                screenshot_dir=payload.screenshot_dir,
                user_id=payload.user_id,
                run_id=payload.run_id,
                stage="post_submit" if verified_ok else "validation_error",
            )
            screenshots.append(post_shot)

            if not submitted_ok:
                log_step("submit_and_verify", "VALIDATION_FAILED", {"errors": submit_errs})
                return ApplicationExecutionResult(
                    status="VALIDATION_FAILED",
                    platform=platform,
                    application_url=payload.application_url,
                    final_url=page.url,
                    detected_fields=detected_fields,
                    mapped_fields=mappings,
                    unresolved_questions=[],
                    validation_errors=submit_errs,
                    safety_check=post_safety,
                    screenshots=screenshots,
                    submission_verified=False,
                    confirmation_text=None,
                    audit_events=audit,
                )

            final_status = "VERIFIED" if verified_ok else "SUBMISSION_UNKNOWN"
            log_step("submit_and_verify", final_status, {"confirmation_text": conf_text, "errors": submit_errs})
            return ApplicationExecutionResult(
                status=final_status,
                platform=platform,
                application_url=payload.application_url,
                final_url=page.url,
                detected_fields=detected_fields,
                mapped_fields=mappings,
                unresolved_questions=[],
                validation_errors=submit_errs,
                safety_check=post_safety,
                screenshots=screenshots,
                submission_verified=verified_ok,
                confirmation_text=conf_text,
                audit_events=audit,
            )
