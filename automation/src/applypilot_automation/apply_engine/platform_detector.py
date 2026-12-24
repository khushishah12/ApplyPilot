"""ATS platform detection (Greenhouse, Lever, compatible generic HTML forms)."""

from urllib.parse import urlparse

from playwright.sync_api import Page

from applypilot_automation.apply_engine.models import SupportedPlatform


def detect_application_platform(page: Page, url: str) -> SupportedPlatform:
    """Identify supported ATS platform from URL patterns and live DOM markers."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()

    if "greenhouse.io" in host or "/greenhouse" in path or page.locator("#application_form, form[data-platform='greenhouse']").count() > 0:
        return "greenhouse"

    if "lever.co" in host or "/lever" in path or page.locator("form.application-form, form[data-platform='lever']").count() > 0:
        return "lever"

    if page.locator("form").count() > 0:
        return "generic_html"

    return "unsupported"
