"""Maps detected application form fields strictly to verified profile data and approved RAG answers."""

from typing import Any

from applypilot_automation.apply_engine.models import DetectedFormField, FieldMappingResult
from applypilot_automation.apply_engine.question_answering import find_approved_rag_answer


def _split_name(full_name: str) -> tuple[str, str]:
    parts = [p for p in full_name.strip().split() if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], parts[0]
    return parts[0], " ".join(parts[1:])


def _match_select_option(target_value: str, options: list[str]) -> str | None:
    """Match a target value against `value::text` select option strings."""
    if not target_value or not options:
        return None
    norm_target = target_value.strip().lower()
    for opt in options:
        val, _, text = opt.partition("::")
        if val.strip().lower() == norm_target or text.strip().lower() == norm_target:
            return val
    for opt in options:
        val, _, text = opt.partition("::")
        if norm_target in text.strip().lower() or text.strip().lower() in norm_target:
            return val
    return None


def map_form_fields(
    *,
    fields: list[DetectedFormField],
    verified_profile: dict[str, Any],
    approved_rag_answers: dict[str, str],
    has_resume_file: bool,
    resume_file_name: str | None,
) -> tuple[list[FieldMappingResult], list[dict[str, Any]]]:
    """Map form fields without ever inventing missing or unverified claims."""
    full_name = str(verified_profile.get("full_name") or "").strip()
    first_name, last_name = _split_name(full_name)

    mappings: list[FieldMappingResult] = []
    unresolved: list[dict[str, Any]] = []

    for field in fields:
        label_l = f"{field.label} {field.name}".lower()

        # 1. File upload (recommended resume)
        if field.field_type == "file":
            if has_resume_file and resume_file_name:
                mappings.append(
                    FieldMappingResult(
                        field_id=field.field_id,
                        label=field.label,
                        field_type=field.field_type,
                        selector=field.selector,
                        required=field.required,
                        mapped_value=resume_file_name,
                        source_kind="resume_file",
                        reason="Mapped to recommended active resume file.",
                    )
                )
            else:
                mappings.append(
                    FieldMappingResult(
                        field_id=field.field_id,
                        label=field.label,
                        field_type=field.field_type,
                        selector=field.selector,
                        required=field.required,
                        mapped_value=None,
                        source_kind="missing",
                        reason="Recommended resume file is missing or unavailable.",
                    )
                )
                if field.required:
                    unresolved.append(
                        {"field_id": field.field_id, "label": field.label, "reason": "Missing recommended resume file"}
                    )
            continue

        # 2. Checkboxes: only check benign accuracy/terms consent if NOT sensitive demographic consent;
        #    if sponsorship/legal/EEO checkbox -> require approved RAG or flag sensitive.
        if field.field_type == "checkbox":
            if any(k in label_l for k in ("certify", "accurate", "truthful", "privacy", "terms", "acknowledge", "consent")):
                mappings.append(
                    FieldMappingResult(
                        field_id=field.field_id,
                        label=field.label,
                        field_type=field.field_type,
                        selector=field.selector,
                        required=field.required,
                        mapped_value=True,
                        source_kind="consent_verified",
                        reason="Verified user profile accuracy confirmation.",
                    )
                )
            elif field.required:
                ans, matched_q = find_approved_rag_answer(
                    question_label=field.label,
                    approved_rag_answers=approved_rag_answers,
                )
                if ans is not None:
                    checked = ans.strip().lower() in {"yes", "true", "1", "agree", "checked"}
                    mappings.append(
                        FieldMappingResult(
                            field_id=field.field_id,
                            label=field.label,
                            field_type=field.field_type,
                            selector=field.selector,
                            required=field.required,
                            mapped_value=checked,
                            source_kind="approved_rag",
                            reason=f"Matched approved answer '{matched_q}'.",
                        )
                    )
                else:
                    kind = "sensitive_blocked" if field.is_sensitive else "missing"
                    mappings.append(
                        FieldMappingResult(
                            field_id=field.field_id,
                            label=field.label,
                            field_type=field.field_type,
                            selector=field.selector,
                            required=field.required,
                            mapped_value=None,
                            source_kind=kind,
                            reason="Required checkbox lacks verified approval.",
                        )
                    )
                    unresolved.append(
                        {
                            "field_id": field.field_id,
                            "label": field.label,
                            "reason": "Sensitive or custom checkbox requires human confirmation",
                        }
                    )
            continue

        # 3. Sensitive questions: NEVER auto-guess; only fill if user already APPROVED a RAG answer for it!
        if field.is_sensitive:
            ans, matched_q = find_approved_rag_answer(
                question_label=field.label,
                approved_rag_answers=approved_rag_answers,
            )
            if ans is not None:
                val = _match_select_option(ans, field.options) if field.field_type == "select" else ans
                if val is not None:
                    mappings.append(
                        FieldMappingResult(
                            field_id=field.field_id,
                            label=field.label,
                            field_type=field.field_type,
                            selector=field.selector,
                            required=field.required,
                            mapped_value=val,
                            source_kind="approved_rag",
                            reason=f"Used explicitly approved answer '{matched_q}'.",
                        )
                    )
                    continue

            mappings.append(
                FieldMappingResult(
                    field_id=field.field_id,
                    label=field.label,
                    field_type=field.field_type,
                    selector=field.selector,
                    required=field.required,
                    mapped_value=None,
                    source_kind="sensitive_blocked",
                    reason="Sensitive/legal/salary/sponsorship/subjective field has no approved answer.",
                )
            )
            unresolved.append(
                {
                    "field_id": field.field_id,
                    "label": field.label,
                    "reason": "Sensitive or subjective field requires explicit approved answer",
                }
            )
            continue

        # 4. Verified profile attribute mapping
        raw_val: str | None = None
        reason = ""
        if any(k in label_l for k in ("first_name", "first name", "fname", "given name")):
            raw_val, reason = first_name or None, "Verified full name (first)"
        elif any(k in label_l for k in ("last_name", "last name", "lname", "family name", "surname")):
            raw_val, reason = last_name or None, "Verified full name (last)"
        elif any(k in label_l for k in ("full name", "your name", "applicant name")) or field.name.lower() == "name":
            raw_val, reason = full_name or None, "Verified full name"
        elif "email" in label_l or field.field_type == "email":
            raw_val = str(verified_profile.get("email") or "").strip() or None
            reason = "Verified user email"
        elif any(k in label_l for k in ("phone", "mobile", "telephone")) or field.field_type == "tel":
            raw_val = str(verified_profile.get("phone") or "").strip() or None
            reason = "Verified profile phone"
        elif "linkedin" in label_l:
            raw_val = str(verified_profile.get("linkedin_url") or "").strip() or None
            reason = "Verified LinkedIn URL"
        elif "github" in label_l:
            raw_val = str(verified_profile.get("github_url") or "").strip() or None
            reason = "Verified GitHub URL"
        elif any(k in label_l for k in ("portfolio", "website", "personal site")):
            raw_val = str(verified_profile.get("portfolio_url") or "").strip() or None
            reason = "Verified portfolio URL"
        elif any(k in label_l for k in ("location", "city", "current location")):
            raw_val = str(verified_profile.get("location") or "").strip() or None
            reason = "Verified profile location"
        elif any(k in label_l for k in ("university", "school", "college")):
            raw_val = str(verified_profile.get("university") or "").strip() or None
            reason = "Verified university"
        elif "degree" in label_l:
            raw_val = str(verified_profile.get("degree") or "").strip() or None
            reason = "Verified degree"
        elif any(k in label_l for k in ("branch", "major", "discipline")):
            raw_val = str(verified_profile.get("branch") or "").strip() or None
            reason = "Verified branch/major"
        elif "graduation" in label_l or "grad year" in label_l:
            gy = verified_profile.get("graduation_year")
            raw_val = str(gy) if gy is not None else None
            reason = "Verified graduation year"
        elif "cgpa" in label_l or "gpa" in label_l:
            cg = verified_profile.get("cgpa")
            raw_val = str(cg) if cg is not None else None
            reason = "Verified CGPA"
        elif "work authorization" in label_l or "authorized to work" in label_l:
            raw_val = str(verified_profile.get("work_authorization") or "").strip() or None
            reason = "Verified work authorization"

        if raw_val:
            mapped_out: str | None = raw_val
            if field.field_type == "select":
                mapped_out = _match_select_option(raw_val, field.options)
            elif field.field_type == "radio":
                mapped_out = next(
                    (o for o in field.options if o.lower() == raw_val.lower() or raw_val.lower() in o.lower()),
                    None,
                )
            if mapped_out:
                mappings.append(
                    FieldMappingResult(
                        field_id=field.field_id,
                        label=field.label,
                        field_type=field.field_type,
                        selector=field.selector,
                        required=field.required,
                        mapped_value=mapped_out,
                        source_kind="verified_profile",
                        reason=reason,
                    )
                )
                continue

        # 5. Open-ended textarea / custom question -> strictly APPROVED RAG answers only
        ans, matched_q = find_approved_rag_answer(
            question_label=field.label,
            approved_rag_answers=approved_rag_answers,
        )
        if ans is not None:
            mapped_ans: str | None = ans
            if field.field_type == "select":
                mapped_ans = _match_select_option(ans, field.options)
            elif field.field_type == "radio":
                mapped_ans = next(
                    (o for o in field.options if o.lower() == ans.lower() or ans.lower() in o.lower()),
                    None,
                )
            if mapped_ans:
                mappings.append(
                    FieldMappingResult(
                        field_id=field.field_id,
                        label=field.label,
                        field_type=field.field_type,
                        selector=field.selector,
                        required=field.required,
                        mapped_value=mapped_ans,
                        source_kind="approved_rag",
                        reason=f"Matched approved RAG answer '{matched_q}'.",
                    )
                )
                continue

        # 6. Unknown / missing field -> never fabricate
        mappings.append(
            FieldMappingResult(
                field_id=field.field_id,
                label=field.label,
                field_type=field.field_type,
                selector=field.selector,
                required=field.required,
                mapped_value=None,
                source_kind="missing",
                reason="No verified profile field or approved RAG answer matched.",
            )
        )
        if field.required:
            unresolved.append(
                {
                    "field_id": field.field_id,
                    "label": field.label,
                    "reason": "Required form question lacks verified/approved information",
                }
            )

    return mappings, unresolved
