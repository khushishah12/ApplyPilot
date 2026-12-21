"""Canonical text formatting for resumes and jobs prior to TF-IDF or Transformer encoding."""

import re
from typing import Any


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def format_resume_for_matching(
    *,
    title: str = "",
    headline: str | None = None,
    skills: list[str] | None = None,
    summary: str | None = None,
    raw_text: str | None = None,
    experience_texts: list[str] | None = None,
    project_texts: list[str] | None = None,
    education_texts: list[str] | None = None,
) -> str:
    """Build a dense, structured representation of one candidate resume for semantic matching."""
    parts: list[str] = []
    if title:
        parts.append(f"Resume Focus: {title}")
    if headline:
        parts.append(f"Headline: {headline}")
    if skills:
        parts.append(f"Skills: {', '.join(dict.fromkeys(s.strip() for s in skills if s.strip()))}")
    if summary:
        parts.append(f"Summary: {summary}")
    if education_texts:
        parts.append(f"Education: {' | '.join(education_texts)}")
    if experience_texts:
        parts.append(f"Experience: {' | '.join(experience_texts)}")
    if project_texts:
        parts.append(f"Projects: {' | '.join(project_texts)}")
    if raw_text:
        parts.append(f"Details: {raw_text[:2500]}")
    return normalize_whitespace("\n".join(parts))


def format_job_for_matching(
    *,
    title: str,
    company_name: str = "",
    location: str | None = None,
    work_mode: str | None = None,
    employment_type: str | None = None,
    required_skills: list[str] | None = None,
    preferred_skills: list[str] | None = None,
    responsibilities: list[str] | None = None,
    description: str = "",
    eligibility: dict[str, Any] | None = None,
) -> str:
    """Build a structured representation of a job posting for TF-IDF and Transformer encoders."""
    parts: list[str] = [f"Role: {title}"]
    if company_name:
        parts.append(f"Company: {company_name}")
    meta = [m for m in [employment_type, work_mode if work_mode != "UNKNOWN" else None, location if location != "UNKNOWN" else None] if m]
    if meta:
        parts.append(f"Context: {', '.join(meta)}")
    if required_skills:
        parts.append(f"Required Skills: {', '.join(required_skills)}")
    if preferred_skills:
        parts.append(f"Preferred Skills: {', '.join(preferred_skills)}")
    if responsibilities:
        parts.append(f"Responsibilities: {' '.join(responsibilities[:6])}")
    if eligibility:
        elig_bits = [f"{k}: {v}" for k, v in eligibility.items() if v and v != "UNKNOWN"]
        if elig_bits:
            parts.append(f"Eligibility: {', '.join(elig_bits)}")
    if description:
        parts.append(f"Description: {description[:2500]}")
    return normalize_whitespace("\n".join(parts))
