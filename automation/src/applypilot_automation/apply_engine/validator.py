"""Pre-submission form validation (required fields, email/URL format, HTML5 checkValidity)."""

from typing import Any

from playwright.sync_api import Page

from applypilot_automation.apply_engine.models import DetectedFormField, FieldMappingResult


def validate_filled_form(
    page: Page,
    *,
    fields: list[DetectedFormField],
    mappings: list[FieldMappingResult],
) -> list[str]:
    """Verify all required fields are populated and pass HTML5 constraint validation."""
    errors: list[str] = []
    mapping_by_id = {m.field_id: m for m in mappings}

    for field in fields:
        m = mapping_by_id.get(field.field_id)
        if not field.required:
            continue
        if m is None or m.mapped_value is None or m.mapped_value == "":
            errors.append(f"Required field '{field.label or field.field_id}' is missing a verified value.")
            continue
        if field.field_type == "checkbox" and m.mapped_value is False:
            errors.append(f"Required checkbox '{field.label or field.field_id}' is unchecked.")

    dom_errors: list[str] = page.evaluate(
        """() => {
            const form = document.querySelector('form');
            if (!form) return ['No form found on page'];
            const errs = [];
            for (const el of form.querySelectorAll('input, textarea, select')) {
                if (!el.checkValidity()) {
                    const name = el.name || el.id || el.type;
                    errs.push(`${name}: ${el.validationMessage || 'invalid value'}`);
                }
            }
            return errs;
        }"""
    )
    for err in dom_errors:
        if err not in errors:
            errors.append(err)

    # Also check visible client-side error banners if already rendered
    visible_errs: list[str] = page.evaluate(
        """() => {
            const nodes = Array.from(document.querySelectorAll('.field-error, .error-message, [role="alert"].form-error'));
            return nodes.map(n => (n.innerText || '').trim()).filter(Boolean);
        }"""
    )
    for verr in visible_errs:
        if verr not in errors:
            errors.append(verr)

    return errors
