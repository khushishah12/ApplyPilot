"""Phase 6 tests: feature engineering, calibrated suitability models, hard eligibility overrides, and API/Neon persistence."""

from decimal import Decimal
import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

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
from ml.inference.recommender import HardEligibilityEngine, SuitabilityRecommender
from ml.preprocessing.feature_engineering import (
    FEATURE_NAMES,
    CandidateFeatureInput,
    JobFeatureInput,
    extract_pair_features,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PHASE6_REPORT = _REPO_ROOT / "ml" / "experiments" / "phase6_evaluation_report.json"


def _register_user_with_profile(
    client: TestClient,
    *,
    email: str,
    grad_year: int | None,
    cgpa: float | None,
    yoe: int | None,
    degree: str | None = "B.Tech",
    branch: str | None = "Computer Science",
) -> tuple[str, dict[str, str]]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": "Candidate Six",
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user_id = res.json()["user"]["id"]

    prof_payload: dict[str, object] = {
        "location": "Remote",
        "skills": ["Python", "PyTorch"],
    }
    if degree is not None:
        prof_payload["degree"] = degree
    if branch is not None:
        prof_payload["branch"] = branch
    if grad_year is not None:
        prof_payload["graduation_year"] = grad_year
    if cgpa is not None:
        prof_payload["cgpa"] = cgpa
    if yoe is not None:
        prof_payload["years_of_experience"] = yoe

    prof_res = client.patch("/api/v1/profile", headers=headers, json=prof_payload)
    assert prof_res.status_code == 200
    return user_id, headers


def _seed_three_resumes_in_store(db_store: dict, user_id_str: str) -> list[Resume]:
    from uuid import UUID

    uid = UUID(user_id_str)
    specs = [
        (
            1,
            "AI/ML Research Resume",
            [
                {"normalized_name": "Python", "name": "Python"},
                {"normalized_name": "PyTorch", "name": "PyTorch"},
                {"normalized_name": "Machine Learning", "name": "Machine Learning"},
                {"normalized_name": "Natural Language Processing", "name": "Natural Language Processing"},
            ],
            "Trained PyTorch transformers, NLP embeddings, and spaCy extraction models.",
        ),
        (
            2,
            "Backend Python Engineer",
            [
                {"normalized_name": "Python", "name": "Python"},
                {"normalized_name": "FastAPI", "name": "FastAPI"},
                {"normalized_name": "PostgreSQL", "name": "PostgreSQL"},
                {"normalized_name": "Docker", "name": "Docker"},
            ],
            "Built FastAPI microservices, SQLAlchemy ORM schemas, and PostgreSQL workers.",
        ),
        (
            3,
            "Frontend React Developer",
            [
                {"normalized_name": "TypeScript", "name": "TypeScript"},
                {"normalized_name": "React", "name": "React"},
                {"normalized_name": "Next.js", "name": "Next.js"},
            ],
            "Developed accessible Next.js App Router dashboards with Tailwind CSS.",
        ),
    ]
    created: list[Resume] = []
    for slot, title, skills, raw in specs:
        r = Resume(
            id=uuid4(),
            user_id=uid,
            slot_number=slot,
            title=title,
            is_active=True,
            is_primary=(slot == 1),
            current_version=1,
            parse_status="completed",
            parsed_data={"skills": skills, "raw_text": raw},
        )
        db_store[Resume].append(r)
        created.append(r)
    return created


def test_phase6_feature_engineering_and_trained_calibration_report() -> None:
    """Verify all 11 features and confirm Phase 6 report includes calibrated LogReg/RF/XGB/MLP."""
    cand = CandidateFeatureInput(
        resume_id="res-1",
        slot_number=1,
        resume_title="AI/ML Engineering Intern",
        skills=["Python", "PyTorch", "Machine Learning", "SQL"],
        project_texts=["Built transformer job matcher in PyTorch and spaCy"],
        experience_texts=["ML Intern building NLP retrieval models"],
        years_of_experience=1,
        degree="B.Tech",
        branch="Computer Science",
        graduation_year=2026,
        cgpa=8.5,
        preferred_roles=["AI/ML Intern"],
    )
    job = JobFeatureInput(
        job_id="job-1",
        title="AI/ML Engineering Intern",
        company_name="VectorLabs",
        required_skills=["Python", "PyTorch", "Natural Language Processing"],
        preferred_skills=["FastAPI"],
        responsibilities=["Train transformer embeddings in PyTorch"],
        description="ML internship focused on PyTorch and NLP.",
        education_requirements=["B.Tech Computer Science"],
        graduation_year_min=2025,
        graduation_year_max=2027,
        min_cgpa=7.5,
        min_experience_years=0,
        employment_type="internship",
    )

    extracted = extract_pair_features(
        candidate=cand,
        job=job,
        transformer_similarity=0.84,
        cross_encoder_score=0.91,
    )
    assert len(extracted.feature_vector) == len(FEATURE_NAMES)
    assert set(extracted.features.keys()) == set(FEATURE_NAMES)
    assert extracted.missing_required_skills == ["Natural Language Processing"]
    assert extracted.features["missing_required_count"] == 1.0
    assert extracted.features["graduation_year_compatibility"] == 1.0

    assert _PHASE6_REPORT.exists(), "Phase 6 evaluation report must exist"
    report = json.loads(_PHASE6_REPORT.read_text(encoding="utf-8"))
    families = {row["model_family"] for row in report["test_evaluations"]}
    assert families == {"logistic_regression", "random_forest", "xgboost", "pytorch_mlp"}
    for row in report["test_evaluations"]:
        assert 0.0 <= row["calibrated_log_loss"]
        assert 0.0 <= row["calibrated_brier"]
        assert 0.0 <= row["calibrated_ece"] <= 1.0


def test_hard_eligibility_engine_overrides_semantic_and_preserves_unknown() -> None:
    """Hard failures yield INELIGIBLE override; missing fields yield UNKNOWN rather than rejection."""
    engine = HardEligibilityEngine()
    job = JobFeatureInput(
        job_id="job-strict",
        title="ML Intern 2026",
        company_name="StrictCo",
        required_skills=["Python", "PyTorch"],
        preferred_skills=[],
        responsibilities=[],
        description="Must graduate 2026-2027 with CGPA >= 8.0.",
        education_requirements=["B.Tech Computer Science"],
        graduation_year_min=2026,
        graduation_year_max=2027,
        min_cgpa=8.0,
        min_experience_years=0,
        employment_type="internship",
    )

    # Case A: Missing CGPA & grad year -> UNKNOWN, NOT INELIGIBLE
    missing_cand = CandidateFeatureInput(
        resume_id="r-missing",
        slot_number=1,
        resume_title="AI/ML",
        skills=["Python", "PyTorch"],
        project_texts=[],
        experience_texts=[],
        degree="B.Tech",
        branch="Computer Science",
        graduation_year=None,
        cgpa=None,
    )
    res_unknown = engine.evaluate(candidate=missing_cand, job=job)
    assert res_unknown.status == "UNKNOWN"
    assert len(res_unknown.unknown_rules) == 2
    assert res_unknown.failed_rules == []

    # Case B: CGPA fails hard constraint -> INELIGIBLE overrides high semantic match
    ineligible_cand = CandidateFeatureInput(
        resume_id="r-lowcgpa",
        slot_number=1,
        resume_title="AI/ML",
        skills=["Python", "PyTorch"],
        project_texts=["PyTorch transformer ranker"],
        experience_texts=[],
        degree="B.Tech",
        branch="Computer Science",
        graduation_year=2026,
        cgpa=6.5,
    )
    recommender = SuitabilityRecommender()
    rec_out = recommender.recommend_for_job(
        candidates=[ineligible_cand],
        resume_texts=["AI/ML Python PyTorch transformer ranker"],
        job=job,
        job_text="ML Intern 2026 Python PyTorch CGPA 8.0",
    )
    assert rec_out.recommendation_status == "INELIGIBLE_ALL"
    assert rec_out.eligibility_status == "INELIGIBLE"
    assert rec_out.recommended_resume_id is None
    assert rec_out.evaluations[0].is_overridden_by_eligibility is True


def test_phase6_api_recommendation_explainability_and_unverified_feedback(
    client: TestClient,
    db_store: dict,
) -> None:
    """Verify 3-resume recommendation endpoint, Neon persistence across 6 tables, and unverified feedback."""
    user_id, headers = _register_user_with_profile(
        client,
        email="phase6_user@example.com",
        grad_year=2026,
        cgpa=8.6,
        yoe=1,
    )
    resumes = _seed_three_resumes_in_store(db_store, user_id)

    job = DiscoveredJob(
        id=uuid4(),
        canonical_key="phase6-aiml-job",
        title="AI/ML Engineering Intern",
        normalized_title="ai ml engineering intern",
        company_name="VectorAI",
        normalized_company="vectorai",
        description="Build PyTorch NLP transformers, Python services, and Docker containers.",
        location="Remote",
        work_mode="remote",
        employment_type="internship",
        required_skills=["Python", "PyTorch", "Machine Learning", "Docker"],
        preferred_skills=["FastAPI"],
        education_requirements=["B.Tech Computer Science"],
        graduation_year_min=2025,
        graduation_year_max=2027,
        min_cgpa=Decimal("7.50"),
        min_experience_years=0,
        original_job_url="https://example.com/jobs/phase6-aiml",
        primary_source_platform="greenhouse",
        status="ACTIVE",
        content_fingerprint="phase6fp001",
    )
    db_store[DiscoveredJob].append(job)

    # 1. Compute recommendation
    rec_res = client.post(f"/api/v1/recommendations/jobs/{job.id}", headers=headers)
    assert rec_res.status_code == 200
    body = rec_res.json()
    assert body["recommendation_status"] == "RECOMMENDED"
    assert body["eligibility_status"] == "ELIGIBLE"
    assert body["recommended_slot_number"] == 1
    assert len(body["evaluations"]) == 3
    assert "Docker" in body["missing_skills"]
    assert len(body["strengths"]) >= 1

    # Sum of calibrated probabilities across the 4 suitability classes ~ 1.0
    probs = body["evaluations"][0]["calibrated_probabilities"]
    assert abs(sum(probs.values()) - 1.0) < 0.01

    # 2. Verify all Neon tables populated and traceable to model_version_id
    assert len(db_store[ModelVersion]) >= 1
    assert len(db_store[EligibilityResult]) == 3
    assert len(db_store[ResumeJobScore]) == 3
    assert len(db_store[JobSuitabilityPrediction]) == 3
    assert len(db_store[ResumeRecommendation]) == 1

    # 3. Verify model registry endpoint
    models_res = client.get("/api/v1/recommendations/models", headers=headers)
    assert models_res.status_code == 200
    assert any(m["is_active"] for m in models_res.json())

    # 4. Submit correction feedback -> must stay UNVERIFIED
    fb_res = client.post(
        f"/api/v1/recommendations/jobs/{job.id}/feedback",
        headers=headers,
        json={
            "is_useful": False,
            "selected_resume_id": str(resumes[1].id),
            "corrected_suitability_label": 2,
            "feedback_comment": "Backend resume fits Docker requirement better",
        },
    )
    assert fb_res.status_code == 201
    fb_body = fb_res.json()
    assert fb_body["is_verified"] is False
    assert fb_body["verification_status"] == "UNVERIFIED"
    assert len(db_store[RecommendationFeedback]) == 1
