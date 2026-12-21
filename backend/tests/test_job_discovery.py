"""Comprehensive Phase 3 tests for autonomous job discovery, connectors, deduplication, lifecycle, and Celery."""

from datetime import UTC, datetime, timedelta
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from app.models.job_source import JobSource
from app.services.job_discovery_service import (
    expire_past_deadline_jobs,
    run_due_source_scans,
)
from applypilot_automation.discovery.connectors import (
    CareerPageConnector,
    GreenhouseConnector,
    LeverConnector,
    PublicFeedConnector,
)
from applypilot_automation.discovery.extractor import extract_job_fields
from applypilot_automation.discovery.types import ConnectorBlockedError, RawJobListing
from applypilot_automation.workers.celery_app import celery_app
from applypilot_automation.workers.tasks import scan_source_task


def _register_candidate(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123",
            "full_name": "Discovery Candidate",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Populate profile & preferences for personalized discovery
    client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "AI/ML & Backend Intern",
            "graduation_year": 2026,
            "cgpa": 9.0,
            "skills": ["Python", "PyTorch", "FastAPI", "PostgreSQL"],
        },
    )
    client.post("/api/v1/profile/skills", headers=headers, json={"name": "Python"})
    client.post("/api/v1/profile/skills", headers=headers, json={"name": "FastAPI"})
    client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "target_roles": ["AI/ML Intern", "Software Engineering Intern", "Data Science Intern"],
            "preferred_locations": ["Remote", "San Francisco"],
            "remote_preference": "hybrid",
            "employment_types": ["internship", "full_time"],
            "internship_duration_months": 6,
            "excluded_companies": ["BlockedCorp"],
        },
    )
    return headers


def test_connectors_respect_robots_and_parse_official_feeds() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/robots.txt") and "blocked.example.com" in url:
            return httpx.Response(200, text="User-agent: *\nDisallow: /careers\n")
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if "blocked.example.com" in url:
            return httpx.Response(200, text="<html></html>")
        if "captcha.example.com" in url:
            return httpx.Response(200, text="<html><body>Verify you are human - reCAPTCHA</body></html>")
        if "boards-api.greenhouse.io" in url:
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 101,
                            "title": "Machine Learning Intern",
                            "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
                            "location": {"name": "Remote - US"},
                            "updated_at": "2026-12-20T10:00:00Z",
                            "content": "<p>6-month internship in Python, PyTorch. Class of 2026. $5000 - $6000/month</p>",
                        }
                    ]
                },
            )
        if "api.lever.co" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "lev-202",
                        "text": "Data Science Intern",
                        "hostedUrl": "https://jobs.lever.co/acme/lev-202",
                        "createdAt": 1766200000000,
                        "workplaceType": "hybrid",
                        "categories": {"location": "San Francisco, CA", "commitment": "Internship"},
                        "descriptionPlain": "Python, SQL, Pandas required. Bachelor's in Computer Science.",
                    }
                ],
            )
        if url.endswith("/jobs.xml"):
            xml = """<?xml version="1.0" encoding="UTF-8"?>
            <rss version="2.0"><channel><item>
                <title>Data Engineering Intern</title>
                <link>https://careers.feedcorp.io/jobs/de-1</link>
                <guid>de-1</guid>
                <description>Apache Spark, SQL, Python 12-week internship.</description>
            </item></channel></rss>"""
            return httpx.Response(200, text=xml)
        if "careers.open.example.com" in url:
            ld = json.dumps(
                {
                    "@type": "JobPosting",
                    "title": "Software Engineering Intern",
                    "url": "https://careers.open.example.com/jobs/swe-1",
                    "identifier": "swe-1",
                    "hiringOrganization": {"name": "OpenTech"},
                    "jobLocationType": "TELECOMMUTE",
                    "employmentType": "INTERN",
                    "description": "FastAPI and PostgreSQL internship. CGPA >= 8.0",
                }
            )
            return httpx.Response(200, text=f'<html><script type="application/ld+json">{ld}</script></html>')
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        gh = GreenhouseConnector().fetch_listings(
            base_url="https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true",
            board_identifier="acme",
            config={"company_name": "Acme AI"},
            respect_robots_txt=False,
            rate_limit_rpm=60,
            etag=None,
            last_modified=None,
            previous_content_hash=None,
            user_agent="ApplyPilotTest",
            http_client=http_client,
        )
        assert len(gh.listings) == 1
        gh_fields = extract_job_fields(gh.listings[0])
        assert gh_fields.role_category == "ai_ml_internship"
        assert gh_fields.internship_duration_months == 6
        assert gh_fields.graduation_year_min == 2026
        assert "Python" in gh_fields.required_skills and "PyTorch" in gh_fields.required_skills

        lv = LeverConnector().fetch_listings(
            base_url="https://api.lever.co/v0/postings/acme?mode=json",
            board_identifier="acme",
            config={"company_name": "Acme AI"},
            respect_robots_txt=False,
            rate_limit_rpm=60,
            etag=None,
            last_modified=None,
            previous_content_hash=None,
            user_agent="ApplyPilotTest",
            http_client=http_client,
        )
        assert len(lv.listings) == 1
        assert extract_job_fields(lv.listings[0]).role_category == "data_science_internship"

        rss = PublicFeedConnector().fetch_listings(
            base_url="https://feedcorp.io/jobs.xml",
            board_identifier="feedcorp",
            config={"company_name": "FeedCorp"},
            respect_robots_txt=False,
            rate_limit_rpm=60,
            etag=None,
            last_modified=None,
            previous_content_hash=None,
            user_agent="ApplyPilotTest",
            http_client=http_client,
        )
        assert len(rss.listings) == 1
        assert extract_job_fields(rss.listings[0]).internship_duration_months == 3

        cp = CareerPageConnector().fetch_listings(
            base_url="https://careers.open.example.com/jobs",
            board_identifier="opentech",
            config={},
            respect_robots_txt=True,
            rate_limit_rpm=60,
            etag=None,
            last_modified=None,
            previous_content_hash=None,
            user_agent="ApplyPilotTest",
            http_client=http_client,
        )
        assert len(cp.listings) == 1
        assert float(extract_job_fields(cp.listings[0]).min_cgpa) == 8.0

        # robots.txt Disallow halts politely
        with pytest.raises(ConnectorBlockedError, match="robots.txt"):
            CareerPageConnector().fetch_listings(
                base_url="https://blocked.example.com/careers/jobs",
                board_identifier="blocked",
                config={},
                respect_robots_txt=True,
                rate_limit_rpm=60,
                etag=None,
                last_modified=None,
                previous_content_hash=None,
                user_agent="ApplyPilotTest",
                http_client=http_client,
            )

        # Anti-bot / CAPTCHA halts politely without bypassing
        with pytest.raises(ConnectorBlockedError, match="CAPTCHA"):
            CareerPageConnector().fetch_listings(
                base_url="https://captcha.example.com/jobs",
                board_identifier="captcha",
                config={},
                respect_robots_txt=False,
                rate_limit_rpm=60,
                etag=None,
                last_modified=None,
                previous_content_hash=None,
                user_agent="ApplyPilotTest",
                http_client=http_client,
            )


def test_deduplication_separate_openings_and_personalization(client: TestClient) -> None:
    headers = _register_candidate(client, "discover@example.com")
    now = datetime.now(UTC)
    future_deadline = (now + timedelta(days=14)).isoformat()
    past_deadline = (now - timedelta(days=2)).isoformat()

    # Source 1 (Mock Greenhouse-like)
    src1 = client.post(
        "/api/v1/jobs/sources",
        headers=headers,
        json={
            "name": "Mock Board A",
            "platform": "mock",
            "base_url": "mock://board-a",
            "config_json": {
                "listings": [
                    {
                        "source_identifier": "a-1",
                        "source_platform": "greenhouse",
                        "title": "AI/ML Intern",
                        "company_name": "NovaTech Inc.",
                        "description_raw": "<p>Build LLM agents using Python and PyTorch. 6-month internship for Class of 2026.</p>",
                        "original_job_url": "https://novatech.ai/jobs/ai-ml-intern?utm_source=gh",
                        "location": "Remote",
                        "work_mode_hint": "remote",
                        "employment_type_hint": "internship",
                        "posting_date": now.isoformat(),
                        "deadline": future_deadline,
                    },
                    {
                        # Distinct opening at same company (Senior role, NOT intern) -> must NOT merge!
                        "source_identifier": "a-2",
                        "source_platform": "greenhouse",
                        "title": "Senior AI/ML Engineer",
                        "company_name": "NovaTech Inc.",
                        "description_raw": "5+ years of experience building distributed ML systems.",
                        "original_job_url": "https://novatech.ai/jobs/senior-ai-ml",
                        "location": "Remote",
                        "work_mode_hint": "remote",
                        "employment_type_hint": "full_time",
                        "posting_date": now.isoformat(),
                    },
                    {
                        # Expired listing -> must NOT be recommended!
                        "source_identifier": "a-3",
                        "source_platform": "greenhouse",
                        "title": "Software Engineering Intern",
                        "company_name": "NovaTech Inc.",
                        "description_raw": "Python FastAPI internship.",
                        "original_job_url": "https://novatech.ai/jobs/expired-swe",
                        "location": "San Francisco, CA",
                        "employment_type_hint": "internship",
                        "deadline": past_deadline,
                    },
                    {
                        # Excluded company in user preferences -> discovered globally, not recommended!
                        "source_identifier": "a-4",
                        "source_platform": "greenhouse",
                        "title": "AI/ML Intern",
                        "company_name": "BlockedCorp",
                        "description_raw": "Python internship.",
                        "original_job_url": "https://blockedcorp.com/jobs/1",
                        "location": "Remote",
                        "employment_type_hint": "internship",
                    },
                ]
            },
        },
    )
    assert src1.status_code == 201

    # Source 2 cross-posts the EXACT same NovaTech AI/ML Intern opening under a different URL/ID
    src2 = client.post(
        "/api/v1/jobs/sources",
        headers=headers,
        json={
            "name": "Mock Board B",
            "platform": "mock",
            "base_url": "mock://board-b",
            "config_json": {
                "listings": [
                    {
                        "source_identifier": "b-99",
                        "source_platform": "lever",
                        "title": "AI/ML Intern (Summer 2026)",
                        "company_name": "NovaTech",
                        "description_raw": "Build LLM agents using Python and PyTorch. 6-month internship for Class of 2026.",
                        "original_job_url": "https://jobs.lever.co/novatech/b-99",
                        "location": "Remote",
                        "work_mode_hint": "remote",
                        "employment_type_hint": "internship",
                        "posting_date": now.isoformat(),
                        "deadline": future_deadline,
                    }
                ]
            },
        },
    )
    assert src2.status_code == 201

    scan_resp = client.post("/api/v1/jobs/discover/scan", headers=headers, json={})
    assert scan_resp.status_code == 200
    scan_data = scan_resp.json()
    assert scan_data["sources_scanned"] == 2
    assert scan_data["jobs_created"] == 3  # AI/ML Intern, Senior AI/ML Engineer, BlockedCorp Intern (+1 already expired)
    assert scan_data["jobs_deduplicated"] == 1  # Cross-posted NovaTech AI/ML Intern deduplicated!
    assert scan_data["jobs_expired_or_closed"] == 1

    # Personalized feed omits expired & BlockedCorp jobs, and merges cross-posted NovaTech Intern
    pers = client.get("/api/v1/jobs?personalized=true", headers=headers)
    assert pers.status_code == 200
    pers_items = pers.json()["items"]
    assert len(pers_items) == 1
    assert pers_items[0]["title"] == "AI/ML Intern"
    assert pers_items[0]["status"] == "ACTIVE"

    # Detail view shows both source records linked to the single canonical job
    detail = client.get(f"/api/v1/jobs/{pers_items[0]['id']}", headers=headers)
    assert detail.status_code == 200
    assert len(detail.json()["source_records"]) == 2

    # Filtering & pagination on all active jobs (should have 3 active: AI/ML Intern, Senior AI/ML, BlockedCorp)
    all_active = client.get("/api/v1/jobs?role_category=ai_ml_internship", headers=headers)
    assert all_active.status_code == 200
    assert all_active.json()["total"] == 2


def test_lifecycle_updates_closures_unchanged_skip_and_source_failures(
    client: TestClient,
    db_store,
) -> None:
    headers = _register_candidate(client, "lifecycle@example.com")
    now = datetime.now(UTC)

    src_resp = client.post(
        "/api/v1/jobs/sources",
        headers=headers,
        json={
            "name": "Lifecycle Mock Source",
            "platform": "mock",
            "base_url": "mock://lifecycle",
            "config_json": {
                "listings": [
                    {
                        "source_identifier": "life-1",
                        "title": "Software Engineering Intern",
                        "company_name": "PulseSystems",
                        "description_raw": "Python and FastAPI internship.",
                        "original_job_url": "https://pulsesystems.dev/jobs/life-1",
                        "location": "Remote",
                        "employment_type_hint": "internship",
                    },
                    {
                        "source_identifier": "life-2",
                        "title": "Data Science Intern",
                        "company_name": "PulseSystems",
                        "description_raw": "SQL and Pandas internship.",
                        "original_job_url": "https://pulsesystems.dev/jobs/life-2",
                        "location": "Remote",
                        "employment_type_hint": "internship",
                    },
                ]
            },
        },
    )
    src_id = src_resp.json()["id"]

    # Scan 1: discovers life-1 & life-2
    s1 = client.post("/api/v1/jobs/discover/scan", headers=headers, json={"source_id": src_id}).json()
    assert s1["jobs_created"] == 2

    # Scan 2 (unchanged): skips re-processing cleanly
    client.patch(
        f"/api/v1/jobs/sources/{src_id}",
        headers=headers,
        json={"config_json": {"simulate_unchanged": True}},
    )
    s2 = client.post("/api/v1/jobs/discover/scan", headers=headers, json={"source_id": src_id}).json()
    assert s2["scan_runs"][0]["status"] == "skipped_unchanged"

    # Scan 3: life-1 updated, life-2 removed from source -> life-1 UPDATED, life-2 CLOSED
    client.patch(
        f"/api/v1/jobs/sources/{src_id}",
        headers=headers,
        json={
            "config_json": {
                "listings": [
                    {
                        "source_identifier": "life-1",
                        "title": "Software Engineering Intern",
                        "company_name": "PulseSystems",
                        "description_raw": "Python, FastAPI, and PostgreSQL internship. Updated stipend $4000/month.",
                        "original_job_url": "https://pulsesystems.dev/jobs/life-1",
                        "location": "Remote",
                        "employment_type_hint": "internship",
                    }
                ]
            }
        },
    )
    s3 = client.post("/api/v1/jobs/discover/scan", headers=headers, json={"source_id": src_id}).json()
    assert s3["jobs_updated"] == 1
    assert s3["jobs_expired_or_closed"] == 1

    active_list = client.get("/api/v1/jobs", headers=headers).json()
    assert active_list["total"] == 1
    assert active_list["items"][0]["status"] == "UPDATED"

    closed_list = client.get("/api/v1/jobs?status=CLOSED&include_inactive=true", headers=headers).json()
    assert closed_list["total"] == 1

    # Scan 4: Temporary failure degrades source health without crashing API
    client.patch(
        f"/api/v1/jobs/sources/{src_id}",
        headers=headers,
        json={"config_json": {"simulate_temporary_failure": True}},
    )
    s4 = client.post("/api/v1/jobs/discover/scan", headers=headers, json={"source_id": src_id}).json()
    assert s4["scan_runs"][0]["status"] == "failed"

    sources = client.get("/api/v1/jobs/sources", headers=headers).json()
    assert sources[0]["health_status"] == "degraded"
    assert sources[0]["consecutive_failures"] == 1

    # Scheduled due scan helper respects next_scan_at
    from tests.conftest import InMemorySession
    import threading

    session = InMemorySession(db_store, threading.Lock(), threading.Semaphore(1))
    src_obj = db_store[JobSource][0]
    src_obj.next_scan_at = now + timedelta(hours=12)
    not_due = run_due_source_scans(session)
    assert not_due["sources_scanned"] == 0

    src_obj.next_scan_at = now - timedelta(minutes=1)
    due = run_due_source_scans(session)
    assert due["sources_scanned"] == 1
    assert expire_past_deadline_jobs(session) == 0


def test_celery_beat_schedule_and_retry_policy_configured() -> None:
    assert "run-due-job-discovery-scans" in celery_app.conf.beat_schedule
    assert "expire-past-deadline-jobs-daily" in celery_app.conf.beat_schedule
    assert scan_source_task.max_retries == 3
    assert scan_source_task.retry_backoff is True
