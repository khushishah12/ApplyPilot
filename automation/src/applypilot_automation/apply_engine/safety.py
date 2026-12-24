"""Strict safety guardrail checks: never bypass CAPTCHA, OTP, login verification, or anti-bot gates."""

from playwright.sync_api import Page

from applypilot_automation.apply_engine.models import SafetyCheckResult

_CAPTCHA_SELECTORS = (
    ".g-recaptcha",
    ".h-captcha",
    ".cf-turnstile",
    "[data-sitekey]",
    "iframe[src*='recaptcha']",
    "iframe[src*='hcaptcha']",
    "iframe[src*='turnstile']",
    "#captcha-challenge",
    "[data-captcha='true']",
)

_OTP_KEYWORDS = (
    "one-time password",
    "verification code",
    "enter otp",
    "enter the code",
    "two-factor",
    "2fa code",
    "authenticator app",
)

_LOGIN_WALL_KEYWORDS = (
    "sign in to apply",
    "log in to continue",
    "login required",
    "please sign in to submit",
)

_ANTIBOT_KEYWORDS = (
    "verify you are human",
    "are you a robot",
    "checking your browser before accessing",
    "attention required! | cloudflare",
    "access denied",
)


def inspect_page_safety(page: Page) -> SafetyCheckResult:
    """Detect CAPTCHA, OTP/2FA, login gates, or anti-bot challenges; halt immediately if present."""
    for sel in _CAPTCHA_SELECTORS:
        try:
            loc = page.locator(sel)
            if loc.count() > 0:
                return SafetyCheckResult(
                    is_blocked=True,
                    block_type="captcha",
                    details=f"CAPTCHA element detected ({sel}). Automation halted for human completion.",
                )
        except Exception:
            continue

    try:
        body_text = (page.inner_text("body") or "").lower()
    except Exception:
        body_text = ""

    for kw in _CAPTCHA_SELECTORS:
        if "captcha" in body_text and ("verify" in body_text or "challenge" in body_text or "robot" in body_text):
            return SafetyCheckResult(
                is_blocked=True,
                block_type="captcha",
                details="CAPTCHA verification prompt detected on page. Automation halted.",
            )

    for kw in _OTP_KEYWORDS:
        if kw in body_text:
            return SafetyCheckResult(
                is_blocked=True,
                block_type="otp",
                details=f"OTP / verification code gate detected ('{kw}'). Human intervention required.",
            )

    # Login gate check: password field present WITHOUT a job application form or explicit sign-in prompt
    has_password = page.locator("input[type='password']").count() > 0
    if has_password or any(kw in body_text for kw in _LOGIN_WALL_KEYWORDS):
        return SafetyCheckResult(
            is_blocked=True,
            block_type="login_required",
            details="Login or authentication wall detected. User must sign in manually.",
        )

    for kw in _ANTIBOT_KEYWORDS:
        if kw in body_text:
            return SafetyCheckResult(
                is_blocked=True,
                block_type="antibot",
                details=f"Anti-bot protection challenge detected ('{kw}'). Automation halted.",
            )

    return SafetyCheckResult(is_blocked=False, block_type="none", details=None)
