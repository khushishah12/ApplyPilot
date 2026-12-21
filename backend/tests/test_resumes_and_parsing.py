"""Tests for PDF/DOCX uploads, PyMuPDF + python-docx + spaCy parsing, R2 storage, 3-resume limit, and concurrency."""

from concurrent.futures import ThreadPoolExecutor
import io
import zipfile

import docx
from fastapi.testclient import TestClient
import fitz

from tests.conftest import FakeResumeStorage


def _make_sample_pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    text = """Alex Rivera
alex.rivera@example.com | +1 415 555 0199
https://linkedin.com/in/alexrivera https://github.com/alexrivera

EDUCATION
National Institute of Technology
B.Tech in Computer Science and Engineering (2022 - 2026) | CGPA: 9.15/10

SKILLS
Languages: py, ts, js, SQL
Frameworks & Tools: FastAPI, react.js, postgres, k8s, Docker, Git

EXPERIENCE
Backend Engineering Intern | CloudScale Labs | May 2025 - Aug 2025
- Built microservices with FastAPI and PostgreSQL.

PROJECTS
ApplyPilot Engine | Python, FastAPI, Docker https://github.com/alexrivera/applypilot
- Designed resume parsing and semantic matching services.

CERTIFICATIONS
AWS Certified Developer - Amazon Web Services - 2025

ACHIEVEMENTS
- Winner of National Cloud Hackathon 2025
"""
    page.insert_text((50, 50), text, fontsize=10)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_sample_docx_bytes() -> bytes:
    document = docx.Document()
    document.add_paragraph("Jordan Lee")
    document.add_paragraph("jordan.lee@example.com")
    document.add_paragraph("EDUCATION")
    document.add_paragraph("Stanford University - M.S. in Computer Science, 2025, GPA: 3.9/4.0")
    document.add_paragraph("SKILLS")
    document.add_paragraph("py, postgresql, nextjs, docker, playwright")
    document.add_paragraph("INTERNSHIPS")
    document.add_paragraph("Software Engineer Intern | Acme AI | Jun 2024 - Sep 2024")
    document.add_paragraph("- Automated browser workflows using Playwright.")
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def _register_user(client: TestClient, email: str) -> tuple[dict[str, str], str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123",
            "full_name": "Candidate User",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]["id"]


def test_pdf_and_docx_upload_parsing_and_taxonomy(
    client: TestClient,
    fake_storage: FakeResumeStorage,
) -> None:
    headers, user_id = _register_user(client, "parser@example.com")
    pdf_bytes = _make_sample_pdf_bytes()
    docx_bytes = _make_sample_docx_bytes()

    # Upload PDF into slot 1
    up_pdf = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("backend_resume.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Backend Resume", "slot_number": "1"},
    )
    assert up_pdf.status_code == 201
    pdf_data = up_pdf.json()
    assert pdf_data["slot_number"] == 1
    assert pdf_data["is_primary"] is True
    assert pdf_data["parse_status"] == "parsed"
    assert pdf_data["r2_object_key"].startswith(f"users/{user_id}/resumes/{pdf_data['id']}/v1/")
    assert pdf_data["r2_object_key"] in fake_storage.objects

    extracted = pdf_data["extracted_data"]["extracted_json"]
    normalized_skills = {s["normalized_name"] for s in extracted["skills"]}
    assert {"Python", "TypeScript", "JavaScript", "PostgreSQL", "React", "Kubernetes", "Docker"}.issubset(
        normalized_skills
    )
    assert len(extracted["education"]) >= 1
    assert extracted["education"][0]["cgpa"] == 9.15
    assert len(extracted["internships"]) >= 1
    assert len(extracted["projects"]) >= 1
    assert len(extracted["certifications"]) >= 1
    assert len(extracted["achievements"]) >= 1

    # Upload DOCX into slot 2
    up_docx = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={
            "file": (
                "fullstack_resume.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"title": "Full-Stack Resume", "slot_number": "2"},
    )
    assert up_docx.status_code == 201
    docx_data = up_docx.json()
    assert docx_data["slot_number"] == 2
    docx_skills = {s["normalized_name"] for s in docx_data["extracted_data"]["extracted_json"]["skills"]}
    assert {"Python", "PostgreSQL", "Next.js", "Docker", "Playwright"}.issubset(docx_skills)

    # Download URL works
    dl_resp = client.get(f"/api/v1/resumes/{pdf_data['id']}/download", headers=headers)
    assert dl_resp.status_code == 200
    assert "download_url" in dl_resp.json()


def test_invalid_file_uploads_rejected(client: TestClient) -> None:
    headers, _ = _register_user(client, "invalidfiles@example.com")

    # Unsupported extension
    bad_ext = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
    )
    assert bad_ext.status_code == 422

    # Empty file
    empty_pdf = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_pdf.status_code == 422

    # Spoofed PDF without %PDF- magic bytes
    spoof_pdf = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
    )
    assert spoof_pdf.status_code == 422

    # Spoofed DOCX (zip without word/document.xml)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.txt", "world")
    spoof_docx = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={
            "file": (
                "fake.docx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert spoof_docx.status_code == 422


def test_three_resume_limit_replacement_and_deletion(
    client: TestClient,
    fake_storage: FakeResumeStorage,
) -> None:
    headers, _ = _register_user(client, "slots@example.com")
    pdf_bytes = _make_sample_pdf_bytes()

    created_ids: list[str] = []
    for idx in range(1, 4):
        resp = client.post(
            "/api/v1/resumes",
            headers=headers,
            files={"file": (f"resume_{idx}.pdf", pdf_bytes, "application/pdf")},
            data={"title": f"Resume {idx}"},
        )
        assert resp.status_code == 201
        created_ids.append(resp.json()["id"])

    portfolio = client.get("/api/v1/resumes", headers=headers).json()
    assert portfolio["active_count"] == 3
    assert portfolio["is_complete"] is True

    # 4th upload must be rejected with 409 Conflict
    fourth = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("resume_4.pdf", pdf_bytes, "application/pdf")},
    )
    assert fourth.status_code == 409

    # Replace slot 1 -> increments version to 2
    docx_bytes = _make_sample_docx_bytes()
    replaced = client.put(
        f"/api/v1/resumes/{created_ids[0]}/replace",
        headers=headers,
        files={
            "file": (
                "resume_v2.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"title": "Updated Backend Resume"},
    )
    assert replaced.status_code == 200
    rep_data = replaced.json()
    assert rep_data["current_version"] == 2
    assert len(rep_data["versions"]) == 2

    # Delete slot 1 -> frees slot and removes objects from R2
    old_keys = [v["r2_object_key"] for v in rep_data["versions"]]
    deleted = client.delete(f"/api/v1/resumes/{created_ids[0]}", headers=headers)
    assert deleted.status_code == 204
    for k in old_keys:
        assert k not in fake_storage.objects

    portfolio_after = client.get("/api/v1/resumes", headers=headers).json()
    assert portfolio_after["active_count"] == 2
    assert portfolio_after["is_complete"] is False

    # Uploading again fills the freed slot
    reupload = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("new_slot1.pdf", pdf_bytes, "application/pdf")},
    )
    assert reupload.status_code == 201
    assert reupload.json()["slot_number"] == 1


def test_concurrent_uploads_never_exceed_three_resumes(client: TestClient) -> None:
    headers, _ = _register_user(client, "concurrent@example.com")
    pdf_bytes = _make_sample_pdf_bytes()

    def upload_worker(index: int) -> int:
        resp = client.post(
            "/api/v1/resumes",
            headers=headers,
            files={"file": (f"concurrent_{index}.pdf", pdf_bytes, "application/pdf")},
            data={"title": f"Concurrent {index}"},
        )
        return resp.status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(upload_worker, range(5)))

    assert statuses.count(201) == 3
    assert statuses.count(409) == 2

    portfolio = client.get("/api/v1/resumes", headers=headers).json()
    assert portfolio["active_count"] == 3
    assert {r["slot_number"] for r in portfolio["resumes"]} == {1, 2, 3}
