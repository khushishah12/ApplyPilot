"""Screenshot capture manager storing artifacts on disk (never inside Neon DB)."""

from pathlib import Path

from playwright.sync_api import Page

from applypilot_automation.apply_engine.models import ScreenshotArtifact


def capture_stage_screenshot(
    page: Page,
    *,
    screenshot_dir: str | Path,
    user_id: str,
    run_id: str,
    stage: str,
) -> ScreenshotArtifact:
    """Save a full-page PNG screenshot for audit review and verification."""
    target_dir = Path(screenshot_dir) / str(user_id) / str(run_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    file_path = target_dir / f"{stage}.png"
    page.screenshot(path=str(file_path), full_page=True)
    return ScreenshotArtifact(
        stage=stage,
        file_path=str(file_path),
        page_url=page.url,
    )
