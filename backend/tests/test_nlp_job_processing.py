"""Tests for Phase 4 NLP job processing, taxonomy normalization, UNKNOWN fields, reprocessing, and evaluation."""

from fastapi.testclient import TestClient

from applypilot_ml.nlp.evaluator import evaluate_nlp_pipeline
from applypilot_ml.nlp.job_nlp_processor import process_job_description


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123",
            "full_name": "NLP Tester",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_nlp_pipeline_cleaning_normalization_and_unknown_markers() -> None:
    raw_jd = """
    <p>Join our hybrid 6-month internship in Seattle, WA.</p>
    <h3>Responsibilities</h3>
    <ul>
      <li>Build distributed ML pipelines in Python and PyTorch.</li>
      <li>Collaborate across engineering teams with strong communication skills.</li>
    </ul>
    <h3>Requirements</h3>
    <ul>
      <li>Currently pursuing B.Tech in Computer Science, Class of 2026.</li>
      <li>Minimum CGPA: 8.5</li>
      <li>Proficiency in JS, ML, PyTorch, and PostgreSQL.</li>
    </ul>
    <h3>Preferred Qualifications</h3>
    <ul>
      <li>Experience with Docker and AWS.</li>
      <li>Optional: familiarity with Rust.</li>
    </ul>
    <p>We are an Equal Opportunity Employer and all qualified applicants will receive consideration.</p>
    """
    out = process_job_description(
        title="ML & Backend Intern",
        company_name="NovaLabs",
        raw_description=raw_jd,
        location="Seattle, WA",
    )

    assert "Equal Opportunity Employer" not in out.cleaned_description
    assert "Equal Opportunity Employer" in out.original_description

    by_name = {s.normalized_name: s for s in out.skills}
    assert by_name["JavaScript"].requirement_type == "required"
    assert by_name["Machine Learning"].requirement_type == "required"
    assert by_name["PyTorch"].requirement_type == "required"
    assert by_name["PostgreSQL"].requirement_type == "required"
    assert by_name["Communication"].skill_type == "non_technical"
    assert by_name["Docker"].requirement_type == "preferred"
    assert by_name["AWS"].requirement_type == "preferred"
    assert by_name["Rust"].requirement_type == "optional"

    assert out.requirements.degree_status == "SPECIFIED"
    assert "B.Tech" in out.requirements.degree_requirements
    assert out.requirements.graduation_year_min == 2026
    assert float(out.requirements.min_cgpa) == 8.5
    assert out.requirements.internship_duration_months == 6
    assert out.requirements.work_mode == "hybrid"
    assert out.requirements.experience_status == "UNKNOWN"  # Not specified -> must remain UNKNOWN
    assert len(out.responsibilities) == 2

    # Minimal ambiguous JD must explicitly mark missing fields UNKNOWN (never invent values)
    minimal = process_job_description(
        title="Software Engineer",
        company_name="MinimalCo",
        raw_description="Work on internal tools and databases.",
        location=None,
    )
    assert minimal.location_extracted == "UNKNOWN"
    assert minimal.work_mode_extracted == "UNKNOWN"
    assert minimal.requirements.degree_status == "UNKNOWN"
    assert minimal.requirements.graduation_year_status == "UNKNOWN"
    assert minimal.requirements.cgpa_status == "UNKNOWN"
    assert minimal.requirements.experience_status == "UNKNOWN"
    assert minimal.requirements.internship_duration_status == "UNKNOWN"


def test_neon_nlp_persistence_and_taxonomy_reprocessing(client: TestClient) -> None:
    headers = _register_and_headers(client, "nlp@example.com")

    # Register a mock job source containing a niche framework ('Temporal') not yet in taxonomy
    src = client.post(
        "/api/v1/jobs/sources",
        headers=headers,
        json={
            "name": "NLP Mock Board",
            "platform": "mock",
            "base_url": "mock://nlp-board",
            "config_json": {
                "listings": [
                    {
                        "source_identifier": "nlp-1",
                        "title": "AI Workflow Engineer",
                        "company_name": "OrchestraAI",
                        "description_raw": "Responsibilities\n- Build durable workflows using Python, JS, and Temporal.\nRequirements\n- 2+ years of experience in ML and PostgreSQL.",
                        "original_job_url": "https://orchestra.ai/jobs/1",
                        "location": "Remote",
                    }
                ]
            },
        },
    )
    assert src.status_code == 201

    scan = client.post("/api/v1/jobs/discover/scan", headers=headers, json={})
    assert scan.status_code == 200

    jobs = client.get("/api/v1/jobs", headers=headers).json()["items"]
    assert len(jobs) == 1
    job_id = jobs[0]["id"]

    # Structured NLP representation was automatically persisted in Neon on discovery
    structured_v1 = client.get(f"/api/v1/jobs/{job_id}/structured", headers=headers)
    assert structured_v1.status_code == 200
    s1 = structured_v1.json()
    v1_skills = {sk["normalized_name"] for sk in s1["skills"]}
    assert {"Python", "JavaScript", "Machine Learning", "PostgreSQL"}.issubset(v1_skills)
    assert "Temporal" not in v1_skills
    assert s1["requirements"]["min_experience_years"] == 2
    assert s1["requirements"]["cgpa_status"] == "UNKNOWN"

    # Update configurable skill taxonomy to add 'Temporal'
    add_tax = client.post(
        "/api/v1/jobs/nlp/taxonomy",
        headers=headers,
        json={
            "canonical_name": "Temporal",
            "category": "technical_tool",
            "skill_type": "technical",
            "aliases": ["temporal", "temporal.io"],
            "taxonomy_version": "2026.12.v2",
        },
    )
    assert add_tax.status_code == 201

    # Reprocess jobs -> detects taxonomy version change and re-extracts Temporal
    reproc = client.post("/api/v1/jobs/nlp/reprocess", headers=headers, json={"force": False})
    assert reproc.status_code == 200
    assert reproc.json()["processed_count"] == 1

    structured_v2 = client.get(f"/api/v1/jobs/{job_id}/structured", headers=headers).json()
    v2_skills = {sk["normalized_name"] for sk in structured_v2["skills"]}
    assert "Temporal" in v2_skills
    assert structured_v2["taxonomy_version"] != s1["taxonomy_version"]


def test_nlp_golden_dataset_precision_recall_f1(client: TestClient) -> None:
    report = evaluate_nlp_pipeline()
    assert report.dataset_size >= 6
    assert report.macro_f1 >= 0.85
    for m in report.metrics:
        assert m.precision >= 0.80
        assert m.recall >= 0.80

    headers = _register_and_headers(client, "nlpeval@example.com")
    api_report = client.get("/api/v1/jobs/nlp/evaluate", headers=headers)
    assert api_report.status_code == 200
    assert api_report.json()["macro_f1"] >= 0.85
