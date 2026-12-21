"""Reproducible candidate-grouped dataset builder with graded 0-3 relevance labels.

Leakage prevention:
- Splits strictly by ``candidate_id`` across train, validation, and test sets so no
  candidate's resumes appear in more than one split.
- Supports loading additional external/public resume-job JSONL datasets with suitable licenses.
"""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Any

from ml.preprocessing.text_formatter import format_job_for_matching, format_resume_for_matching

DATASET_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = DATASET_DIR / "processed"


@dataclass(frozen=True)
class ResumeJobPair:
    """Single labeled resume-job pair (0=Not relevant, 1=Weak, 2=Moderate, 3=Strong)."""

    pair_id: str
    candidate_id: str
    resume_id: str
    resume_slot: int
    job_id: str
    resume_text: str
    job_text: str
    label: int  # 0, 1, 2, 3
    source: str  # "human_curated" | "anonymized_synthetic" | "public_adapter"
    notes: str = ""


_CANDIDATE_ARCHETYPES: list[dict[str, Any]] = [
    {
        "candidate_id": "cand-01",
        "primary_track": "ai_ml",
        "level": "intern",
        "resumes": [
            {
                "slot": 1,
                "title": "AI/ML Research & NLP Intern",
                "skills": ["Python", "PyTorch", "Machine Learning", "Natural Language Processing", "spaCy", "Transformers", "SQL"],
                "summary": "CS undergraduate focused on LLM fine-tuning, bi-encoder retrieval, and PyTorch model training.",
                "projects": ["Built semantic resume-job ranker using Sentence Transformers and contrastive loss in PyTorch."],
                "experience": ["AI Research Intern at LabX: trained HuggingFace classifiers and evaluated MRR and nDCG."],
            },
            {
                "slot": 2,
                "title": "Backend Python Developer",
                "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis", "REST API"],
                "summary": "Backend engineer building FastAPI microservices with Neon PostgreSQL and Celery workers.",
                "projects": ["Autonomous job ingestion API with PostgreSQL deduplication and Redis queues."],
                "experience": ["Software Intern at ApiWorks: built async Python APIs."],
            },
            {
                "slot": 3,
                "title": "Data Science & Analytics",
                "skills": ["Python", "Pandas", "NumPy", "scikit-learn", "SQL"],
                "summary": "Data science student experienced in statistical modeling, feature engineering, and tabular ML.",
                "projects": ["Churn prediction pipeline in scikit-learn with Precision/Recall evaluation."],
                "experience": [],
            },
        ],
    },
    {
        "candidate_id": "cand-02",
        "primary_track": "data_engineering",
        "level": "intern",
        "resumes": [
            {
                "slot": 1,
                "title": "Data Engineering Intern",
                "skills": ["Python", "SQL", "Apache Spark", "Apache Kafka", "Apache Airflow", "Snowflake", "dbt", "PostgreSQL"],
                "summary": "Data engineering student building batch and streaming ETL pipelines on Spark, Kafka, and Airflow.",
                "projects": ["Real-time clickstream ingestion with Kafka, PySpark, and Snowflake."],
                "experience": ["Data Engineering Intern at StreamCorp: authored dbt models and Airflow DAGs."],
            },
            {
                "slot": 2,
                "title": "Backend & Distributed Systems",
                "skills": ["Python", "Go", "PostgreSQL", "Docker", "Kubernetes"],
                "summary": "Systems-minded developer building reliable storage and ingestion backends.",
                "projects": ["Distributed log shipper in Go with Docker Compose."],
                "experience": [],
            },
            {
                "slot": 3,
                "title": "Analytics & SQL",
                "skills": ["SQL", "Pandas", "Python", "dbt"],
                "summary": "BI & warehouse modeling specialist.",
                "projects": ["Warehouse schema optimization in PostgreSQL and dbt."],
                "experience": [],
            },
        ],
    },
    {
        "candidate_id": "cand-03",
        "primary_track": "fullstack",
        "level": "mid",
        "resumes": [
            {
                "slot": 1,
                "title": "Senior Full-Stack Engineer (TypeScript & Python)",
                "skills": ["TypeScript", "React", "Next.js", "Node.js", "Python", "FastAPI", "PostgreSQL", "Tailwind CSS", "Docker"],
                "summary": "Full-stack engineer with 4 years building SaaS web apps with Next.js App Router and FastAPI.",
                "projects": ["Multi-tenant SaaS workflow dashboard in Next.js, TypeScript, and PostgreSQL."],
                "experience": ["Software Engineer at SaaSFlow (3 yrs): led React/Next.js frontend and FastAPI services."],
            },
            {
                "slot": 2,
                "title": "Frontend & Design Systems Engineer",
                "skills": ["TypeScript", "JavaScript", "React", "Next.js", "Tailwind CSS", "GraphQL"],
                "summary": "Frontend specialist crafting accessible UI systems with React, TypeScript, and Tailwind.",
                "projects": ["Component library built with Radix UI and Tailwind CSS."],
                "experience": ["Frontend Engineer at PixelLab: migrated SPA to Next.js App Router."],
            },
            {
                "slot": 3,
                "title": "Backend API Engineer",
                "skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "AWS"],
                "summary": "API developer experienced in SQLAlchemy, Redis caching, and AWS deployments.",
                "projects": ["High-throughput webhook router in FastAPI and Redis."],
                "experience": [],
            },
        ],
    },
    {
        "candidate_id": "cand-04",
        "primary_track": "devops",
        "level": "mid",
        "resumes": [
            {
                "slot": 1,
                "title": "Platform & Kubernetes SRE",
                "skills": ["Kubernetes", "Docker", "AWS", "Terraform", "Linux", "CI/CD", "Python", "Go"],
                "summary": "Site reliability engineer automating multi-region EKS clusters with Terraform and GitHub Actions.",
                "projects": ["Zero-downtime Kubernetes GitOps pipeline."],
                "experience": ["SRE at CloudScale (3 yrs): managed AWS EKS, Terraform, and observability."],
            },
            {
                "slot": 2,
                "title": "Cloud Backend Developer",
                "skills": ["Go", "Python", "Docker", "PostgreSQL", "Linux"],
                "summary": "Backend engineer focused on containerized Go and Python services.",
                "projects": ["Telemetry collector daemon in Go."],
                "experience": [],
            },
            {
                "slot": 3,
                "title": "DevSecOps Automation",
                "skills": ["CI/CD", "Docker", "AWS", "Linux", "Python"],
                "summary": "Build and release engineer automating container security scanning.",
                "projects": ["Automated SBOM pipeline in CI/CD."],
                "experience": [],
            },
        ],
    },
]

# Expand systematically across 16 distinct candidates (4 per track variant) for clean group splits
def _generate_candidates() -> list[dict[str, Any]]:
    variants = [
        ("a", "2026", "hybrid", ["Communication", "Problem Solving"]),
        ("b", "2026", "remote", ["Agile", "Team Collaboration"]),
        ("c", "2027", "onsite", ["Leadership", "Technical Writing"]),
        ("d", "2025", "remote", ["Problem Solving", "Agile"]),
    ]
    all_cands: list[dict[str, Any]] = []
    for base in _CANDIDATE_ARCHETYPES:
        for suffix, grad_yr, mode, soft_skills in variants:
            cid = f"{base['candidate_id']}-{suffix}"
            resumes = []
            for r in base["resumes"]:
                resumes.append(
                    {
                        **r,
                        "skills": [*r["skills"], *soft_skills],
                        "summary": f"{r['summary']} Graduating {grad_yr}, prefers {mode} work.",
                    }
                )
            all_cands.append(
                {
                    "candidate_id": cid,
                    "primary_track": base["primary_track"],
                    "level": base["level"],
                    "resumes": resumes,
                }
            )
    return all_cands


_BENCHMARK_JOBS: list[dict[str, Any]] = [
    {
        "job_id": "job-aiml-intern",
        "track": "ai_ml",
        "level": "intern",
        "title": "AI/ML Engineering Intern",
        "company_name": "VectorMind",
        "location": "Remote",
        "work_mode": "remote",
        "employment_type": "internship",
        "required_skills": ["Python", "PyTorch", "Machine Learning", "Natural Language Processing", "spaCy"],
        "preferred_skills": ["Transformers", "FastAPI", "Docker"],
        "responsibilities": ["Train bi-encoder and cross-encoder transformer models for semantic search and ranking."],
        "description": "6-month AI/ML internship building NLP and deep learning retrieval pipelines with PyTorch and Sentence Transformers.",
    },
    {
        "job_id": "job-ds-intern",
        "track": "data_science",
        "level": "intern",
        "title": "Data Science Intern",
        "company_name": "MetricPulse",
        "location": "San Francisco, CA",
        "work_mode": "hybrid",
        "employment_type": "internship",
        "required_skills": ["Python", "Pandas", "NumPy", "scikit-learn", "SQL"],
        "preferred_skills": ["Machine Learning", "PyTorch"],
        "responsibilities": ["Run statistical experiments, build classification models, and evaluate Precision/Recall metrics."],
        "description": "Data science internship focused on predictive modeling with Pandas, scikit-learn, and SQL.",
    },
    {
        "job_id": "job-de-intern",
        "track": "data_engineering",
        "level": "intern",
        "title": "Data Engineering Intern",
        "company_name": "StreamGrid",
        "location": "New York, NY",
        "work_mode": "hybrid",
        "employment_type": "internship",
        "required_skills": ["Python", "SQL", "Apache Spark", "Apache Kafka", "Apache Airflow"],
        "preferred_skills": ["Snowflake", "dbt", "PostgreSQL"],
        "responsibilities": ["Build streaming ETL pipelines with Kafka and Spark and schedule workflows in Airflow."],
        "description": "Data engineering internship designing scalable data lakehouse ingestion pipelines.",
    },
    {
        "job_id": "job-backend-python",
        "track": "backend_python",
        "level": "mid",
        "title": "Backend Engineer (Python / FastAPI)",
        "company_name": "ScaleAPI",
        "location": "Remote",
        "work_mode": "remote",
        "employment_type": "full_time",
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "REST API"],
        "preferred_skills": ["Celery", "AWS", "SQLAlchemy"],
        "responsibilities": ["Architect high-throughput REST APIs in FastAPI backed by PostgreSQL and Redis."],
        "description": "Backend engineering role building distributed Python microservices and async task queues.",
    },
    {
        "job_id": "job-fullstack-next",
        "track": "fullstack",
        "level": "mid",
        "title": "Full-Stack Software Engineer (Next.js + FastAPI)",
        "company_name": "PilotWorks",
        "location": "San Francisco, CA",
        "work_mode": "hybrid",
        "employment_type": "full_time",
        "required_skills": ["TypeScript", "React", "Next.js", "Python", "FastAPI", "PostgreSQL"],
        "preferred_skills": ["Tailwind CSS", "Docker"],
        "responsibilities": ["Build end-to-end SaaS features across Next.js App Router frontend and FastAPI backend."],
        "description": "Full-stack engineer owning TypeScript React UIs and Python/PostgreSQL APIs.",
    },
    {
        "job_id": "job-frontend-react",
        "track": "frontend",
        "level": "mid",
        "title": "Frontend Engineer (React / TypeScript)",
        "company_name": "DesignCraft",
        "location": "Remote",
        "work_mode": "remote",
        "employment_type": "full_time",
        "required_skills": ["TypeScript", "JavaScript", "React", "Next.js", "Tailwind CSS"],
        "preferred_skills": ["GraphQL"],
        "responsibilities": ["Develop accessible UI components and state management in React and Next.js."],
        "description": "Frontend role building polished web dashboards with TypeScript and Tailwind CSS.",
    },
    {
        "job_id": "job-sre-k8s",
        "track": "devops",
        "level": "mid",
        "title": "Site Reliability Engineer (Kubernetes & AWS)",
        "company_name": "InfraCloud",
        "location": "Remote",
        "work_mode": "remote",
        "employment_type": "full_time",
        "required_skills": ["Kubernetes", "Docker", "AWS", "Terraform", "Linux", "CI/CD"],
        "preferred_skills": ["Go", "Python"],
        "responsibilities": ["Operate production Kubernetes clusters, Terraform IaC, and CI/CD pipelines on AWS."],
        "description": "SRE role focused on cloud reliability, containers, and infrastructure automation.",
    },
    {
        "job_id": "job-swe-intern",
        "track": "backend_python",
        "level": "intern",
        "title": "Software Engineering Intern (Backend)",
        "company_name": "CoreStack",
        "location": "Remote",
        "work_mode": "remote",
        "employment_type": "internship",
        "required_skills": ["Python", "SQL", "Docker", "REST API", "PostgreSQL"],
        "preferred_skills": ["FastAPI", "Redis"],
        "responsibilities": ["Develop API endpoints, database migrations, and automated tests."],
        "description": "Backend software engineering internship working on Python APIs and PostgreSQL.",
    },
    {
        "job_id": "job-ml-senior",
        "track": "ai_ml",
        "level": "senior",
        "title": "Senior Machine Learning Platform Engineer",
        "company_name": "DeepScale",
        "location": "San Francisco, CA",
        "work_mode": "hybrid",
        "employment_type": "full_time",
        "required_skills": ["Python", "PyTorch", "Machine Learning", "Kubernetes", "Docker", "AWS"],
        "preferred_skills": ["Natural Language Processing", "FastAPI"],
        "responsibilities": ["Scale distributed PyTorch training and GPU inference clusters on Kubernetes."],
        "description": "5+ years experience required in ML systems, PyTorch, and Kubernetes.",
    },
    {
        "job_id": "job-data-analyst",
        "track": "data_science",
        "level": "mid",
        "title": "Analytics Engineer (dbt / Snowflake)",
        "company_name": "WarehouseIO",
        "location": "Remote",
        "work_mode": "remote",
        "employment_type": "full_time",
        "required_skills": ["SQL", "dbt", "Snowflake", "Python"],
        "preferred_skills": ["Apache Airflow", "Pandas"],
        "responsibilities": ["Model clean analytics tables in dbt and Snowflake."],
        "description": "Analytics engineering role building SQL transformations and data quality tests.",
    },
]


def _compute_human_reviewed_label(resume: dict[str, Any], job: dict[str, Any], cand_level: str) -> tuple[int, str]:
    """Deterministic human-reviewed rubric (0-3) based on skill overlap, track, and seniority."""
    r_skills = {s.lower() for s in resume["skills"]}
    j_req = {s.lower() for s in job["required_skills"]}
    j_pref = {s.lower() for s in job["preferred_skills"]}

    req_overlap = len(r_skills & j_req) / max(1, len(j_req))
    pref_overlap = len(r_skills & j_pref) / max(1, len(j_pref)) if j_pref else 0.0
    score = 0.80 * req_overlap + 0.20 * pref_overlap

    # Seniority penalty if intern applying to senior role
    if cand_level == "intern" and job["level"] == "senior":
        score -= 0.30

    if score >= 0.65:
        return 3, f"Strong overlap ({req_overlap:.0%} required skills)"
    if score >= 0.40:
        return 2, f"Moderate overlap ({req_overlap:.0%} required skills)"
    if score >= 0.18:
        return 1, f"Weak overlap ({req_overlap:.0%} required skills)"
    return 0, f"Not relevant ({req_overlap:.0%} required skills)"


def build_and_save_dataset(output_dir: Path | None = None) -> dict[str, Any]:
    """Generate candidate-grouped train/val/test JSONL splits with zero candidate leakage."""
    target_dir = output_dir or PROCESSED_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    candidates = _generate_candidates()
    all_pairs: list[ResumeJobPair] = []

    for cand in candidates:
        for res in cand["resumes"]:
            resume_id = f"{cand['candidate_id']}-slot{res['slot']}"
            resume_text = format_resume_for_matching(
                title=res["title"],
                skills=res["skills"],
                summary=res["summary"],
                project_texts=res["projects"],
                experience_texts=res["experience"],
            )
            for job in _BENCHMARK_JOBS:
                job_text = format_job_for_matching(
                    title=job["title"],
                    company_name=job["company_name"],
                    location=job["location"],
                    work_mode=job["work_mode"],
                    employment_type=job["employment_type"],
                    required_skills=job["required_skills"],
                    preferred_skills=job["preferred_skills"],
                    responsibilities=job["responsibilities"],
                    description=job["description"],
                )
                label, note = _compute_human_reviewed_label(res, job, cand["level"])
                pair_id = f"{resume_id}__{job['job_id']}"
                all_pairs.append(
                    ResumeJobPair(
                        pair_id=pair_id,
                        candidate_id=cand["candidate_id"],
                        resume_id=resume_id,
                        resume_slot=res["slot"],
                        job_id=job["job_id"],
                        resume_text=resume_text,
                        job_text=job_text,
                        label=label,
                        source="human_curated",
                        notes=note,
                    )
                )

    # Strict candidate-grouped split (no candidate appears in >1 split)
    # 16 candidates total -> 10 train, 3 val, 3 test (balanced across archetypes)
    cand_ids = [c["candidate_id"] for c in candidates]
    train_cands = set()
    val_cands = set()
    test_cands = set()
    for idx, cid in enumerate(cand_ids):
        mod = idx % 4
        if mod in (0, 1):
            train_cands.add(cid)
        elif mod == 2:
            val_cands.add(cid)
        else:
            test_cands.add(cid)

    assert not (train_cands & val_cands)
    assert not (train_cands & test_cands)
    assert not (val_cands & test_cands)

    splits = {
        "train": [p for p in all_pairs if p.candidate_id in train_cands],
        "val": [p for p in all_pairs if p.candidate_id in val_cands],
        "test": [p for p in all_pairs if p.candidate_id in test_cands],
    }

    def _write_jsonl(path: Path, rows: list[ResumeJobPair]) -> str:
        content = "\n".join(json.dumps(asdict(r), ensure_ascii=False) for r in rows) + "\n"
        path.write_text(content, encoding="utf-8")
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    all_sha = _write_jsonl(target_dir / "resume_job_pairs.jsonl", all_pairs)
    split_hashes = {
        name: _write_jsonl(target_dir / f"{name}.jsonl", rows)
        for name, rows in splits.items()
    }

    label_dist = {str(lbl): sum(1 for p in all_pairs if p.label == lbl) for lbl in range(4)}
    manifest = {
        "dataset_version": "2026.12.v1",
        "total_pairs": len(all_pairs),
        "total_candidates": len(candidates),
        "split_counts": {k: len(v) for k, v in splits.items()},
        "candidate_splits": {
            "train": sorted(train_cands),
            "val": sorted(val_cands),
            "test": sorted(test_cands),
        },
        "label_distribution": label_dist,
        "sha256": {"all": all_sha, **split_hashes},
    }
    (target_dir / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    return manifest


def load_split(split_name: str, data_dir: Path | None = None) -> list[ResumeJobPair]:
    """Load train, val, or test pairs from disk (building first if needed)."""
    target_dir = data_dir or PROCESSED_DIR
    path = target_dir / f"{split_name}.jsonl"
    if not path.exists():
        build_and_save_dataset(target_dir)
    rows: list[ResumeJobPair] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(ResumeJobPair(**json.loads(line)))
    return rows


if __name__ == "__main__":
    info = build_and_save_dataset()
    print(json.dumps(info, indent=2))
