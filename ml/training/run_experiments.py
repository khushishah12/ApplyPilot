"""Reproducible Deep Learning training, hard-negative mining, cross-encoder reranking, and MLflow tracking."""

from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
import json
import os
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
from sentence_transformers import InputExample, SentenceTransformer
from sentence_transformers.sentence_transformer import losses
from torch.utils.data import DataLoader

from ml.datasets.build_dataset import ResumeJobPair, build_and_save_dataset, load_split
from ml.embeddings.encoder import BiEncoderEmbedder
from ml.evaluation.metrics import (
    RankingEvaluationSummary,
    evaluate_ranking_predictions,
    find_optimal_f1_threshold,
)
from ml.models.cross_encoder_reranker import CrossEncoderReranker, DEFAULT_CROSS_ENCODER_MODEL
from ml.models.tfidf_baseline import TfidfCosineMatcher

ML_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = ML_ROOT / "artifacts"
EXPERIMENTS_DIR = ML_ROOT / "experiments"
MLRUNS_DIR = EXPERIMENTS_DIR / "mlruns"

FINETUNED_BI_ENCODER_DIR = ARTIFACTS_DIR / "bi_encoder_finetuned_v1"
TFIDF_ARTIFACT_PATH = ARTIFACTS_DIR / "tfidf_baseline_v1.pkl"
REPORT_PATH = EXPERIMENTS_DIR / "evaluation_report.json"


def mine_hard_negatives(
    train_pairs: list[ResumeJobPair],
    base_model: BiEncoderEmbedder,
    *,
    top_n_hard: int = 2,
) -> list[tuple[str, str, str]]:
    """Mine hard-negative (resume, positive_job, hard_negative_job) triplets from training split."""
    by_resume: dict[str, list[ResumeJobPair]] = defaultdict(list)
    for pair in train_pairs:
        by_resume[pair.resume_id].append(pair)

    triplets: list[tuple[str, str, str]] = []
    for _rid, rows in by_resume.items():
        positives = [r for r in rows if r.label >= 2]
        negatives = [r for r in rows if r.label <= 1]
        if not positives or not negatives:
            continue

        neg_scores = base_model.score_pairs(
            [n.resume_text for n in negatives],
            [n.job_text for n in negatives],
        )
        ranked_negs = sorted(
            zip(negatives, neg_scores, strict=True),
            key=lambda item: item[1],
            reverse=True,
        )
        hard_negs = [neg for neg, _ in ranked_negs[:top_n_hard]]
        for pos in positives:
            for hard_neg in hard_negs:
                triplets.append((pos.resume_text, pos.job_text, hard_neg.job_text))
    return triplets


def finetune_bi_encoder(
    train_pairs: list[ResumeJobPair],
    *,
    base_model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    output_dir: Path = FINETUNED_BI_ENCODER_DIR,
    epochs: int = 2,
    batch_size: int = 16,
    learning_rate: float = 2e-5,
) -> dict[str, Any]:
    """Fine-tune a SentenceTransformer bi-encoder with graded CosineSimilarityLoss + hard-negative MNR loss."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Mine hard negatives using the pre-trained base model
    base_embedder = BiEncoderEmbedder(base_model_name)
    triplets = mine_hard_negatives(train_pairs, base_embedder, top_n_hard=2)

    # 2. Prepare graded positive/negative cosine examples (label / 3.0)
    cosine_examples = [
        InputExample(texts=[p.resume_text, p.job_text], label=float(p.label) / 3.0)
        for p in train_pairs
    ]
    triplet_examples = [
        InputExample(texts=[anchor, pos, neg])
        for anchor, pos, neg in triplets
    ]

    model = SentenceTransformer(base_model_name, device="cpu")
    cosine_loader = DataLoader(cosine_examples, shuffle=True, batch_size=batch_size)
    cosine_loss = losses.CosineSimilarityLoss(model=model)

    train_objectives: list[tuple[DataLoader, Any]] = [(cosine_loader, cosine_loss)]
    if triplet_examples:
        triplet_loader = DataLoader(triplet_examples, shuffle=True, batch_size=batch_size)
        mnr_loss = losses.MultipleNegativesRankingLoss(model=model)
        train_objectives.append((triplet_loader, mnr_loss))

    total_steps = sum(len(loader) for loader, _ in train_objectives) * epochs
    warmup_steps = max(1, int(total_steps * 0.1))

    model.fit(
        train_objectives=train_objectives,
        epochs=epochs,
        warmup_steps=warmup_steps,
        optimizer_params={"lr": learning_rate},
        output_path=str(output_dir),
        show_progress_bar=False,
    )

    config_summary = {
        "base_model": base_model_name,
        "epochs": epochs,
        "batch_size": batch_size,
        "learning_rate": learning_rate,
        "cosine_pair_count": len(cosine_examples),
        "hard_negative_triplet_count": len(triplet_examples),
        "output_dir": str(output_dir),
    }
    (output_dir / "training_config.json").write_text(
        json.dumps(config_summary, indent=2),
        encoding="utf-8",
    )
    return config_summary


def _rerank_top_k_with_cross_encoder(
    pairs: list[ResumeJobPair],
    bi_scores: list[float],
    reranker: CrossEncoderReranker,
    *,
    top_k: int = 5,
) -> list[float]:
    """Rerank the top-K bi-encoder candidates per resume query using the Cross-Encoder."""
    by_resume: dict[str, list[tuple[int, ResumeJobPair, float]]] = defaultdict(list)
    for idx, (pair, sc) in enumerate(zip(pairs, bi_scores, strict=True)):
        by_resume[pair.resume_id].append((idx, pair, sc))

    final_scores = list(bi_scores)
    to_rerank_indices: list[int] = []
    to_rerank_resumes: list[str] = []
    to_rerank_jobs: list[str] = []

    for _rid, items in by_resume.items():
        items.sort(key=lambda t: t[2], reverse=True)
        for idx, pair, _ in items[:top_k]:
            to_rerank_indices.append(idx)
            to_rerank_resumes.append(pair.resume_text)
            to_rerank_jobs.append(pair.job_text)

    if to_rerank_indices:
        ce_scores = reranker.score_pairs(to_rerank_resumes, to_rerank_jobs)
        for idx, ce_sc, bi_sc in zip(
            to_rerank_indices,
            ce_scores,
            [bi_scores[i] for i in to_rerank_indices],
            strict=True,
        ):
            # Combine reranked cross-encoder score (0.7) with bi-encoder score (0.3), keeping non-top-k strictly below top-k
            final_scores[idx] = 1.0 + (0.70 * ce_sc + 0.30 * bi_sc)

        # Normalize back into [0, 1] preserving strict top-k reranked ordering
        max_sc = max(final_scores) if final_scores else 1.0
        if max_sc > 1.0:
            final_scores = [round(s / max_sc, 6) for s in final_scores]

    return final_scores


def run_full_benchmark(*, epochs: int = 2) -> dict[str, Any]:
    """Run baseline, pretrained bi-encoders, fine-tuned bi-encoder, and cross-encoder reranker with MLflow logging."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    MLRUNS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = build_and_save_dataset()
    train_pairs = load_split("train")
    val_pairs = load_split("val")
    test_pairs = load_split("test")

    val_qids = [p.resume_id for p in val_pairs]
    val_labels = [p.label for p in val_pairs]
    test_qids = [p.resume_id for p in test_pairs]
    test_labels = [p.label for p in test_pairs]

    mlflow.set_tracking_uri(MLRUNS_DIR.resolve().as_uri())
    mlflow.set_experiment("applypilot-resume-job-matching")

    results: list[RankingEvaluationSummary] = []
    run_ids: dict[str, str] = {}

    def _log_and_record(
        model_name: str,
        val_scores: list[float],
        test_scores: list[float],
        params: dict[str, Any],
        artifact_path: Path | None = None,
    ) -> RankingEvaluationSummary:
        thresh = find_optimal_f1_threshold(val_labels, val_scores)
        val_summary = evaluate_ranking_predictions(
            model_name=model_name,
            split_name="val",
            query_ids=val_qids,
            labels=val_labels,
            scores=val_scores,
            threshold=thresh,
        )
        test_summary = evaluate_ranking_predictions(
            model_name=model_name,
            split_name="test",
            query_ids=test_qids,
            labels=test_labels,
            scores=test_scores,
            threshold=thresh,
        )
        with mlflow.start_run(run_name=model_name) as run:
            mlflow.log_params(params)
            mlflow.log_metrics(
                {
                    "val_mrr": val_summary.mrr,
                    "val_ndcg_at_3": val_summary.ndcg_at_3,
                    "val_f1": val_summary.f1,
                    "test_recall_at_1": test_summary.recall_at_1,
                    "test_recall_at_3": test_summary.recall_at_3,
                    "test_recall_at_5": test_summary.recall_at_5,
                    "test_precision_at_1": test_summary.precision_at_1,
                    "test_precision_at_3": test_summary.precision_at_3,
                    "test_precision_at_5": test_summary.precision_at_5,
                    "test_mrr": test_summary.mrr,
                    "test_ndcg_at_3": test_summary.ndcg_at_3,
                    "test_ndcg_at_5": test_summary.ndcg_at_5,
                    "test_precision": test_summary.precision,
                    "test_recall": test_summary.recall,
                    "test_f1": test_summary.f1,
                }
            )
            if artifact_path is not None and artifact_path.exists():
                mlflow.log_param("artifact_path", str(artifact_path))
            run_ids[model_name] = run.info.run_id
        results.append(test_summary)
        return test_summary

    # 1. TF-IDF + Cosine Similarity Baseline
    tfidf = TfidfCosineMatcher().fit([p.resume_text for p in train_pairs] + [p.job_text for p in train_pairs])
    tfidf.save(TFIDF_ARTIFACT_PATH)
    _log_and_record(
        "tfidf-cosine-baseline",
        tfidf.score_pairs([p.resume_text for p in val_pairs], [p.job_text for p in val_pairs]),
        tfidf.score_pairs([p.resume_text for p in test_pairs], [p.job_text for p in test_pairs]),
        {"model_type": "tfidf", "ngram_range": "(1,2)"},
        TFIDF_ARTIFACT_PATH,
    )

    # 2. Pretrained all-MiniLM-L6-v2
    minilm = BiEncoderEmbedder("sentence-transformers/all-MiniLM-L6-v2")
    _log_and_record(
        "all-MiniLM-L6-v2",
        minilm.score_pairs([p.resume_text for p in val_pairs], [p.job_text for p in val_pairs]),
        minilm.score_pairs([p.resume_text for p in test_pairs], [p.job_text for p in test_pairs]),
        {"model_type": "bi_encoder_pretrained", "base_model": "all-MiniLM-L6-v2", "dim": minilm.embedding_dim},
    )

    # 3. Pretrained all-mpnet-base-v2
    mpnet = BiEncoderEmbedder("sentence-transformers/all-mpnet-base-v2")
    _log_and_record(
        "all-mpnet-base-v2",
        mpnet.score_pairs([p.resume_text for p in val_pairs], [p.job_text for p in val_pairs]),
        mpnet.score_pairs([p.resume_text for p in test_pairs], [p.job_text for p in test_pairs]),
        {"model_type": "bi_encoder_pretrained", "base_model": "all-mpnet-base-v2", "dim": mpnet.embedding_dim},
    )

    # 4. Fine-Tuned Bi-Encoder (Contrastive + Hard Negative Mining)
    train_cfg = finetune_bi_encoder(train_pairs, epochs=epochs)
    finetuned = BiEncoderEmbedder(FINETUNED_BI_ENCODER_DIR)
    ft_val_scores = finetuned.score_pairs([p.resume_text for p in val_pairs], [p.job_text for p in val_pairs])
    ft_test_scores = finetuned.score_pairs([p.resume_text for p in test_pairs], [p.job_text for p in test_pairs])
    _log_and_record(
        "bi-encoder-finetuned-v1",
        ft_val_scores,
        ft_test_scores,
        {
            "model_type": "bi_encoder_finetuned",
            "base_model": "all-MiniLM-L6-v2",
            "epochs": epochs,
            "hard_negative_triplets": train_cfg["hard_negative_triplet_count"],
        },
        FINETUNED_BI_ENCODER_DIR,
    )

    # 5. Cross-Encoder Reranking on Top-5 Bi-Encoder Candidates
    reranker = CrossEncoderReranker(DEFAULT_CROSS_ENCODER_MODEL)
    ce_val_scores = _rerank_top_k_with_cross_encoder(val_pairs, ft_val_scores, reranker, top_k=5)
    ce_test_scores = _rerank_top_k_with_cross_encoder(test_pairs, ft_test_scores, reranker, top_k=5)
    _log_and_record(
        "cross-encoder-reranker-top5",
        ce_val_scores,
        ce_test_scores,
        {
            "model_type": "cross_encoder_reranker",
            "reranker_model": DEFAULT_CROSS_ENCODER_MODEL,
            "retriever_model": "bi-encoder-finetuned-v1",
            "top_k": 5,
        },
    )

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset_manifest": manifest,
        "mlflow_tracking_uri": MLRUNS_DIR.resolve().as_uri(),
        "mlflow_run_ids": run_ids,
        "training_config": train_cfg,
        "test_evaluations": [asdict(r) for r in results],
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    out = run_full_benchmark(epochs=2)
    print(json.dumps(out["test_evaluations"], indent=2))
