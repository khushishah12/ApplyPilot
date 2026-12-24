"""Live DOM form inspection extracting inputs, selects, textareas, checkboxes, radios, and file fields."""

from typing import Any

from playwright.sync_api import Page

from applypilot_automation.apply_engine.models import DetectedFormField

_SENSITIVE_FIELD_HINTS = (
    "salary",
    "compensation",
    "stipend",
    "sponsor",
    "visa",
    "gender",
    "race",
    "ethnicity",
    "veteran",
    "disability",
    "criminal",
    "felony",
    "ssn",
    "national id",
    "citizenship",
    "why are you interested",
    "why do you want",
)

_DOM_EXTRACT_JS = """
() => {
  const forms = Array.from(document.querySelectorAll('form'));
  if (!forms.length) return [];
  const form = forms[0];
  const elements = Array.from(form.querySelectorAll('input, textarea, select'));
  const seenRadio = new Set();
  const results = [];

  const resolveLabel = (el) => {
    if (el.id) {
      const lbl = form.querySelector(`label[for="${CSS.escape(el.id)}"]`) || document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl && lbl.innerText) return lbl.innerText.trim();
    }
    const parentLabel = el.closest('label');
    if (parentLabel && parentLabel.innerText) {
      return parentLabel.innerText.replace(el.value || '', '').trim();
    }
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label').trim();
    const wrapper = el.closest('.field, .form-group, .application-question, div');
    if (wrapper) {
      const lbl = wrapper.querySelector('label, .label, .question-label');
      if (lbl && lbl.innerText) return lbl.innerText.trim();
    }
    return (el.placeholder || el.name || el.id || '').trim();
  };

  elements.forEach((el, idx) => {
    const tag = el.tagName.toLowerCase();
    const rawType = (el.getAttribute('type') || (tag === 'textarea' ? 'textarea' : tag === 'select' ? 'select' : 'text')).toLowerCase();
    if (['hidden', 'submit', 'button', 'reset', 'image'].includes(rawType)) return;
    if (rawType === 'radio') {
      const rname = el.name || `radio_${idx}`;
      if (seenRadio.has(rname)) return;
      seenRadio.add(rname);
      const radios = Array.from(form.querySelectorAll(`input[type="radio"][name="${CSS.escape(rname)}"]`));
      const opts = radios.map(r => r.value || resolveLabel(r)).filter(Boolean);
      results.push({
        field_id: el.id || rname,
        name: rname,
        label: resolveLabel(el) || rname,
        field_type: 'radio',
        required: radios.some(r => r.required || r.getAttribute('aria-required') === 'true'),
        selector: `input[type="radio"][name="${rname}"]`,
        placeholder: '',
        options: opts,
      });
      return;
    }

    const name = el.name || el.id || `field_${idx}`;
    const id = el.id || name;
    let selector = '';
    if (el.id) {
      selector = `#${CSS.escape(el.id)}`;
    } else if (el.name) {
      selector = `${tag}[name="${el.name}"]`;
    } else {
      selector = `${tag}:nth-of-type(${idx + 1})`;
    }

    let options = [];
    if (tag === 'select') {
      options = Array.from(el.options)
        .filter(o => o.value !== '')
        .map(o => `${o.value}::${(o.text || o.value).trim()}`);
    }

    results.push({
      field_id: id,
      name,
      label: resolveLabel(el),
      field_type: rawType,
      required: Boolean(el.required || el.getAttribute('aria-required') === 'true'),
      selector,
      placeholder: (el.placeholder || '').trim(),
      options,
    });
  });

  return results;
}
"""


def detect_form_fields(page: Page) -> list[DetectedFormField]:
    """Extract structured form fields from the first application form on the page."""
    raw_items: list[dict[str, Any]] = page.evaluate(_DOM_EXTRACT_JS)
    fields: list[DetectedFormField] = []
    for item in raw_items:
        label_lower = f"{item.get('label', '')} {item.get('name', '')}".lower()
        is_sensitive = any(hint in label_lower for hint in _SENSITIVE_FIELD_HINTS)
        fields.append(
            DetectedFormField(
                field_id=str(item["field_id"]),
                name=str(item["name"]),
                label=str(item["label"]),
                field_type=str(item["field_type"]),
                required=bool(item["required"]),
                selector=str(item["selector"]),
                placeholder=str(item.get("placeholder") or ""),
                options=[str(o) for o in (item.get("options") or [])],
                is_sensitive=is_sensitive,
            )
        )
    return fields
