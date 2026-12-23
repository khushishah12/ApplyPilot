"""Backend ML inference, Neon model-registry sync, 3-resume ranking, and feedback service."""

from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.discovered_job import DiscoveredJob
from app.models.ml_models import (
    MLEvaluationSummary,
    MLModel,
    MLModelFeedback,
    MLModelVersion,
    MLTrainingRun,
    ResumeJobMatchScore,
)
from app.models.profile import UserProfile
from app.models.resume import Resume
from app.models.skill import UserSkill
from app.models.user_job_match import UserJobMatch
from ml.inference.matcher import ResumeJobMatchingEngine, build_job_text_from_fields
from ml.preprocessing.text_formatter import format_resume_for_matching

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPORT_PATH = _REPO_ROOT / "ml" / "experiments" / "evaluation_report.json"


@lru_cache(maxsize=1)
def get_matching_engine() -> ResumeJobMatchingEngine:
    """Return cached deep learning inference engine."""
    return ResumeJobMatchingEngine()


def build_resume_text_from_db(db: Session, resume: Resume, user_id: UUID) -> str:
    """Assemble structured text for one resume from its parsed extraction and user profile."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    user_skills = list(db.scalars(select(UserSkill).where(UserSkill.user_id == user_id)))

    extracted = resume.extracted_data.extracted_json if resume.extracted_data else (resume.parsed_data or {})
    parsed_skills = [
        str(s.get("normalized_name") or s.get("name") or "")
        for s in (extracted.get("skills") or [])
        if isinstance(s, dict)
    ]
    scoped_user_skills = [
        s.normalized_name for s in user_skills if s.source_resume_id in (None, resume.id)
    ]
    all_skills = list(dict.fromkeys(s for s in (parsed_skills + scoped_user_skills) if s))
    if not all_skills and profile and profile.skills:
        all_skills = list(profile.skills)
    raw_text = (
        resume.extracted_data.raw_text
        if resume.extracted_data
        else str(extracted.get("raw_text") or "") or None
    )

    return format_resume_for_matching(
        title=resume.title,
        headline=profile.headline if profile else None,
        skills=all_skills,
        summary=profile.summary if profile else None,
        raw_text=raw_text,
    )


def build_job_text_from_db(job: DiscoveredJob) -> str:
    """Assemble structured job text using Phase 4 NLP extraction when present."""
    latest_ext = job.extraction_results[0] if getattr(job, "extraction_results", None) else None
    if latest_ext is not None:
        req_skills = [s.normalized_name for s in latest_ext.skills if s.requirement_type == "required"]
        pref_skills = [s.normalized_name for s in latest_ext.skills if s.requirement_type in {"preferred", "optional"}]
        resps = [r.description for r in latest_ext.responsibilities]
        desc = latest_ext.cleaned_description
    else:
        req_skills = list(job.required_skills or [])
        pref_skills = list(job.preferred_skills or [])
        resps = []
        desc = job.description

    return build_job_text_from_fields(
        title=job.title,
        company_name=job.company_name,
        location=job.location,
        work_mode=job.work_mode,
        employment_type=job.employment_type,
        required_skills=req_skills,
        preferred_skills=pref_skills,
        responsibilities=resps,
        description=desc,
    )


def rank_user_resumes_for_job(
    db: Session,
    *,
    user_id: UUID,
    job: DiscoveredJob,
    use_reranker: bool = True,
    engine: ResumeJobMatchingEngine | None = None,
) -> list[dict[str, Any]]:
    """Compare all active user resumes (up to 3) against `job` and persist scores in Neon."""
    active_resumes = list(
        db.scalars(
            select(Resume)
            .where(Resume.user_id == user_id, Resume.is_active.is_(True))
            .order_by(Resume.slot_number.asc())
        )
    )
    if not active_resumes:
        return []

    matcher = engine or get_matching_engine()
    job_text = build_job_text_from_db(job)

    resume_inputs: list[dict[str, Any]] = []
    for res in active_resumes:
        resume_inputs.append(
            {
                "resume_id": str(res.id),
                "slot_number": res.slot_number,
                "title": res.title,
                "raw_text": build_resume_text_from_db(db, res, user_id),
            }
        )

    ranked = matcher.rank_resumes_for_job(
        resumes=resume_inputs,
        job_text=job_text,
        use_reranker=use_reranker,
    )

    now = datetime.now(UTC)
    for item in ranked:
        rid = UUID(item.resume_id)
        existing = db.scalar(
            select(ResumeJobMatchScore).where(
                ResumeJobMatchScore.resume_id == rid,
                ResumeJobMatchScore.discovered_job_id == job.id,
            )
        )
        if existing is None:
            existing = ResumeJobMatchScore(
                id=uuid4(),
                user_id=user_id,
                resume_id=rid,
                discovered_job_id=job.id,
                model_version=item.model_version,
                bi_encoder_score=Decimal(str(item.bi_encoder_score)),
                cross_encoder_score=(
                    Decimal(str(item.cross_encoder_score))
                    if item.cross_encoder_score is not None
                    else None
                ),
                final_score_pct=Decimal(str(item.final_score_pct)),
                rank_for_job=item.rank,
                computed_at=now,
            )
            db.add(existing)
        else:
            existing.model_version = item.model_version
            existing.bi_encoder_score = Decimal(str(item.bi_encoder_score))
            existing.cross_encoder_score = (
                Decimal(str(item.cross_encoder_score))
                if item.cross_encoder_score is not None
                else None
            )
            existing.final_score_pct = Decimal(str(item.final_score_pct))
            existing.rank_for_job = item.rank
            existing.computed_at = now
            db.add(existing)

    # Also update UserJobMatch.match_score with top-ranked resume score
    if ranked:
        top = ranked[0]
        user_match = db.scalar(
            select(UserJobMatch).where(
                UserJobMatch.user_id == user_id,
                UserJobMatch.discovered_job_id == job.id,
            )
        )
        if user_match is None:
            user_match = UserJobMatch(
                id=uuid4(),
                user_id=user_id,
                discovered_job_id=job.id,
                discovery_reason=f"Best match: Resume Slot {top.slot_number} ({top.title})",
                match_score=Decimal(str(top.final_score_pct)),
            )
            db.add(user_match)
        else:
            user_match.match_score = Decimal(str(top.final_score_pct))
            db.add(user_match)

    db.commit()

    return [
        {
            "resume_id": UUID(item.resume_id),
            "slot_number": item.slot_number,
            "title": item.title,
            "rank": item.rank,
            "bi_encoder_score": item.bi_encoder_score,
            "cross_encoder_score": item.cross_encoder_score,
            "final_score_pct": item.final_score_pct,
            "model_version": item.model_version,
        }
        for item in ranked
    ]


def sync_experiment_report_to_neon(db: Session, report_path: Path | None = None) -> list[MLModel]:
    """Persist experiment report metadata, model versions, training runs, and evaluation summaries to Neon."""
    target = report_path or _REPORT_PATH
    if not target.exists():
        return list(db.scalars(select(MLModel)))

    report = json.loads(target.read_text(encoding="utf-8"))
    run_ids: dict[str, str] = report.get("mlflow_run_ids", {})
    dataset_ver = str(report.get("dataset_manifest", {}).get("dataset_version", "2026.12.v1"))
    train_cfg = report.get("training_config", {})

    for eval_row in report.get("test_evaluations", []):
        model_name = str(eval_row["model_name"])
        model = db.scalar(select(MLModel).where(MLModel.name == model_name))
        if model is None:
            if "tfidf" in model_name:
                m_type, arch = "tfidf", "sklearn-tfidf"
            elif "cross-encoder" in model_name:
                m_type, arch = "cross_encoder", "ms-marco-MiniLM-L-6-v2"
            elif "mpnet" in model_name:
                m_type, arch = "bi_encoder", "all-mpnet-base-v2"
            else:
                m_type, arch = "bi_encoder", "all-MiniLM-L6-v2"

            model = MLModel(
                id=uuid4(),
                name=model_name,
                model_type=m_type,
                base_architecture=arch,
                description=f"ApplyPilot {m_type} matching model ({arch})",
            )
            db.add(model)
            db.flush()

        ver_str = "v1"
        version = db.scalar(
            select(MLModelVersion).where(
                MLModelVersion.model_id == model.id,
                MLModelVersion.version == ver_str,
            )
        )
        if version is None:
            artifact_uri = (
                "ml/artifacts/bi_encoder_finetuned_v1"
                if "finetuned" in model_name
                else (
                    "ml/artifacts/tfidf_baseline_v1.pkl"
                    if "tfidf" in model_name
                    else f"hf://{model.base_architecture}"
                )
            )
            version = MLModelVersion(
                id=uuid4(),
                model_id=model.id,
                version=ver_str,
                artifact_uri=artifact_uri,
                embedding_dim=768 if "mpnet" in model_name else (384 if "MiniLM" in model.base_architecture else None),
                is_active=("finetuned" in model_name),
                metrics_summary=eval_row,
            )
            db.add(version)
            db.flush()

            train_run = MLTrainingRun(
                id=uuid4(),
                model_version_id=version.id,
                mlflow_run_id=run_ids.get(model_name),
                experiment_name="applypilot-resume-job-matching",
                dataset_version=dataset_ver,
                hyperparameters=train_cfg if "finetuned" in model_name else {},
                status="completed",
                completed_at=datetime.now(UTC),
            )
            db.add(train_run)
            db.flush()

            db.add(
                MLEvaluationSummary(
                    id=uuid4(),
                    model_version_id=version.id,
                    training_run_id=train_run.id,
                    split_name=str(eval_row["split_name"]),
                    num_queries=int(eval_row["num_queries"]),
                    num_pairs=int(eval_row["num_pairs"]),
                    recall_at_1=Decimal(str(eval_row["recall_at_1"])),
                    recall_at_3=Decimal(str(eval_row["recall_at_3"])),
                    recall_at_5=Decimal(str(eval_row["recall_at_5"])),
                    precision_at_1=Decimal(str(eval_row["precision_at_1"])),
                    precision_at_3=Decimal(str(eval_row["precision_at_3"])),
                    precision_at_5=Decimal(str(eval_row["precision_at_5"])),
                    mrr=Decimal(str(eval_row["mrr"])),
                    ndcg_at_3=Decimal(str(eval_row["ndcg_at_3"])),
                    ndcg_at_5=Decimal(str(eval_row["ndcg_at_5"])),
                    precision=Decimal(str(eval_row["precision"])),
                    recall=Decimal(str(eval_row["recall"])),
                    f1=Decimal(str(eval_row["f1"])),
                    threshold=Decimal(str(eval_row["threshold"])),
                )
            )

    db.commit()
    return list(db.scalars(select(MLModel)))


def record_match_feedback(
    db: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    discovered_job_id: UUID,
    relevance_label: int,
    feedback_note: str | None = None,
    model_version: str | None = None,
) -> MLModelFeedback:
    existing = db.scalar(
        select(MLModelFeedback).where(
            MLModelFeedback.user_id == user_id,
            MLModelFeedback.resume_id == resume_id,
            MLModelFeedback.discovered_job_id == discovered_job_id,
        )
    )
    if existing is None:
        existing = MLModelFeedback(
            id=uuid4(),
            user_id=user_id,
            resume_id=resume_id,
            discovered_job_id=discovered_job_id,
            relevance_label=relevance_label,
            feedback_note=feedback_note,
            model_version=model_version,
        )
    else:
        existing.relevance_label = relevance_label
        existing.feedback_note = feedback_note
        existing.model_version = model_version
    db.add(existing)
    db.commit()
    db.refresh(existing)
    return existing
