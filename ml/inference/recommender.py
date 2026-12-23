"""Phase 6 rule-based Hard Eligibility Engine & calibrated ML Resume Recommender."""

from dataclasses import dataclass
from pathlib import Path
import pickle
from typing import Any, Sequence

import numpy as np

from ml.inference.matcher import ResumeJobMatchingEngine
from ml.models.suitability_classifiers import SUITABILITY_LABELS
from ml.preprocessing.feature_engineering import (
    FEATURE_SCHEMA_VERSION,
    CandidateFeatureInput,
    ExtractedPairFeatures,
    JobFeatureInput,
    _degree_bucket,
    extract_pair_features,
)

ML_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECOMMENDER_ARTIFACT = ML_ROOT / "artifacts" / "suitability_recommender_v1.pkl"


@dataclass(frozen=True)
class EligibilityRuleCheck:
    """Result of evaluating a single hard eligibility rule."""

    criterion: str
    status: str  # "PASS" | "FAIL" | "UNKNOWN"
    required_value: str
    candidate_value: str
    reason: str


@dataclass(frozen=True)
class EligibilityEvaluation:
    """Aggregate hard eligibility decision (ELIGIBLE, INELIGIBLE, UNKNOWN)."""

    status: str  # "ELIGIBLE" | "INELIGIBLE" | "UNKNOWN"
    passed_rules: list[str]
    failed_rules: list[str]
    unknown_rules: list[str]
    checks: list[EligibilityRuleCheck]


class HardEligibilityEngine:
    """Separate rule-based hard eligibility engine.

    Rules:
    - Hard eligibility restrictions MUST override ML suitability scores.
    - Missing candidate or job information MUST yield UNKNOWN rather than rejection.
    """

    def evaluate(
        self,
        *,
        candidate: CandidateFeatureInput,
        job: JobFeatureInput,
        candidate_location: str | None = None,
        location_restrictions: Sequence[str] = (),
        strict_remote_only: bool = False,
    ) -> EligibilityEvaluation:
        checks: list[EligibilityRuleCheck] = []

        # 1. Graduation year window
        if job.graduation_year_min is not None or job.graduation_year_max is not None:
            lo = job.graduation_year_min
            hi = job.graduation_year_max
            req_str = f"{lo or '*'}-{hi or '*'}"
            if candidate.graduation_year is None:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="graduation_year",
                        status="UNKNOWN",
                        required_value=req_str,
                        candidate_value="UNKNOWN",
                        reason=f"Job specifies graduation year {req_str}, candidate graduation year is missing.",
                    )
                )
            elif (lo is not None and candidate.graduation_year < lo) or (
                hi is not None and candidate.graduation_year > hi
            ):
                checks.append(
                    EligibilityRuleCheck(
                        criterion="graduation_year",
                        status="FAIL",
                        required_value=req_str,
                        candidate_value=str(candidate.graduation_year),
                        reason=(
                            f"Candidate graduation year {candidate.graduation_year} is outside "
                            f"required range {req_str}."
                        ),
                    )
                )
            else:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="graduation_year",
                        status="PASS",
                        required_value=req_str,
                        candidate_value=str(candidate.graduation_year),
                        reason=f"Graduation year {candidate.graduation_year} satisfies {req_str}.",
                    )
                )

        # 2. Minimum CGPA
        if job.min_cgpa is not None:
            req_cgpa = float(job.min_cgpa)
            if candidate.cgpa is None:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="min_cgpa",
                        status="UNKNOWN",
                        required_value=f">= {req_cgpa:.2f}",
                        candidate_value="UNKNOWN",
                        reason=f"Job requires minimum CGPA {req_cgpa:.2f}, candidate CGPA is not provided.",
                    )
                )
            elif float(candidate.cgpa) < req_cgpa:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="min_cgpa",
                        status="FAIL",
                        required_value=f">= {req_cgpa:.2f}",
                        candidate_value=f"{float(candidate.cgpa):.2f}",
                        reason=f"Candidate CGPA {float(candidate.cgpa):.2f} is below required {req_cgpa:.2f}.",
                    )
                )
            else:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="min_cgpa",
                        status="PASS",
                        required_value=f">= {req_cgpa:.2f}",
                        candidate_value=f"{float(candidate.cgpa):.2f}",
                        reason=f"Candidate CGPA {float(candidate.cgpa):.2f} meets >= {req_cgpa:.2f}.",
                    )
                )

        # 3. Minimum / Maximum Experience
        if (job.min_experience_years is not None and job.min_experience_years > 0) or (
            job.max_experience_years is not None
        ):
            min_yoe = job.min_experience_years
            max_yoe = job.max_experience_years
            req_yoe_str = f"{min_yoe if min_yoe is not None else 0}-{max_yoe if max_yoe is not None else '+'} yrs"
            if candidate.years_of_experience is None:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="experience_years",
                        status="UNKNOWN",
                        required_value=req_yoe_str,
                        candidate_value="UNKNOWN",
                        reason=f"Job requires {req_yoe_str} experience, candidate experience years missing.",
                    )
                )
            elif (min_yoe is not None and candidate.years_of_experience < min_yoe) or (
                max_yoe is not None and candidate.years_of_experience > max_yoe
            ):
                checks.append(
                    EligibilityRuleCheck(
                        criterion="experience_years",
                        status="FAIL",
                        required_value=req_yoe_str,
                        candidate_value=f"{candidate.years_of_experience} yrs",
                        reason=f"Candidate experience ({candidate.years_of_experience} yrs) fails {req_yoe_str}.",
                    )
                )
            else:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="experience_years",
                        status="PASS",
                        required_value=req_yoe_str,
                        candidate_value=f"{candidate.years_of_experience} yrs",
                        reason=f"Candidate experience ({candidate.years_of_experience} yrs) satisfies {req_yoe_str}.",
                    )
                )

        # 4. Degree restriction
        clean_degrees = [
            d.strip()
            for d in job.education_requirements
            if d and d.strip().upper() != "UNKNOWN"
        ]
        if clean_degrees:
            req_deg_str = ", ".join(clean_degrees)
            cand_deg_text = " ".join(p for p in (candidate.degree, candidate.branch) if p).strip()
            if not cand_deg_text:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="degree_requirement",
                        status="UNKNOWN",
                        required_value=req_deg_str,
                        candidate_value="UNKNOWN",
                        reason="Job states degree requirements, candidate degree is not filled.",
                    )
                )
            else:
                req_buckets = _degree_bucket(req_deg_str)
                cand_buckets = _degree_bucket(cand_deg_text)
                phd_fail = "phd" in req_buckets and "phd" not in cand_buckets and "bachelor" in cand_buckets
                masters_only_fail = (
                    "master" in req_buckets
                    and "bachelor" not in req_buckets
                    and not ({"master", "phd"} & cand_buckets)
                )
                if phd_fail or masters_only_fail:
                    checks.append(
                        EligibilityRuleCheck(
                            criterion="degree_requirement",
                            status="FAIL",
                            required_value=req_deg_str,
                            candidate_value=cand_deg_text,
                            reason=f"Degree '{cand_deg_text}' does not satisfy hard degree requirement '{req_deg_str}'.",
                        )
                    )
                elif not req_buckets or not cand_buckets:
                    checks.append(
                        EligibilityRuleCheck(
                            criterion="degree_requirement",
                            status="UNKNOWN",
                            required_value=req_deg_str,
                            candidate_value=cand_deg_text,
                            reason="Could not conclusively verify degree equivalence.",
                        )
                    )
                else:
                    checks.append(
                        EligibilityRuleCheck(
                            criterion="degree_requirement",
                            status="PASS",
                            required_value=req_deg_str,
                            candidate_value=cand_deg_text,
                            reason=f"Degree '{cand_deg_text}' is compatible with '{req_deg_str}'.",
                        )
                    )

        # 5. Hard work mode / location restriction
        clean_locs = [loc.strip() for loc in location_restrictions if loc and loc.strip().upper() != "UNKNOWN"]
        if clean_locs and job.work_mode.lower() == "onsite":
            req_loc = ", ".join(clean_locs)
            if strict_remote_only and candidate.work_mode_preference == "remote":
                checks.append(
                    EligibilityRuleCheck(
                        criterion="work_mode_location",
                        status="FAIL",
                        required_value=f"onsite ({req_loc})",
                        candidate_value="remote-only preference",
                        reason=f"Onsite role in {req_loc} conflicts with remote-only constraint.",
                    )
                )
            elif not candidate_location and not candidate.preferred_locations:
                checks.append(
                    EligibilityRuleCheck(
                        criterion="work_mode_location",
                        status="UNKNOWN",
                        required_value=req_loc,
                        candidate_value="UNKNOWN",
                        reason=f"Location restriction '{req_loc}' requires candidate location confirmation.",
                    )
                )
            else:
                cand_locs = " ".join([candidate_location or "", *candidate.preferred_locations]).lower()
                if any(loc.lower() in cand_locs for loc in clean_locs) or "remote" in cand_locs:
                    checks.append(
                        EligibilityRuleCheck(
                            criterion="work_mode_location",
                            status="PASS",
                            required_value=req_loc,
                            candidate_value=candidate_location or ", ".join(candidate.preferred_locations),
                            reason=f"Candidate location aligns with {req_loc}.",
                        )
                    )
                else:
                    checks.append(
                        EligibilityRuleCheck(
                            criterion="work_mode_location",
                            status="UNKNOWN",
                            required_value=req_loc,
                            candidate_value=candidate_location or ", ".join(candidate.preferred_locations),
                            reason=f"Candidate location differs from {req_loc}; relocation willingness unknown.",
                        )
                    )

        passed = [c.reason for c in checks if c.status == "PASS"]
        failed = [c.reason for c in checks if c.status == "FAIL"]
        unknown = [c.reason for c in checks if c.status == "UNKNOWN"]

        if failed:
            status = "INELIGIBLE"
        elif unknown or not checks:
            # If no hard rules fired or any rule has missing info -> UNKNOWN if unknown exists, else ELIGIBLE
            status = "UNKNOWN" if unknown else "ELIGIBLE"
        else:
            status = "ELIGIBLE"

        return EligibilityEvaluation(
            status=status,
            passed_rules=passed,
            failed_rules=failed,
            unknown_rules=unknown,
            checks=checks,
        )


@dataclass(frozen=True)
class ResumeSuitabilityEvaluation:
    """Calibrated suitability + hard eligibility evaluation for a single resume."""

    resume_id: str
    slot_number: int
    resume_title: str
    rank: int
    predicted_class: int
    predicted_label: str
    effective_label: str
    is_overridden_by_eligibility: bool
    eligibility: EligibilityEvaluation
    calibrated_probabilities: dict[str, float]
    confidence_score: float
    suitability_score_pct: float
    extracted_features: ExtractedPairFeatures
    model_version: str


@dataclass(frozen=True)
class JobRecommendationOutput:
    """Final explainable recommendation selecting best eligible resume for one job."""

    recommended_resume_id: str | None
    recommended_slot_number: int | None
    recommended_resume_title: str | None
    recommendation_status: str  # "RECOMMENDED" | "ELIGIBLE_REVIEW_UNKNOWN" | "INELIGIBLE_ALL"
    eligibility_status: str
    suitability_label: str
    suitability_score_pct: float
    calibrated_probability: float
    explanation_summary: str
    strengths: list[str]
    weaknesses: list[str]
    missing_skills: list[str]
    model_version: str
    calibration_method: str
    evaluations: list[ResumeSuitabilityEvaluation]


class SuitabilityRecommender:
    """Loads calibrated Phase 6 classifier + Phase 5 transformers to produce explainable recommendations."""

    def __init__(
        self,
        *,
        artifact_path: str | Path = DEFAULT_RECOMMENDER_ARTIFACT,
        matching_engine: ResumeJobMatchingEngine | None = None,
        eligibility_engine: HardEligibilityEngine | None = None,
    ) -> None:
        self.artifact_path = Path(artifact_path)
        self.matching_engine = matching_engine or ResumeJobMatchingEngine()
        self.eligibility_engine = eligibility_engine or HardEligibilityEngine()

        self._calibrated_model: Any | None = None
        self.model_version = "phase6-heuristic-fallback-v1"
        self.model_family = "heuristic_fallback"
        self.calibration_method = "none"
        self.feature_schema_version = FEATURE_SCHEMA_VERSION

        if self.artifact_path.exists():
            with self.artifact_path.open("rb") as fh:
                payload = pickle.load(fh)
            self._calibrated_model = payload["calibrated_estimator"]
            self.model_version = str(payload.get("version") or "phase6-calibrated-v1")
            self.model_family = str(payload.get("model_family") or "calibrated_classifier")
            self.calibration_method = str(payload.get("calibration_method") or "temperature_scaling_val")
            self.feature_schema_version = str(payload.get("feature_schema_version") or FEATURE_SCHEMA_VERSION)

    def _predict_calibrated_proba(self, feature_vectors: list[list[float]]) -> np.ndarray:
        if self._calibrated_model is not None:
            return np.asarray(
                self._calibrated_model.predict_proba(np.asarray(feature_vectors, dtype=np.float32)),
                dtype=np.float64,
            )

        # Deterministic calibrated-like fallback if artifact has not been trained yet
        probs: list[list[float]] = []
        for vec in feature_vectors:
            # vec[0]=bi_sim, vec[1]=ce_score, vec[2]=req_cov
            score = 0.45 * vec[2] + 0.30 * vec[0] + 0.25 * vec[1]
            logits = np.array(
                [
                    max(0.0, 1.0 - score * 2.5),
                    max(0.0, 1.0 - abs(score - 0.35) * 3.0),
                    max(0.0, 1.0 - abs(score - 0.60) * 3.0),
                    max(0.0, score * 2.2 - 0.7),
                ],
                dtype=np.float64,
            )
            exps = np.exp(logits - np.max(logits))
            probs.append((exps / np.sum(exps)).tolist())
        return np.asarray(probs, dtype=np.float64)

    def recommend_for_job(
        self,
        *,
        candidates: Sequence[CandidateFeatureInput],
        resume_texts: Sequence[str],
        job: JobFeatureInput,
        job_text: str,
        candidate_location: str | None = None,
        location_restrictions: Sequence[str] = (),
        strict_remote_only: bool = False,
    ) -> JobRecommendationOutput:
        """Evaluate all resumes (up to 3), enforce hard eligibility overrides, and explain recommendation."""
        if not candidates:
            return JobRecommendationOutput(
                recommended_resume_id=None,
                recommended_slot_number=None,
                recommended_resume_title=None,
                recommendation_status="INELIGIBLE_ALL",
                eligibility_status="UNKNOWN",
                suitability_label="Not suitable",
                suitability_score_pct=0.0,
                calibrated_probability=0.0,
                explanation_summary="No active resumes uploaded. Upload all 3 resumes to receive recommendations.",
                strengths=[],
                weaknesses=["No active resumes found in portfolio"],
                missing_skills=list(job.required_skills),
                model_version=self.model_version,
                calibration_method=self.calibration_method,
                evaluations=[],
            )

        pair_results = [
            self.matching_engine.compare_resume_and_job(
                resume_text=r_txt,
                job_text=job_text,
                use_reranker=True,
            )
            for r_txt in resume_texts
        ]

        extracted_list: list[ExtractedPairFeatures] = []
        vectors: list[list[float]] = []
        eligibilities: list[EligibilityEvaluation] = []
        for cand, match_res in zip(candidates, pair_results, strict=True):
            bi_sc = float(match_res["bi_encoder_score"])
            ce_sc = float(match_res["cross_encoder_score"] or bi_sc)
            feat = extract_pair_features(
                candidate=cand,
                job=job,
                transformer_similarity=bi_sc,
                cross_encoder_score=ce_sc,
            )
            elig = self.eligibility_engine.evaluate(
                candidate=cand,
                job=job,
                candidate_location=candidate_location,
                location_restrictions=location_restrictions,
                strict_remote_only=strict_remote_only,
            )
            extracted_list.append(feat)
            vectors.append(feat.feature_vector)
            eligibilities.append(elig)

        prob_matrix = self._predict_calibrated_proba(vectors)

        # Expected ordinal relevance mapped to 0-100 suitability score: E[label]/3 * 100
        expected_scores = [
            float((0.0 * p[0] + 1.0 * p[1] + 2.0 * p[2] + 3.0 * p[3]) / 3.0) * 100.0
            for p in prob_matrix
        ]

        # Rank order: ELIGIBLE (priority 2) > UNKNOWN (priority 1) > INELIGIBLE (priority 0), then suitability_score
        eligibility_priority = {"ELIGIBLE": 2, "UNKNOWN": 1, "INELIGIBLE": 0}
        sortable = []
        for idx, (cand, feat, elig, probs, sc_pct) in enumerate(
            zip(candidates, extracted_list, eligibilities, prob_matrix, expected_scores, strict=True)
        ):
            sortable.append(
                (
                    eligibility_priority.get(elig.status, 1),
                    sc_pct,
                    idx,
                    cand,
                    feat,
                    elig,
                    probs,
                )
            )
        sortable.sort(key=lambda row: (row[0], row[1]), reverse=True)

        evals: list[ResumeSuitabilityEvaluation] = []
        for rank_idx, (_prio, sc_pct, _idx, cand, feat, elig, probs) in enumerate(sortable, start=1):
            pred_cls = int(np.argmax(probs))
            pred_lbl = SUITABILITY_LABELS[pred_cls]
            is_overridden = elig.status == "INELIGIBLE"
            effective_lbl = "Not suitable (Ineligible)" if is_overridden else pred_lbl
            prob_dict = {
                "Not suitable": round(float(probs[0]), 4),
                "Weak match": round(float(probs[1]), 4),
                "Moderate match": round(float(probs[2]), 4),
                "Strong match": round(float(probs[3]), 4),
            }
            confidence = float(probs[pred_cls])
            evals.append(
                ResumeSuitabilityEvaluation(
                    resume_id=cand.resume_id,
                    slot_number=cand.slot_number,
                    resume_title=cand.resume_title,
                    rank=rank_idx,
                    predicted_class=pred_cls,
                    predicted_label=pred_lbl,
                    effective_label=effective_lbl,
                    is_overridden_by_eligibility=is_overridden,
                    eligibility=elig,
                    calibrated_probabilities=prob_dict,
                    confidence_score=round(confidence, 4),
                    suitability_score_pct=round(sc_pct, 2),
                    extracted_features=feat,
                    model_version=self.model_version,
                )
            )

        eligible_or_unknown = [e for e in evals if e.eligibility.status != "INELIGIBLE"]
        if not eligible_or_unknown:
            top = evals[0]
            failed_msg = "; ".join(top.eligibility.failed_rules) or "Hard eligibility constraints not satisfied."
            return JobRecommendationOutput(
                recommended_resume_id=None,
                recommended_slot_number=None,
                recommended_resume_title=None,
                recommendation_status="INELIGIBLE_ALL",
                eligibility_status="INELIGIBLE",
                suitability_label="Not suitable (Ineligible)",
                suitability_score_pct=0.0,
                calibrated_probability=top.calibrated_probabilities.get(top.predicted_label, top.confidence_score),
                explanation_summary=(
                    f"Hard eligibility override: No resume is eligible for '{job.title}'. {failed_msg}"
                ),
                strengths=top.extracted_features.strengths,
                weaknesses=[*top.eligibility.failed_rules, *top.extracted_features.weaknesses],
                missing_skills=top.extracted_features.missing_required_skills,
                model_version=self.model_version,
                calibration_method=self.calibration_method,
                evaluations=evals,
            )

        chosen = eligible_or_unknown[0]
        rec_status = (
            "RECOMMENDED"
            if chosen.eligibility.status == "ELIGIBLE"
            else "ELIGIBLE_REVIEW_UNKNOWN"
        )
        req_cov_pct = chosen.extracted_features.features["required_skill_coverage"] * 100.0
        explanation_parts = [
            f"Selected Slot {chosen.slot_number} ('{chosen.resume_title}') as {chosen.effective_label} "
            f"({chosen.suitability_score_pct:.1f}% expected fit, {chosen.confidence_score:.0%} calibrated confidence).",
            f"Required skill coverage: {req_cov_pct:.0f}%.",
        ]
        if chosen.eligibility.status == "ELIGIBLE":
            explanation_parts.append("All extracted hard eligibility requirements passed.")
        else:
            explanation_parts.append(
                f"Eligibility is UNKNOWN (not rejected due to missing info): {'; '.join(chosen.eligibility.unknown_rules)}."
            )
        if chosen.extracted_features.missing_required_skills:
            explanation_parts.append(
                f"Skill gaps to address: {', '.join(chosen.extracted_features.missing_required_skills[:4])}."
            )

        return JobRecommendationOutput(
            recommended_resume_id=chosen.resume_id,
            recommended_slot_number=chosen.slot_number,
            recommended_resume_title=chosen.resume_title,
            recommendation_status=rec_status,
            eligibility_status=chosen.eligibility.status,
            suitability_label=chosen.effective_label,
            suitability_score_pct=chosen.suitability_score_pct,
            calibrated_probability=chosen.confidence_score,
            explanation_summary=" ".join(explanation_parts),
            strengths=chosen.extracted_features.strengths,
            weaknesses=[*chosen.eligibility.unknown_rules, *chosen.extracted_features.weaknesses],
            missing_skills=chosen.extracted_features.missing_required_skills,
            model_version=self.model_version,
            calibration_method=self.calibration_method,
            evaluations=evals,
        )
