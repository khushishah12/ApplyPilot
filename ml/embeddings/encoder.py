"""Sentence-Transformers bi-encoder wrapper with normalized embeddings and caching."""

from functools import lru_cache
from pathlib import Path
from typing import Sequence

import numpy as np
from sentence_transformers import SentenceTransformer


@lru_cache(maxsize=4)
def _load_sentence_transformer(model_name_or_path: str) -> SentenceTransformer:
    try:
        return SentenceTransformer(model_name_or_path, device="cpu", local_files_only=True)
    except OSError:
        return SentenceTransformer(model_name_or_path, device="cpu")


class BiEncoderEmbedder:
    """Generates L2-normalized semantic embeddings for resumes and jobs."""

    def __init__(self, model_name_or_path: str | Path) -> None:
        self.model_name_or_path = str(model_name_or_path)
        self.model = _load_sentence_transformer(self.model_name_or_path)

    @property
    def embedding_dim(self) -> int:
        dim = self.model.get_sentence_embedding_dimension()
        return int(dim) if dim is not None else 384

    def encode(self, texts: Sequence[str], *, batch_size: int = 16) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.embedding_dim), dtype=np.float32)
        emb = self.model.encode(
            list(texts),
            batch_size=batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(emb, dtype=np.float32)

    def score_pairs(
        self,
        resume_texts: Sequence[str],
        job_texts: Sequence[str],
        *,
        batch_size: int = 16,
    ) -> list[float]:
        r_emb = self.encode(resume_texts, batch_size=batch_size)
        j_emb = self.encode(job_texts, batch_size=batch_size)
        sims = np.sum(r_emb * j_emb, axis=1)
        # Map cosine similarity [-1, 1] cleanly into [0, 1] relevance probability space
        return [float(max(0.0, min(1.0, s))) for s in sims]
