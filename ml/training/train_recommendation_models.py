"""Phase 6 training, tuning, probability calibration, and MLflow comparison for 4 suitability models."""

from dataclasses import asdict
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import pickle
from typing import Any

os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
import numpy as np

from ml.datasets.build_dataset import (
    _BENCHMARK_JOBS,
    _generate_candidates,
    ResumeJobPair,
    build_and_save_dataset,
    load_split,
)
from ml.embeddings.encoder import BiEncoderEmbedder
from ml.models.cross_encoder_reranker import CrossEncoderReranker, DEFAULT_CROSS_ENCODER_MODEL
from ml.models.suitability_classifiers import (
    SUITABILITY_LABELS,
    evaluate_classifier,
    tune_and_train_models,
)
from ml.preprocessing.feature_engineering import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    CandidateFeatureInput,
    JobFeatureInput,
    extract_pair_features,
)

ML_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = ML_ROOT / "artifacts"
EXPERIMENTS_DIR = ML_ROOT / "experiments"
MLRUNS_DIR = EXPERIMENTS_DIR / "mlruns"

FINETUNED_BI_ENCODER_DIR = ARTIFACTS_DIR / "bi_encoder_finetuned_v1"
FALLBACK_BI_ENCODER = "sentence-transformers/all-MiniLM-L6-v2"
RECOMMENDER_ARTIFACT_PATH = ARTIFACTS_DIR / "suitability_recommender_v1.pkl"
PHASE6_REPORT_PATH = EXPERIMENTS_DIR / "phase6_evaluation_report.json"


def _build_metadata_lookup() -> tuple[dict[str, CandidateFeatureInput], dict[str, JobFeatureInput]]:
    """Build deterministic structured candidate & job metadata matching build_dataset.py."""
    grad_years = {"a": 2026, "b": 2026, "c": 2027, "d": 2025}
    work_prefs = {"a": "hybrid", "b": "remote", "c": "onsite", "d": "remote"}

    cand_map: dict[str, CandidateFeatureInput] = {}
    for cand in _generate_candidates():
        cid = cand["candidate_id"]
        suffix = cid.split("-")[-1]
        yoe = 0 if cand["level"] == "intern" else 3
        degree = "B.Tech Computer Science" if cand["level"] == "intern" else "B.E. Computer Engineering"

        for res in cand["resumes"]:
            rid = f"{cid}-slot{res['slot']}"
            cand_map[rid] = CandidateFeatureInput(
                resume_id=rid,
                slot_number=int(res["slot"]),
                resume_title=res["title"],
                skills=list(res["skills"]),
                project_texts=list(res["projects"]),
                experience_texts=list(res["experience"]),
                years_of_experience=yoe,
                degree=degree,
                branch="Computer Science",
                graduation_year=grad_years.get(suffix),
                cgpa=8.2,
                preferred_roles=[res["title"]],
                work_mode_preference=work_prefs.get(suffix),
            )

    job_map: dict[str, JobFeatureInput] = {}
    for job in _BENCHMARK_JOBS:
        min_exp = 0 if job["level"] == "intern" else (5 if job["level"] == "senior" else 2)
        grad_min = 2025 if job["level"] == "intern" else None
        grad_max = 2027 if job["level"] == "intern" else None
        job_map[job["job_id"]] = JobFeatureInput(
            job_id=job["job_id"],
            title=job["title"],
            company_name=job["company_name"],
            required_skills=list(job["required_skills"]),
            preferred_skills=list(job["preferred_skills"]),
            responsibilities=list(job["responsibilities"]),
            description=job["description"],
            education_requirements=["B.Tech / B.E. Computer Science"],
            graduation_year_min=grad_min,
            graduation_year_max=grad_max,
            min_cgpa=7.0 if job["level"] == "intern" else None,
            min_experience_years=min_exp,
            employment_type=job["employment_type"],
            work_mode=job["work_mode"],
            location=job["location"],
        )

    return cand_map, job_map


def _featurize_split(
    pairs: list[ResumeJobPair],
    *,
    cand_map: dict[str, CandidateFeatureInput],
    job_map: dict[str, JobFeatureInput],
    bi_encoder: BiEncoderEmbedder,
    cross_encoder: CrossEncoderReranker,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute feature matrix X (N x D) and label array y (N,) for a dataset split."""
    resume_texts = [p.resume_text for p in pairs]
    job_texts = [p.job_text for p in pairs]

    bi_scores = bi_encoder.score_pairs(resume_texts, job_texts)
    ce_scores = cross_encoder.score_pairs(resume_texts, job_texts)

    rows: list[list[float]] = []
    labels: list[int] = []
    for pair, bi_sc, ce_sc in zip(pairs, bi_scores, ce_scores, strict=True):
        cand_in = cand_map[pair.resume_id]
        job_in = job_map[pair.job_id]
        extracted = extract_pair_features(
            candidate=cand_in,
            job=job_in,
            transformer_similarity=bi_sc,
            cross_encoder_score=ce_sc,
        )
        rows.append(extracted.feature_vector)
        labels.append(int(pair.label))

    return np.asarray(rows, dtype=np.float32), np.asarray(labels, dtype=np.int64)


def run_phase6_training() -> dict[str, Any]:
    """Train, tune, calibrate, and evaluate all 4 Phase 6 classifiers with MLflow logging."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    MLRUNS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = build_and_save_dataset()
    train_pairs = load_split("train")
    val_pairs = load_split("val")
    test_pairs = load_split("test")

    bi_model_path = (
        str(FINETUNED_BI_ENCODER_DIR)
        if (FINETUNED_BI_ENCODER_DIR / "config.json").exists()
        else FALLBACK_BI_ENCODER
    )
    bi_encoder = BiEncoderEmbedder(bi_model_path)
    cross_encoder = CrossEncoderReranker(DEFAULT_CROSS_ENCODER_MODEL)

    cand_map, job_map = _build_metadata_lookup()
    X_train, y_train = _featurize_split(
        train_pairs,
        cand_map=cand_map,
        job_map=job_map,
        bi_encoder=bi_encoder,
        cross_encoder=cross_encoder,
    )
    X_val, y_val = _featurize_split(
        val_pairs,
        cand_map=cand_map,
        job_map=job_map,
        bi_encoder=bi_encoder,
        cross_encoder=cross_encoder,
    )
    X_test, y_test = _featurize_split(
        test_pairs,
        cand_map=cand_map,
        job_map=job_map,
        bi_encoder=bi_encoder,
        cross_encoder=cross_encoder,
    )

    trained = tune_and_train_models(X_train, y_train, X_val, y_val)

    tracking_uri = MLRUNS_DIR.resolve().as_uri()
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("applypilot-phase6-suitability-recommendation")

    val_evaluations: list[dict[str, Any]] = []
    test_evaluations: list[dict[str, Any]] = []
    mlflow_run_ids: dict[str, str] = {}

    best_family = ""
    best_val_score = (-1.0, float("inf"))  # (val_macro_f1, -val_calibrated_log_loss)

    for family, (base_est, cal_est, best_params) in trained.items():
        val_metrics = evaluate_classifier(
            model_family=family,
            best_hyperparameters=best_params,
            base_estimator=base_est,
            calibrated_estimator=cal_est,
            X=X_val,
            y=y_val,
            split_name="val",
        )
        test_metrics = evaluate_classifier(
            model_family=family,
            best_hyperparameters=best_params,
            base_estimator=base_est,
            calibrated_estimator=cal_est,
            X=X_test,
            y=y_test,
            split_name="test",
        )
        val_evaluations.append(asdict(val_metrics))
        test_evaluations.append(asdict(test_metrics))

        with mlflow.start_run(run_name=f"phase6-{family}") as run:
            mlflow.log_params(
                {
                    "model_family": family,
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                    "dataset_version": manifest["dataset_version"],
                    "calibration_method": "temperature_scaling_val",
                    **best_params,
                }
            )
            mlflow.log_metrics(
                {
                    "val_accuracy": val_metrics.accuracy,
                    "val_macro_f1": val_metrics.macro_f1,
                    "val_calibrated_log_loss": val_metrics.calibrated_log_loss,
                    "val_calibrated_brier": val_metrics.calibrated_brier,
                    "test_accuracy": test_metrics.accuracy,
                    "test_macro_f1": test_metrics.macro_f1,
                    "test_weighted_f1": test_metrics.weighted_f1,
                    "test_uncalibrated_log_loss": test_metrics.uncalibrated_log_loss,
                    "test_calibrated_log_loss": test_metrics.calibrated_log_loss,
                    "test_uncalibrated_brier": test_metrics.uncalibrated_brier,
                    "test_calibrated_brier": test_metrics.calibrated_brier,
                    "test_uncalibrated_ece": test_metrics.uncalibrated_ece,
                    "test_calibrated_ece": test_metrics.calibrated_ece,
                }
            )
            mlflow_run_ids[family] = run.info.run_id

        score_key = (val_metrics.macro_f1, -val_metrics.calibrated_log_loss)
        if score_key > best_val_score:
            best_val_score = score_key
            best_family = family

    best_base, best_cal, best_params = trained[best_family]
    selected_version = f"phase6-{best_family}-v1"

    artifact_payload = {
        "model_name": "suitability-recommender",
        "model_family": best_family,
        "version": selected_version,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "feature_names": list(FEATURE_NAMES),
        "suitability_labels": SUITABILITY_LABELS,
        "calibration_method": "temperature_scaling_val",
        "hyperparameters": best_params,
        "base_estimator": best_base,
        "calibrated_estimator": best_cal,
        "mlflow_run_id": mlflow_run_ids[best_family],
        "created_at": datetime.now(UTC).isoformat(),
    }
    with RECOMMENDER_ARTIFACT_PATH.open("wb") as fh:
        pickle.dump(artifact_payload, fh)

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset_version": manifest["dataset_version"],
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "feature_names": list(FEATURE_NAMES),
        "split_counts": manifest["split_counts"],
        "selected_model_family": best_family,
        "selected_model_version": selected_version,
        "artifact_path": str(RECOMMENDER_ARTIFACT_PATH),
        "mlflow_tracking_uri": tracking_uri,
        "mlflow_run_ids": mlflow_run_ids,
        "validation_evaluations": val_evaluations,
        "test_evaluations": test_evaluations,
    }
    PHASE6_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    output = run_phase6_training()
    print(json.dumps(output["test_evaluations"], indent=2))
