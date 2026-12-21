"""Cross-encoder reranker for top-K candidate pairs."""

from functools import lru_cache
import math
from typing import Sequence

from sentence_transformers import CrossEncoder

DEFAULT_CROSS_ENCODER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@lru_cache(maxsize=2)
def _load_cross_encoder(model_name_or_path: str) -> CrossEncoder:
    try:
        return CrossEncoder(model_name_or_path, device="cpu", local_files_only=True)
    except OSError:
        return CrossEncoder(model_name_or_path, device="cpu")


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


class CrossEncoderReranker:
    """Jointly encodes (resume, job) pairs to refine top-K bi-encoder rankings."""

    def __init__(self, model_name_or_path: str = DEFAULT_CROSS_ENCODER_MODEL) -> None:
        self.model_name_or_path = model_name_or_path
        self.model = _load_cross_encoder(model_name_or_path)

    def score_pairs(
        self,
        resume_texts: Sequence[str],
        job_texts: Sequence[str],
        *,
        batch_size: int = 16,
    ) -> list[float]:
        pairs = list(zip(resume_texts, job_texts, strict=True))
        if not pairs:
            return []
        raw_logits = self.model.predict(pairs, batch_size=batch_size, show_progress_bar=False)
        return [float(_sigmoid(float(logit))) for logit in raw_logits]
