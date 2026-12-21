"""API integration tests for user profile and application preferences CRUD."""

from fastapi.testclient import TestClient


def _register_and_get_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123",
            "full_name": "Test Candidate",
        },
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_profile_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/profile").status_code == 401
    assert client.get("/api/v1/preferences").status_code == 401


def test_profile_get_put_and_patch(client: TestClient) -> None:
    headers = _register_and_get_headers(client, "profile@example.com")

    initial = client.get("/api/v1/profile", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["skills"] == []

    updated = client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "Senior Backend Engineer",
            "phone": "+1-555-0101",
            "location": "San Francisco, CA",
            "linkedin_url": "https://linkedin.com/in/candidate",
            "github_url": "https://github.com/candidate",
            "portfolio_url": "https://candidate.dev",
            "summary": "Distributed systems & Python FastAPI specialist.",
            "years_of_experience": 6,
            "skills": ["Python", "FastAPI", "python", "PostgreSQL"],
            "work_authorization": "US Citizen",
            "requires_sponsorship": False,
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["headline"] == "Senior Backend Engineer"
    assert body["skills"] == ["Python", "FastAPI", "PostgreSQL"]
    assert body["years_of_experience"] == 6

    patched = client.patch(
        "/api/v1/profile",
        headers=headers,
        json={"location": "Remote, US"},
    )
    assert patched.status_code == 200
    assert patched.json()["location"] == "Remote, US"
    assert patched.json()["headline"] == "Senior Backend Engineer"


def test_profile_rejects_invalid_url(client: TestClient) -> None:
    headers = _register_and_get_headers(client, "badurl@example.com")
    resp = client.patch(
        "/api/v1/profile",
        headers=headers,
        json={"github_url": "javascript:alert(1)"},
    )
    assert resp.status_code == 422


def test_preferences_get_put_and_patch(client: TestClient) -> None:
    headers = _register_and_get_headers(client, "prefs@example.com")

    initial = client.get("/api/v1/preferences", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["remote_preference"] == "hybrid"
    assert initial.json()["auto_apply_enabled"] is False

    updated = client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "target_roles": ["Staff Software Engineer", "Backend Architect"],
            "preferred_locations": ["Remote", "New York, NY"],
            "remote_preference": "remote",
            "employment_types": ["full_time"],
            "min_salary": 180000,
            "salary_currency": "usd",
            "experience_levels": ["senior", "staff"],
            "excluded_companies": ["Acme Corp"],
            "auto_apply_enabled": True,
            "daily_application_limit": 25,
            "match_threshold": 82,
        },
    )
    assert updated.status_code == 200
    prefs = updated.json()
    assert prefs["remote_preference"] == "remote"
    assert prefs["salary_currency"] == "USD"
    assert prefs["min_salary"] == 180000
    assert prefs["auto_apply_enabled"] is True
    assert prefs["daily_application_limit"] == 25
    assert prefs["match_threshold"] == 82

    patched = client.patch(
        "/api/v1/preferences",
        headers=headers,
        json={"daily_application_limit": 15},
    )
    assert patched.status_code == 200
    assert patched.json()["daily_application_limit"] == 15
    assert patched.json()["remote_preference"] == "remote"
