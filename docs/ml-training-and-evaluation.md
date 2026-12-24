# ApplyPilot ML Training & Evaluation Report

This document summarizes the NLP extraction, Deep Learning resume-to-job matching, and calibrated ML suitability recommendation pipelines implemented in `ml/` and integrated with Neon PostgreSQL.

## 1. Phase 4: NLP Job Processing (`ml/nlp` & `backend/app/services/nlp_processor.py`)

Raw job descriptions discovered in Phase 3 are cleaned and transformed into structured records stored in Neon (`job_requirements`, `job_skills`, `job_responsibilities`, `job_qualifications`, `job_extraction_results`, `skill_taxonomy`):

- **Boilerplate & Text Cleaning**: Strips HTML/formatting artifacts and segments sections into responsibilities, hard requirements, and preferred qualifications.
- **Skill Taxonomy Normalization**: Normalizes surface variants (e.g., `JS` -> `JavaScript`, `ML` -> `Machine Learning`, `PyTorch` -> `PyTorch`, `PostgreSQL` -> `PostgreSQL`) and tags each skill as `REQUIRED`, `PREFERRED`, or `OPTIONAL`.
- **Eligibility Extraction**: Extracts degree constraints, graduation year restrictions, minimum CGPA, experience years, internship duration, work mode, and location restrictions while explicitly marking unstated attributes as `UNKNOWN` instead of fabricating values.
- **Versioned Reprocessing**: Each `job_extraction_results` record tracks the taxonomy/model version and extraction confidence so historical listings can be cleanly reprocessed without losing the raw `discovered_jobs.description`.

## 2. Phase 5: Deep Learning Resume-to-Job Matching (`ml/`)

### 2.1 Workspace Layout

- `ml/datasets/`: Reproducible candidate-split resume-job relevance dataset
- `ml/preprocessing/`: Text normalization and feature extraction helpers
- `ml/embeddings/`: Sentence-Transformer embedding wrappers and TF-IDF baseline
- `ml/models/`: Bi-encoder fine-tuning and cross-encoder reranking architectures
- `ml/training/`: Contrastive/ranking training loops and calibration scripts
- `ml/evaluation/`: Ranking & classification metric computation (`Recall@K`, `Precision@K`, `MRR`, `nDCG@K`, `Precision`, `Recall`, `F1`)
- `ml/inference/`: Runtime model loading for FastAPI inference endpoints
- `ml/experiments/`: Saved JSON evaluation reports (`evaluation_report.json`, `phase6_evaluation_report.json`) and MLflow tracking metadata
- `ml/artifacts/`: Versioned trained model checkpoints stored externally from Neon

### 2.2 Dataset & Leakage Prevention

- **Dataset version**: `2026.12.v1`
- **Total resume-job pairs**: `480` across `16` distinct candidates
- **Relevance labels**:
  - `0` (Not relevant): `180` pairs
  - `1` (Weak match): `168` pairs
  - `2` (Moderate match): `84` pairs
  - `3` (Strong match): `48` pairs
- **Candidate-grouped splits (zero candidate leakage across splits)**:
  - `train`: `240` pairs (`8` candidates)
  - `val`: `120` pairs (`4` candidates)
  - `test`: `120` pairs (`4` candidates)

### 2.3 Phase 5 Experimental Test Results (12 Queries, 120 Test Pairs)

All metrics below are actual recorded outputs from `ml/experiments/evaluation_report.json`:

| Model / Strategy | Recall@1 | Recall@3 | Recall@5 | Prec@1 | Prec@3 | Prec@5 | MRR | nDCG@3 | nDCG@5 | Threshold | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `tfidf-cosine-baseline` | 0.3611 | 0.9028 | 1.0000 | 0.9167 | 0.8056 | 0.5500 | 0.9583 | 0.9467 | 0.9602 | 0.10 | 0.9375 | 0.4545 | 0.6122 |
| `all-MiniLM-L6-v2` | 0.3889 | 0.8056 | 0.9722 | 1.0000 | 0.7222 | 0.5333 | 1.0000 | 0.9326 | 0.9640 | 0.60 | 0.7949 | 0.9394 | 0.8611 |
| `all-mpnet-base-v2` | 0.3472 | 0.7778 | 0.9167 | 0.9167 | 0.6944 | 0.5000 | 0.9583 | 0.8777 | 0.8865 | 0.60 | 0.7812 | 0.7576 | 0.7692 |
| `bi-encoder-finetuned-v1` | 0.3889 | 0.9583 | 1.0000 | 1.0000 | 0.8611 | 0.5500 | 1.0000 | 1.0000 | 0.9927 | 0.50 | 1.0000 | 0.9091 | 0.9524 |
| `cross-encoder-reranker-top5` | 0.3889 | 0.9306 | 1.0000 | 1.0000 | 0.8333 | 0.5500 | 1.0000 | 0.9920 | 0.9919 | 0.75 | 0.8286 | 0.8788 | 0.8529 |

**Fine-tuning Configuration (`bi-encoder-finetuned-v1`)**:
- `epochs = 2`, `batch_size = 16`, `lr = 2e-5`
- `cosine_pairs = 240`, `hard_neg_triplets = 132`
- `train_loss = 1.614`, `runtime = 192s`

## 3. Phase 6: Calibrated ML Suitability & Hard Eligibility Engine

### 3.1 Feature Engineering (`feature_schema_version = "2026.12.phase6.v1"`)

Suitability models consume structured features combining:
- Bi-encoder semantic similarity and cross-encoder rerank scores
- Required skill coverage and preferred skill coverage
- Project relevance and work/internship experience relevance
- Education compatibility, graduation year compatibility, role relevance, and missing skill gaps

### 3.2 Phase 6 Experimental Test Results (120 Test Pairs, `temperature_scaling_val`)

All classifiers were evaluated with probability calibration via validation temperature scaling (`ml/experiments/phase6_evaluation_report.json`):

| Model | Hyperparameters / Weighting | Accuracy | Macro F1 | Weighted F1 | LogLoss (Before -> After) | Brier (Before -> After) | ECE (Before -> After) |
|---|---|---:|---:|---:|---:|---:|---:|
| `logistic_regression` | `C=1.0`, `balanced` | 0.9583 | 0.9651 | 0.9583 | 0.2158 -> 0.2121 | 0.0951 -> 0.0968 | 0.1076 -> 0.1071 |
| `random_forest` | `n_estimators=100`, `max_depth=6`, `balanced_subsample` | 0.9917 | 0.9942 | 0.9917 | 0.0989 -> 0.0311 | 0.0364 -> 0.0175 | 0.0702 -> 0.0086 |
| `xgboost` | `n_estimators=150`, `max_depth=3`, `lr=0.05`, `sample_weight=balanced` | 0.9833 | 0.9853 | 0.9834 | 0.0668 -> 0.0741 | 0.0303 -> 0.0312 | 0.0331 -> 0.0196 |
| `pytorch_mlp` (selected) | `hidden_dim=32`, `lr=0.003`, `epochs=90`, `inverse_frequency` | 1.0000 | 1.0000 | 1.0000 | 0.0068 -> 0.0067 | 0.0021 -> 0.0021 | 0.0062 -> 0.0060 |

### 3.3 Hard Eligibility Override & Resume Selection

- **Rule-Based Eligibility (`eligibility_results`)**: Computes `ELIGIBLE`, `INELIGIBLE`, or `UNKNOWN` against graduation year, degree/branch, CGPA, and location rules. Missing data yields `UNKNOWN` (not rejection).
- **Override Guarantee**: Hard `INELIGIBLE` restrictions override high ML semantic scores; an ineligible resume is never selected as the primary recommendation.
- **Neon Traceability & Feedback**: Every prediction in `job_suitability_predictions`, `resume_job_scores`, and `resume_recommendations` is linked to a `model_versions` record. User feedback is persisted in `recommendation_feedback` for offline review and is never auto-trained without verification.
