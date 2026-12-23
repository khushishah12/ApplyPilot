"""Grounded Gemini RAG assistant with strict anti-hallucination and sensitivity confirmation rules."""

from dataclasses import dataclass
import json
import re
from typing import Any, Sequence

from ml.rag.vector_store import RetrievedChunk

_SENSITIVE_RULES: list[tuple[str, tuple[str, ...], str]] = [
    (
        "sponsorship",
        ("sponsor", "sponsorship", "visa sponsorship", "h1b", "h-1b", "require visa"),
        "Visa sponsorship questions require explicit user confirmation before submission.",
    ),
    (
        "salary",
        ("salary", "compensation", "stipend", "pay expectation", "expected ctc", "expected pay", "hourly rate"),
        "Salary and compensation questions require user confirmation.",
    ),
    (
        "legal_demographic",
        (
            "work authorization",
            "authorized to work",
            "citizenship",
            "citizen",
            "gender",
            "race",
            "ethnicity",
            "veteran",
            "disability",
            "criminal",
            "felony",
            "background check",
            "non-compete",
            "nda",
            "legal",
            "eeo",
            "demographic",
        ),
        "Legal, work-authorization, or demographic questions require explicit user confirmation.",
    ),
    (
        "subjective",
        (
            "why are you interested",
            "why do you want to work",
            "why this company",
            "why apply",
            "career goal",
            "5 years",
            "relocate",
            "relocation",
            "notice period",
            "start date",
            "when can you start",
        ),
        "Subjective motivation, availability, or relocation questions require user review and confirmation.",
    ),
]

_STOPWORDS = frozenset(
    {
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "how",
        "your",
        "you",
        "have",
        "with",
        "about",
        "this",
        "that",
        "role",
        "company",
        "explain",
        "describe",
        "relevant",
        "experience",
        "skills",
        "project",
        "suitable",
        "interested",
        "please",
        "tell",
        "share",
        "does",
        "have",
        "using",
        "used",
        "worked",
        "work",
        "any",
        "do",
        "are",
        "for",
        "the",
        "and",
        "with",
        "from",
        "into",
    }
)

_TOPIC_EXTRACT_PATTERNS = (
    re.compile(r"(?:experience\s+(?:with|in|using)|knowledge\s+of|proficient\s+in|certified\s+in)\s+([a-z0-9\+\#\.\- ]{2,40})", re.I),
    re.compile(r"(?:certifications?\s+(?:in|for))\s+([a-z0-9\+\#\.\- ]{2,40})", re.I),
)


@dataclass(frozen=True)
class QuestionClassification:
    category: str  # "experience" | "role_fit" | "skill" | "project" | "subjective" | "salary" | "sponsorship" | "legal_demographic" | "general"
    requires_confirmation: bool
    confirmation_reason: str | None


@dataclass(frozen=True)
class GroundedAnswerOutput:
    answer_text: str
    cited_chunk_ids: list[str]
    needs_user_input: bool
    missing_info_prompt: str | None
    requires_confirmation: bool
    confirmation_reason: str | None
    question_category: str
    approval_status: str  # "PENDING_REVIEW" | "NEEDS_USER_INPUT" | "REQUIRES_CONFIRMATION"
    model_identifier: str


def classify_question(question_text: str) -> QuestionClassification:
    """Classify question type and flag sensitive/legal/demographic/salary/sponsorship/subjective questions."""
    lowered = question_text.lower().strip()
    for category, keywords, reason in _SENSITIVE_RULES:
        if any(kw in lowered for kw in keywords):
            return QuestionClassification(
                category=category,
                requires_confirmation=True,
                confirmation_reason=reason,
            )

    if any(k in lowered for k in ("project", "built", "portfolio")):
        return QuestionClassification(category="project", requires_confirmation=False, confirmation_reason=None)
    if any(k in lowered for k in ("suitable", "good fit", "fit for this role", "qualified")):
        return QuestionClassification(category="role_fit", requires_confirmation=False, confirmation_reason=None)
    if any(k in lowered for k in ("python", "skill", "tool", "framework", "language", "experience with")):
        return QuestionClassification(category="skill", requires_confirmation=False, confirmation_reason=None)
    if any(k in lowered for k in ("experience", "internship", "background", "work history")):
        return QuestionClassification(category="experience", requires_confirmation=False, confirmation_reason=None)
    return QuestionClassification(category="general", requires_confirmation=False, confirmation_reason=None)


def _extract_explicit_topic_terms(question_text: str) -> list[str]:
    """Extract explicit skill/certification entities named in questions like 'experience with Rust'."""
    topics: list[str] = []
    for pat in _TOPIC_EXTRACT_PATTERNS:
        for match in pat.finditer(question_text):
            raw = match.group(1).strip(" ?.!,")
            for tok in re.findall(r"[a-z0-9\+\#\.\-]+", raw.lower()):
                if tok not in _STOPWORDS and len(tok) >= 2:
                    topics.append(tok)
    return list(dict.fromkeys(topics))


def _check_missing_evidence(
    *,
    question_text: str,
    classification: QuestionClassification,
    retrieved: Sequence[RetrievedChunk],
    min_similarity: float,
) -> tuple[bool, str | None]:
    """Detect when verified knowledge lacks support so we ask the user instead of fabricating."""
    if not retrieved:
        return (
            True,
            "No verified profile, resume, skill, project, or experience records were found in your knowledge base. "
            "Please add and verify your profile/resume details before answering this question.",
        )

    combined_corpus = " ".join(f"{c.title} {c.content}" for c in retrieved).lower()
    explicit_terms = _extract_explicit_topic_terms(question_text)
    if explicit_terms:
        missing_terms = [t for t in explicit_terms if not re.search(rf"\b{re.escape(t)}\b", combined_corpus)]
        if len(missing_terms) == len(explicit_terms):
            missing_display = ", ".join(missing_terms)
            return (
                True,
                f"Your verified profile and resumes do not contain any record of '{missing_display}'. "
                f"Please confirm whether you have experience with {missing_display} and add/verify it in Profile or Resumes.",
            )

    top_sim = max(c.similarity_score for c in retrieved)
    if top_sim < min_similarity:
        return (
            True,
            "Retrieved verified information has low relevance to this question. "
            "Please verify or add matching details in your Profile or Resumes.",
        )

    if classification.category == "sponsorship":
        has_sponsorship_fact = any("sponsorship" in c.content.lower() or "authorization" in c.content.lower() for c in retrieved)
        if not has_sponsorship_fact:
            return (
                True,
                "Your verified profile does not specify work authorization or visa sponsorship status. "
                "Please update those fields in Profile & Preferences before confirming.",
            )

    if classification.category == "salary":
        has_salary_fact = any(
            any(k in c.content.lower() for k in ("salary", "stipend", "compensation"))
            for c in retrieved
        )
        if not has_salary_fact:
            return (
                True,
                "No verified expected salary or stipend is configured in Preferences. "
                "Please enter your expected compensation range.",
            )

    return False, None


class ApplicationRagAssistant:
    """Grounded RAG QA engine using Gemini SDK (`google-genai`) and strict anti-hallucination guardrails."""

    def __init__(
        self,
        *,
        gemini_api_key: str | None = None,
        gemini_model: str = "gemini-2.5-flash",
        min_similarity: float = 0.22,
    ) -> None:
        self.gemini_api_key = (gemini_api_key or "").strip() or None
        self.gemini_model = gemini_model
        self.min_similarity = min_similarity

    def _build_system_instruction(self) -> str:
        return (
            "You are ApplyPilot's strictly grounded job application assistant.\n"
            "STRICT RULES:\n"
            "1. Answer ONLY using facts explicitly stated in VERIFIED_SOURCES.\n"
            "2. NEVER invent skills, metrics, projects, experience, certifications, achievements, or company claims.\n"
            "3. If VERIFIED_SOURCES do not contain enough evidence to answer accurately, set needs_user_input=true "
            "and write a clear question in missing_info_prompt asking the user for the missing fact.\n"
            "4. Keep the answer concise, first-person, professional, and cite the exact chunk_ids used in cited_chunk_ids.\n"
            "5. Return ONLY valid JSON with keys: answer_text (string), cited_chunk_ids (array of strings), "
            "needs_user_input (boolean), missing_info_prompt (string or null)."
        )

    def _generate_with_gemini(
        self,
        *,
        question_text: str,
        job_context: str | None,
        retrieved: Sequence[RetrievedChunk],
    ) -> dict[str, Any] | None:
        if not self.gemini_api_key:
            return None

        try:
            from google import genai
            from google.genai import types
        except ImportError:
            return None

        sources_block = "\n\n".join(
            f"[chunk_id={c.chunk_id} | source_type={c.source_type} | title={c.title} | sim={c.similarity_score:.2f}]\n{c.content}"
            for c in retrieved
        )
        prompt = (
            f"APPLICATION_QUESTION: {question_text}\n"
            f"TARGET_JOB_CONTEXT: {job_context or 'Not specified'}\n\n"
            f"VERIFIED_SOURCES:\n{sources_block}"
        )

        client = genai.Client(api_key=self.gemini_api_key)
        response = client.models.generate_content(
            model=self.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=self._build_system_instruction(),
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            return None
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            return {
                "answer_text": raw_text,
                "cited_chunk_ids": [c.chunk_id for c in retrieved[:3]],
                "needs_user_input": False,
                "missing_info_prompt": None,
            }
        return parsed if isinstance(parsed, dict) else None

    def _extractive_grounded_answer(
        self,
        *,
        question_text: str,
        classification: QuestionClassification,
        job_context: str | None,
        retrieved: Sequence[RetrievedChunk],
    ) -> tuple[str, list[str]]:
        """Deterministic extractive synthesis strictly bounded to retrieved verified chunks."""
        top_chunks = list(retrieved[:3])
        cited_ids = [c.chunk_id for c in top_chunks]

        bullets = [f"{c.title}: {c.content}" for c in top_chunks]
        if classification.category == "subjective":
            intro = (
                f"Draft motivation based strictly on your verified profile"
                f"{f' for ({job_context})' if job_context else ''}: please personalize why this specific company interests you before submitting."
            )
            return f"{intro}\n\nVerified background:\n- " + "\n- ".join(bullets), cited_ids

        if classification.category in {"sponsorship", "legal_demographic", "salary"}:
            intro = "Verified record summary (requires your explicit confirmation before submission):"
            return f"{intro}\n- " + "\n- ".join(bullets), cited_ids

        answer = "Based on my verified profile and resume records:\n- " + "\n- ".join(bullets)
        return answer, cited_ids

    def answer_question(
        self,
        *,
        question_text: str,
        retrieved_chunks: Sequence[RetrievedChunk],
        job_context: str | None = None,
        use_gemini: bool = True,
    ) -> GroundedAnswerOutput:
        """Produce a strictly grounded answer, asking the user when info is missing and enforcing confirmation gates."""
        classification = classify_question(question_text)
        missing, missing_prompt = _check_missing_evidence(
            question_text=question_text,
            classification=classification,
            retrieved=retrieved_chunks,
            min_similarity=self.min_similarity,
        )

        if missing:
            return GroundedAnswerOutput(
                answer_text=(
                    missing_prompt
                    or "Insufficient verified information found to answer without guessing. Please provide verified details."
                ),
                cited_chunk_ids=[],
                needs_user_input=True,
                missing_info_prompt=missing_prompt,
                requires_confirmation=classification.requires_confirmation,
                confirmation_reason=classification.confirmation_reason,
                question_category=classification.category,
                approval_status="NEEDS_USER_INPUT",
                model_identifier="guardrail-missing-evidence-v1",
            )

        valid_chunk_ids = {c.chunk_id for c in retrieved_chunks}
        model_id = "grounded-extractive-fallback-v1"

        gemini_payload = None
        if use_gemini and self.gemini_api_key:
            try:
                gemini_payload = self._generate_with_gemini(
                    question_text=question_text,
                    job_context=job_context,
                    retrieved=retrieved_chunks,
                )
            except Exception:
                gemini_payload = None

        if gemini_payload is not None and gemini_payload.get("answer_text"):
            model_id = f"gemini:{self.gemini_model}"
            raw_cited = [
                str(cid)
                for cid in (gemini_payload.get("cited_chunk_ids") or [])
                if str(cid) in valid_chunk_ids
            ]
            cited_ids = raw_cited or [c.chunk_id for c in retrieved_chunks[:3]]
            needs_input = bool(gemini_payload.get("needs_user_input", False))
            missing_q = gemini_payload.get("missing_info_prompt")
            answer_text = str(gemini_payload["answer_text"]).strip()
        else:
            needs_input = False
            missing_q = None
            answer_text, cited_ids = self._extractive_grounded_answer(
                question_text=question_text,
                classification=classification,
                job_context=job_context,
                retrieved=retrieved_chunks,
            )

        # Subjective questions like "Why are you interested in this company?" lack company-specific intent unless verified
        if classification.category == "subjective" and not needs_input and not missing_q:
            missing_q = "Please review and personalize your specific motivation for this company before approval."

        if needs_input:
            status = "NEEDS_USER_INPUT"
        elif classification.requires_confirmation:
            status = "REQUIRES_CONFIRMATION"
        else:
            status = "PENDING_REVIEW"

        return GroundedAnswerOutput(
            answer_text=answer_text,
            cited_chunk_ids=cited_ids,
            needs_user_input=needs_input,
            missing_info_prompt=missing_q,
            requires_confirmation=classification.requires_confirmation,
            confirmation_reason=classification.confirmation_reason,
            question_category=classification.category,
            approval_status=status,
            model_identifier=model_id,
        )
