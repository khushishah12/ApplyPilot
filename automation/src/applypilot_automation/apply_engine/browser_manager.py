"""Playwright browser lifecycle manager (no anti-bot evasion or stealth spoofing)."""

from contextlib import contextmanager
from typing import Iterator

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright


class BrowserManager:
    """Manages an isolated Chromium browser context for deterministic form automation."""

    def __init__(self, *, headless: bool = True, timeout_ms: int = 15000) -> None:
        self.headless = headless
        self.timeout_ms = timeout_ms

    @contextmanager
    def open_page(self) -> Iterator[Page]:
        """Launch Chromium, open an isolated context/page, and guarantee cleanup."""
        with sync_playwright() as p:
            browser: Browser = p.chromium.launch(headless=self.headless)
            context: BrowserContext = browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent="ApplyPilotApplicationAssistant/0.8 (+https://applypilot.ai)",
            )
            page: Page = context.new_page()
            page.set_default_timeout(self.timeout_ms)
            try:
                yield page
            finally:
                context.close()
                browser.close()
