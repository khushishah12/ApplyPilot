"""Tests for profile verification, entity CRUD, review/confirm flow, and user data isolation."""

from fastapi.testclient import TestClient

from tests.test_resumes_and_parsing import _make_sample_pdf_bytes, _register_user


def test_resume_confirm_and_profile_verification_workflow(client: TestClient) -> None:
    headers, _ = _register_user(client, "verify@example.com")
    pdf_bytes = _make_sample_pdf_bytes()

    up = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    # Import parsed data as unverified draft first (never assume extracted data is accurate)
    confirm_draft = client.post(
        f"/api/v1/resumes/{resume_id}/confirm",
        headers=headers,
        json={
            "skills": [{"name": "py"}, {"name": "postgres"}],
            "education": [
                {
                    "institution": "NIT",
                    "degree": "B.Tech",
                    "branch": "Computer Science",
                    "graduation_year": 2026,
                    "cgpa": 9.15,
                }
            ],
            "projects": [{"title": "ApplyPilot Engine", "tech_stack": ["Python", "FastAPI"]}],
            "experience": [
                {
                    "company": "CloudScale Labs",
                    "title": "Backend Intern",
                    "experience_type": "internship",
                    "is_internship": True,
                }
            ],
            "certifications": [{"name": "AWS Certified Developer", "issuer": "AWS"}],
            "achievements": ["National Cloud Hackathon Winner"],
            "mark_verified": False,
        },
    )
    assert confirm_draft.status_code == 200
    assert confirm_draft.json()["review_status"] == "reviewed"
    assert confirm_draft.json()["skills_imported"] == 2

    complete = client.get("/api/v1/profile/complete", headers=headers).json()
    assert len(complete["skills"]) == 2
    assert all(s["is_verified"] is False for s in complete["skills"])
    assert {s["normalized_name"] for s in complete["skills"]} == {"Python", "PostgreSQL"}
    assert complete["education"][0]["is_verified"] is False

    # User corrects & verifies an education entry
    edu_id = complete["education"][0]["id"]
    patched_edu = client.patch(
        f"/api/v1/profile/education/{edu_id}",
        headers=headers,
        json={"institution": "National Institute of Technology", "is_verified": True},
    )
    assert patched_edu.status_code == 200
    assert patched_edu.json()["is_verified"] is True
    assert patched_edu.json()["verified_at"] is not None

    # User verifies core profile + academic summary
    core_put = client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "Backend & Distributed Systems Engineer",
            "university": "National Institute of Technology",
            "degree": "B.Tech",
            "branch": "Computer Science",
            "graduation_year": 2026,
            "cgpa": 9.15,
            "achievements": ["National Cloud Hackathon Winner"],
            "is_verified": True,
        },
    )
    assert core_put.status_code == 200
    assert core_put.json()["is_verified"] is True
    assert core_put.json()["university"] == "National Institute of Technology"

    # Update internship & stipend preferences
    prefs_put = client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "target_roles": ["Backend Engineer Intern", "SDE Intern"],
            "preferred_locations": ["Remote", "Bengaluru"],
            "remote_preference": "hybrid",
            "employment_types": ["internship", "full_time"],
            "expected_stipend": 45000,
            "salary_currency": "INR",
            "internship_availability": "Summer 2026",
            "internship_duration_months": 6,
        },
    )
    assert prefs_put.status_code == 200
    assert prefs_put.json()["expected_stipend"] == 45000
    assert prefs_put.json()["internship_duration_months"] == 6


def test_user_data_isolation_across_resumes_and_entities(client: TestClient) -> None:
    headers_a, _ = _register_user(client, "usera@example.com")
    headers_b, _ = _register_user(client, "userb@example.com")

    pdf_bytes = _make_sample_pdf_bytes()
    resume_a = client.post(
        "/api/v1/resumes",
        headers=headers_a,
        files={"file": ("a.pdf", pdf_bytes, "application/pdf")},
    ).json()
    skill_a = client.post(
        "/api/v1/profile/skills",
        headers=headers_a,
        json={"name": "FastAPI"},
    ).json()
    edu_a = client.post(
        "/api/v1/profile/education",
        headers=headers_a,
        json={"institution": "MIT"},
    ).json()
    proj_a = client.post(
        "/api/v1/profile/projects",
        headers=headers_a,
        json={"title": "Secret Project"},
    ).json()
    exp_a = client.post(
        "/api/v1/profile/experience",
        headers=headers_a,
        json={"company": "Secret Corp", "title": "Engineer"},
    ).json()
    cert_a = client.post(
        "/api/v1/profile/certifications",
        headers=headers_a,
        json={"name": "Secret Cert"},
    ).json()

    # User B cannot view, modify, or delete any of User A's resources
    assert client.get(f"/api/v1/resumes/{resume_a['id']}/download", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/resumes/{resume_a['id']}/extracted", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/resumes/{resume_a['id']}", headers=headers_b).status_code == 404
    assert client.patch(
        f"/api/v1/profile/skills/{skill_a['id']}",
        headers=headers_b,
        json={"is_verified": False},
    ).status_code == 404
    assert client.delete(f"/api/v1/profile/education/{edu_a['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/profile/projects/{proj_a['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/profile/experience/{exp_a['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/profile/certifications/{cert_a['id']}", headers=headers_b).status_code == 404

    # User B's lists remain completely empty
    assert client.get("/api/v1/resumes", headers=headers_b).json()["active_count"] == 0
    assert client.get("/api/v1/profile/skills", headers=headers_b).json() == []
