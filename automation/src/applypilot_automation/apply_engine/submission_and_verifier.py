"""Safe submission execution and post-submit confirmation verification."""

from playwright.sync_api import Page

from applypilot_automation.apply_engine.adapters import BaseApplicationAdapter

_CONFIRMATION_KEYWORDS = (
    "application submitted",
    "thank you for applying",
    "thanks for applying",
    "we have received your application",
    "application received",
    "successfully submitted",
)


def submit_and_verify(
    page: Page,
    *,
    adapter: BaseApplicationAdapter,
) -> tuple[bool, bool, str | None, list[str]]:
    """Submit form once and verify confirmation without blind retries on ambiguous state.

    Returns `(submitted_cleanly, verified_confirmed, confirmation_text, error_messages)`.
    """
    adapter.submit(page)
    page.wait_for_timeout(150)

    # Check if submission triggered server/client validation errors
    errs: list[str] = page.evaluate(
        """() => {
            const nodes = Array.from(document.querySelectorAll('.field-error, .error-message, [data-validation-error="true"], .invalid-feedback'));
            return nodes.map(n => (n.innerText || '').trim()).filter(Boolean);
        }"""
    )
    if errs:
        return False, False, None, errs

    body_text = (page.inner_text("body") or "").strip()
    lowered = body_text.lower()
    if any(kw in lowered for kw in _CONFIRMATION_KEYWORDS) or page.locator(
        "[data-application-confirmed='true'], .confirmation-banner, .application-confirmation"
    ).count() > 0:
        first_line = next((line.strip() for line in body_text.splitlines() if line.strip()), "Application confirmed.")
        return True, True, first_line[:300], []

    # Ambiguous post-submit state -> NEVER blindly retry
    return (
        True,
        False,
        None,
        ["Submission executed, but confirmation banner was not detected. Do not retry automatically; verify manually."],
    )
