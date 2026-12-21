"""Neon PostgreSQL persistence and versioned reprocessing for NLP job extraction."""

from datetime import UTC, datetime
import hashlib
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.discovered_job import DiscoveredJob
from app.models.job_extraction_result import JobExtractionResult
from app.models.job_qualification import JobQualification
from app.models.job_requirement import JobRequirement
from app.models.job_responsibility import JobResponsibility
from app.models.job_skill import JobSkill
from app.models.skill_taxonomy import SkillTaxonomyEntry
from applypilot_ml.nlp.job_nlp_processor import MODEL_VERSION, process_job_description
from applypilot_ml.nlp.taxonomy import (
    SkillTaxonomyMatcher,
    TaxonomySkillSpec,
    load_default_taxonomy,
)


def ensure_default_skill_taxonomy(db: Session) -> list[SkillTaxonomyEntry]:
    """Seed Neon skill_taxonomy table from default_taxonomy.json if empty."""
    existing = list(db.scalars(select(SkillTaxonomyEntry)))
    if existing:
        return existing

    version, specs = load_default_taxonomy()
    created: list[SkillTaxonomyEntry] = []
    for spec in specs:
        row = SkillTaxonomyEntry(
            id=uuid4(),
            canonical_name=spec.canonical_name,
            category=spec.category,
            skill_type=spec.skill_type,
            aliases=list(spec.aliases),
            taxonomy_version=version,
            is_active=True,
        )
        db.add(row)
        created.append(row)
    db.commit()
    return created


def build_taxonomy_matcher_from_db(
    db: Session,
) -> tuple[SkillTaxonomyMatcher, dict[str, UUID], str]:
    """Build a SkillTaxonomyMatcher and canonical->UUID map from active Neon taxonomy rows."""
    rows = ensure_default_skill_taxonomy(db)
    active_rows = [r for r in rows if r.is_active]

    specs: list[TaxonomySkillSpec] = []
    id_map: dict[str, UUID] = {}
    version_parts: list[str] = []

    for r in sorted(active_rows, key=lambda x: x.canonical_name.lower()):
        specs.append(
            TaxonomySkillSpec(
                canonical_name=r.canonical_name,
                category=r.category,
                skill_type=r.skill_type,
                aliases=tuple(str(a).lower() for a in (r.aliases or [])),
                taxonomy_version=r.taxonomy_version,
            )
        )
        id_map[r.canonical_name] = r.id
        version_parts.append(f"{r.canonical_name}:{r.taxonomy_version}:{','.join(r.aliases or [])}")

    base_ver = active_rows[0].taxonomy_version if active_rows else "2026.12.v1"
    digest = hashlib.sha256("|".join(version_parts).encode("utf-8")).hexdigest()[:8]
    effective_version = f"{base_ver}+{digest}"
    return SkillTaxonomyMatcher(specs, taxonomy_version=effective_version), id_map, effective_version


def process_discovered_job(
    db: Session,
    job: DiscoveredJob,
    *,
    model_version: str = MODEL_VERSION,
    force: bool = False,
) -> JobExtractionResult:
    """Process or reprocess a DiscoveredJob via spaCy NLP and persist structured records in Neon."""
    matcher, taxonomy_id_map, taxonomy_version = build_taxonomy_matcher_from_db(db)

    latest = db.scalar(
        select(JobExtractionResult).where(
            JobExtractionResult.discovered_job_id == job.id,
            JobExtractionResult.is_latest.is_(True),
        )
    )
    if (
        latest is not None
        and not force
        and latest.model_version == model_version
        and latest.taxonomy_version == taxonomy_version
    ):
        return latest

    now = datetime.now(UTC)
    if latest is not None:
        latest.is_latest = False
        db.add(latest)
        db.flush()

    output = process_job_description(
        title=job.title,
        company_name=job.company_name,
        raw_description=job.description,
        location=job.location,
        work_mode_hint=job.work_mode if job.work_mode != "unknown" else None,
        taxonomy=matcher,
        model_version=model_version,
    )

    extraction = JobExtractionResult(
        id=uuid4(),
        discovered_job_id=job.id,
        model_version=output.model_version,
        taxonomy_version=output.taxonomy_version,
        extraction_status="completed",
        is_latest=True,
        cleaned_description=output.cleaned_description,
        original_description=output.original_description,
        normalized_title=output.normalized_title,
        company_name=output.company_name,
        location_extracted=output.location_extracted,
        work_mode_extracted=output.work_mode_extracted,
        overall_confidence=output.overall_confidence,
        structured_payload=output.structured_payload,
        processed_at=now,
    )
    db.add(extraction)
    db.flush()

    req = db.scalar(
        select(JobRequirement).where(JobRequirement.discovered_job_id == job.id)
    )
    if req is None:
        req = JobRequirement(
            id=uuid4(),
            discovered_job_id=job.id,
            extraction_result_id=extraction.id,
            processed_at=now,
            confidence=output.requirements.confidence,
            model_version=output.model_version,
            taxonomy_version=output.taxonomy_version,
        )

    req.extraction_result_id = extraction.id
    req.degree_requirements = output.requirements.degree_requirements
    req.degree_status = output.requirements.degree_status
    req.graduation_year_min = output.requirements.graduation_year_min
    req.graduation_year_max = output.requirements.graduation_year_max
    req.graduation_year_status = output.requirements.graduation_year_status
    req.min_cgpa = output.requirements.min_cgpa
    req.cgpa_status = output.requirements.cgpa_status
    req.min_experience_years = output.requirements.min_experience_years
    req.max_experience_years = output.requirements.max_experience_years
    req.experience_status = output.requirements.experience_status
    req.location_restrictions = output.requirements.location_restrictions
    req.location_status = output.requirements.location_status
    req.work_mode = output.requirements.work_mode
    req.internship_duration_months = output.requirements.internship_duration_months
    req.internship_duration_status = output.requirements.internship_duration_status
    req.hard_requirements = output.requirements.hard_requirements
    req.preferred_summary = output.requirements.preferred_summary
    req.confidence = output.requirements.confidence
    req.model_version = output.model_version
    req.taxonomy_version = output.taxonomy_version
    req.processed_at = now
    db.add(req)

    for sk in output.skills:
        db.add(
            JobSkill(
                id=uuid4(),
                discovered_job_id=job.id,
                extraction_result_id=extraction.id,
                taxonomy_id=taxonomy_id_map.get(sk.normalized_name),
                raw_mention=sk.raw_mention,
                normalized_name=sk.normalized_name,
                skill_type=sk.skill_type,
                category=sk.category,
                requirement_type=sk.requirement_type,
                confidence=sk.confidence,
            )
        )

    for idx, (resp_text, conf) in enumerate(output.responsibilities):
        db.add(
            JobResponsibility(
                id=uuid4(),
                discovered_job_id=job.id,
                extraction_result_id=extraction.id,
                order_index=idx,
                description=resp_text,
                confidence=conf,
            )
        )

    for idx, (q_type, q_text, conf) in enumerate(output.qualifications):
        db.add(
            JobQualification(
                id=uuid4(),
                discovered_job_id=job.id,
                extraction_result_id=extraction.id,
                qualification_type=q_type,
                order_index=idx,
                description=q_text,
                confidence=conf,
            )
        )

    db.commit()
    db.refresh(extraction)
    return extraction


def reprocess_jobs(
    db: Session,
    *,
    force: bool = False,
    model_version: str = MODEL_VERSION,
) -> dict[str, int | str]:
    """Reprocess discovered jobs whose model_version or taxonomy_version is outdated (or all if force=True)."""
    _, _, effective_taxonomy_version = build_taxonomy_matcher_from_db(db)
    jobs = list(db.scalars(select(DiscoveredJob)))

    processed = 0
    skipped = 0
    for job in jobs:
        latest = db.scalar(
            select(JobExtractionResult).where(
                JobExtractionResult.discovered_job_id == job.id,
                JobExtractionResult.is_latest.is_(True),
            )
        )
        if (
            not force
            and latest is not None
            and latest.model_version == model_version
            and latest.taxonomy_version == effective_taxonomy_version
        ):
            skipped += 1
            continue
        process_discovered_job(db, job, model_version=model_version, force=True)
        processed += 1

    return {
        "total_jobs": len(jobs),
        "processed_count": processed,
        "skipped_up_to_date": skipped,
        "model_version": model_version,
        "taxonomy_version": effective_taxonomy_version,
    }
