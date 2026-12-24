"""Phase 6 ML recommendation service, Neon persistence, model registry sync, and feedback handling."""

from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
import time
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security_logging import record_monitoring_event

from app.models.discovered_job import DiscoveredJob
from app.models.ml_recommendation import (
    EligibilityResult,
    JobSuitabilityPrediction,
    ModelVersion,
    RecommendationFeedback,
    ResumeJobScore,
    ResumeRecommendation,
)
from app.models.resume import Resume
from app.schemas.recommendations import (
    EligibilityResponse,
    EligibilityRuleCheckResponse,
    JobRecommendationResponse,
    ResumeSuitabilityItemResponse,
)
from app.services.eligibility_service import (
    build_candidate_feature_input,
    build_job_feature_input,
)
from app.services.ml_matching_service import build_job_text_from_db, build_resume_text_from_db
from ml.inference.recommender import JobRecommendationOutput, SuitabilityRecommender

_REPO_ROOT = Path(__file__).resolve().parents[3]
_PHASE6_REPORT_PATH = _REPO_ROOT / "ml" / "experiments" / "phase6_evaluation_report.json"


@lru_cache(maxsize=1)
def get_recommender() -> SuitabilityRecommender:
    """Return cached Phase 6 suitability & eligibility recommender."""
    return SuitabilityRecommender()


def sync_phase6_models_to_neon(
    db: Session,
    *,
    recommender: SuitabilityRecommender | None = None,
) -> ModelVersion:
    """Ensure Phase 6 trained/fallback model metadata exists in Neon `model_versions` and return active version."""
    rec = recommender or get_recommender()
    active_version: ModelVersion | None = None

    if _PHASE6_REPORT_PATH.exists():
        report = json.loads(_PHASE6_REPORT_PATH.read_text(encoding="utf-8"))
        selected_family = str(report.get("selected_model_family") or rec.model_family)
        run_ids = report.get("mlflow_run_ids") or {}
        artifact_path = str(report.get("artifact_path") or rec.artifact_path)
        feature_schema = str(report.get("feature_schema_version") or rec.feature_schema_version)

        for ev in report.get("test_evaluations") or []:
            family = str(ev["model_family"])
            version_str = f"phase6-{family}-v1"
            existing = db.scalar(
                select(ModelVersion).where(
                    ModelVersion.model_name == "suitability-recommender",
                    ModelVersion.version == version_str,
                )
            )
            is_selected = family == selected_family
            if existing is None:
                row = ModelVersion(
                    id=uuid4(),
                    model_name="suitability-recommender",
                    model_family=family,
                    version=version_str,
                    artifact_uri=artifact_path,
                    calibration_method="temperature_scaling_val",
                    feature_schema_version=feature_schema,
                    mlflow_run_id=run_ids.get(family),
                    hyperparameters=ev.get("best_hyperparameters") or {},
                    metrics_summary=ev,
                    is_active=is_selected,
                )
                db.add(row)
                db.flush()
                if is_selected:
                    active_version = row
            else:
                existing.is_active = is_selected
                existing.metrics_summary = ev
                existing.hyperparameters = ev.get("best_hyperparameters") or {}
                existing.mlflow_run_id = run_ids.get(family)
                db.add(existing)
                if is_selected:
                    active_version = existing

        db.commit()

    if active_version is None:
        existing_active = db.scalar(
            select(ModelVersion).where(
                ModelVersion.model_name == "suitability-recommender",
                ModelVersion.version == rec.model_version,
            )
        )
        if existing_active is not None:
            return existing_active

        row = ModelVersion(
            id=uuid4(),
            model_name="suitability-recommender",
            model_family=rec.model_family,
            version=rec.model_version,
            artifact_uri=str(rec.artifact_path),
            calibration_method=rec.calibration_method,
            feature_schema_version=rec.feature_schema_version,
            mlflow_run_id=None,
            hyperparameters={},
            metrics_summary={},
            is_active=True,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    db.refresh(active_version)
    return active_version


def recommend_resume_for_job(
    db: Session,
    *,
    user_id: UUID,
    job: DiscoveredJob,
    recommender: SuitabilityRecommender | None = None,
) -> JobRecommendationResponse:
    """Evaluate suitability & hard eligibility for all active resumes, persist to Neon, and return explanation."""
    rec_engine = recommender or get_recommender()
    active_model = sync_phase6_models_to_neon(db, recommender=rec_engine)

    active_resumes = list(
        db.scalars(
            select(Resume)
            .where(Resume.user_id == user_id, Resume.is_active.is_(True))
            .order_by(Resume.slot_number.asc())
        )
    )

    job_in, loc_restrictions = build_job_feature_input(job)
    job_text = build_job_text_from_db(job)

    cand_inputs = []
    resume_texts = []
    cand_loc: str | None = None
    strict_remote_only = False
    for res in active_resumes:
        c_in, ctx = build_candidate_feature_input(db, resume=res, user_id=user_id)
        cand_inputs.append(c_in)
        resume_texts.append(build_resume_text_from_db(db, res, user_id))
        cand_loc = ctx["candidate_location"]
        strict_remote_only = ctx["strict_remote_only"]

    t0 = time.perf_counter()
    output: JobRecommendationOutput = rec_engine.recommend_for_job(
        candidates=cand_inputs,
        resume_texts=resume_texts,
        job=job_in,
        job_text=job_text,
        candidate_location=cand_loc,
        location_restrictions=loc_restrictions,
        strict_remote_only=strict_remote_only,
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)
    record_monitoring_event(
        db,
        category="ml_inference",
        severity="info",
        component="recommendation_engine",
        message=f"Recommended resume ({output.recommendation_status}) using {active_model.version}",
        user_id=user_id,
        latency_ms=latency_ms,
        metadata={"model_version": active_model.version, "eligibility_status": output.eligibility_status},
        commit=False,
    )

    now = datetime.now(UTC)
    selected_eligibility_id: UUID | None = None

    for item in output.evaluations:
        resume_uuid = UUID(item.resume_id)

        # 1. Persist eligibility_results
        elig_row = db.scalar(
            select(EligibilityResult).where(
                EligibilityResult.resume_id == resume_uuid,
                EligibilityResult.discovered_job_id == job.id,
            )
        )
        rule_details = [
            {
                "criterion": c.criterion,
                "status": c.status,
                "required_value": c.required_value,
                "candidate_value": c.candidate_value,
                "reason": c.reason,
            }
            for c in item.eligibility.checks
        ]
        if elig_row is None:
            elig_row = EligibilityResult(
                id=uuid4(),
                user_id=user_id,
                resume_id=resume_uuid,
                discovered_job_id=job.id,
                status=item.eligibility.status,
                passed_rules=item.eligibility.passed_rules,
                failed_rules=item.eligibility.failed_rules,
                unknown_rules=item.eligibility.unknown_rules,
                rule_details=rule_details,
                evaluated_at=now,
            )
            db.add(elig_row)
            db.flush()
        else:
            elig_row.status = item.eligibility.status
            elig_row.passed_rules = item.eligibility.passed_rules
            elig_row.failed_rules = item.eligibility.failed_rules
            elig_row.unknown_rules = item.eligibility.unknown_rules
            elig_row.rule_details = rule_details
            elig_row.evaluated_at = now
            db.add(elig_row)

        if output.recommended_resume_id and item.resume_id == output.recommended_resume_id:
            selected_eligibility_id = elig_row.id

        # 2. Persist resume_job_scores
        feats = item.extracted_features.features
        score_row = db.scalar(
            select(ResumeJobScore).where(
                ResumeJobScore.resume_id == resume_uuid,
                ResumeJobScore.discovered_job_id == job.id,
            )
        )
        if score_row is None:
            score_row = ResumeJobScore(
                id=uuid4(),
                user_id=user_id,
                resume_id=resume_uuid,
                discovered_job_id=job.id,
                model_version_id=active_model.id,
                model_version=active_model.version,
                transformer_similarity=Decimal(str(feats["transformer_similarity"])),
                cross_encoder_score=Decimal(str(feats["cross_encoder_score"])),
                required_skill_coverage=Decimal(str(feats["required_skill_coverage"])),
                preferred_skill_coverage=Decimal(str(feats["preferred_skill_coverage"])),
                project_relevance=Decimal(str(feats["project_relevance"])),
                experience_relevance=Decimal(str(feats["experience_relevance"])),
                education_compatibility=Decimal(str(feats["education_compatibility"])),
                graduation_year_compatibility=Decimal(str(feats["graduation_year_compatibility"])),
                role_relevance=Decimal(str(feats["role_relevance"])),
                missing_skills_count=int(feats["missing_required_count"]),
                missing_skills=item.extracted_features.missing_required_skills,
                feature_vector=feats,
                suitability_score_pct=Decimal(str(item.suitability_score_pct)),
                rank_among_resumes=item.rank,
            )
            db.add(score_row)
        else:
            score_row.model_version_id = active_model.id
            score_row.model_version = active_model.version
            score_row.transformer_similarity = Decimal(str(feats["transformer_similarity"]))
            score_row.cross_encoder_score = Decimal(str(feats["cross_encoder_score"]))
            score_row.required_skill_coverage = Decimal(str(feats["required_skill_coverage"]))
            score_row.preferred_skill_coverage = Decimal(str(feats["preferred_skill_coverage"]))
            score_row.project_relevance = Decimal(str(feats["project_relevance"]))
            score_row.experience_relevance = Decimal(str(feats["experience_relevance"]))
            score_row.education_compatibility = Decimal(str(feats["education_compatibility"]))
            score_row.graduation_year_compatibility = Decimal(str(feats["graduation_year_compatibility"]))
            score_row.role_relevance = Decimal(str(feats["role_relevance"]))
            score_row.missing_skills_count = int(feats["missing_required_count"])
            score_row.missing_skills = item.extracted_features.missing_required_skills
            score_row.feature_vector = feats
            score_row.suitability_score_pct = Decimal(str(item.suitability_score_pct))
            score_row.rank_among_resumes = item.rank
            db.add(score_row)

        # 3. Persist job_suitability_predictions
        pred_row = db.scalar(
            select(JobSuitabilityPrediction).where(
                JobSuitabilityPrediction.resume_id == resume_uuid,
                JobSuitabilityPrediction.discovered_job_id == job.id,
            )
        )
        if pred_row is None:
            pred_row = JobSuitabilityPrediction(
                id=uuid4(),
                user_id=user_id,
                resume_id=resume_uuid,
                discovered_job_id=job.id,
                model_version_id=active_model.id,
                model_version=active_model.version,
                predicted_class=item.predicted_class,
                predicted_label=item.predicted_label,
                effective_label=item.effective_label,
                eligibility_status=item.eligibility.status,
                is_overridden_by_eligibility=item.is_overridden_by_eligibility,
                calibrated_probabilities=item.calibrated_probabilities,
                confidence_score=Decimal(str(item.confidence_score)),
                calibration_method=output.calibration_method,
                predicted_at=now,
            )
            db.add(pred_row)
        else:
            pred_row.model_version_id = active_model.id
            pred_row.model_version = active_model.version
            pred_row.predicted_class = item.predicted_class
            pred_row.predicted_label = item.predicted_label
            pred_row.effective_label = item.effective_label
            pred_row.eligibility_status = item.eligibility.status
            pred_row.is_overridden_by_eligibility = item.is_overridden_by_eligibility
            pred_row.calibrated_probabilities = item.calibrated_probabilities
            pred_row.confidence_score = Decimal(str(item.confidence_score))
            pred_row.calibration_method = output.calibration_method
            pred_row.predicted_at = now
            db.add(pred_row)

    # 4. Build response evaluation items & persist resume_recommendations
    eval_responses: list[ResumeSuitabilityItemResponse] = []
    rankings_snapshot: list[dict[str, Any]] = []
    for item in output.evaluations:
        elig_resp = EligibilityResponse(
            status=item.eligibility.status,
            passed_rules=item.eligibility.passed_rules,
            failed_rules=item.eligibility.failed_rules,
            unknown_rules=item.eligibility.unknown_rules,
            checks=[
                EligibilityRuleCheckResponse(
                    criterion=c.criterion,
                    status=c.status,
                    required_value=c.required_value,
                    candidate_value=c.candidate_value,
                    reason=c.reason,
                )
                for c in item.eligibility.checks
            ],
        )
        resp_item = ResumeSuitabilityItemResponse(
            resume_id=item.resume_id,
            slot_number=item.slot_number,
            resume_title=item.resume_title,
            rank=item.rank,
            predicted_class=item.predicted_class,
            predicted_label=item.predicted_label,
            effective_label=item.effective_label,
            is_overridden_by_eligibility=item.is_overridden_by_eligibility,
            eligibility=elig_resp,
            calibrated_probabilities=item.calibrated_probabilities,
            confidence_score=item.confidence_score,
            suitability_score_pct=item.suitability_score_pct,
            features=item.extracted_features.features,
            matched_required_skills=item.extracted_features.matched_required_skills,
            missing_required_skills=item.extracted_features.missing_required_skills,
            matched_preferred_skills=item.extracted_features.matched_preferred_skills,
            strengths=item.extracted_features.strengths,
            weaknesses=item.extracted_features.weaknesses,
            model_version=active_model.version,
        )
        eval_responses.append(resp_item)
        rankings_snapshot.append(resp_item.model_dump())

    rec_uuid = UUID(output.recommended_resume_id) if output.recommended_resume_id else None
    rec_row = db.scalar(
        select(ResumeRecommendation).where(
            ResumeRecommendation.user_id == user_id,
            ResumeRecommendation.discovered_job_id == job.id,
        )
    )
    if rec_row is None:
        rec_row = ResumeRecommendation(
            id=uuid4(),
            user_id=user_id,
            discovered_job_id=job.id,
            recommended_resume_id=rec_uuid,
            eligibility_result_id=selected_eligibility_id,
            model_version_id=active_model.id,
            model_version=active_model.version,
            recommendation_status=output.recommendation_status,
            eligibility_status=output.eligibility_status,
            suitability_label=output.suitability_label,
            suitability_score_pct=Decimal(str(output.suitability_score_pct)),
            calibrated_probability=Decimal(str(output.calibrated_probability)),
            explanation_summary=output.explanation_summary,
            strengths=output.strengths,
            weaknesses=output.weaknesses,
            missing_skills=output.missing_skills,
            all_resume_rankings=rankings_snapshot,
            recommended_at=now,
        )
        db.add(rec_row)
    else:
        rec_row.recommended_resume_id = rec_uuid
        rec_row.eligibility_result_id = selected_eligibility_id
        rec_row.model_version_id = active_model.id
        rec_row.model_version = active_model.version
        rec_row.recommendation_status = output.recommendation_status
        rec_row.eligibility_status = output.eligibility_status
        rec_row.suitability_label = output.suitability_label
        rec_row.suitability_score_pct = Decimal(str(output.suitability_score_pct))
        rec_row.calibrated_probability = Decimal(str(output.calibrated_probability))
        rec_row.explanation_summary = output.explanation_summary
        rec_row.strengths = output.strengths
        rec_row.weaknesses = output.weaknesses
        rec_row.missing_skills = output.missing_skills
        rec_row.all_resume_rankings = rankings_snapshot
        rec_row.recommended_at = now
        db.add(rec_row)

    db.commit()
    db.refresh(rec_row)

    return JobRecommendationResponse(
        recommendation_id=rec_row.id,
        discovered_job_id=job.id,
        job_title=job.title,
        company_name=job.company_name,
        recommended_resume_id=rec_uuid,
        recommended_slot_number=output.recommended_slot_number,
        recommended_resume_title=output.recommended_resume_title,
        recommendation_status=output.recommendation_status,
        eligibility_status=output.eligibility_status,
        suitability_label=output.suitability_label,
        suitability_score_pct=output.suitability_score_pct,
        calibrated_probability=output.calibrated_probability,
        explanation_summary=output.explanation_summary,
        strengths=output.strengths,
        weaknesses=output.weaknesses,
        missing_skills=output.missing_skills,
        model_version_id=active_model.id,
        model_version=active_model.version,
        calibration_method=output.calibration_method,
        recommended_at=rec_row.recommended_at,
        evaluations=eval_responses,
    )


def record_recommendation_feedback(
    db: Session,
    *,
    user_id: UUID,
    discovered_job_id: UUID,
    recommendation_id: UUID | None,
    recommended_resume_id: UUID | None,
    selected_resume_id: UUID | None,
    model_version_id: UUID | None,
    is_useful: bool,
    corrected_suitability_label: int | None,
    feedback_comment: str | None,
) -> RecommendationFeedback:
    """Persist user feedback as UNVERIFIED (`is_verified=False`); never auto-train on unverified rows."""
    row = RecommendationFeedback(
        id=uuid4(),
        user_id=user_id,
        recommendation_id=recommendation_id,
        discovered_job_id=discovered_job_id,
        recommended_resume_id=recommended_resume_id,
        selected_resume_id=selected_resume_id,
        model_version_id=model_version_id,
        is_useful=is_useful,
        corrected_suitability_label=corrected_suitability_label,
        feedback_comment=feedback_comment,
        is_verified=False,
        verification_status="UNVERIFIED",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
