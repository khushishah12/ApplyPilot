"""Phase 9 full end-to-end integration tests: Ph1->Ph9 pipeline, tracker, Gmail OAuth, R2 screenshots, and security."""

from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.core.security_logging import redact_sensitive_text, sanitize_metadata
from app.models.application import Application
from app.models.application_automation import ApplicationRun, ApplicationScreenshot
from app.models.discovered_job import DiscoveredJob
from app.models.phase9_models import NotificationLog, OAuthConnection, SystemMonitoringEvent
from app.models.rag_assistant import ApplicationQuestion, GeneratedAnswer
from app.services.gmail_service import decrypt_token, encrypt_token
from applypilot_automation.apply_engine.mock_sites import run_mock_ats_server


def test_secret_redaction_and_encrypted_oauth_tokens() -> None:
    """Verify logs scrub secrets/OAuth tokens/DB credentials and Fernet encrypts OAuth tokens."""
    raw = "Error connecting postgresql+psycopg://alice:SuperSecret99@ep-host.neon.tech/db with Bearer eyJhbGciOi.secretToken and AIzaSyDummyKey123456789012345"
    redacted = redact_sensitive_text(raw)
    assert "SuperSecret99" not in redacted
    assert "eyJhbGciOi" not in redacted
    assert "AIzaSyDummyKey" not in redacted

    safe_meta = sanitize_metadata({"password": "123", "access_token": "ya29.abc", "ok": "hello"})
    assert safe_meta["password"] == "[REDACTED]"
    assert safe_meta["access_token"] == "[REDACTED]"
    assert safe_meta["ok"] == "hello"

    cipher = encrypt_token("ya29.mock-oauth-token")
    assert cipher != "ya29.mock-oauth-token"
    assert decrypt_token(cipher) == "ya29.mock-oauth-token"


def test_full_e2e_pipeline_registration_to_tracking_and_gmail_notification(
    client: TestClient,
    db_store: dict,
    fake_storage,
) -> None:
    """Test complete user journey across Phases 1-9 with R2 screenshots, Gmail notification, duplicate guard, and tracker."""
    # 1. Registration (Phase 1)
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "e2e_phase9@example.com",
            "password": "StrongPassword!123",
            "full_name": "Ananya Rao",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user_id = UUID(reg.json()["user"]["id"])

    # 2. Profile setup + verification & preferences (Phase 1-2)
    prof = client.patch(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "AI/ML & Python Intern",
            "phone": "+91-9988776655",
            "location": "Remote",
            "university": "IIT Test",
            "degree": "B.Tech",
            "branch": "Computer Science",
            "graduation_year": 2026,
            "cgpa": 8.8,
            "years_of_experience": 1,
            "skills": ["Python", "PyTorch", "Machine Learning", "FastAPI"],
            "work_authorization": "Authorized",
            "is_verified": True,
        },
    )
    assert prof.status_code == 200
    assert client.patch(
        "/api/v1/preferences",
        headers=headers,
        json={"target_roles": ["AI/ML Engineering Intern"], "auto_apply_enabled": True},
    ).status_code == 200

    # 3. Three resume uploads (Phase 2)
    import fitz

    def _pdf_bytes(text: str) -> bytes:
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), text)
        raw = doc.tobytes()
        doc.close()
        return raw

    resume_specs = [
        (1, "AI ML Resume", "Ananya Rao\nSKILLS\nPython, PyTorch, Machine Learning, NLP\nPROJECTS\nBuilt semantic matcher."),
        (2, "Backend Resume", "Ananya Rao\nSKILLS\nPython, FastAPI, PostgreSQL, Docker\nEXPERIENCE\nBuilt APIs."),
        (3, "Frontend Resume", "Ananya Rao\nSKILLS\nTypeScript, React, Next.js\nPROJECTS\nBuilt dashboards."),
    ]
    slot1_id = ""
    for slot, title, txt in resume_specs:
        up = client.post(
            "/api/v1/resumes",
            headers=headers,
            files={"file": (f"slot{slot}.pdf", _pdf_bytes(txt), "application/pdf")},
            data={"title": title, "slot_number": str(slot)},
        )
        assert up.status_code == 201
        if slot == 1:
            slot1_id = up.json()["id"]

    # Mark slot 1 extracted data verified + add verified skill/project for Phase 7 RAG
    client.patch(
        f"/api/v1/resumes/{slot1_id}/extracted",
        headers=headers,
        json={
            "extracted_json": {
                "skills": [
                    {"name": "Python", "normalized_name": "Python"},
                    {"name": "PyTorch", "normalized_name": "PyTorch"},
                    {"name": "Machine Learning", "normalized_name": "Machine Learning"},
                    {"name": "Natural Language Processing", "normalized_name": "Natural Language Processing"},
                ],
                "projects": [{"title": "Semantic Matcher", "description": "Built PyTorch NLP matcher."}],
            },
            "review_status": "verified",
        },
    )
    client.post(
        "/api/v1/profile/skills",
        headers=headers,
        json={"name": "Python", "category": "language", "is_verified": True},
    )
    client.post(
        "/api/v1/profile/projects",
        headers=headers,
        json={
            "title": "ApplyPilot Matcher",
            "description": "Built Python and PyTorch semantic matcher.",
            "tech_stack": ["Python", "PyTorch"],
            "is_verified": True,
        },
    )

    with run_mock_ats_server() as srv:
        # 4. Autonomous Job Discovery (Phase 3) pointing to mock Greenhouse ATS URL
        src = client.post(
            "/api/v1/jobs/sources",
            headers=headers,
            json={
                "name": "Phase9 Mock Board",
                "platform": "mock",
                "base_url": "mock://phase9-board",
                "config_json": {
                    "listings": [
                        {
                            "source_identifier": "p9-gh-1",
                            "title": "AI/ML Engineering Intern",
                            "company_name": "VectorAI",
                            "description_raw": "Python, PyTorch, and Machine Learning internship. B.Tech required.",
                            "original_job_url": f"{srv.base_url}/greenhouse/apply",
                            "direct_apply_url": f"{srv.base_url}/greenhouse/apply",
                            "location": "Remote",
                            "employment_type_hint": "internship",
                        }
                    ]
                },
            },
        )
        assert src.status_code == 201
        scan = client.post("/api/v1/jobs/discover/scan", headers=headers, json={})
        assert scan.status_code == 200
        job_id = client.get("/api/v1/jobs", headers=headers).json()["items"][0]["id"]

        # 5. NLP Processing (Phase 4)
        nlp_res = client.post(f"/api/v1/jobs/{job_id}/process", headers=headers)
        assert nlp_res.status_code == 200

        # 6. Deep Learning 3-Resume Matching (Phase 5)
        rank_res = client.post(f"/api/v1/ml/rank-resumes/{job_id}", headers=headers, json={"use_reranker": True})
        assert rank_res.status_code == 200
        assert rank_res.json()["active_resumes_evaluated"] == 3

        # 7. Calibrated ML Suitability Recommendation (Phase 6)
        rec_res = client.post(f"/api/v1/recommendations/jobs/{job_id}", headers=headers)
        assert rec_res.status_code == 200
        assert rec_res.json()["recommended_slot_number"] == 1

        # 8. RAG KB Rebuild + Question Answering + Approval (Phase 7)
        assert client.post("/api/v1/assistant/knowledge-base/rebuild", headers=headers).status_code == 200
        ask_res = client.post(
            "/api/v1/assistant/ask",
            headers=headers,
            json={"question_text": "Explain your experience with Python.", "discovered_job_id": job_id, "use_gemini": False},
        )
        assert ask_res.status_code == 201
        ans_id = ask_res.json()["id"]
        assert client.patch(
            f"/api/v1/assistant/answers/{ans_id}",
            headers=headers,
            json={"decision": "APPROVED"},
        ).status_code == 200

        # 9. Connect mock Gmail OAuth 2.0 encrypted token + mock Gmail API send (Phase 9)
        db_store[OAuthConnection].append(
            OAuthConnection(
                id=uuid4(),
                user_id=user_id,
                provider="gmail",
                account_email="e2e_phase9@example.com",
                encrypted_access_token=encrypt_token("ya29.test-access-token"),
                encrypted_refresh_token=encrypt_token("1//test-refresh"),
                scopes=["https://www.googleapis.com/auth/gmail.send"],
            )
        )
        gmail_status = client.get("/api/v1/notifications/gmail/status", headers=headers)
        assert gmail_status.status_code == 200
        assert gmail_status.json()["connected"] is True

        sent_emails: list[dict] = []

        class FakeGmailService:
            def users(self):
                return self

            def messages(self):
                return self

            def send(self, userId: str, body: dict):
                sent_emails.append({"userId": userId, "body": body})
                return SimpleNamespace(execute=lambda: {"id": "gmail-msg-001"})

        with patch("app.services.gmail_service.build", return_value=FakeGmailService()):
            # 10. Playwright Assisted Application -> Prepare -> Approve & Submit -> Verify
            prep = client.post(
                "/api/v1/applications/prepare",
                headers=headers,
                json={"discovered_job_id": job_id, "mode": "assisted"},
            )
            assert prep.status_code == 201
            run_id = prep.json()["id"]
            assert prep.json()["status"] == "AWAITING_USER_APPROVAL"

            sub = client.post(
                f"/api/v1/applications/runs/{run_id}/approve-submit",
                headers=headers,
                json={"confirmed_approval": True},
            )
            assert sub.status_code == 200
            assert sub.json()["status"] == "VERIFIED"

        # 11. Private R2 screenshot storage & short-lived presigned URL
        shots = [s for s in db_store[ApplicationScreenshot] if str(s.application_run_id) == run_id]
        assert any(s.r2_object_key and s.r2_object_key in fake_storage.objects for s in shots)
        presigned = client.get(
            f"/api/v1/applications/runs/{run_id}/screenshots/{shots[-1].id}/presigned-url",
            headers=headers,
        )
        assert presigned.status_code == 200
        assert presigned.json()["storage"] == "r2"
        assert presigned.json()["expires_in"] == 300

        # 12. Duplicate prevention: second prepare for same canonical job blocked!
        dup = client.post(
            "/api/v1/applications/prepare",
            headers=headers,
            json={"discovered_job_id": job_id, "mode": "assisted"},
        )
        assert dup.status_code == 422
        assert "duplicate" in dup.json()["detail"].lower()

        # 13. Gmail notification sent & recorded
        assert len(sent_emails) == 1
        notifs = client.get("/api/v1/notifications", headers=headers).json()
        assert len(notifs) >= 1
        assert notifs[0]["delivery_status"] == "SENT"
        assert "VectorAI" in notifs[0]["subject"]
        assert "Slot 1: AI ML Resume" in notifs[0]["body_text"]

        # 14. Application Tracker search, filter, sort, pagination
        tracker = client.get(
            "/api/v1/applications/tracker?status=APPLIED&search=VectorAI",
            headers=headers,
        )
        assert tracker.status_code == 200
        tbody = tracker.json()
        assert tbody["total"] == 1
        assert tbody["items"][0]["status"] == "APPLIED"
        assert tbody["status_counts"]["APPLIED"] == 1

        # 15. Monitoring overview recorded ML inference telemetry
        mon = client.get("/api/v1/monitoring/overview", headers=headers)
        assert mon.status_code == 200
        assert mon.json()["ml_inference_count"] >= 1
        assert len(db_store[SystemMonitoringEvent]) >= 1


def test_ambiguous_submission_unknown_blocks_retry_until_manually_resolved(
    client: TestClient,
    db_store: dict,
) -> None:
    """Verify SUBMISSION_UNKNOWN blocks blind retries until user resolves after inspecting evidence."""
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "unknown_res@example.com", "password": "StrongPassword!123", "full_name": "Test User"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    uid = UUID(reg.json()["user"]["id"])

    job = DiscoveredJob(
        id=uuid4(),
        canonical_key="unknown-job-key",
        title="Backend Intern",
        normalized_title="backend intern",
        company_name="AmbiguousCo",
        normalized_company="ambiguousco",
        description="Python role",
        original_job_url="https://example.com/ambig",
        direct_apply_url="https://example.com/ambig",
        primary_source_platform="greenhouse",
        status="ACTIVE",
        content_fingerprint="ambig001",
    )
    db_store[DiscoveredJob].append(job)

    app_row = Application(
        id=uuid4(),
        user_id=uid,
        discovered_job_id=job.id,
        canonical_job_key=job.canonical_key,
        job_title=job.title,
        company_name=job.company_name,
        job_url=job.direct_apply_url,
        status="SUBMISSION_UNKNOWN",
    )
    db_store[Application].append(app_row)

    # Blind retry blocked
    retry_res = client.post(
        "/api/v1/applications/prepare",
        headers=headers,
        json={"discovered_job_id": str(job.id), "mode": "assisted"},
    )
    assert retry_res.status_code == 422
    assert "SUBMISSION_UNKNOWN" in retry_res.json()["detail"]

    # Manual resolution to FAILED unblocks state cleanly
    res_ok = client.post(
        f"/api/v1/applications/{app_row.id}/resolve-unknown",
        headers=headers,
        json={"resolution": "FAILED", "notes": "Checked inbox, no confirmation email received."},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["status"] == "FAILED"
