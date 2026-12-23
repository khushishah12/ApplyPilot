"""Structured feature engineering and explainability signals for resume-job suitability prediction."""

from dataclasses import dataclass
import re
from typing import Any, Sequence

FEATURE_SCHEMA_VERSION = "2026.12.phase6.v1"

FEATURE_NAMES: tuple[str, ...] = (
    "transformer_similarity",
    "cross_encoder_score",
    "required_skill_coverage",
    "preferred_skill_coverage",
    "project_relevance",
    "experience_relevance",
    "education_compatibility",
    "graduation_year_compatibility",
    "role_relevance",
    "missing_required_count",
    "missing_required_ratio",
)

_TOKEN_RE = re.compile(r"[a-z0-9\+\#\.]{2,}")
_STOPWORDS = frozenset(
    {
        "and",
        "the",
        "for",
        "with",
        "using",
        "build",
        "built",
        "role",
        "engineer",
        "engineering",
        "developer",
        "intern",
        "internship",
        "senior",
        "junior",
        "focused",
        "work",
        "worked",
        "experience",
        "required",
        "preferred",
        "skills",
    }
)

_SKILL_ALIASES: dict[str, str] = {
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "ml": "machine learning",
    "nlp": "natural language processing",
    "dl": "deep learning",
    "k8s": "kubernetes",
    "postgres": "postgresql",
    "nextjs": "next.js",
    "next": "next.js",
    "sklearn": "scikit-learn",
    "spark": "apache spark",
    "kafka": "apache kafka",
    "airflow": "apache airflow",
}

_DEGREE_SYNONYMS: dict[str, set[str]] = {
    "bachelor": {"b.tech", "btech", "b.e", "be", "b.s", "bs", "bsc", "bachelor", "bachelors", "undergraduate"},
    "master": {"m.tech", "mtech", "m.s", "ms", "msc", "master", "masters", "graduate"},
    "phd": {"phd", "ph.d", "doctorate"},
    "cs_it": {
        "computer science",
        "cs",
        "cse",
        "information technology",
        "it",
        "software engineering",
        "data science",
        "artificial intelligence",
        "ai",
        "ece",
    },
}


def canonicalize_skill(raw: str) -> str:
    cleaned = " ".join(raw.strip().lower().split())
    return _SKILL_ALIASES.get(cleaned, cleaned)


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in _TOKEN_RE.findall(text.lower())
        if tok not in _STOPWORDS and len(tok) >= 2
    }


def _jaccard_overlap(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _coverage_ratio(candidate_tokens: set[str], target_tokens: set[str]) -> float:
    if not target_tokens:
        return 0.0
    return len(candidate_tokens & target_tokens) / len(target_tokens)


def _degree_bucket(text: str) -> set[str]:
    lowered = text.lower()
    buckets: set[str] = set()
    for bucket, terms in _DEGREE_SYNONYMS.items():
        if any(term in lowered for term in terms):
            buckets.add(bucket)
    return buckets


@dataclass(frozen=True)
class CandidateFeatureInput:
    """Structured candidate + resume signals for Phase 6 feature extraction."""

    resume_id: str
    slot_number: int
    resume_title: str
    skills: Sequence[str]
    project_texts: Sequence[str]
    experience_texts: Sequence[str]
    years_of_experience: int | None = None
    degree: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    cgpa: float | None = None
    preferred_roles: Sequence[str] = ()
    preferred_locations: Sequence[str] = ()
    work_mode_preference: str | None = None


@dataclass(frozen=True)
class JobFeatureInput:
    """Structured job signals extracted in Phases 3 & 4."""

    job_id: str
    title: str
    company_name: str
    required_skills: Sequence[str]
    preferred_skills: Sequence[str]
    responsibilities: Sequence[str]
    description: str
    education_requirements: Sequence[str] = ()
    graduation_year_min: int | None = None
    graduation_year_max: int | None = None
    min_cgpa: float | None = None
    min_experience_years: int | None = None
    max_experience_years: int | None = None
    employment_type: str = "full_time"
    work_mode: str = "unknown"
    location: str | None = None


@dataclass(frozen=True)
class ExtractedPairFeatures:
    """Engineered numeric features plus human-readable match explanation signals."""

    features: dict[str, float]
    feature_vector: list[float]
    matched_required_skills: list[str]
    missing_required_skills: list[str]
    matched_preferred_skills: list[str]
    missing_preferred_skills: list[str]
    strengths: list[str]
    weaknesses: list[str]


def compute_education_compatibility(
    candidate_degree: str | None,
    candidate_branch: str | None,
    job_education_requirements: Sequence[str],
) -> float:
    """Score education compatibility in [0.0, 1.0], keeping unknown fields neutral (0.5)."""
    reqs = [r.strip() for r in job_education_requirements if r and r.strip().upper() != "UNKNOWN"]
    if not reqs:
        return 0.75 if (candidate_degree or candidate_branch) else 0.5

    cand_text = " ".join(part for part in (candidate_degree, candidate_branch) if part)
    if not cand_text.strip():
        return 0.5

    cand_buckets = _degree_bucket(cand_text)
    req_text = " ".join(reqs)
    req_buckets = _degree_bucket(req_text)

    if not req_buckets or not cand_buckets:
        tok_overlap = _jaccard_overlap(_tokenize(cand_text), _tokenize(req_text))
        return round(min(1.0, 0.5 + 0.5 * tok_overlap), 4)

    # Check level mismatch (e.g. strictly PhD required when candidate has Bachelor)
    if "phd" in req_buckets and "phd" not in cand_buckets and "bachelor" in cand_buckets:
        return 0.15
    if "master" in req_buckets and not ({"master", "phd"} & cand_buckets):
        return 0.35

    overlap = len(cand_buckets & req_buckets) / len(req_buckets)
    return round(min(1.0, 0.4 + 0.6 * overlap), 4)


def compute_graduation_year_compatibility(
    candidate_grad_year: int | None,
    job_grad_min: int | None,
    job_grad_max: int | None,
) -> float:
    """Score graduation year fit: 1.0 inside window, 0.5 if either side missing, 0.0-0.25 if outside."""
    if job_grad_min is None and job_grad_max is None:
        return 0.8 if candidate_grad_year is not None else 0.5
    if candidate_grad_year is None:
        return 0.5

    lo = job_grad_min if job_grad_min is not None else candidate_grad_year
    hi = job_grad_max if job_grad_max is not None else candidate_grad_year
    if lo <= candidate_grad_year <= hi:
        return 1.0

    distance = min(abs(candidate_grad_year - lo), abs(candidate_grad_year - hi))
    if distance == 1:
        return 0.25
    return 0.0


def extract_pair_features(
    *,
    candidate: CandidateFeatureInput,
    job: JobFeatureInput,
    transformer_similarity: float,
    cross_encoder_score: float,
) -> ExtractedPairFeatures:
    """Compute all 11 Phase 6 features and explanation bullets for a (resume, job) pair."""
    cand_skills_norm = {canonicalize_skill(s): s for s in candidate.skills if s and s.strip()}

    req_norm_pairs = [(canonicalize_skill(s), s) for s in job.required_skills if s and s.strip()]
    pref_norm_pairs = [(canonicalize_skill(s), s) for s in job.preferred_skills if s and s.strip()]

    # Deduplicate by normalized key while keeping original display label
    req_seen: dict[str, str] = {}
    for norm, orig in req_norm_pairs:
        req_seen.setdefault(norm, orig)
    pref_seen: dict[str, str] = {}
    for norm, orig in pref_norm_pairs:
        pref_seen.setdefault(norm, orig)

    matched_req = [orig for norm, orig in req_seen.items() if norm in cand_skills_norm]
    missing_req = [orig for norm, orig in req_seen.items() if norm not in cand_skills_norm]

    matched_pref = [orig for norm, orig in pref_seen.items() if norm in cand_skills_norm]
    missing_pref = [orig for norm, orig in pref_seen.items() if norm not in cand_skills_norm]

    req_cov = len(matched_req) / len(req_seen) if req_seen else 0.5
    pref_cov = len(matched_pref) / len(pref_seen) if pref_seen else 0.5
    missing_count = float(len(missing_req))
    missing_ratio = (len(missing_req) / len(req_seen)) if req_seen else 0.0

    job_target_tokens = _tokenize(
        " ".join(
            [
                job.title,
                *job.required_skills,
                *job.preferred_skills,
                *job.responsibilities,
                job.description,
            ]
        )
    )
    proj_tokens = _tokenize(" ".join(candidate.project_texts))
    exp_tokens = _tokenize(" ".join(candidate.experience_texts))

    proj_cov = _coverage_ratio(proj_tokens, _tokenize(" ".join([*job.required_skills, *job.responsibilities, job.title])))
    if not candidate.project_texts:
        project_relevance = 0.0
    else:
        project_relevance = min(1.0, 0.65 * proj_cov + 0.35 * _jaccard_overlap(proj_tokens, job_target_tokens) * 2.0)

    exp_cov = _coverage_ratio(exp_tokens, _tokenize(" ".join([job.title, *job.required_skills, *job.responsibilities])))
    years_score = 0.5
    if job.min_experience_years is not None and candidate.years_of_experience is not None:
        if candidate.years_of_experience >= job.min_experience_years:
            years_score = 1.0
        elif job.min_experience_years > 0:
            years_score = max(0.0, candidate.years_of_experience / job.min_experience_years)
    elif job.employment_type == "internship":
        years_score = 0.85 if (candidate.years_of_experience or 0) <= 2 else 0.7

    if not candidate.experience_texts and candidate.years_of_experience is None:
        experience_relevance = 0.25 if job.employment_type == "internship" else 0.1
    else:
        experience_relevance = min(1.0, 0.55 * exp_cov + 0.45 * years_score)

    education_compat = compute_education_compatibility(
        candidate.degree,
        candidate.branch,
        job.education_requirements,
    )
    grad_year_compat = compute_graduation_year_compatibility(
        candidate.graduation_year,
        job.graduation_year_min,
        job.graduation_year_max,
    )

    job_title_tokens = _tokenize(job.title)
    role_texts = [candidate.resume_title, *candidate.preferred_roles]
    best_role_sim = 0.0
    for role_txt in role_texts:
        rt = _tokenize(role_txt)
        if rt and job_title_tokens:
            sim = max(
                _jaccard_overlap(rt, job_title_tokens),
                _coverage_ratio(rt, job_title_tokens) * 0.85,
            )
            best_role_sim = max(best_role_sim, sim)

    features = {
        "transformer_similarity": round(float(transformer_similarity), 4),
        "cross_encoder_score": round(float(cross_encoder_score), 4),
        "required_skill_coverage": round(float(req_cov), 4),
        "preferred_skill_coverage": round(float(pref_cov), 4),
        "project_relevance": round(float(project_relevance), 4),
        "experience_relevance": round(float(experience_relevance), 4),
        "education_compatibility": round(float(education_compat), 4),
        "graduation_year_compatibility": round(float(grad_year_compat), 4),
        "role_relevance": round(float(best_role_sim), 4),
        "missing_required_count": round(float(missing_count), 4),
        "missing_required_ratio": round(float(missing_ratio), 4),
    }

    strengths: list[str] = []
    weaknesses: list[str] = []
    if matched_req:
        strengths.append(f"Matches {len(matched_req)}/{len(req_seen)} required skills ({', '.join(matched_req[:4])})")
    if matched_pref:
        strengths.append(f"Covers preferred skills: {', '.join(matched_pref[:3])}")
    if transformer_similarity >= 0.65 or cross_encoder_score >= 0.70:
        strengths.append(
            f"Strong deep semantic fit (bi-encoder {transformer_similarity:.2f}, cross-encoder {cross_encoder_score:.2f})"
        )
    if project_relevance >= 0.45:
        strengths.append("Relevant project stack aligns with job deliverables")
    if best_role_sim >= 0.45:
        strengths.append(f"Resume track '{candidate.resume_title}' aligns directly with '{job.title}'")

    if missing_req:
        weaknesses.append(f"Missing {len(missing_req)} required skill(s): {', '.join(missing_req[:5])}")
    if not candidate.experience_texts and (job.min_experience_years or 0) >= 2:
        weaknesses.append(f"No prior work history recorded against {job.min_experience_years}+ yrs experience target")
    if grad_year_compat == 0.0:
        weaknesses.append("Graduation year falls outside job requirement window")
    if best_role_sim < 0.2:
        weaknesses.append(f"Resume title '{candidate.resume_title}' targets a different role specialization")

    vector = [features[name] for name in FEATURE_NAMES]
    return ExtractedPairFeatures(
        features=features,
        feature_vector=vector,
        matched_required_skills=matched_req,
        missing_required_skills=missing_req,
        matched_preferred_skills=matched_pref,
        missing_preferred_skills=missing_pref,
        strengths=strengths,
        weaknesses=weaknesses,
    )
