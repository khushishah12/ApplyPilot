"""Deduplication heuristics that merge cross-source duplicates without conflating separate openings."""

from difflib import SequenceMatcher
import hashlib
import re

from applypilot_automation.discovery.types import ExtractedJobFields

_SENIORITY_TOKENS = {"intern", "internship", "junior", "jr", "senior", "sr", "staff", "principal", "lead", "ii", "iii", "iv", "2", "3"}
_NOISE_TITLE_PARENS_RE = re.compile(r"\b(summer|fall|winter|spring|202\d|remote|hybrid|onsite)\b", re.I)


def build_canonical_key(fields: ExtractedJobFields) -> str:
    """Build a stable canonical key combining company, title, employment type, and location bucket."""
    if fields.canonical_url:
        # Still differentiate via normalized company+title+location when cross-posted across boards
        pass
    loc_bucket = _location_bucket(fields.location, fields.work_mode)
    base = f"{fields.normalized_company}::{fields.normalized_title}::{fields.employment_type}::{loc_bucket}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:48]


def _location_bucket(location: str | None, work_mode: str) -> str:
    if work_mode == "remote" and (not location or "remote" in location.lower()):
        return "remote"
    if not location:
        return work_mode or "unspecified"
    first_city = location.split(",")[0].strip().lower()
    return re.sub(r"[^a-z0-9]+", " ", first_city).strip() or "unspecified"


def _seniority_signature(norm_title: str) -> frozenset[str]:
    tokens = set(norm_title.split())
    return frozenset(tokens & _SENIORITY_TOKENS)


def _strip_seasonal_noise(norm_title: str) -> str:
    cleaned = _NOISE_TITLE_PARENS_RE.sub("", norm_title)
    return re.sub(r"\s+", " ", cleaned).strip()


def is_likely_duplicate(
    *,
    incoming: ExtractedJobFields,
    existing_norm_company: str,
    existing_norm_title: str,
    existing_employment_type: str,
    existing_location: str | None,
    existing_work_mode: str,
    existing_description: str,
) -> bool:
    """Return True only if incoming posting represents the same opening as an existing canonical job."""
    if incoming.normalized_company != existing_norm_company:
        return False
    if incoming.employment_type != existing_employment_type:
        return False

    # Never merge openings with differing seniority levels (e.g. Junior vs Senior, Intern vs Full-Time)
    if _seniority_signature(incoming.normalized_title) != _seniority_signature(existing_norm_title):
        return False

    # Never merge openings in clearly distinct cities unless both are remote
    inc_bucket = _location_bucket(incoming.location, incoming.work_mode)
    ext_bucket = _location_bucket(existing_location, existing_work_mode)
    if inc_bucket != ext_bucket and not ("unspecified" in {inc_bucket, ext_bucket}):
        return False

    # Exact normalized title match
    if incoming.normalized_title == existing_norm_title:
        return True

    # Near-identical title (e.g. seasonal suffix differences) + high description similarity
    clean_inc = _strip_seasonal_noise(incoming.normalized_title)
    clean_ext = _strip_seasonal_noise(existing_norm_title)
    if clean_inc == clean_ext and clean_inc:
        desc_sim = SequenceMatcher(
            None,
            incoming.description[:500].lower(),
            existing_description[:500].lower(),
        ).ratio()
        return desc_sim >= 0.72

    title_sim = SequenceMatcher(None, clean_inc, clean_ext).ratio()
    if title_sim >= 0.88:
        desc_sim = SequenceMatcher(
            None,
            incoming.description[:500].lower(),
            existing_description[:500].lower(),
        ).ratio()
        return desc_sim >= 0.80

    return False
