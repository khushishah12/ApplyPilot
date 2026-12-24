"""Modular ATS adapters for Greenhouse, Lever, and compatible generic HTML application forms."""

from abc import ABC, abstractmethod
from typing import Iterable

from playwright.sync_api import Page

from applypilot_automation.apply_engine.models import FieldMappingResult, SupportedPlatform
from applypilot_automation.apply_engine.resume_uploader import upload_resume_to_field


class BaseApplicationAdapter(ABC):
    """Modular base class for ATS-specific form filling, submission, and verification."""

    platform_name: SupportedPlatform

    @abstractmethod
    def submit_selector(self) -> str:
        """Primary CSS selector for the form's submit button."""

    def fill_form(
        self,
        page: Page,
        *,
        mappings: Iterable[FieldMappingResult],
        resume_file_path: str | None,
    ) -> list[str]:
        """Fill mapped form fields and attach resume; returns any fill/upload errors."""
        errors: list[str] = []
        for mapping in mappings:
            if mapping.mapped_value is None:
                continue

            if mapping.field_type == "file":
                if not resume_file_path:
                    errors.append("Resume file path is required for upload.")
                    continue
                ok, err = upload_resume_to_field(
                    page,
                    selector=mapping.selector,
                    file_path=resume_file_path,
                )
                if not ok and err:
                    errors.append(err)
                continue

            loc = page.locator(mapping.selector).first
            if loc.count() == 0:
                if mapping.required:
                    errors.append(f"Form element not found for '{mapping.label}'.")
                continue

            if mapping.field_type == "checkbox":
                want = bool(mapping.mapped_value)
                if want:
                    loc.check()
                else:
                    loc.uncheck()
            elif mapping.field_type == "select":
                loc.select_option(str(mapping.mapped_value))
            elif mapping.field_type == "radio":
                radios = page.locator(mapping.selector)
                val_str = str(mapping.mapped_value).lower()
                matched = False
                for idx in range(radios.count()):
                    r = radios.nth(idx)
                    rv = (r.get_attribute("value") or "").lower()
                    if rv == val_str or val_str in rv:
                        r.check()
                        matched = True
                        break
                if not matched and mapping.required:
                    errors.append(f"Could not match radio option '{mapping.mapped_value}' for '{mapping.label}'.")
            else:
                loc.fill(str(mapping.mapped_value))

        return errors

    def submit(self, page: Page) -> None:
        """Click the platform submit button."""
        for sel in (self.submit_selector(), "button[type='submit']", "input[type='submit']"):
            loc = page.locator(sel).first
            if loc.count() > 0:
                loc.click()
                page.wait_for_load_state("domcontentloaded")
                return
        raise RuntimeError(f"Submit button not found for platform {self.platform_name}.")


class GreenhouseAdapter(BaseApplicationAdapter):
    platform_name: SupportedPlatform = "greenhouse"

    def submit_selector(self) -> str:
        return "#submit_app, button[type='submit']"


class LeverAdapter(BaseApplicationAdapter):
    platform_name: SupportedPlatform = "lever"

    def submit_selector(self) -> str:
        return ".application-submit, button[type='submit']"


class GenericHtmlAdapter(BaseApplicationAdapter):
    platform_name: SupportedPlatform = "generic_html"

    def submit_selector(self) -> str:
        return "button[type='submit'], input[type='submit']"


def get_platform_adapter(platform: SupportedPlatform) -> BaseApplicationAdapter | None:
    """Resolve modular adapter for a detected platform; returns None if unsupported."""
    if platform == "greenhouse":
        return GreenhouseAdapter()
    if platform == "lever":
        return LeverAdapter()
    if platform == "generic_html":
        return GenericHtmlAdapter()
    return None
