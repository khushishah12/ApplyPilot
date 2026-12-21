"""Tests for Phase 5 Deep Learning resume-to-job matching, dataset splits, metrics, 3-resume ranking, and feedback."""

from fastapi.testclient import TestClient
import fitz

from ml.datasets.build_dataset import build_and_save_dataset, load_split
from ml.evaluation.metrics import evaluate_ranking_predictions
from ml.models.tfidf_baseline import TfidfCosineMatcher


def _make_pdf_with_text(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((40, 40), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def _register_user(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123", "full_name": "ML Candidate"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_candidate_grouped_dataset_has_zero_leakage(tmp_path) -> None:
    manifest = build_and_save_dataset(tmp_path)
    assert manifest["total_pairs"] > 100

    train = load_split("train", tmp_path)
    val = load_split("val", tmp_path)
    test = load_split("test", tmp_path)

    train_cands = {p.candidate_id for p in train}
    val_cands = {p.candidate_id for p in val}
    test_cands = {p.candidate_id for p in test}

    assert train_cands and val_cands and test_cands
    assert not (train_cands & val_cands)
    assert not (train_cands & test_cands)
    assert not (val_cands & test_cands)

    labels = {p.label for p in train + val + test}
    assert labels == {0, 1, 2, 3}


def test_tfidf_baseline_and_ranking_metrics(tmp_path) -> None:
    build_and_save_dataset(tmp_path)
    train = load_split("train", tmp_path)
    test = load_split("test", tmp_path)

    baseline = TfidfCosineMatcher().fit(
        [p.resume_text for p in train] + [p.job_text for p in train]
    )
    scores = baseline.score_pairs(
        [p.resume_text for p in test],
        [p.job_text for p in test],
    )
    summary = evaluate_ranking_predictions(
        model_name="tfidf-baseline",
        split_name="test",
        query_ids=[p.resume_id for p in test],
        labels=[p.label for p in test],
        scores=scores,
    )
    assert summary.num_queries > 0
    assert 0.0 <= summary.mrr <= 1.0
    assert 0.0 <= summary.ndcg_at_3 <= 1.0
    assert 0.0 <= summary.recall_at_3 <= 1.0


def test_deep_learning_inference_3_resume_ranking_and_feedback(client: TestClient) -> None:
    headers_a = _register_user(client, "mla@example.com")
    headers_b = _register_user(client, "mlb@example.com")

    # Upload 3 specialized resumes for User A
    resumes_spec = [
        (
            1,
            "AI ML NLP Resume",
            "Alex Rivera\nSKILLS\nPython, PyTorch, Machine Learning, spaCy, Transformers, NLP\nPROJECTS\nBuilt Sentence-Transformer bi-encoder and cross-encoder ranking engine in PyTorch.",
        ),
        (
            2,
            "Backend API Resume",
            "Alex Rivera\nSKILLS\nPython, FastAPI, PostgreSQL, Redis, Docker\nEXPERIENCE\nBuilt REST microservices with SQLAlchemy.",
        ),
        (
            3,
            "Frontend UI Resume",
            "Alex Rivera\nSKILLS\nTypeScript, React, Next.js, Tailwind CSS, Figma\nPROJECTS\nDesigned SaaS React dashboards.",
        ),
    ]
    resume_ids: dict[int, str] = {}
    for slot, title, content in resumes_spec:
        up = client.post(
            "/api/v1/resumes",
            headers=headers_a,
            files={"file": (f"slot{slot}.pdf", _make_pdf_with_text(content), "application/pdf")},
            data={"title": title, "slot_number": str(slot)},
        )
        assert up.status_code == 201
        resume_ids[slot] = up.json()["id"]

    # Discover an AI/ML NLP Internship job
    src = client.post(
        "/api/v1/jobs/sources",
        headers=headers_a,
        json={
            "name": "ML Mock Board",
            "platform": "mock",
            "base_url": "mock://ml-board",
            "config_json": {
                "listings": [
                    {
                        "source_identifier": "ml-job-1",
                        "title": "AI/ML & NLP Research Intern",
                        "company_name": "DeepSemantic Labs",
                        "description_raw": "Train PyTorch bi-encoder and cross-encoder transformer models for semantic NLP matching using spaCy and Python.",
                        "original_job_url": "https://deepsemantic.ai/jobs/ml-1",
                        "location": "Remote",
                        "employment_type_hint": "internship",
                    }
                ]
            },
        },
    )
    assert src.status_code == 201
    client.post("/api/v1/jobs/discover/scan", headers=headers_a, json={})
    job_id = client.get("/api/v1/jobs", headers=headers_a).json()["items"][0]["id"]

    # 1. Generate resume & job embeddings
    r_emb = client.post(
        "/api/v1/ml/embeddings/resume",
        headers=headers_a,
        json={"resume_id": resume_ids[1]},
    )
    assert r_emb.status_code == 200
    assert r_emb.json()["embedding_dim"] >= 384

    j_emb = client.post(
        "/api/v1/ml/embeddings/job",
        headers=headers_a,
        json={"job_id": job_id},
    )
    assert j_emb.status_code == 200
    assert j_emb.json()["embedding_dim"] == r_emb.json()["embedding_dim"]

    # 2. Direct comparison endpoint
    cmp_resp = client.post(
        "/api/v1/ml/compare",
        headers=headers_a,
        json={"resume_id": resume_ids[1], "job_id": job_id, "use_reranker": True},
    )
    assert cmp_resp.status_code == 200
    assert cmp_resp.json()["cross_encoder_score"] is not None

    # 3. Rank all 3 active resumes against the AI/ML job
    rank_resp = client.post(
        f"/api/v1/ml/rank-resumes/{job_id}",
        headers=headers_a,
        json={"use_reranker": True},
    )
    assert rank_resp.status_code == 200
    rank_data = rank_resp.json()
    assert rank_data["active_resumes_evaluated"] == 3
    assert [r["rank"] for r in rank_data["rankings"]] == [1, 2, 3]
    # Slot 1 (AI/ML) must outrank Slot 3 (Frontend) on an AI/ML PyTorch NLP job
    assert rank_data["best_resume_id"] == resume_ids[1]
    assert rank_data["rankings"][-1]["resume_id"] != resume_ids[1]

    # 4. Model registry & evaluation summary endpoint
    models_resp = client.get("/api/v1/ml/models", headers=headers_a)
    assert models_resp.status_code == 200

    # 5. Feedback persistence & user data isolation
    fb_ok = client.post(
        "/api/v1/ml/feedback",
        headers=headers_a,
        json={
            "resume_id": resume_ids[1],
            "discovered_job_id": job_id,
            "relevance_label": 3,
            "feedback_note": "Strong match on PyTorch & NLP.",
        },
    )
    assert fb_ok.status_code == 201
    assert fb_ok.json()["relevance_label"] == 3

    # User B cannot embed or submit feedback on User A's resume
    assert (
        client.post(
            "/api/v1/ml/embeddings/resume",
            headers=headers_b,
            json={"resume_id": resume_ids[1]},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/ml/feedback",
            headers=headers_b,
            json={
                "resume_id": resume_ids[1],
                "discovered_job_id": job_id,
                "relevance_label": 2,
            },
        ).status_code
        == 404
    )
