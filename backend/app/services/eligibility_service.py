"""Separate rule-based Eligibility Service & DB-to-ML feature input builders."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.discovered_job import DiscoveredJob
from app.models.education import Education
from app.models.experience import Experience
from app.models.preference import ApplicationPreference
from app.models.profile import UserProfile
from app.models.project import Project
from app.models.resume import Resume
from app.models.skill import UserSkill
from ml.inference.recommender import EligibilityEvaluation, HardEligibilityEngine
from ml.preprocessing.feature_engineering import CandidateFeatureInput, JobFeatureInput


def _safe_float(val: Decimal | float | int | None) -> float | None:
    if val is None:
        return None
    return float(val)


def build_job_feature_input(db_job: DiscoveredJob) -> tuple[JobFeatureInput, list[str]]:
    """Build structured JobFeatureInput + location_restrictions from Phase 3/4 Neon records."""
    latest_ext = db_job.extraction_results[0] if getattr(db_job, "extraction_results", None) else None
    req_row = latest_ext.requirements if latest_ext is not None else None

    if latest_ext is not None:
        req_skills = [s.normalized_name for s in latest_ext.skills if s.requirement_type == "required"]
        pref_skills = [
            s.normalized_name
            for s in latest_ext.skills
            if s.requirement_type in {"preferred", "optional"}
        ]
        resps = [r.description for r in latest_ext.responsibilities]
        desc = latest_ext.cleaned_description or db_job.description
    else:
        req_skills = list(db_job.required_skills or [])
        pref_skills = list(db_job.preferred_skills or [])
        resps = []
        desc = db_job.description

    if req_row is not None:
        edu_reqs = list(req_row.degree_requirements or [])
        grad_min = req_row.graduation_year_min
        grad_max = req_row.graduation_year_max
        min_cgpa = _safe_float(req_row.min_cgpa)
        min_exp = req_row.min_experience_years
        max_exp = req_row.max_experience_years
        loc_restrictions = list(req_row.location_restrictions or [])
        work_mode = req_row.work_mode if req_row.work_mode != "UNKNOWN" else db_job.work_mode
    else:
        edu_reqs = list(db_job.education_requirements or [])
        grad_min = db_job.graduation_year_min
        grad_max = db_job.graduation_year_max
        min_cgpa = _safe_float(db_job.min_cgpa)
        min_exp = db_job.min_experience_years
        max_exp = db_job.max_experience_years
        loc_restrictions = [db_job.location] if db_job.location else []
        work_mode = db_job.work_mode

    return (
        JobFeatureInput(
            job_id=str(db_job.id),
            title=db_job.title,
            company_name=db_job.company_name,
            required_skills=req_skills,
            preferred_skills=pref_skills,
            responsibilities=resps,
            description=desc,
            education_requirements=edu_reqs,
            graduation_year_min=grad_min,
            graduation_year_max=grad_max,
            min_cgpa=min_cgpa,
            min_experience_years=min_exp,
            max_experience_years=max_exp,
            employment_type=db_job.employment_type,
            work_mode=work_mode,
            location=db_job.location,
        ),
        loc_restrictions,
    )


def build_candidate_feature_input(
    db: Session,
    *,
    resume: Resume,
    user_id: UUID,
) -> tuple[CandidateFeatureInput, dict[str, Any]]:
    """Assemble per-resume + user-profile CandidateFeatureInput & eligibility context."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    prefs = db.scalar(select(ApplicationPreference).where(ApplicationPreference.user_id == user_id))
    user_skills = list(db.scalars(select(UserSkill).where(UserSkill.user_id == user_id)))
    edu_rows = list(db.scalars(select(Education).where(Education.user_id == user_id)))
    proj_rows = list(db.scalars(select(Project).where(Project.user_id == user_id)))
    exp_rows = list(db.scalars(select(Experience).where(Experience.user_id == user_id)))

    extracted = resume.extracted_data.extracted_json if resume.extracted_data else (resume.parsed_data or {})
    parsed_skills = [
        str(s.get("normalized_name") or s.get("name") or "")
        for s in (extracted.get("skills") or [])
        if isinstance(s, dict)
    ]

    # Scope skills to THIS resume slot (+ manual un-scoped user skills) so the 3 resumes stay differentiated;
    # fall back to profile.skills only if no resume-specific skills exist.
    scoped_user_skills = [
        us.normalized_name
        for us in user_skills
        if us.source_resume_id in (None, resume.id)
    ]
    resume_scoped = [s for s in (parsed_skills + scoped_user_skills) if s]
    if not resume_scoped and profile and profile.skills:
        resume_scoped = [s for s in profile.skills if s]
    combined_skills = list(dict.fromkeys(resume_scoped))

    parsed_projects = [
        f"{p.get('title', '')}: {p.get('description', '')} {' '.join(p.get('tech_stack') or [])}".strip()
        for p in (extracted.get("projects") or [])
        if isinstance(p, dict)
    ]
    db_projects = [
        f"{p.title}: {p.description or ''} {' '.join(p.tech_stack or [])}".strip()
        for p in proj_rows
        if p.source_resume_id in (None, resume.id)
    ]
    project_texts = [t for t in (parsed_projects + db_projects) if t]

    parsed_exps = [
        f"{e.get('title', '')} at {e.get('company', '')}: {e.get('description', '')}".strip()
        for e in (extracted.get("experience") or [])
        if isinstance(e, dict)
    ]
    db_exps = [
        f"{e.title} at {e.company}: {e.description or ''}".strip()
        for e in exp_rows
        if e.source_resume_id in (None, resume.id)
    ]
    exp_texts = [t for t in (parsed_exps + db_exps) if t]

    # Education precedence: verified/latest Education row -> UserProfile fields -> parsed resume education
    primary_edu = edu_rows[0] if edu_rows else None
    parsed_edu_list = extracted.get("education") or []
    parsed_edu = parsed_edu_list[0] if parsed_edu_list and isinstance(parsed_edu_list[0], dict) else {}

    degree = (
        (primary_edu.degree if primary_edu and primary_edu.degree else None)
        or (profile.degree if profile and profile.degree else None)
        or parsed_edu.get("degree")
    )
    branch = (
        (primary_edu.branch if primary_edu and primary_edu.branch else None)
        or (profile.branch if profile and profile.branch else None)
        or parsed_edu.get("branch")
    )
    grad_year = (
        (primary_edu.graduation_year if primary_edu and primary_edu.graduation_year is not None else None)
        or (profile.graduation_year if profile and profile.graduation_year is not None else None)
        or parsed_edu.get("graduation_year")
    )
    cgpa = (
        _safe_float(primary_edu.cgpa)
        if primary_edu and primary_edu.cgpa is not None
        else (
            _safe_float(profile.cgpa)
            if profile and profile.cgpa is not None
            else _safe_float(parsed_edu.get("cgpa"))
        )
    )
    yoe = profile.years_of_experience if profile else None

    cand_input = CandidateFeatureInput(
        resume_id=str(resume.id),
        slot_number=resume.slot_number,
        resume_title=resume.title,
        skills=combined_skills,
        project_texts=project_texts,
        experience_texts=exp_texts,
        years_of_experience=yoe,
        degree=degree,
        branch=branch,
        graduation_year=int(grad_year) if grad_year is not None else None,
        cgpa=cgpa,
        preferred_roles=list(prefs.target_roles) if prefs and prefs.target_roles else [],
        preferred_locations=list(prefs.preferred_locations) if prefs and prefs.preferred_locations else [],
        work_mode_preference=prefs.remote_preference if prefs else None,
    )
    context = {
        "candidate_location": profile.location if profile else None,
        "strict_remote_only": bool(prefs and prefs.remote_preference == "remote" and not prefs.preferred_locations),
    }
    return cand_input, context


def evaluate_resume_job_eligibility(
    db: Session,
    *,
    user_id: UUID,
    resume: Resume,
    job: DiscoveredJob,
) -> EligibilityEvaluation:
    """Run rule-based eligibility separately from ML suitability prediction."""
    cand_in, ctx = build_candidate_feature_input(db, resume=resume, user_id=user_id)
    job_in, loc_restrictions = build_job_feature_input(job)
    return HardEligibilityEngine().evaluate(
        candidate=cand_in,
        job=job_in,
        candidate_location=ctx["candidate_location"],
        location_restrictions=loc_restrictions,
        strict_remote_only=ctx["strict_remote_only"],
    )
