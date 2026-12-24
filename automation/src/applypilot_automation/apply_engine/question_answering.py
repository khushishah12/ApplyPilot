"""Bridges application form questions strictly to user-approved RAG answers (never invents)."""

import re

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = frozenset({"the", "and", "for", "with", "your", "you", "this", "that", "what", "are", "how", "have"})


def _tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS}


def find_approved_rag_answer(
    *,
    question_label: str,
    approved_rag_answers: dict[str, str],
) -> tuple[str | None, str | None]:
    """Match a form question ONLY against explicitly APPROVED RAG answers (`approval_status == 'APPROVED'`).

    Returns `(answer_text, matched_question_key)` or `(None, None)` when no verified approved match exists.
    """
    if not approved_rag_answers or not question_label.strip():
        return None, None

    norm_q = " ".join(question_label.lower().strip().split())
    for q_key, ans_text in approved_rag_answers.items():
        if " ".join(q_key.lower().strip().split()) == norm_q:
            return ans_text, q_key

    q_tokens = _tokens(question_label)
    if not q_tokens:
        return None, None

    best_score = 0.0
    best_pair: tuple[str, str] | None = None
    for q_key, ans_text in approved_rag_answers.items():
        k_tokens = _tokens(q_key)
        if not k_tokens:
            continue
        jaccard = len(q_tokens & k_tokens) / len(q_tokens | k_tokens)
        containment = len(q_tokens & k_tokens) / min(len(q_tokens), len(k_tokens))
        score = 0.5 * jaccard + 0.5 * containment
        if score > best_score:
            best_score = score
            best_pair = (ans_text, q_key)

    if best_pair is not None and best_score >= 0.45:
        return best_pair[0], best_pair[1]
    return None, None
