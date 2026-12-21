"""Precision, Recall, and F1 evaluation harness on manually reviewed job descriptions."""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from applypilot_ml.nlp.job_nlp_processor import process_job_description
from applypilot_ml.nlp.taxonomy import SkillTaxonomyMatcher

_EVAL_DATASET_PATH = Path(__file__).with_name("eval_dataset.json")


@dataclass(frozen=True)
class TaskMetrics:
    task: str
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class EvaluationReport:
    dataset_size: int
    metrics: list[TaskMetrics]
    macro_f1: float


def _compute_prf(task: str, tp: int, fp: int, fn: int) -> TaskMetrics:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return TaskMetrics(
        task=task,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
    )


def evaluate_nlp_pipeline(
    *,
    dataset_path: Path | None = None,
    taxonomy: SkillTaxonomyMatcher | None = None,
) -> EvaluationReport:
    """Evaluate extraction Precision, Recall, and F1 against manually reviewed ground-truth JDs."""
    path = dataset_path or _EVAL_DATASET_PATH
    cases: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    matcher = taxonomy or SkillTaxonomyMatcher.default()

    req_tp = req_fp = req_fn = 0
    pref_tp = pref_fp = pref_fn = 0
    edu_tp = edu_fp = edu_fn = 0
    elig_tp = elig_fp = elig_fn = 0

    for case in cases:
        output = process_job_description(
            title=case["title"],
            company_name=case["company_name"],
            raw_description=case["raw_description"],
            location=case.get("location"),
            taxonomy=matcher,
        )
        exp = case["expected"]

        # 1. Required skills
        pred_req = {s.normalized_name for s in output.skills if s.requirement_type == "required"}
        gold_req = set(exp.get("required_skills", []))
        req_tp += len(pred_req & gold_req)
        req_fp += len(pred_req - gold_req)
        req_fn += len(gold_req - pred_req)

        # 2. Preferred + optional skills
        pred_pref = {
            s.normalized_name for s in output.skills if s.requirement_type in {"preferred", "optional"}
        }
        gold_pref = set(exp.get("preferred_skills", [])) | set(exp.get("optional_skills", []))
        pref_tp += len(pred_pref & gold_pref)
        pref_fp += len(pred_pref - gold_pref)
        pref_fn += len(gold_pref - pred_pref)

        # 3. Education requirements
        pred_edu = set(output.requirements.degree_requirements)
        gold_edu = set(exp.get("education_requirements", []))
        edu_tp += len(pred_edu & gold_edu)
        edu_fp += len(pred_edu - gold_edu)
        edu_fn += len(gold_edu - pred_edu)

        # 4. Scalar eligibility fields (grad year, cgpa, min exp, internship duration, work mode)
        scalar_checks = [
            (output.requirements.graduation_year_min, exp.get("graduation_year_min")),
            (
                float(output.requirements.min_cgpa) if output.requirements.min_cgpa is not None else None,
                exp.get("min_cgpa"),
            ),
            (output.requirements.min_experience_years, exp.get("min_experience_years")),
            (output.requirements.internship_duration_months, exp.get("internship_duration_months")),
            (output.requirements.work_mode, exp.get("work_mode")),
        ]
        for pred_val, gold_val in scalar_checks:
            gold_present = gold_val is not None and gold_val != "UNKNOWN"
            pred_present = pred_val is not None and pred_val != "UNKNOWN"
            if gold_present and pred_val == gold_val:
                elig_tp += 1
            elif pred_present and not gold_present:
                elig_fp += 1
            elif gold_present and pred_val != gold_val:
                elig_fn += 1
                if pred_present:
                    elig_fp += 1

    metrics = [
        _compute_prf("required_skills", req_tp, req_fp, req_fn),
        _compute_prf("preferred_optional_skills", pref_tp, pref_fp, pref_fn),
        _compute_prf("education_requirements", edu_tp, edu_fp, edu_fn),
        _compute_prf("eligibility_fields", elig_tp, elig_fp, elig_fn),
    ]
    macro_f1 = round(sum(m.f1 for m in metrics) / len(metrics), 4)
    return EvaluationReport(dataset_size=len(cases), metrics=metrics, macro_f1=macro_f1)
