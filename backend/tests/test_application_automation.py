"""Phase 8 Playwright E2E tests against local mock Greenhouse, Lever, generic HTML, and blocked sites."""

from pathlib import Path
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.models.application import Application
from app.models.application_automation import (
    ApplicationAuditLog,
    ApplicationRun,
    ApplicationScreenshot,
)
from app.models.discovered_job import DiscoveredJob
from app.models.ml_recommendation import ModelVersion, ResumeRecommendation
from app.models.preference import ApplicationPreference
from app.models.profile import UserProfile
from app.models.rag_assistant import ApplicationQuestion, GeneratedAnswer
from app.models.resume import Resume
from applypilot_automation.apply_engine.mock_sites import run_mock_ats_server


def _make_sample_pdf() -> bytes:
    return b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n%%EOF\n"


def _setup_verified_candidate_and_resume(
    client: TestClient,
    db_store: dict,
    fake_storage,
    *,
    email: str,
    full_name: str,
    auto_apply_enabled: bool = False,
) -> tuple[UUID, dict[str, str], Resume]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": full_name},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    uid = UUID(res.json()["user"]["id"])

    prof = next(p for p in db_store[UserProfile] if p.user_id == uid)
    prof.is_verified = True
    prof.phone = "+91-9876543210"
    prof.location = "Bengaluru, India"
    prof.linkedin_url = "https://linkedin.com/in/applypilot-candidate"
    prof.github_url = "https://github.com/applypilot-candidate"
    prof.university = "IIT Test"
    prof.degree = "B.Tech"
    prof.branch = "Computer Science"
    prof.graduation_year = 2026
    prof.work_authorization = "Authorized"

    pref = next(p for p in db_store[ApplicationPreference] if p.user_id == uid)
    pref.auto_apply_enabled = auto_apply_enabled

    resume_id = uuid4()
    r2_key = fake_storage.build_object_key(
        user_id=uid,
        resume_id=resume_id,
        version_number=1,
        file_name="aiml_resume.pdf",
    )
    fake_storage.upload_object(key=r2_key, data=_make_sample_pdf(), content_type="application/pdf")

    resume = Resume(
        id=resume_id,
        user_id=uid,
        slot_number=1,
        title="AI/ML Intern Resume",
        file_name="aiml_resume.pdf",
        mime_type="application/pdf",
        r2_object_key=r2_key,
        is_active=True,
        is_primary=True,
        current_version=1,
        parse_status="completed",
    )
    db_store[Resume].append(resume)

    # Approved RAG answers matching mock ATS questions
    for q_txt, a_txt in (
        ("Explain your experience with Python.", "I built semantic job matching APIs in Python, FastAPI, and PyTorch."),
        ("Describe a relevant project.", "Built ApplyPilot's FAISS and Sentence-Transformer retrieval engine."),
    ):
        q = ApplicationQuestion(
            id=uuid4(),
            user_id=uid,
            question_text=q_txt,
            question_category="skill",
            requires_confirmation=False,
        )
        db_store[ApplicationQuestion].append(q)
        db_store[GeneratedAnswer].append(
            GeneratedAnswer(
                id=uuid4(),
                user_id=uid,
                question_id=q.id,
                namespace=f"user-{uid}",
                answer_text=a_txt,
                approval_status="APPROVED",
                needs_user_input=False,
                requires_confirmation=False,
                model_identifier="gemini:gemini-2.5-flash",
            )
        )

    return uid, headers, resume


def _create_job_with_recommendation(
    db_store: dict,
    *,
    user_id: UUID,
    resume_id: UUID,
    title: str,
    company: str,
    apply_url: str,
    platform: str,
) -> DiscoveredJob:
    job = DiscoveredJob(
        id=uuid4(),
        canonical_key=f"phase8-{uuid4()}",
        title=title,
        normalized_title=title.lower(),
        company_name=company,
        normalized_company=company.lower(),
        description="Automated test job description.",
        location="Remote",
        work_mode="remote",
        employment_type="internship",
        required_skills=["Python"],
        preferred_skills=[],
        education_requirements=[],
        original_job_url=apply_url,
        direct_apply_url=apply_url,
        primary_source_platform=platform,
        status="ACTIVE",
        content_fingerprint=f"fp-{uuid4()}",
    )
    db_store[DiscoveredJob].append(job)

    mv = ModelVersion(
        id=uuid4(),
        model_name="suitability-recommender",
        model_family="pytorch_mlp",
        version=f"v-{uuid4()}",
        artifact_uri="local",
        calibration_method="temperature_scaling_val",
        feature_schema_version="2026.12.phase6.v1",
        is_active=True,
    )
    db_store[ModelVersion].append(mv)
    db_store[ResumeRecommendation].append(
        ResumeRecommendation(
            id=uuid4(),
            user_id=user_id,
            discovered_job_id=job.id,
            recommended_resume_id=resume_id,
            model_version_id=mv.id,
            model_version=mv.version,
            recommendation_status="RECOMMENDED",
            eligibility_status="ELIGIBLE",
            suitability_label="Strong match",
            suitability_score_pct=92,
            calibrated_probability=0.95,
            explanation_summary="Recommended AI/ML resume.",
            strengths=[],
            weaknesses=[],
            missing_skills=[],
            all_resume_rankings=[],
        )
    )
    return job


def test_greenhouse_assisted_mode_prepares_screenshots_and_submits_only_after_approval(
    client: TestClient,
    db_store: dict,
    fake_storage,
) -> None:
    uid, headers, resume = _setup_verified_candidate_and_resume(
        client, db_store, fake_storage, email="gh_user@example.com", full_name="Aarav Sharma"
    )

    with run_mock_ats_server() as srv:
        job = _create_job_with_recommendation(
            db_store,
            user_id=uid,
            resume_id=resume.id,
            title="AI/ML Engineering Intern",
            company="VectorAI",
            apply_url=f"{srv.base_url}/greenhouse/apply",
            platform="greenhouse",
        )

        # 1. Prepare in Assisted Mode -> fills form, uploads resume, captures screenshot, STOPS before submit
        prep_res = client.post(
            "/api/v1/applications/prepare",
            headers=headers,
            json={"discovered_job_id": str(job.id), "mode": "assisted"},
        )
        assert prep_res.status_code == 201
        prep = prep_res.json()
        assert prep["platform_detected"] == "greenhouse"
        assert prep["status"] == "AWAITING_USER_APPROVAL"
        assert prep["submission_verified"] is False
        assert len(srv.submissions) == 0  # MUST NOT submit before user approval!
        assert any(s["stage"] == "pre_submit" and Path(s["file_path"]).exists() for s in prep["screenshots"])

        # Verify screenshot image endpoint works for owner
        shot_id = prep["screenshots"][0]["id"]
        img_res = client.get(
            f"/api/v1/applications/runs/{prep['id']}/screenshots/{shot_id}",
            headers=headers,
        )
        assert img_res.status_code == 200
        assert img_res.headers["content-type"] == "image/png"

        # 2. Explicit approval -> submits form & verifies confirmation banner
        app_res = client.post(
            f"/api/v1/applications/runs/{prep['id']}/approve-submit",
            headers=headers,
            json={"confirmed_approval": True},
        )
        assert app_res.status_code == 200
        submitted = app_res.json()
        assert submitted["status"] == "VERIFIED"
        assert submitted["submission_verified"] is True
        assert "thank you for applying" in (submitted["submission_confirmation_text"] or "").lower()
        assert len(srv.submissions) == 1
        assert srv.submissions[0]["fields"]["first_name"] == "Aarav"
        assert srv.submissions[0]["fields"]["last_name"] == "Sharma"
        assert srv.submissions[0]["fields"]["degree"] == "btech"
        assert srv.submissions[0]["files"] == ["aiml_resume.pdf"]
        assert db_store[Application][0].status == "applied"
        assert len(db_store[ApplicationAuditLog]) >= 5


def test_lever_authorized_automatic_mode_and_auth_guards(
    client: TestClient,
    db_store: dict,
    fake_storage,
) -> None:
    uid, headers, resume = _setup_verified_candidate_and_resume(
        client,
        db_store,
        fake_storage,
        email="lever_user@example.com",
        full_name="Meera Nair",
        auto_apply_enabled=True,
    )

    with run_mock_ats_server() as srv:
        job = _create_job_with_recommendation(
            db_store,
            user_id=uid,
            resume_id=resume.id,
            title="Data Engineering Intern",
            company="StreamGrid",
            apply_url=f"{srv.base_url}/lever/apply",
            platform="lever",
        )

        # Unauthorized automatic attempt (authorize_auto_submit=False) MUST fail with 422
        unauth = client.post(
            "/api/v1/applications/prepare",
            headers=headers,
            json={
                "discovered_job_id": str(job.id),
                "mode": "automatic",
                "authorize_auto_submit": False,
            },
        )
        assert unauth.status_code == 422
        assert len(srv.submissions) == 0

        # Authorized automatic attempt submits & verifies
        auto_res = client.post(
            "/api/v1/applications/prepare",
            headers=headers,
            json={
                "discovered_job_id": str(job.id),
                "mode": "automatic",
                "authorize_auto_submit": True,
            },
        )
        assert auto_res.status_code == 201
        body = auto_res.json()
        assert body["platform_detected"] == "lever"
        assert body["status"] == "VERIFIED"
        assert body["submission_verified"] is True
        assert len(srv.submissions) == 1
        assert srv.submissions[0]["fields"]["name"] == "Meera Nair"
        assert srv.submissions[0]["files"] == ["aiml_resume.pdf"]


def test_sensitive_question_stops_automation_and_safety_blocks_captcha_and_otp(
    client: TestClient,
    db_store: dict,
    fake_storage,
) -> None:
    uid_a, headers_a, resume_a = _setup_verified_candidate_and_resume(
        client,
        db_store,
        fake_storage,
        email="safety_a@example.com",
        full_name="Rohan Verma",
        auto_apply_enabled=True,
    )
    _uid_b, headers_b, _resume_b = _setup_verified_candidate_and_resume(
        client, db_store, fake_storage, email="safety_b@example.com", full_name="Other User"
    )

    with run_mock_ats_server() as srv:
        # 1. Generic form containing sensitive salary question -> MUST stop at NEEDS_HUMAN_INPUT
        generic_job = _create_job_with_recommendation(
            db_store,
            user_id=uid_a,
            resume_id=resume_a.id,
            title="Software Engineer",
            company="GenericCo",
            apply_url=f"{srv.base_url}/generic/apply",
            platform="career_page",
        )
        gen_res = client.post(
            "/api/v1/applications/prepare",
            headers=headers_a,
            json={
                "discovered_job_id": str(generic_job.id),
                "mode": "automatic",
                "authorize_auto_submit": True,
            },
        )
        assert gen_res.status_code == 201
        gen_body = gen_res.json()
        assert gen_body["platform_detected"] == "generic_html"
        assert gen_body["status"] == "NEEDS_HUMAN_INPUT"
        assert any("salary" in q["label"].lower() for q in gen_body["unresolved_questions"])
        assert len(srv.submissions) == 0

        # Cross-user isolation: User B cannot inspect or cancel User A's run
        assert client.get(f"/api/v1/applications/runs/{gen_body['id']}", headers=headers_b).status_code == 404
        assert client.post(f"/api/v1/applications/runs/{gen_body['id']}/cancel", headers=headers_b).status_code == 404

        # 2. CAPTCHA-protected page -> immediately halts with BLOCKED_SAFETY
        cap_job = _create_job_with_recommendation(
            db_store,
            user_id=uid_a,
            resume_id=resume_a.id,
            title="Captcha Job",
            company="LockedCo",
            apply_url=f"{srv.base_url}/blocked/captcha",
            platform="greenhouse",
        )
        cap_res = client.post(
            "/api/v1/applications/prepare",
            headers=headers_a,
            json={"discovered_job_id": str(cap_job.id), "mode": "assisted"},
        )
        assert cap_res.status_code == 201
        cap_body = cap_res.json()
        assert cap_body["status"] == "BLOCKED_SAFETY"
        assert cap_body["safety_block_type"] == "captcha"
        assert any(s["stage"] == "blocked_safety" for s in cap_body["screenshots"])
        assert len(srv.submissions) == 0

        # 3. OTP-protected page -> immediately halts with BLOCKED_SAFETY
        otp_job = _create_job_with_recommendation(
            db_store,
            user_id=uid_a,
            resume_id=resume_a.id,
            title="OTP Job",
            company="OtpCo",
            apply_url=f"{srv.base_url}/blocked/otp",
            platform="greenhouse",
        )
        otp_res = client.post(
            "/api/v1/applications/prepare",
            headers=headers_a,
            json={"discovered_job_id": str(otp_job.id), "mode": "assisted"},
        )
        assert otp_res.status_code == 201
        assert otp_res.json()["status"] == "BLOCKED_SAFETY"
        assert otp_res.json()["safety_block_type"] == "otp"
        assert len(srv.submissions) == 0
