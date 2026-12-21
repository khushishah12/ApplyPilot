"""Resume text extraction (PyMuPDF + python-docx) and spaCy NLP parser."""

from dataclasses import dataclass
from functools import lru_cache
import io
import re
from typing import Any

import docx
import fitz  # PyMuPDF
import spacy
from spacy.language import Language

from app.services.skill_taxonomy import (
    SKILL_ALIAS_INDEX,
    all_taxonomy_aliases,
    normalize_skill_list,
)


class ResumeParseError(RuntimeError):
    """Raised when resume text extraction fails."""


@dataclass(frozen=True)
class ParsedResumeResult:
    """Structured output produced by the resume parsing engine."""

    raw_text: str
    parser_engine: str
    extracted_json: dict[str, Any]


_SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("education", re.compile(r"^(education|academic background|academics|qualifications)$", re.I)),
    ("skills", re.compile(r"^(skills|technical skills|core competencies|tech stack|skills\s*&\s*tools|tools\s*&\s*technologies)$", re.I)),
    ("internships", re.compile(r"^(internships|internship experience)$", re.I)),
    ("experience", re.compile(r"^(experience|work experience|professional experience|employment history)$", re.I)),
    ("projects", re.compile(r"^(projects|personal projects|academic projects|key projects)$", re.I)),
    ("certifications", re.compile(r"^(certifications|licenses\s*&\s*certifications|certificates|courses)$", re.I)),
    ("achievements", re.compile(r"^(achievements|awards|honors|honors\s*&\s*awards|accomplishments)$", re.I)),
    ("summary", re.compile(r"^(summary|professional summary|profile|objective|about me)$", re.I)),
]

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)?\d{3}[\s.-]?\d{4}")
_URL_RE = re.compile(r"https?://[^\s,)>]+", re.I)
_YEAR_RANGE_RE = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4})\s*[-–—to]+\s*((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}|Present|Current)",
    re.I,
)
_CGPA_RE = re.compile(r"(?:CGPA|GPA)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)(?:\s*/\s*(\d{1,2}(?:\.\d{1,2})?))?", re.I)
_DEGREE_RE = re.compile(
    r"\b(B\.?Tech|B\.?E\.?|B\.?Sc\.?|B\.?S\.?|M\.?Tech|M\.?S\.?|M\.?Sc\.?|MBA|Ph\.?D\.?|Bachelor(?:'s)?(?:\s+of\s+[A-Za-z\s]+)?|Master(?:'s)?(?:\s+of\s+[A-Za-z\s]+)?)\b",
    re.I,
)
_BRANCH_RE = re.compile(
    r"\b(?:in\s+)?(Computer Science(?:\s+and\s+Engineering)?|Information Technology|Software Engineering|Data Science|Artificial Intelligence|Electrical Engineering|Electronics(?:\s+and\s+Communication)?|Mechanical Engineering|Civil Engineering)\b",
    re.I,
)
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


@lru_cache(maxsize=1)
def get_spacy_nlp() -> tuple[Language, str]:
    """Load spaCy pipeline with an EntityRuler seeded from the skill taxonomy."""
    engine_label = "pymupdf+spacy"
    try:
        nlp = spacy.load("en_core_web_sm")
        engine_label = "pymupdf+spacy(en_core_web_sm)"
    except OSError:
        nlp = spacy.blank("en")
        engine_label = "pymupdf+spacy(blank_en)"

    if "skill_ruler" not in nlp.pipe_names:
        ruler = nlp.add_pipe("entity_ruler", name="skill_ruler", config={"phrase_matcher_attr": "LOWER"})
        patterns = [
            {"label": "SKILL", "pattern": alias, "id": entry.canonical_name}
            for alias, entry in all_taxonomy_aliases()
            if len(alias) >= 2 and alias.isalnum()
        ]
        if patterns:
            ruler.add_patterns(patterns)

    return nlp, engine_label


def extract_text_from_pdf(data: bytes) -> str:
    """Extract readable text from PDF bytes using PyMuPDF."""
    try:
        with fitz.open(stream=data, filetype="pdf") as doc:
            pages = [page.get_text("text") for page in doc]
        return "\n".join(pages).strip()
    except Exception as exc:
        raise ResumeParseError(f"Failed to read PDF document: {type(exc).__name__}") from exc


def extract_text_from_docx(data: bytes) -> str:
    """Extract readable text from DOCX paragraphs and tables using python-docx."""
    try:
        document = docx.Document(io.BytesIO(data))
        lines: list[str] = []
        for para in document.paragraphs:
            text = para.text.strip()
            if text:
                lines.append(text)
        for table in document.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_cells:
                    lines.append(" | ".join(dict.fromkeys(row_cells)))
        return "\n".join(lines).strip()
    except Exception as exc:
        raise ResumeParseError(f"Failed to read DOCX document: {type(exc).__name__}") from exc


def _split_into_sections(raw_text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current_section = "header"

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        normalized_header = re.sub(r"[:\-–—_]+$", "", line).strip()
        matched_section: str | None = None
        if len(normalized_header) <= 45:
            for section_name, pattern in _SECTION_PATTERNS:
                if pattern.match(normalized_header):
                    matched_section = section_name
                    break

        if matched_section is not None:
            current_section = matched_section
            sections.setdefault(current_section, [])
        else:
            sections.setdefault(current_section, []).append(line)

    return sections


def _extract_contact(raw_text: str, header_lines: list[str]) -> dict[str, Any]:
    emails = _EMAIL_RE.findall(raw_text)
    phones = _PHONE_RE.findall(raw_text)
    urls = _URL_RE.findall(raw_text)

    linkedin_url = next((u for u in urls if "linkedin.com" in u.lower()), None)
    github_url = next((u for u in urls if "github.com" in u.lower()), None)
    portfolio_url = next(
        (u for u in urls if "linkedin.com" not in u.lower() and "github.com" not in u.lower()),
        None,
    )

    candidate_name = None
    for line in header_lines[:3]:
        if "@" not in line and "http" not in line.lower() and len(line.split()) <= 5:
            candidate_name = line
            break

    return {
        "name": candidate_name,
        "email": emails[0].lower() if emails else None,
        "phone": phones[0].strip() if phones else None,
        "linkedin_url": linkedin_url,
        "github_url": github_url,
        "portfolio_url": portfolio_url,
    }


def _extract_skills(raw_text: str, skill_lines: list[str], nlp: Language) -> tuple[list[dict[str, str]], list[str]]:
    discovered_raw: list[str] = []

    # 1. spaCy EntityRuler matches across the full resume
    doc = nlp(raw_text)
    for ent in doc.ents:
        if ent.label_ == "SKILL":
            discovered_raw.append(ent.ent_id_ or ent.text)

    # 2. Boundary-safe scan for symbolic/punctuation skills (C++, C#, Next.js, CI/CD, etc.)
    lowered_text = raw_text.lower()
    for alias, entry in all_taxonomy_aliases():
        if not alias.isalnum():
            if alias in lowered_text:
                discovered_raw.append(entry.canonical_name)

    # 3. Delimited tokens inside dedicated Skills section
    for line in skill_lines:
        # Remove category prefix like "Languages: Python, TypeScript"
        if ":" in line:
            line = line.split(":", 1)[1]
        for token in re.split(r"[,|•;/]+", line):
            cleaned = token.strip(" .-*")
            if 1 <= len(cleaned) <= 40:
                if cleaned.lower() in SKILL_ALIAS_INDEX or len(cleaned.split()) <= 3:
                    discovered_raw.append(cleaned)

    normalized = normalize_skill_list(discovered_raw)
    skills_payload = [
        {"name": item.canonical_name, "normalized_name": item.canonical_name, "category": item.category}
        for item in normalized
    ]
    tools = [
        item.canonical_name
        for item in normalized
        if item.category in {"technical_tool", "cloud", "database", "ml_ai"}
    ]
    return skills_payload, tools


def _extract_education(lines: list[str]) -> list[dict[str, Any]]:
    if not lines:
        return []

    entries: list[dict[str, Any]] = []
    block_text = "\n".join(lines)
    # Group education lines into entry chunks when a degree or university keyword appears
    chunks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        is_new_institution = bool(
            re.search(r"\b(university|institute|college|school|academy|iit|nit|bits|mit|stanford)\b", line, re.I)
            or _DEGREE_RE.search(line)
        )
        if is_new_institution and current and len(current) >= 2:
            chunks.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        chunks.append(current)

    for chunk in chunks:
        joined = " | ".join(chunk)
        degree_match = _DEGREE_RE.search(joined)
        branch_match = _BRANCH_RE.search(joined)
        cgpa_match = _CGPA_RE.search(joined)
        years = [int(y) for y in _YEAR_RE.findall(joined)]

        institution = chunk[0]
        # Clean trailing years/cgpa from institution string
        institution_clean = re.sub(r"\s*[\(\|].*$", "", institution).strip() or institution

        cgpa_val: float | None = None
        grade_scale: str | None = None
        if cgpa_match:
            cgpa_val = float(cgpa_match.group(1))
            grade_scale = cgpa_match.group(2)

        entries.append(
            {
                "institution": institution_clean[:255],
                "degree": degree_match.group(1).strip() if degree_match else None,
                "branch": branch_match.group(1).strip() if branch_match else None,
                "start_year": min(years) if len(years) >= 2 else None,
                "graduation_year": max(years) if years else None,
                "cgpa": cgpa_val,
                "grade_scale": grade_scale,
                "description": joined[:500] if block_text else None,
            }
        )

    return entries


def _extract_experience(lines: list[str], *, force_internship: bool = False) -> list[dict[str, Any]]:
    if not lines:
        return []

    entries: list[dict[str, Any]] = []
    current_entry: dict[str, Any] | None = None

    for line in lines:
        is_bullet = line.startswith(("•", "-", "*", "▪"))
        date_match = _YEAR_RANGE_RE.search(line)

        if not is_bullet and (date_match or "|" in line or " at " in line.lower() or current_entry is None):
            if current_entry is not None:
                entries.append(current_entry)

            header = line
            start_date = date_match.group(1) if date_match else None
            end_date = date_match.group(2) if date_match else None
            is_current = bool(end_date and end_date.lower() in {"present", "current"})
            if date_match:
                header = header.replace(date_match.group(0), "").strip(" |,-–—")

            parts = [p.strip() for p in re.split(r"\s*[|@–—]\s*|\s+at\s+", header) if p.strip()]
            title = parts[0] if parts else header or "Role"
            company = parts[1] if len(parts) > 1 else "Organization"
            is_intern = force_internship or ("intern" in title.lower())

            current_entry = {
                "company": company[:255],
                "title": title[:255],
                "experience_type": "internship" if is_intern else "full_time",
                "is_internship": is_intern,
                "start_date": start_date,
                "end_date": end_date,
                "is_current": is_current,
                "description": None,
                "achievements": [],
            }
        elif current_entry is not None:
            cleaned_bullet = line.lstrip("•-*▪ ").strip()
            if cleaned_bullet:
                current_entry["achievements"].append(cleaned_bullet)

    if current_entry is not None:
        for item in entries + [current_entry]:
            if item["achievements"] and not item["description"]:
                item["description"] = " ".join(item["achievements"][:2])
        entries.append(current_entry)

    return entries


def _extract_projects(lines: list[str], nlp: Language) -> list[dict[str, Any]]:
    if not lines:
        return []

    projects: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for line in lines:
        is_bullet = line.startswith(("•", "-", "*", "▪"))
        if not is_bullet and (current is None or "|" in line or len(line) <= 90):
            if current is not None and (current["highlights"] or current["description"] or "|" in line):
                projects.append(current)
                current = None

            if current is None:
                urls = _URL_RE.findall(line)
                cleaned_line = _URL_RE.sub("", line).strip(" |,-–—")
                parts = [p.strip() for p in cleaned_line.split("|") if p.strip()]
                title = parts[0] if parts else cleaned_line or "Project"
                stack_raw = parts[1] if len(parts) > 1 else ""
                stack_tokens = [s.strip() for s in re.split(r"[,;/]+", stack_raw) if s.strip()]
                # Also detect known skills in title/stack
                _, detected_tools = _extract_skills(cleaned_line, stack_tokens, nlp)
                norm_stack = [s.canonical_name for s in normalize_skill_list(stack_tokens + detected_tools)]

                repo_url = next((u for u in urls if "github.com" in u.lower()), None)
                project_url = next((u for u in urls if u != repo_url), None)

                current = {
                    "title": title[:255],
                    "description": None,
                    "tech_stack": norm_stack,
                    "project_url": project_url,
                    "repo_url": repo_url,
                    "highlights": [],
                }
                continue

        if current is not None:
            cleaned = line.lstrip("•-*▪ ").strip()
            if cleaned:
                current["highlights"].append(cleaned)
                if not current["description"]:
                    current["description"] = cleaned

    if current is not None:
        projects.append(current)

    return projects


def _extract_certifications(lines: list[str]) -> list[dict[str, Any]]:
    certs: list[dict[str, Any]] = []
    for line in lines:
        cleaned = line.lstrip("•-*▪ ").strip()
        if not cleaned:
            continue
        urls = _URL_RE.findall(cleaned)
        no_url = _URL_RE.sub("", cleaned).strip(" |,-–—")
        year_match = _YEAR_RE.search(no_url)
        parts = [p.strip() for p in re.split(r"\s*[|–—\-]\s*", no_url) if p.strip()]
        name = parts[0] if parts else no_url
        issuer = parts[1] if len(parts) > 1 and not _YEAR_RE.fullmatch(parts[1]) else None
        certs.append(
            {
                "name": name[:255],
                "issuer": issuer[:255] if issuer else None,
                "issue_date": year_match.group(1) if year_match else None,
                "credential_url": urls[0] if urls else None,
            }
        )
    return certs


def _extract_achievements(lines: list[str]) -> list[str]:
    return [line.lstrip("•-*▪ ").strip() for line in lines if line.lstrip("•-*▪ ").strip()]


def parse_resume_bytes(*, data: bytes, extension: str) -> ParsedResumeResult:
    """Extract raw text and structured NLP metadata from a PDF or DOCX resume."""
    ext = extension.lower()
    if ext == ".pdf":
        raw_text = extract_text_from_pdf(data)
    elif ext == ".docx":
        raw_text = extract_text_from_docx(data)
    else:
        raise ResumeParseError(f"Unsupported extension '{extension}' for resume parsing.")

    nlp, engine_label = get_spacy_nlp()
    if ext == ".docx":
        engine_label = engine_label.replace("pymupdf", "python-docx")

    sections = _split_into_sections(raw_text)
    contact = _extract_contact(raw_text, sections.get("header", []))
    skills, technical_tools = _extract_skills(raw_text, sections.get("skills", []), nlp)
    education = _extract_education(sections.get("education", []))
    work_experience = _extract_experience(sections.get("experience", []), force_internship=False)
    internships = _extract_experience(sections.get("internships", []), force_internship=True)
    combined_experience = work_experience + internships
    projects = _extract_projects(sections.get("projects", []), nlp)
    certifications = _extract_certifications(sections.get("certifications", []))
    achievements = _extract_achievements(sections.get("achievements", []))

    extracted_json: dict[str, Any] = {
        "contact": contact,
        "education": education,
        "skills": skills,
        "technical_tools": technical_tools,
        "projects": projects,
        "experience": combined_experience,
        "internships": [item for item in combined_experience if item.get("is_internship")],
        "certifications": certifications,
        "achievements": achievements,
    }

    return ParsedResumeResult(
        raw_text=raw_text,
        parser_engine=engine_label,
        extracted_json=extracted_json,
    )
