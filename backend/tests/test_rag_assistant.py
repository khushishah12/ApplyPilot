"""Phase 7 tests: verified-only RAG KB, FAISS user namespace isolation, Gemini grounding, anti-hallucination, and approvals."""

from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.models.certification import Certification
from app.models.education import Education
from app.models.experience import Experience
from app.models.extracted_resume_data import ExtractedResumeData
from app.models.profile import UserProfile
from app.models.project import Project
from app.models.rag_assistant import (
    AnswerApproval,
    AnswerSource,
    ApplicationQuestion,
    GeneratedAnswer,
    KnowledgeChunk,
    KnowledgeDocument,
)
from app.models.resume import Resume
from app.models.skill import UserSkill
from ml.rag.assistant import ApplicationRagAssistant
from ml.rag.vector_store import RetrievedChunk


def _register_verified_user(
    client: TestClient,
    db_store: dict,
    *,
    email: str,
    full_name: str,
    skill_name: str,
    project_title: str,
    project_desc: str,
    cert_name: str,
    include_unverified_trap: bool = False,
) -> tuple[UUID, dict[str, str]]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": full_name},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    uid = UUID(res.json()["user"]["id"])

    # Verify profile directly in store
    prof = next(p for p in db_store[UserProfile] if p.user_id == uid)
    prof.is_verified = True
    prof.headline = f"{skill_name} Engineer"
    prof.summary = f"Verified developer experienced in {skill_name} and production APIs."
    prof.university = "IIT Test"
    prof.degree = "B.Tech"
    prof.branch = "Computer Science"
    prof.graduation_year = 2026
    prof.work_authorization = "Authorized to work in India"
    prof.requires_sponsorship = False
    prof.achievements = ["Won National AI Hackathon 2025"]

    db_store[UserSkill].append(
        UserSkill(
            id=uuid4(),
            user_id=uid,
            name=skill_name,
            normalized_name=skill_name,
            category="language",
            is_verified=True,
        )
    )
    db_store[Education].append(
        Education(
            id=uuid4(),
            user_id=uid,
            institution="IIT Test",
            degree="B.Tech",
            branch="Computer Science",
            graduation_year=2026,
            is_verified=True,
        )
    )
    db_store[Project].append(
        Project(
            id=uuid4(),
            user_id=uid,
            title=project_title,
            description=project_desc,
            tech_stack=[skill_name, "PostgreSQL"],
            is_verified=True,
        )
    )
    db_store[Experience].append(
        Experience(
            id=uuid4(),
            user_id=uid,
            company="TechCorp",
            title="Software Intern",
            experience_type="internship",
            is_internship=True,
            description=f"Built backend automation services with {skill_name}.",
            is_verified=True,
        )
    )
    db_store[Certification].append(
        Certification(
            id=uuid4(),
            user_id=uid,
            name=cert_name,
            issuer="VerifiedOrg",
            is_verified=True,
        )
    )

    # Verified resume slot 1
    r1 = Resume(
        id=uuid4(),
        user_id=uid,
        slot_number=1,
        title=f"{skill_name} Resume",
        r2_object_key=f"users/{uid}/resumes/slot1/v1/resume.pdf",
        is_active=True,
        is_primary=True,
        current_version=1,
        parse_status="completed",
    )
    db_store[Resume].append(r1)
    db_store[ExtractedResumeData].append(
        ExtractedResumeData(
            id=uuid4(),
            resume_id=r1.id,
            user_id=uid,
            extraction_status="completed",
            raw_text=f"{full_name} verified resume highlighting {skill_name}, {project_title}, and TechCorp internship.",
            review_status="verified",
        )
    )

    if include_unverified_trap:
        # Unverified certification + unverified resume MUST NEVER enter RAG KB
        db_store[Certification].append(
            Certification(
                id=uuid4(),
                user_id=uid,
                name="UNVERIFIED_TRAP_AWS_ARCHITECT",
                issuer="FakeIssuer",
                is_verified=False,
            )
        )
        r2 = Resume(
            id=uuid4(),
            user_id=uid,
            slot_number=2,
            title="Unverified Trap Resume",
            is_active=True,
            is_primary=False,
            current_version=1,
            parse_status="completed",
        )
        db_store[Resume].append(r2)
        db_store[ExtractedResumeData].append(
            ExtractedResumeData(
                id=uuid4(),
                resume_id=r2.id,
                user_id=uid,
                extraction_status="completed",
                raw_text="UNVERIFIED_TRAP_RUST_KUBERNETES_EXPERTISE",
                review_status="pending_review",
            )
        )

    return uid, headers


def test_verified_only_kb_r2_storage_and_cross_user_faiss_isolation(
    client: TestClient,
    db_store: dict,
    fake_storage,
) -> None:
    """Verify KB indexes only verified records, uploads snapshots to R2, and isolates user FAISS namespaces."""
    uid_a, headers_a = _register_verified_user(
        client,
        db_store,
        email="rag_a@example.com",
        full_name="Alice Verified",
        skill_name="Python",
        project_title="Autonomous Job Parser",
        project_desc="Parsed job descriptions using Python, spaCy, and FastAPI.",
        cert_name="Python Developer Certificate",
        include_unverified_trap=True,
    )
    uid_b, headers_b = _register_verified_user(
        client,
        db_store,
        email="rag_b@example.com",
        full_name="Bob Isolated",
        skill_name="Go",
        project_title="SECRET_BOB_GO_COMPILER",
        project_desc="Implemented distributed Raft consensus in Go.",
        cert_name="SECRET_BOB_CERTIFICATION",
    )

    kb_a = client.post("/api/v1/assistant/knowledge-base/rebuild", headers=headers_a)
    assert kb_a.status_code == 200
    kb_a_body = kb_a.json()
    assert kb_a_body["namespace"] == f"user-{uid_a}"
    assert kb_a_body["total_documents"] >= 7
    assert "index.faiss" in kb_a_body["faiss_artifact_uri"]

    # Confirm R2 uploaded verified snapshots and NO unverified traps were indexed
    assert any(f"users/{uid_a}/knowledge/" in k for k in fake_storage.objects)
    a_chunks = [c.content for c in db_store[KnowledgeChunk] if c.user_id == uid_a]
    assert all("UNVERIFIED_TRAP" not in text for text in a_chunks)

    kb_b = client.post("/api/v1/assistant/knowledge-base/rebuild", headers=headers_b)
    assert kb_b.status_code == 200
    assert kb_b.json()["namespace"] == f"user-{uid_b}"

    # Ask Alice about Bob's secret Go project -> must NOT retrieve Bob's chunks
    ask_leak = client.post(
        "/api/v1/assistant/ask",
        headers=headers_a,
        json={"question_text": "Explain your experience with Go and Raft consensus", "use_gemini": False},
    )
    assert ask_leak.status_code == 201
    leak_body = ask_leak.json()
    assert leak_body["needs_user_input"] is True
    assert leak_body["approval_status"] == "NEEDS_USER_INPUT"
    assert "SECRET_BOB" not in leak_body["answer_text"]
    assert all("SECRET_BOB" not in s["source_snippet"] for s in leak_body["sources"])


def test_grounded_qa_missing_info_guardrail_and_sensitive_confirmation_flow(
    client: TestClient,
    db_store: dict,
) -> None:
    """Verify grounded answers, missing-skill deferral, confirmation gate, edits, and approvals."""
    uid, headers = _register_verified_user(
        client,
        db_store,
        email="rag_guard@example.com",
        full_name="Carol Candidate",
        skill_name="Python",
        project_title="Semantic Resume Matcher",
        project_desc="Built Sentence-Transformer and FAISS matcher in Python.",
        cert_name="Deep Learning Specialization",
    )

    # 1. Grounded question ("Explain your experience with Python")
    py_res = client.post(
        "/api/v1/assistant/ask",
        headers=headers,
        json={"question_text": "Explain your experience with Python.", "use_gemini": False},
    )
    assert py_res.status_code == 201
    py_body = py_res.json()
    assert py_body["needs_user_input"] is False
    assert py_body["approval_status"] == "PENDING_REVIEW"
    assert "Python" in py_body["answer_text"]
    assert len(py_body["sources"]) >= 1
    assert len(db_store[ApplicationQuestion]) >= 1
    assert len(db_store[GeneratedAnswer]) >= 1
    assert len(db_store[AnswerSource]) >= 1

    # 2. Missing skill -> must ask user instead of fabricating
    rust_res = client.post(
        "/api/v1/assistant/ask",
        headers=headers,
        json={"question_text": "Explain your experience with Rust.", "use_gemini": False},
    )
    assert rust_res.status_code == 201
    rust_body = rust_res.json()
    assert rust_body["needs_user_input"] is True
    assert rust_body["approval_status"] == "NEEDS_USER_INPUT"
    assert "rust" in (rust_body["missing_info_prompt"] or "").lower()

    # 3. Sensitive sponsorship/subjective question -> requires explicit confirmation
    sens_res = client.post(
        "/api/v1/assistant/ask",
        headers=headers,
        json={"question_text": "Do you require visa sponsorship now or in the future?", "use_gemini": False},
    )
    assert sens_res.status_code == 201
    sens_body = sens_res.json()
    assert sens_body["requires_confirmation"] is True
    assert sens_body["approval_status"] == "REQUIRES_CONFIRMATION"

    # Attempt approval WITHOUT confirmed_sensitive=True -> rejected with 422
    unconfirmed_rev = client.patch(
        f"/api/v1/assistant/answers/{sens_body['id']}",
        headers=headers,
        json={"decision": "APPROVED", "confirmed_sensitive": False},
    )
    assert unconfirmed_rev.status_code == 422

    # Edit + approve WITH confirmed_sensitive=True -> persisted approval audit
    approved_rev = client.patch(
        f"/api/v1/assistant/answers/{sens_body['id']}",
        headers=headers,
        json={
            "decision": "APPROVED",
            "edited_answer_text": "No, I am authorized to work without visa sponsorship.",
            "reviewer_note": "Confirmed work auth status",
            "confirmed_sensitive": True,
        },
    )
    assert approved_rev.status_code == 200
    rev_body = approved_rev.json()
    assert rev_body["approval_status"] == "APPROVED"
    assert rev_body["final_answer_text"] == "No, I am authorized to work without visa sponsorship."
    assert len(rev_body["approvals"]) == 1
    assert rev_body["approvals"][0]["confirmed_sensitive"] is True
    assert len(db_store[AnswerApproval]) == 1


def test_gemini_sdk_client_grounded_generation() -> None:
    """Verify ApplicationRagAssistant calls maintained `google.genai.Client` cleanly."""
    chunk = RetrievedChunk(
        chunk_id="c-1",
        document_id="d-1",
        source_type="project",
        source_ref_id=None,
        title="Verified Project — ApplyPilot",
        content="Built autonomous job matcher in Python, FastAPI, and PyTorch.",
        similarity_score=0.88,
        rank_order=1,
        metadata={},
    )

    fake_response = SimpleNamespace(
        text='{"answer_text": "I built ApplyPilot using Python, FastAPI, and PyTorch.", "cited_chunk_ids": ["c-1"], "needs_user_input": false, "missing_info_prompt": null}'
    )

    class FakeModels:
        def generate_content(self, *, model: str, contents: str, config: object):
            assert model == "gemini-2.5-flash"
            assert "c-1" in contents
            assert "ApplyPilot" in contents
            return fake_response

    class FakeClient:
        def __init__(self, api_key: str) -> None:
            assert api_key == "fake-gemini-key"
            self.models = FakeModels()

    with patch("google.genai.Client", FakeClient):
        assistant = ApplicationRagAssistant(gemini_api_key="fake-gemini-key", gemini_model="gemini-2.5-flash")
        out = assistant.answer_question(
            question_text="Describe a relevant project.",
            retrieved_chunks=[chunk],
            use_gemini=True,
        )

    assert out.model_identifier == "gemini:gemini-2.5-flash"
    assert out.cited_chunk_ids == ["c-1"]
    assert out.needs_user_input is False
    assert "PyTorch" in out.answer_text
