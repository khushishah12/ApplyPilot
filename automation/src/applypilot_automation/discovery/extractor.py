"""Structured job field extraction from raw API/RSS/career-page postings."""

from decimal import Decimal
import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from applypilot_automation.discovery.types import ExtractedJobFields, RawJobListing

_TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gh_src", "ref", "source"}
_COMPANY_SUFFIX_RE = re.compile(
    r"\b(inc\.?|incorporated|llc|ltd\.?|limited|corp\.?|corporation|co\.?|company|technologies|tech|pvt\.?|gmbh|plc)\b",
    re.I,
)

# Canonical skill aliases kept modular inside automation discovery
_SKILL_ALIASES: dict[str, str] = {
    "python": "Python",
    "python3": "Python",
    "py": "Python",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "java": "Java",
    "c++": "C++",
    "cpp": "C++",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
    "sql": "SQL",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "sqlalchemy": "SQLAlchemy",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "aws": "AWS",
    "gcp": "Google Cloud",
    "google cloud": "Google Cloud",
    "azure": "Azure",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "spacy": "spaCy",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "spark": "Apache Spark",
    "apache spark": "Apache Spark",
    "airflow": "Apache Airflow",
    "kafka": "Apache Kafka",
    "dbt": "dbt",
    "snowflake": "Snowflake",
    "git": "Git",
    "linux": "Linux",
    "playwright": "Playwright",
    "celery": "Celery",
}

_GRAD_YEAR_RE = re.compile(r"(?:class of|graduat(?:ing|ion)(?:\s+in|\s+year)?|batch of)\s*(202\d|203\d)", re.I)
_YEAR_LIST_RE = re.compile(r"\b(202[5-9]|203\d)\b")
_CGPA_REQ_RE = re.compile(r"(?:CGPA|GPA)\s*(?:>=|of|above|at least|:)?\s*(\d(?:\.\d{1,2})?)", re.I)
_EXP_RANGE_RE = re.compile(r"(\d+)\s*[-–to]+\s*(\d+)\s*\+?\s*years?(?:\s+of)?\s+experience", re.I)
_EXP_MIN_RE = re.compile(r"(\d+)\s*\+?\s*years?(?:\s+of)?\s+experience", re.I)
_DURATION_MONTHS_RE = re.compile(r"(\d{1,2})\s*[-–]?\s*months?(?:\s+internship)?", re.I)
_DURATION_WEEKS_RE = re.compile(r"(\d{1,2})\s*[-–]?\s*weeks?(?:\s+internship)?", re.I)
_COMP_RANGE_RE = re.compile(
    r"(\$|USD|INR|EUR|GBP|₹|€|£)\s*([\d,]+)(?:\s*(k|K))?\s*[-–to]+\s*(?:\$|USD|INR|EUR|GBP|₹|€|£)?\s*([\d,]+)(?:\s*(k|K))?(?:\s*(?:/|\s*per\s*)(year|yr|month|mo|hour|hr))?",
    re.I,
)
_EDU_TERMS = [
    ("B.Tech", re.compile(r"\b(b\.?tech|bachelor of technology)\b", re.I)),
    ("B.E.", re.compile(r"\b(b\.?e\.?|bachelor of engineering)\b", re.I)),
    ("B.S.", re.compile(r"\b(b\.?s\.?|b\.?sc\.?|bachelor(?:'s)?)\b", re.I)),
    ("M.S.", re.compile(r"\b(m\.?s\.?|m\.?sc\.?|master(?:'s)?)\b", re.I)),
    ("M.Tech", re.compile(r"\b(m\.?tech)\b", re.I)),
    ("Ph.D.", re.compile(r"\b(ph\.?d\.?|doctorate)\b", re.I)),
    ("Computer Science", re.compile(r"\b(computer science|cs)\b", re.I)),
    ("Data Science", re.compile(r"\b(data science)\b", re.I)),
    ("Engineering", re.compile(r"\b(software engineering|electrical engineering|engineering)\b", re.I)),
]


def strip_html_to_text(raw_html: str) -> str:
    """Convert raw HTML or mixed markup into clean readable plain text."""
    if not raw_html:
        return ""
    if "<" not in raw_html:
        return re.sub(r"\n{3,}", "\n\n", raw_html).strip()
    soup = BeautifulSoup(raw_html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln)
    return cleaned.strip()


def normalize_company_name(name: str) -> str:
    """Normalize company name while preserving brand identity."""
    cleaned = _COMPANY_SUFFIX_RE.sub("", name.lower())
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned).strip()
    return cleaned or name.strip().lower()


def normalize_job_title(title: str) -> str:
    """Normalize job title while preserving seniority and specialization tokens."""
    cleaned = title.lower()
    cleaned = re.sub(r"[\(\)\[\]]", " ", cleaned)
    cleaned = re.sub(r"[^a-z0-9+#./-]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def canonicalize_url(url: str | None) -> str | None:
    """Strip tracking query parameters and fragments from job URLs."""
    if not url or not url.strip():
        return None
    parts = urlsplit(url.strip())
    if not parts.scheme or not parts.netloc:
        return None
    filtered_q = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS
    ]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(filtered_q), ""))


def _detect_work_mode(title: str, location: str | None, description: str, hint: str | None) -> str:
    combined = " ".join(p for p in [hint or "", title, location or "", description[:600]] if p).lower()
    if "hybrid" in combined:
        return "hybrid"
    if any(tok in combined for tok in ("remote", "telecommute", "work from home", "wfh", "anywhere")):
        return "remote"
    if any(tok in combined for tok in ("on-site", "onsite", "in-office", "in person")):
        return "onsite"
    return "unknown"


def _detect_employment_type(title: str, description: str, hint: str | None) -> str:
    combined_title = f"{hint or ''} {title}".lower()
    if any(tok in combined_title for tok in ("intern", "internship", "co-op", "coop", "apprentice")):
        return "internship"
    if "part-time" in combined_title or "part time" in combined_title:
        return "part_time"
    if any(tok in combined_title for tok in ("contract", "freelance", "temporary")):
        return "contract"
    if "internship" in description[:400].lower() and "full-time" not in combined_title:
        return "internship"
    return "full_time"


def _detect_role_category(title: str, employment_type: str, description: str) -> str:
    t = f"{title} {description[:300]}".lower()
    is_intern = employment_type == "internship"
    if any(k in t for k in ("ai/ml", "machine learning", "ai engineer", "deep learning", "nlp", "llm", "artificial intelligence")):
        return "ai_ml_internship" if is_intern else "ai_ml"
    if any(k in t for k in ("data scien", "analytics", "quantitative")):
        return "data_science_internship" if is_intern else "data_science"
    if any(k in t for k in ("data engineer", "etl", "data platform", "analytics engineer")):
        return "data_engineering_internship" if is_intern else "data_engineering"
    if any(k in t for k in ("software", "backend", "frontend", "full-stack", "fullstack", "sde", "swe", "platform", "devops", "cloud")):
        return "software_engineering_internship" if is_intern else "software_engineering"
    return "general_internship" if is_intern else "general"


def _extract_skills_split(description: str, tags: list[str]) -> tuple[list[str], list[str]]:
    lower_desc = description.lower()
    pref_idx = -1
    for marker in ("preferred qualifications", "nice to have", "bonus points", "preferred skills", "good to have"):
        pos = lower_desc.find(marker)
        if pos != -1 and (pref_idx == -1 or pos < pref_idx):
            pref_idx = pos

    req_text = lower_desc[:pref_idx] if pref_idx != -1 else lower_desc
    pref_text = lower_desc[pref_idx:] if pref_idx != -1 else ""

    req_skills: list[str] = []
    pref_skills: list[str] = []
    seen_req: set[str] = set()
    seen_pref: set[str] = set()

    for alias, canonical in _SKILL_ALIASES.items():
        pattern = re.compile(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", re.I)
        if pattern.search(req_text) or any(alias == t.lower() for t in tags):
            if canonical not in seen_req:
                seen_req.add(canonical)
                req_skills.append(canonical)
        elif pref_text and pattern.search(pref_text):
            if canonical not in seen_req and canonical not in seen_pref:
                seen_pref.add(canonical)
                pref_skills.append(canonical)

    return req_skills, pref_skills


def _extract_compensation(
    raw: RawJobListing, description: str
) -> tuple[int | None, int | None, str | None, str | None]:
    if raw.compensation_min is not None or raw.compensation_max is not None:
        return (
            raw.compensation_min,
            raw.compensation_max,
            raw.compensation_currency,
            raw.compensation_period,
        )
    m = _COMP_RANGE_RE.search(description)
    if not m:
        return None, None, None, None
    sym, low_s, low_k, high_s, high_k, period_s = m.groups()
    low = int(low_s.replace(",", "")) * (1000 if low_k else 1)
    high = int(high_s.replace(",", "")) * (1000 if high_k else 1)
    curr_map = {"$": "USD", "₹": "INR", "€": "EUR", "£": "GBP"}
    currency = curr_map.get(sym, sym.upper())
    period_map = {"yr": "yearly", "year": "yearly", "mo": "monthly", "month": "monthly", "hr": "hourly", "hour": "hourly"}
    period = period_map.get((period_s or "").lower(), "yearly" if low >= 20000 else "monthly")
    return low, high, currency, period


def extract_job_fields(raw: RawJobListing) -> ExtractedJobFields:
    """Extract clean structured fields from a raw job listing."""
    title = re.sub(r"\s+", " ", raw.title).strip()
    company = re.sub(r"\s+", " ", raw.company_name).strip()
    description = strip_html_to_text(raw.description_raw)
    location = re.sub(r"\s+", " ", raw.location).strip() if raw.location else None

    work_mode = _detect_work_mode(title, location, description, raw.work_mode_hint)
    employment_type = _detect_employment_type(title, description, raw.employment_type_hint)
    role_category = _detect_role_category(title, employment_type, description)
    req_skills, pref_skills = _extract_skills_split(description, raw.tags)

    edu_reqs = [label for label, pat in _EDU_TERMS if pat.search(description)]

    grad_years = [int(y) for y in _GRAD_YEAR_RE.findall(description)]
    if not grad_years and ("graduat" in description.lower() or "class of" in description.lower()):
        grad_years = [int(y) for y in _YEAR_LIST_RE.findall(description)]
    grad_min = min(grad_years) if grad_years else None
    grad_max = max(grad_years) if grad_years else None

    cgpa_match = _CGPA_REQ_RE.search(description)
    min_cgpa = Decimal(cgpa_match.group(1)) if cgpa_match else None

    min_exp: int | None = None
    max_exp: int | None = None
    exp_range = _EXP_RANGE_RE.search(description)
    if exp_range:
        min_exp, max_exp = int(exp_range.group(1)), int(exp_range.group(2))
    else:
        exp_single = _EXP_MIN_RE.search(description)
        if exp_single:
            min_exp = int(exp_single.group(1))

    duration_months: int | None = None
    if employment_type == "internship":
        m_mo = _DURATION_MONTHS_RE.search(description)
        m_wk = _DURATION_WEEKS_RE.search(description)
        if m_mo:
            duration_months = int(m_mo.group(1))
        elif m_wk:
            duration_months = max(1, round(int(m_wk.group(1)) / 4))

    comp_min, comp_max, comp_curr, comp_period = _extract_compensation(raw, description)
    canon_url = canonicalize_url(raw.original_job_url)
    direct_url = canonicalize_url(raw.direct_apply_url) or raw.direct_apply_url or raw.original_job_url

    norm_title = normalize_job_title(title)
    norm_company = normalize_company_name(company)

    fingerprint_raw = "|".join(
        [
            norm_company,
            norm_title,
            description[:1500],
            (location or "").lower(),
            work_mode,
            employment_type,
            str(raw.deadline.isoformat() if raw.deadline else ""),
            str(comp_min or ""),
            str(comp_max or ""),
        ]
    )
    fingerprint = hashlib.sha256(fingerprint_raw.encode("utf-8", errors="ignore")).hexdigest()

    return ExtractedJobFields(
        title=title[:300],
        normalized_title=norm_title[:300],
        company_name=company[:255],
        normalized_company=norm_company[:255],
        description=description,
        location=location[:255] if location else None,
        work_mode=work_mode,
        employment_type=employment_type,
        role_category=role_category,
        required_skills=req_skills,
        preferred_skills=pref_skills,
        education_requirements=edu_reqs,
        graduation_year_min=grad_min,
        graduation_year_max=grad_max,
        min_cgpa=min_cgpa,
        min_experience_years=min_exp,
        max_experience_years=max_exp,
        internship_duration_months=duration_months,
        compensation_min=comp_min,
        compensation_max=comp_max,
        compensation_currency=comp_curr,
        compensation_period=comp_period,
        posting_date=raw.posting_date,
        deadline=raw.deadline,
        canonical_url=canon_url,
        original_job_url=raw.original_job_url,
        direct_apply_url=direct_url,
        content_fingerprint=fingerprint,
    )
