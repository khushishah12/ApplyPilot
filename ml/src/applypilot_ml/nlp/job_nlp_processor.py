"""Reusable spaCy-powered NLP job description processor producing structured Neon-ready fields."""

from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
import re
from typing import Any

import spacy
from spacy.language import Language

from applypilot_ml.nlp.cleaner import clean_job_description
from applypilot_ml.nlp.taxonomy import SkillTaxonomyMatcher, TaxonomySkillSpec

MODEL_VERSION = "spacy-nlp-v1.0.0"

_RESP_HEADER_RE = re.compile(
    r"^(?:responsibilities|key responsibilities|what you(?:'ll| will) do|your role|duties|role overview|about the role)$",
    re.I,
)
_REQ_HEADER_RE = re.compile(
    r"^(?:requirements|required qualifications|minimum qualifications|basic qualifications|must have|what we(?:'re| are) looking for|eligibility|qualifications)$",
    re.I,
)
_PREF_HEADER_RE = re.compile(
    r"^(?:preferred qualifications|preferred skills|nice to have|bonus|bonus points|desired qualifications|plus)$",
    re.I,
)
_OPT_HEADER_RE = re.compile(
    r"^(?:optional|optional skills|good to have|familiarity with)$",
    re.I,
)

_PREFERRED_INLINE_RE = re.compile(
    r"\b(?:preferred|nice to have|bonus|a plus|desired|advantageous|familiarity with)\b",
    re.I,
)
_OPTIONAL_INLINE_RE = re.compile(r"\b(?:optional|good to have|exposure to)\b", re.I)

_DEGREE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("B.Tech", re.compile(r"\b(b\.?tech|bachelor of technology)\b", re.I)),
    ("B.E.", re.compile(r"\b(b\.?e\.?|bachelor of engineering)\b", re.I)),
    ("B.S.", re.compile(r"\b(b\.?s\.?|b\.?sc\.?|bachelor(?:'s)?(?:\s+degree)?)\b", re.I)),
    ("M.S.", re.compile(r"\b(m\.?s\.?|m\.?sc\.?|master(?:'s)?(?:\s+degree)?)\b", re.I)),
    ("M.Tech", re.compile(r"\b(m\.?tech)\b", re.I)),
    ("Ph.D.", re.compile(r"\b(ph\.?d\.?|doctorate)\b", re.I)),
    ("Computer Science", re.compile(r"\b(computer science|cs)\b", re.I)),
    ("Data Science", re.compile(r"\b(data science)\b", re.I)),
    ("Mathematics/Statistics", re.compile(r"\b(mathematics|statistics)\b", re.I)),
]

_GRAD_YEAR_CONTEXT_RE = re.compile(
    r"(?:class of|graduat(?:ing|ion)(?:\s+in|\s+year)?|batch of|students graduating in)\s*[:\-]?\s*(202\d|203\d)(?:\s*(?:/|,|or|and|-)\s*(202\d|203\d))?",
    re.I,
)
_CGPA_RE = re.compile(
    r"(?:minimum\s+)?(?:CGPA|GPA)\s*(?:of|>=|at least|:)?\s*(\d(?:\.\d{1,2})?)",
    re.I,
)
_EXP_RANGE_RE = re.compile(
    r"(\d+)\s*[-–to]+\s*(\d+)\s*\+?\s*years?(?:\s+of)?\s+(?:relevant\s+|industry\s+|software\s+)?experience",
    re.I,
)
_EXP_MIN_RE = re.compile(
    r"(?:at least\s+|minimum\s+(?:of\s+)?)?(\d+)\s*\+?\s*years?(?:\s+of)?\s+(?:relevant\s+|industry\s+|software\s+)?experience",
    re.I,
)
_DURATION_MONTHS_RE = re.compile(r"(\d{1,2})\s*[-–]?\s*months?(?:\s+internship)?", re.I)
_DURATION_WEEKS_RE = re.compile(r"(\d{1,2})\s*[-–]?\s*weeks?(?:\s+internship)?", re.I)


@dataclass(frozen=True)
class ExtractedSkillItem:
    raw_mention: str
    normalized_name: str
    skill_type: str
    category: str
    requirement_type: str  # required | preferred | optional
    confidence: Decimal


@dataclass(frozen=True)
class ExtractedRequirementSummary:
    degree_requirements: list[str]
    degree_status: str
    graduation_year_min: int | None
    graduation_year_max: int | None
    graduation_year_status: str
    min_cgpa: Decimal | None
    cgpa_status: str
    min_experience_years: int | None
    max_experience_years: int | None
    experience_status: str
    location_restrictions: list[str]
    location_status: str
    work_mode: str
    internship_duration_months: int | None
    internship_duration_status: str
    hard_requirements: list[str]
    preferred_summary: list[str]
    confidence: Decimal


@dataclass(frozen=True)
class ProcessedJobOutput:
    model_version: str
    taxonomy_version: str
    normalized_title: str
    company_name: str
    original_description: str
    cleaned_description: str
    location_extracted: str
    work_mode_extracted: str
    overall_confidence: Decimal
    requirements: ExtractedRequirementSummary
    skills: list[ExtractedSkillItem] = field(default_factory=list)
    responsibilities: list[tuple[str, Decimal]] = field(default_factory=list)
    qualifications: list[tuple[str, str, Decimal]] = field(default_factory=list)  # (type, desc, conf)
    structured_payload: dict[str, Any] = field(default_factory=dict)


@lru_cache(maxsize=4)
def _build_spacy_pipeline(taxonomy_signature: str, aliases_tuple: tuple[tuple[str, str], ...]) -> Language:
    """Create a spaCy pipeline with sentencizer and EntityRuler for taxonomy skills."""
    try:
        nlp = spacy.load("en_core_web_sm")
    except OSError:
        nlp = spacy.blank("en")

    if "sentencizer" not in nlp.pipe_names and "parser" not in nlp.pipe_names:
        nlp.add_pipe("sentencizer")

    if "job_skill_ruler" in nlp.pipe_names:
        nlp.remove_pipe("job_skill_ruler")

    ruler = nlp.add_pipe(
        "entity_ruler",
        name="job_skill_ruler",
        config={"phrase_matcher_attr": "LOWER"},
    )
    patterns = [
        {"label": "JOB_SKILL", "pattern": alias, "id": canonical}
        for alias, canonical in aliases_tuple
        if len(alias) >= 2 and alias.replace(" ", "").isalnum()
    ]
    if patterns:
        ruler.add_patterns(patterns)

    return nlp


def _segment_sections(cleaned_text: str) -> list[tuple[str, list[str]]]:
    """Segment lines into labeled sections: overview, responsibilities, required, preferred, optional."""
    sections: list[tuple[str, list[str]]] = []
    current_label = "overview"
    current_lines: list[str] = []

    for raw_line in cleaned_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        header_candidate = re.sub(r"[:\-–—_]+$", "", line).strip()
        new_label: str | None = None
        if len(header_candidate) <= 55:
            if _RESP_HEADER_RE.match(header_candidate):
                new_label = "responsibilities"
            elif _REQ_HEADER_RE.match(header_candidate):
                new_label = "required"
            elif _PREF_HEADER_RE.match(header_candidate):
                new_label = "preferred"
            elif _OPT_HEADER_RE.match(header_candidate):
                new_label = "optional"

        if new_label is not None:
            if current_lines:
                sections.append((current_label, current_lines))
            current_label = new_label
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        sections.append((current_label, current_lines))
    return sections


def _extract_skills_with_tiers(
    sections: list[tuple[str, list[str]]],
    matcher: SkillTaxonomyMatcher,
    nlp: Language,
) -> list[ExtractedSkillItem]:
    """Extract normalized technical & non-technical skills with required/preferred/optional tier."""
    # Priority if seen in multiple sections: required > preferred > optional
    tier_priority = {"required": 3, "preferred": 2, "optional": 1}
    discovered: dict[str, ExtractedSkillItem] = {}
    aliases = matcher.all_aliases_longest_first()

    def _record_skill(spec: TaxonomySkillSpec, raw_mention: str, tier: str, conf: Decimal) -> None:
        key = spec.canonical_name
        existing = discovered.get(key)
        if existing is None or tier_priority[tier] > tier_priority[existing.requirement_type]:
            discovered[key] = ExtractedSkillItem(
                raw_mention=raw_mention[:120],
                normalized_name=spec.canonical_name,
                skill_type=spec.skill_type,
                category=spec.category,
                requirement_type=tier,
                confidence=conf,
            )

    for section_label, lines in sections:
        for line in lines:
            if _OPTIONAL_INLINE_RE.search(line) or section_label == "optional":
                line_tier = "optional"
                base_conf = Decimal("0.880")
            elif section_label == "preferred" or _PREFERRED_INLINE_RE.search(line):
                line_tier = "preferred"
                base_conf = Decimal("0.920") if section_label == "preferred" else Decimal("0.860")
            else:
                line_tier = "required"
                base_conf = Decimal("0.940") if section_label == "required" else Decimal("0.820")

            # 1. spaCy EntityRuler extraction
            doc = nlp(line)
            for ent in doc.ents:
                if ent.label_ == "JOB_SKILL":
                    spec = matcher.normalize(ent.ent_id_ or ent.text)
                    if spec is not None:
                        _record_skill(spec, ent.text, line_tier, base_conf)

            # 2. Boundary-safe scan for symbolic/short tokens (C++, Node.js, JS, ML, CI/CD)
            for alias, spec in aliases:
                if alias.replace(" ", "").isalnum() and len(alias) >= 3:
                    continue
                pattern = re.compile(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", re.I)
                m = pattern.search(line)
                if m:
                    _record_skill(spec, m.group(0), line_tier, base_conf)

    return list(discovered.values())


def _extract_work_mode(title: str, location: str | None, cleaned_text: str) -> str:
    combined = " ".join(p for p in [title, location or "", cleaned_text[:900]] if p).lower()
    if "hybrid" in combined:
        return "hybrid"
    if any(tok in combined for tok in ("remote", "telecommute", "work from home", "wfh")):
        return "remote"
    if any(tok in combined for tok in ("on-site", "onsite", "in-office", "in person")):
        return "onsite"
    return "UNKNOWN"


def process_job_description(
    *,
    title: str,
    company_name: str,
    raw_description: str,
    location: str | None = None,
    work_mode_hint: str | None = None,
    taxonomy: SkillTaxonomyMatcher | None = None,
    model_version: str = MODEL_VERSION,
) -> ProcessedJobOutput:
    """Run the full spaCy NLP pipeline on a job listing without inventing missing facts."""
    matcher = taxonomy or SkillTaxonomyMatcher.default()
    aliases_sig = tuple(
        sorted((alias, spec.canonical_name) for alias, spec in matcher.all_aliases_longest_first())
    )
    nlp = _build_spacy_pipeline(matcher.taxonomy_version, aliases_sig)

    cleaned = clean_job_description(raw_description)
    sections = _segment_sections(cleaned)

    # Extract responsibilities and qualifications using spaCy sentences/lines
    responsibilities: list[tuple[str, Decimal]] = []
    qualifications: list[tuple[str, str, Decimal]] = []
    hard_requirements: list[str] = []
    preferred_summary: list[str] = []

    for label, lines in sections:
        for line in lines:
            item_text = line.lstrip("-* ").strip()
            if len(item_text) < 8:
                continue
            if label == "responsibilities":
                responsibilities.append((item_text, Decimal("0.910")))
            elif label == "required":
                if _OPTIONAL_INLINE_RE.search(item_text):
                    qualifications.append(("optional", item_text, Decimal("0.840")))
                    preferred_summary.append(item_text)
                elif _PREFERRED_INLINE_RE.search(item_text):
                    qualifications.append(("preferred", item_text, Decimal("0.860")))
                    preferred_summary.append(item_text)
                else:
                    qualifications.append(("required", item_text, Decimal("0.930")))
                    hard_requirements.append(item_text)
            elif label == "preferred":
                qualifications.append(("preferred", item_text, Decimal("0.920")))
                preferred_summary.append(item_text)
            elif label == "optional":
                qualifications.append(("optional", item_text, Decimal("0.880")))
                preferred_summary.append(item_text)
            else:
                # Classify standalone overview sentences using spaCy sentencizer + cue heuristics
                doc = nlp(item_text)
                for sent in doc.sents:
                    s_txt = sent.text.strip()
                    if len(s_txt) < 12:
                        continue
                    if _PREFERRED_INLINE_RE.search(s_txt):
                        qualifications.append(("preferred", s_txt, Decimal("0.780")))
                        preferred_summary.append(s_txt)
                    elif any(
                        kw in s_txt.lower()
                        for kw in ("must have", "required", "minimum", "cgpa", "gpa", "degree", "years of experience")
                    ):
                        qualifications.append(("required", s_txt, Decimal("0.800")))
                        hard_requirements.append(s_txt)

    skills = _extract_skills_with_tiers(sections, matcher, nlp)

    # Hard eligibility extractions (explicitly UNKNOWN when absent)
    degrees = [label for label, pat in _DEGREE_PATTERNS if pat.search(cleaned)]
    degree_status = "SPECIFIED" if degrees else "UNKNOWN"

    grad_years: list[int] = []
    for m in _GRAD_YEAR_CONTEXT_RE.finditer(cleaned):
        for grp in m.groups():
            if grp:
                grad_years.append(int(grp))
    grad_min = min(grad_years) if grad_years else None
    grad_max = max(grad_years) if grad_years else None
    grad_status = "SPECIFIED" if grad_years else "UNKNOWN"

    cgpa_match = _CGPA_RE.search(cleaned)
    min_cgpa = Decimal(cgpa_match.group(1)) if cgpa_match else None
    cgpa_status = "SPECIFIED" if min_cgpa is not None else "UNKNOWN"

    min_exp: int | None = None
    max_exp: int | None = None
    exp_range = _EXP_RANGE_RE.search(cleaned)
    if exp_range:
        min_exp, max_exp = int(exp_range.group(1)), int(exp_range.group(2))
    else:
        exp_min = _EXP_MIN_RE.search(cleaned)
        if exp_min:
            min_exp = int(exp_min.group(1))
    exp_status = "SPECIFIED" if min_exp is not None else "UNKNOWN"

    duration_months: int | None = None
    m_mo = _DURATION_MONTHS_RE.search(cleaned)
    m_wk = _DURATION_WEEKS_RE.search(cleaned)
    if m_mo:
        duration_months = int(m_mo.group(1))
    elif m_wk:
        duration_months = max(1, round(int(m_wk.group(1)) / 4))
    duration_status = "SPECIFIED" if duration_months is not None else "UNKNOWN"

    loc_clean = re.sub(r"\s+", " ", location).strip() if location and location.strip() else "UNKNOWN"
    loc_restrictions = [loc_clean] if loc_clean != "UNKNOWN" else []
    loc_status = "SPECIFIED" if loc_restrictions else "UNKNOWN"

    work_mode = (
        work_mode_hint.lower()
        if work_mode_hint and work_mode_hint.lower() in {"remote", "hybrid", "onsite"}
        else _extract_work_mode(title, location, cleaned)
    )

    # Confidence calculation based on extracted signal coverage
    signals = 0
    if skills:
        signals += 1
    if responsibilities:
        signals += 1
    if qualifications:
        signals += 1
    if work_mode != "UNKNOWN":
        signals += 1
    if loc_status == "SPECIFIED":
        signals += 1
    if degree_status == "SPECIFIED" or exp_status == "SPECIFIED":
        signals += 1
    overall_conf = Decimal(str(round(min(0.98, 0.40 + signals * 0.095), 3)))
    req_conf = Decimal(str(round(min(0.96, 0.45 + (len(hard_requirements) > 0) * 0.25 + (exp_status == "SPECIFIED" or degree_status == "SPECIFIED") * 0.20), 3)))

    req_summary = ExtractedRequirementSummary(
        degree_requirements=degrees,
        degree_status=degree_status,
        graduation_year_min=grad_min,
        graduation_year_max=grad_max,
        graduation_year_status=grad_status,
        min_cgpa=min_cgpa,
        cgpa_status=cgpa_status,
        min_experience_years=min_exp,
        max_experience_years=max_exp,
        experience_status=exp_status,
        location_restrictions=loc_restrictions,
        location_status=loc_status,
        work_mode=work_mode,
        internship_duration_months=duration_months,
        internship_duration_status=duration_status,
        hard_requirements=hard_requirements,
        preferred_summary=preferred_summary,
        confidence=req_conf,
    )

    norm_title = re.sub(r"\s+", " ", title.strip().lower())
    structured_payload: dict[str, Any] = {
        "normalized_title": norm_title,
        "company_name": company_name.strip(),
        "work_mode": work_mode,
        "location": loc_clean,
        "skills": {
            "required": [s.normalized_name for s in skills if s.requirement_type == "required"],
            "preferred": [s.normalized_name for s in skills if s.requirement_type == "preferred"],
            "optional": [s.normalized_name for s in skills if s.requirement_type == "optional"],
        },
        "eligibility": {
            "degree_requirements": degrees if degrees else "UNKNOWN",
            "graduation_year": (
                f"{grad_min}-{grad_max}" if grad_min and grad_max and grad_min != grad_max else grad_min or "UNKNOWN"
            ),
            "min_cgpa": float(min_cgpa) if min_cgpa is not None else "UNKNOWN",
            "experience_years": (
                f"{min_exp}-{max_exp}" if min_exp is not None and max_exp is not None else (min_exp if min_exp is not None else "UNKNOWN")
            ),
            "internship_duration_months": duration_months if duration_months is not None else "UNKNOWN",
        },
    }

    return ProcessedJobOutput(
        model_version=model_version,
        taxonomy_version=matcher.taxonomy_version,
        normalized_title=norm_title[:300],
        company_name=company_name.strip()[:255],
        original_description=raw_description,
        cleaned_description=cleaned,
        location_extracted=loc_clean[:255],
        work_mode_extracted=work_mode,
        overall_confidence=overall_conf,
        requirements=req_summary,
        skills=skills,
        responsibilities=responsibilities,
        qualifications=qualifications,
        structured_payload=structured_payload,
    )
