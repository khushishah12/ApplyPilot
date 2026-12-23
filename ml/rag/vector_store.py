"""Per-user isolated FAISS vector store backed by Sentence Transformer embeddings."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
import json
import os
from pathlib import Path
from typing import Any, Sequence

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import faiss
import numpy as np

from ml.embeddings.encoder import BiEncoderEmbedder

ML_ROOT = Path(__file__).resolve().parents[1]
FINETUNED_BI_ENCODER_DIR = ML_ROOT / "artifacts" / "bi_encoder_finetuned_v1"
FALLBACK_BI_ENCODER = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_FAISS_ARTIFACTS_DIR = ML_ROOT / "artifacts" / "faiss_indexes"


@dataclass(frozen=True)
class KnowledgeChunkInput:
    """Verified user knowledge chunk ready for embedding and FAISS indexing."""

    chunk_id: str
    document_id: str
    source_type: str
    source_ref_id: str | None
    title: str
    content: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class RetrievedChunk:
    """Single retrieved chunk from the user's isolated FAISS namespace."""

    chunk_id: str
    document_id: str
    source_type: str
    source_ref_id: str | None
    title: str
    content: str
    similarity_score: float
    rank_order: int
    metadata: dict[str, Any]


@dataclass(frozen=True)
class FaissIndexBuildResult:
    """Metadata for a built, versioned per-user FAISS index artifact."""

    namespace: str
    user_id: str
    index_version: int
    artifact_dir: str
    index_file_path: str
    embedding_model: str
    embedding_dim: int
    chunk_count: int
    faiss_vector_ids: dict[str, int]


def get_rag_embedder() -> tuple[BiEncoderEmbedder, str]:
    """Load local Sentence Transformer embedder (fine-tuned or MiniLM)."""
    if FINETUNED_BI_ENCODER_DIR.exists() and (FINETUNED_BI_ENCODER_DIR / "config.json").exists():
        return BiEncoderEmbedder(FINETUNED_BI_ENCODER_DIR), "bi-encoder-finetuned-v1"
    return BiEncoderEmbedder(FALLBACK_BI_ENCODER), "sentence-transformers/all-MiniLM-L6-v2"


class UserFaissVectorStore:
    """Manages isolated, versioned FAISS IndexFlatIP artifacts per user_id."""

    def __init__(
        self,
        *,
        artifacts_root: Path | str = DEFAULT_FAISS_ARTIFACTS_DIR,
        embedder: BiEncoderEmbedder | None = None,
        embedding_model_name: str | None = None,
    ) -> None:
        self.artifacts_root = Path(artifacts_root)
        if embedder is not None:
            self._embedder = embedder
            self.embedding_model_name = embedding_model_name or Path(embedder.model_name_or_path).name
        else:
            self._embedder, self.embedding_model_name = get_rag_embedder()

    @staticmethod
    def namespace_for_user(user_id: str) -> str:
        return f"user-{user_id}"

    def _version_dir(self, user_id: str, index_version: int) -> Path:
        return self.artifacts_root / self.namespace_for_user(user_id) / f"v{index_version}"

    def build_user_index(
        self,
        *,
        user_id: str,
        index_version: int,
        chunks: Sequence[KnowledgeChunkInput],
    ) -> FaissIndexBuildResult:
        """Embed verified chunks for one user and persist a versioned FAISS index artifact."""
        namespace = self.namespace_for_user(user_id)
        out_dir = self._version_dir(user_id, index_version)
        out_dir.mkdir(parents=True, exist_ok=True)

        dim = self._embedder.embedding_dim
        index = faiss.IndexFlatIP(dim)
        vector_id_map: dict[str, int] = {}

        if chunks:
            texts = [f"{c.title}\n{c.content}" for c in chunks]
            embeddings = np.asarray(self._embedder.encode(texts), dtype=np.float32)
            faiss.normalize_L2(embeddings)
            index.add(embeddings)
            for idx, ch in enumerate(chunks):
                vector_id_map[ch.chunk_id] = idx

        index_path = out_dir / "index.faiss"
        faiss.write_index(index, str(index_path))

        chunks_payload = [asdict(c) for c in chunks]
        (out_dir / "chunks.json").write_text(
            json.dumps(chunks_payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        manifest = {
            "namespace": namespace,
            "user_id": str(user_id),
            "index_version": index_version,
            "embedding_model": self.embedding_model_name,
            "embedding_dim": dim,
            "chunk_count": len(chunks),
            "created_at": datetime.now(UTC).isoformat(),
        }
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        return FaissIndexBuildResult(
            namespace=namespace,
            user_id=str(user_id),
            index_version=index_version,
            artifact_dir=str(out_dir),
            index_file_path=str(index_path),
            embedding_model=self.embedding_model_name,
            embedding_dim=dim,
            chunk_count=len(chunks),
            faiss_vector_ids=vector_id_map,
        )

    def search_user_namespace(
        self,
        *,
        user_id: str,
        index_version: int,
        query: str,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Search ONLY within `user_id`'s isolated FAISS index version."""
        namespace = self.namespace_for_user(user_id)
        out_dir = self._version_dir(user_id, index_version)
        manifest_path = out_dir / "manifest.json"
        index_path = out_dir / "index.faiss"
        chunks_path = out_dir / "chunks.json"

        if not manifest_path.exists() or not index_path.exists() or not chunks_path.exists():
            return []

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("user_id") != str(user_id) or manifest.get("namespace") != namespace:
            raise PermissionError(
                f"Namespace isolation violation: attempted access to {manifest.get('namespace')} by user {user_id}."
            )

        chunk_records = json.loads(chunks_path.read_text(encoding="utf-8"))
        if not chunk_records:
            return []

        index = faiss.read_index(str(index_path))
        if index.ntotal == 0:
            return []

        q_vec = np.asarray(self._embedder.encode([query]), dtype=np.float32)
        faiss.normalize_L2(q_vec)

        k = min(max(1, top_k), int(index.ntotal))
        scores, indices = index.search(q_vec, k)

        results: list[RetrievedChunk] = []
        for rank_idx, (vec_idx, sim) in enumerate(zip(indices[0], scores[0], strict=True), start=1):
            if vec_idx < 0 or vec_idx >= len(chunk_records):
                continue
            rec = chunk_records[vec_idx]
            results.append(
                RetrievedChunk(
                    chunk_id=str(rec["chunk_id"]),
                    document_id=str(rec["document_id"]),
                    source_type=str(rec["source_type"]),
                    source_ref_id=rec.get("source_ref_id"),
                    title=str(rec["title"]),
                    content=str(rec["content"]),
                    similarity_score=round(float(max(0.0, min(1.0, sim))), 4),
                    rank_order=rank_idx,
                    metadata=dict(rec.get("metadata") or {}),
                )
            )
        return results
