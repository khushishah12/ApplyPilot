"""Information retrieval and classification evaluation metrics."""

from collections import defaultdict
from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class RankingEvaluationSummary:
    """Comprehensive retrieval + binary classification evaluation metrics."""

    model_name: str
    split_name: str
    num_queries: int
    num_pairs: int
    recall_at_1: float
    recall_at_3: float
    recall_at_5: float
    precision_at_1: float
    precision_at_3: float
    precision_at_5: float
    mrr: float
    ndcg_at_3: float
    ndcg_at_5: float
    threshold: float
    precision: float
    recall: float
    f1: float


def _dcg_at_k(relevances: Sequence[int], k: int) -> float:
    return sum(
        ((2 ** rel) - 1) / math.log2(idx + 2)
        for idx, rel in enumerate(relevances[:k])
    )


def ndcg_at_k(sorted_labels: Sequence[int], k: int) -> float:
    actual = _dcg_at_k(sorted_labels, k)
    ideal = _dcg_at_k(sorted(sorted_labels, reverse=True), k)
    return (actual / ideal) if ideal > 0 else 0.0


def find_optimal_f1_threshold(labels: Sequence[int], scores: Sequence[float]) -> float:
    """Tune binary relevance threshold (label >= 2) on validation predictions only."""
    best_thresh = 0.5
    best_f1 = -1.0
    for step in range(10, 91, 5):
        thresh = step / 100.0
        _, _, f1 = compute_binary_prf(labels, scores, threshold=thresh)
        if f1 > best_f1:
            best_f1 = f1
            best_thresh = thresh
    return best_thresh


def compute_binary_prf(
    labels: Sequence[int],
    scores: Sequence[float],
    *,
    threshold: float = 0.5,
    relevant_min_label: int = 2,
) -> tuple[float, float, float]:
    tp = fp = fn = 0
    for lbl, sc in zip(labels, scores, strict=True):
        gold = lbl >= relevant_min_label
        pred = sc >= threshold
        if gold and pred:
            tp += 1
        elif pred and not gold:
            fp += 1
        elif gold and not pred:
            fn += 1
    p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
    return round(p, 4), round(r, 4), round(f1, 4)


def evaluate_ranking_predictions(
    *,
    model_name: str,
    split_name: str,
    query_ids: Sequence[str],
    labels: Sequence[int],
    scores: Sequence[float],
    threshold: float = 0.5,
    relevant_min_label: int = 2,
) -> RankingEvaluationSummary:
    """Evaluate Recall@K, Precision@K, MRR, nDCG@K (grouped by query_id) and Precision/Recall/F1."""
    grouped: dict[str, list[tuple[float, int]]] = defaultdict(list)
    for qid, lbl, sc in zip(query_ids, labels, scores, strict=True):
        grouped[qid].append((sc, lbl))

    r1_list: list[float] = []
    r3_list: list[float] = []
    r5_list: list[float] = []
    p1_list: list[float] = []
    p3_list: list[float] = []
    p5_list: list[float] = []
    mrr_list: list[float] = []
    ndcg3_list: list[float] = []
    ndcg5_list: list[float] = []

    for _qid, items in grouped.items():
        items.sort(key=lambda pair: pair[0], reverse=True)
        sorted_labels = [lbl for _, lbl in items]
        total_rel = sum(1 for lbl in sorted_labels if lbl >= relevant_min_label)
        if total_rel == 0:
            continue

        for k, r_list, p_list in ((1, r1_list, p1_list), (3, r3_list, p3_list), (5, r5_list, p5_list)):
            top_k = sorted_labels[:k]
            hits = sum(1 for lbl in top_k if lbl >= relevant_min_label)
            r_list.append(hits / total_rel)
            p_list.append(hits / max(1, min(k, len(sorted_labels))))

        rr = 0.0
        for rank_idx, lbl in enumerate(sorted_labels, start=1):
            if lbl >= relevant_min_label:
                rr = 1.0 / rank_idx
                break
        mrr_list.append(rr)
        ndcg3_list.append(ndcg_at_k(sorted_labels, 3))
        ndcg5_list.append(ndcg_at_k(sorted_labels, 5))

    def _avg(vals: list[float]) -> float:
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    prec, rec, f1 = compute_binary_prf(
        labels, scores, threshold=threshold, relevant_min_label=relevant_min_label
    )

    return RankingEvaluationSummary(
        model_name=model_name,
        split_name=split_name,
        num_queries=len(mrr_list),
        num_pairs=len(labels),
        recall_at_1=_avg(r1_list),
        recall_at_3=_avg(r3_list),
        recall_at_5=_avg(r5_list),
        precision_at_1=_avg(p1_list),
        precision_at_3=_avg(p3_list),
        precision_at_5=_avg(p5_list),
        mrr=_avg(mrr_list),
        ndcg_at_3=_avg(ndcg3_list),
        ndcg_at_5=_avg(ndcg5_list),
        threshold=threshold,
        precision=prec,
        recall=rec,
        f1=f1,
    )
