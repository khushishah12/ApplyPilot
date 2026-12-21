"""TF-IDF + cosine similarity baseline for resume-to-job matching."""

from pathlib import Path
import pickle

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class TfidfCosineMatcher:
    """Interpretable lexical baseline using unigram/bigram TF-IDF and cosine similarity."""

    def __init__(self, max_features: int = 10000) -> None:
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=max_features,
            sublinear_tf=True,
            stop_words="english",
        )
        self._is_fitted = False

    def fit(self, corpus_texts: list[str]) -> "TfidfCosineMatcher":
        self.vectorizer.fit(corpus_texts)
        self._is_fitted = True
        return self

    def score_pairs(self, resume_texts: list[str], job_texts: list[str]) -> list[float]:
        if not self._is_fitted:
            self.fit(resume_texts + job_texts)
        r_mat = self.vectorizer.transform(resume_texts)
        j_mat = self.vectorizer.transform(job_texts)
        scores = np.asarray((r_mat.multiply(j_mat)).sum(axis=1)).ravel()
        return [float(max(0.0, min(1.0, s))) for s in scores]

    def encode_dense(self, texts: list[str]) -> list[list[float]]:
        if not self._is_fitted:
            self.fit(texts)
        mat = self.vectorizer.transform(texts)
        return mat.toarray().tolist()

    def similarity_matrix(self, resume_texts: list[str], job_texts: list[str]) -> np.ndarray:
        if not self._is_fitted:
            self.fit(resume_texts + job_texts)
        r_mat = self.vectorizer.transform(resume_texts)
        j_mat = self.vectorizer.transform(job_texts)
        return cosine_similarity(r_mat, j_mat)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as fh:
            pickle.dump(self.vectorizer, fh)

    @classmethod
    def load(cls, path: Path) -> "TfidfCosineMatcher":
        inst = cls()
        with path.open("rb") as fh:
            inst.vectorizer = pickle.load(fh)
        inst._is_fitted = True
        return inst
