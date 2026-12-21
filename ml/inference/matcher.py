"""Inference service comparing all three user resumes against discovered jobs."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ml.embeddings.encoder import BiEncoderEmbedder
from ml.models.cross_encoder_reranker import CrossEncoderReranker, DEFAULT_CROSS_ENCODER_MODEL
from ml.preprocessing.text_formatter import format_job_for_matching, format_resume_for_matching

ML_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FINETUNED_PATH = ML_ROOT / "artifacts" / "bi_encoder_finetuned_v1"
FALLBACK_BI_ENCODER = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass(frozen=True)
class RankedResumeMatch:
    """Relevance scoring result for one resume against one job."""

    resume_id: str
    slot_number: int
    title: str
    rank: int
    bi_encoder_score: float  # 0.0 - 1.0
    cross_encoder_score: float | None  # 0.0 - 1.0
    final_score_pct: float  # 0.0 - 100.0
    model_version: str


class ResumeJobMatchingEngine:
    """Deep Learning inference engine supporting bi-encoder embeddings and cross-encoder reranking."""

    def __init__(
        self,
        *,
        bi_encoder_path: str | Path | None = None,
        cross_encoder_model: str = DEFAULT_CROSS_ENCODER_MODEL,
    ) -> None:
        if bi_encoder_path is not None:
            resolved = str(bi_encoder_path)
            self.bi_encoder_version = Path(resolved).name
        elif DEFAULT_FINETUNED_PATH.exists() and (DEFAULT_FINETUNED_PATH / "config.json").exists():
            resolved = str(DEFAULT_FINETUNED_PATH)
            self.bi_encoder_version = "bi-encoder-finetuned-v1"
        else:
            resolved = FALLBACK_BI_ENCODER
            self.bi_encoder_version = "all-MiniLM-L6-v2"

        self._bi_encoder = BiEncoderEmbedder(resolved)
        self._cross_encoder_model_name = cross_encoder_model
        self._reranker: CrossEncoderReranker | None = None

    def _get_reranker(self) -> CrossEncoderReranker:
        if self._reranker is None:
            self._reranker = CrossEncoderReranker(self._cross_encoder_model_name)
        return self._reranker

    def generate_resume_embedding(self, resume_text: str) -> list[float]:
        emb = self._bi_encoder.encode([resume_text])
        return [float(x) for x in emb[0]]

    def generate_job_embedding(self, job_text: str) -> list[float]:
        emb = self._bi_encoder.encode([job_text])
        return [float(x) for x in emb[0]]

    def compare_resume_and_job(
        self,
        *,
        resume_text: str,
        job_text: str,
        use_reranker: bool = True,
    ) -> dict[str, Any]:
        bi_score = self._bi_encoder.score_pairs([resume_text], [job_text])[0]
        ce_score: float | None = None
        if use_reranker:
            ce_score = self._get_reranker().score_pairs([resume_text], [job_text])[0]
            blended = 0.65 * ce_score + 0.35 * bi_score
        else:
            blended = bi_score

        return {
            "bi_encoder_score": round(bi_score, 4),
            "cross_encoder_score": round(ce_score, 4) if ce_score is not None else None,
            "final_score_pct": round(blended * 100.0, 2),
            "model_version": (
                f"{self.bi_encoder_version}+cross-encoder"
                if use_reranker
                else self.bi_encoder_version
            ),
        }

    def rank_resumes_for_job(
        self,
        *,
        resumes: list[dict[str, Any]],
        job_text: str,
        use_reranker: bool = True,
    ) -> list[RankedResumeMatch]:
        """Compare and rank all active user resumes (up to 3) against a job posting."""
        if not resumes:
            return []

        resume_texts = [
            format_resume_for_matching(
                title=str(r.get("title") or ""),
                headline=r.get("headline"),
                skills=r.get("skills"),
                summary=r.get("summary"),
                raw_text=r.get("raw_text"),
            )
            for r in resumes
        ]
        bi_scores = self._bi_encoder.score_pairs(resume_texts, [job_text] * len(resumes))

        ce_scores: list[float | None] = [None] * len(resumes)
        if use_reranker:
            reranked = self._get_reranker().score_pairs(resume_texts, [job_text] * len(resumes))
            ce_scores = [float(s) for s in reranked]

        scored: list[tuple[float, dict[str, Any], float, float | None]] = []
        for res, bi_sc, ce_sc in zip(resumes, bi_scores, ce_scores, strict=True):
            blended = (0.65 * ce_sc + 0.35 * bi_sc) if ce_sc is not None else bi_sc
            scored.append((blended, res, bi_sc, ce_sc))

        scored.sort(key=lambda item: item[0], reverse=True)
        model_label = (
            f"{self.bi_encoder_version}+cross-encoder"
            if use_reranker
            else self.bi_encoder_version
        )

        ranked_matches: list[RankedResumeMatch] = []
        for rank_idx, (blended, res, bi_sc, ce_sc) in enumerate(scored, start=1):
            ranked_matches.append(
                RankedResumeMatch(
                    resume_id=str(res["resume_id"]),
                    slot_number=int(res["slot_number"]),
                    title=str(res["title"]),
                    rank=rank_idx,
                    bi_encoder_score=round(bi_sc, 4),
                    cross_encoder_score=round(ce_sc, 4) if ce_sc is not None else None,
                    final_score_pct=round(blended * 100.0, 2),
                    model_version=model_label,
                )
            )
        return ranked_matches


def build_job_text_from_fields(
    *,
    title: str,
    company_name: str,
    location: str | None = None,
    work_mode: str | None = None,
    employment_type: str | None = None,
    required_skills: list[str] | None = None,
    preferred_skills: list[str] | None = None,
    responsibilities: list[str] | None = None,
    description: str = "",
) -> str:
    return format_job_for_matching(
        title=title,
        company_name=company_name,
        location=location,
        work_mode=work_mode,
        employment_type=employment_type,
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        responsibilities=responsibilities,
        description=description,
    )
