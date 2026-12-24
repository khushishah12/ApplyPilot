"""Playwright resume file upload helper with post-upload verification."""

from pathlib import Path

from playwright.sync_api import Page


def upload_resume_to_field(page: Page, *, selector: str, file_path: str) -> tuple[bool, str | None]:
    """Attach a local PDF/DOCX resume file to a form `<input type='file'>` element."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return False, f"Resume file not found on disk: {file_path}"

    locator = page.locator(selector).first
    if locator.count() == 0:
        return False, f"Resume file input selector not found: {selector}"

    locator.set_input_files(str(path))
    attached = locator.evaluate("el => el.files && el.files.length > 0 ? el.files[0].name : ''")
    if not attached:
        return False, "File input did not register the attached resume."
    return True, None
