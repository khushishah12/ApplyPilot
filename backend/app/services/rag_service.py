"""Phase 7 RAG service: verified user knowledge ingestion, R2 source keys, FAISS indexing, Gemini QA, and approvals."""

from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
import hashlib
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.certification import Certification
from app.models.discovered_job import DiscoveredJob
from app.models.education import Education
from app.models.experience import Experience
from app.models.preference import ApplicationPreference
from app.models.profile import UserProfile
from app.models.project import Project
from app.models.rag_assistant import (
    AnswerApproval,
    AnswerSource,
    ApplicationQuestion,
    GeneratedAnswer,
    KnowledgeChunk,
    KnowledgeDocument,
)
from app.models.resume import Resume
from app.models.skill import UserSkill
from app.models.user import User
from app.schemas.rag_assistant import (
    AnswerApprovalResponse,
    AnswerSourceResponse,
    GeneratedAnswerResponse,
    KnowledgeBaseStatusResponse,
    KnowledgeDocumentResponse,
)
from app.services.storage import ResumeStorageBackend, StorageError
from ml.rag.assistant import ApplicationRagAssistant
from ml.rag.vector_store import KnowledgeChunkInput, UserFaissVectorStore


@lru_cache(maxsize=1)
def get_rag_vector_store() -> UserFaissVectorStore:
    """Return cached FAISS vector store backed by local Sentence Transformer embeddings."""
    return UserFaissVectorStore()


def get_rag_assistant() -> ApplicationRagAssistant:
    """Build RAG QA assistant configured from runtime Settings (GEMINI_API_KEY, GEMINI_MODEL)."""
    settings = get_settings()
    return ApplicationRagAssistant(
        gemini_api_key=settings.GEMINI_API_KEY,
        gemini_model=settings.GEMINI_MODEL,
        min_similarity=settings.RAG_MIN_SIMILARITY_THRESHOLD,
    )


def _chunk_text(text: str, *, max_chars: int = 550, overlap: int = 100) -> list[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + max_chars)
        chunks.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _try_upload_knowledge_snapshot(
    storage: ResumeStorageBackend,
    *,
    user_id: UUID,
    doc_id: UUID,
    index_version: int,
    file_name: str,
    text_content: str,
) -> str | None:
    key = storage.build_knowledge_object_key(
        user_id=user_id,
        document_id=doc_id,
        version_number=index_version,
        file_name=file_name,
    )
    try:
        storage.upload_object(
            key=key,
            data=text_content.encode("utf-8"),
            content_type="text/plain; charset=utf-8",
        )
        return key
    except StorageError:
        return None


def _collect_verified_source_docs(db: Session, user: User) -> list[dict[str, Any]]:
    """Collect ONLY verified user records across profile, 3 resumes, education, projects, skills, experience, certs, achievements."""
    docs: list[dict[str, Any]] = []

    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    prefs = db.scalar(select(ApplicationPreference).where(ApplicationPreference.user_id == user.id))
    if profile is not None and profile.is_verified:
        profile_lines = [
            f"Candidate Name: {user.full_name}",
            f"Headline: {profile.headline}" if profile.headline else "",
            f"Location: {profile.location}" if profile.location else "",
            f"University / Degree: {' - '.join(p for p in (profile.university, profile.degree, profile.branch) if p)}"
            if any((profile.university, profile.degree, profile.branch))
            else "",
            f"Graduation Year: {profile.graduation_year}" if profile.graduation_year else "",
            f"CGPA: {profile.cgpa}" if profile.cgpa is not None else "",
            f"Years of Experience: {profile.years_of_experience}"
            if profile.years_of_experience is not None
            else "",
            f"Summary: {profile.summary}" if profile.summary else "",
            f"Work Authorization: {profile.work_authorization}; Requires Sponsorship: {profile.requires_sponsorship}"
            if profile.work_authorization is not None
            else "",
        ]
        if prefs is not None:
            if prefs.target_roles:
                profile_lines.append(f"Preferred Roles: {', '.join(prefs.target_roles)}")
            if prefs.min_salary is not None or prefs.expected_stipend is not None:
                profile_lines.append(
                    f"Verified Compensation Preference: min_salary={prefs.min_salary}, "
                    f"expected_stipend={prefs.expected_stipend} {prefs.salary_currency}"
                )
        body = "\n".join(line for line in profile_lines if line)
        if body.strip():
            docs.append(
                {
                    "source_type": "profile",
                    "source_ref_id": profile.id,
                    "title": f"Verified Profile — {user.full_name}",
                    "text": body,
                    "r2_key": None,
                    "metadata": {"verified": True},
                }
            )
        if profile.achievements:
            docs.append(
                {
                    "source_type": "achievement",
                    "source_ref_id": profile.id,
                    "title": "Verified Candidate Achievements",
                    "text": "Verified achievements:\n- " + "\n- ".join(profile.achievements),
                    "r2_key": None,
                    "metadata": {"count": len(profile.achievements)},
                }
            )

    # Verified Skills
    verified_skills = list(
        db.scalars(
            select(UserSkill).where(
                UserSkill.user_id == user.id,
                UserSkill.is_verified.is_(True),
            )
        )
    )
    if verified_skills:
        skill_lines = [
            f"{s.normalized_name} ({s.category}{f', {s.proficiency}' if s.proficiency else ''})"
            for s in verified_skills
        ]
        docs.append(
            {
                "source_type": "skill",
                "source_ref_id": verified_skills[0].id,
                "title": "Verified Technical Skills",
                "text": "Verified technical skills and tools: " + ", ".join(skill_lines),
                "r2_key": None,
                "metadata": {"skill_count": len(verified_skills)},
            }
        )

    # Verified Education
    for edu in db.scalars(
        select(Education).where(Education.user_id == user.id, Education.is_verified.is_(True))
    ):
        edu_text = (
            f"Institution: {edu.institution}. "
            f"Degree: {edu.degree or 'N/A'}, Branch: {edu.branch or 'N/A'}. "
            f"Graduation Year: {edu.graduation_year or 'N/A'}. "
            f"CGPA: {edu.cgpa if edu.cgpa is not None else 'N/A'}. "
            f"{edu.description or ''}"
        ).strip()
        docs.append(
            {
                "source_type": "education",
                "source_ref_id": edu.id,
                "title": f"Verified Education — {edu.institution}",
                "text": edu_text,
                "r2_key": None,
                "metadata": {"graduation_year": edu.graduation_year},
            }
        )

    # Verified Projects
    for proj in db.scalars(
        select(Project).where(Project.user_id == user.id, Project.is_verified.is_(True))
    ):
        proj_parts = [
            f"Project: {proj.title}",
            f"Role: {proj.role}" if proj.role else "",
            f"Tech Stack: {', '.join(proj.tech_stack)}" if proj.tech_stack else "",
            f"Description: {proj.description}" if proj.description else "",
            f"Highlights: {'; '.join(proj.highlights)}" if proj.highlights else "",
        ]
        docs.append(
            {
                "source_type": "project",
                "source_ref_id": proj.id,
                "title": f"Verified Project — {proj.title}",
                "text": ". ".join(p for p in proj_parts if p),
                "r2_key": None,
                "metadata": {"tech_stack": proj.tech_stack},
            }
        )

    # Verified Experience & Internships
    for exp in db.scalars(
        select(Experience).where(Experience.user_id == user.id, Experience.is_verified.is_(True))
    ):
        kind = "Internship" if exp.is_internship or exp.experience_type == "internship" else "Work Experience"
        exp_parts = [
            f"{kind}: {exp.title} at {exp.company}",
            f"Period: {exp.start_date or '?'} to {'Present' if exp.is_current else (exp.end_date or '?')}",
            f"Location: {exp.location}" if exp.location else "",
            f"Details: {exp.description}" if exp.description else "",
            f"Achievements: {'; '.join(exp.achievements)}" if exp.achievements else "",
        ]
        docs.append(
            {
                "source_type": "experience",
                "source_ref_id": exp.id,
                "title": f"Verified {kind} — {exp.title} at {exp.company}",
                "text": ". ".join(p for p in exp_parts if p),
                "r2_key": None,
                "metadata": {"is_internship": exp.is_internship, "company": exp.company},
            }
        )

    # Verified Certifications
    for cert in db.scalars(
        select(Certification).where(
            Certification.user_id == user.id,
            Certification.is_verified.is_(True),
        )
    ):
        cert_text = (
            f"Certification: {cert.name}"
            f"{f' issued by {cert.issuer}' if cert.issuer else ''}"
            f"{f' ({cert.issue_date})' if cert.issue_date else ''}."
        )
        docs.append(
            {
                "source_type": "certification",
                "source_ref_id": cert.id,
                "title": f"Verified Certification — {cert.name}",
                "text": cert_text,
                "r2_key": None,
                "metadata": {"issuer": cert.issuer},
            }
        )

    # Active Resumes ONLY when extracted_data.review_status == "verified"
    for res in db.scalars(
        select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True))
    ):
        ext = res.extracted_data
        if ext is None or ext.review_status != "verified":
            continue
        raw_text = (ext.raw_text or "").strip()
        if not raw_text:
            ext_json = ext.extracted_json or {}
            raw_text = json_summary_from_extracted(res.title, ext_json)
        if raw_text:
            docs.append(
                {
                    "source_type": "resume",
                    "source_ref_id": res.id,
                    "title": f"Verified Resume Slot {res.slot_number} — {res.title}",
                    "text": raw_text,
                    "r2_key": res.r2_object_key,
                    "metadata": {"slot_number": res.slot_number, "file_name": res.file_name},
                }
            )

    return docs


def json_summary_from_extracted(title: str, ext_json: dict[str, Any]) -> str:
    parts = [f"Resume Title: {title}"]
    for section in ("skills", "education", "projects", "experience", "certifications", "achievements"):
        val = ext_json.get(section)
        if val:
            parts.append(f"{section.title()}: {val}")
    return "\n".join(parts)


def rebuild_user_knowledge_base(
    db: Session,
    *,
    user: User,
    storage: ResumeStorageBackend,
    vector_store: UserFaissVectorStore | None = None,
) -> KnowledgeBaseStatusResponse:
    """Build or refresh verified KB documents, R2 references, and a versioned user FAISS index."""
    store = vector_store or get_rag_vector_store()
    namespace = UserFaissVectorStore.namespace_for_user(str(user.id))

    existing_docs = list(
        db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.user_id == user.id))
    )
    next_version = max((d.index_version for d in existing_docs), default=0) + 1

    # Clear prior document/chunk records for this user cleanly before writing new index version
    for old_doc in existing_docs:
        db.delete(old_doc)
    db.flush()

    source_specs = _collect_verified_source_docs(db, user)
    chunk_inputs: list[KnowledgeChunkInput] = []
    created_docs: list[KnowledgeDocument] = []
    pending_chunks: list[tuple[KnowledgeDocument, int, str, dict[str, Any], UUID]] = []

    for spec in source_specs:
        doc_id = uuid4()
        raw_text = str(spec["text"]).strip()
        sha = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        r2_key = spec.get("r2_key") or _try_upload_knowledge_snapshot(
            storage,
            user_id=user.id,
            doc_id=doc_id,
            index_version=next_version,
            file_name=f"{spec['source_type']}_{doc_id}.txt",
            text_content=raw_text,
        )
        pieces = _chunk_text(raw_text)
        doc_row = KnowledgeDocument(
            id=doc_id,
            user_id=user.id,
            namespace=namespace,
            source_type=str(spec["source_type"]),
            source_ref_id=spec.get("source_ref_id"),
            title=str(spec["title"]),
            r2_object_key=r2_key,
            content_sha256=sha,
            is_verified=True,
            index_version=next_version,
            chunk_count=len(pieces),
            doc_metadata=dict(spec.get("metadata") or {}),
        )
        db.add(doc_row)
        created_docs.append(doc_row)

        for idx, piece in enumerate(pieces):
            chunk_id = uuid4()
            pending_chunks.append((doc_row, idx, piece, dict(spec.get("metadata") or {}), chunk_id))
            chunk_inputs.append(
                KnowledgeChunkInput(
                    chunk_id=str(chunk_id),
                    document_id=str(doc_id),
                    source_type=doc_row.source_type,
                    source_ref_id=str(doc_row.source_ref_id) if doc_row.source_ref_id else None,
                    title=doc_row.title,
                    content=piece,
                    metadata=dict(spec.get("metadata") or {}),
                )
            )

    build_res = store.build_user_index(
        user_id=str(user.id),
        index_version=next_version,
        chunks=chunk_inputs,
    )

    for doc_row, idx, piece, meta, chunk_id in pending_chunks:
        ch_row = KnowledgeChunk(
            id=chunk_id,
            user_id=user.id,
            document_id=doc_row.id,
            namespace=namespace,
            chunk_index=idx,
            faiss_vector_id=build_res.faiss_vector_ids[str(chunk_id)],
            index_version=next_version,
            faiss_artifact_uri=build_res.index_file_path,
            embedding_model=build_res.embedding_model,
            content=piece,
            token_count=len(piece.split()),
            chunk_metadata=meta,
        )
        db.add(ch_row)

    db.commit()
    for doc_row in created_docs:
        db.refresh(doc_row)

    return KnowledgeBaseStatusResponse(
        namespace=namespace,
        active_index_version=next_version,
        total_documents=len(created_docs),
        total_chunks=len(pending_chunks),
        faiss_artifact_uri=build_res.index_file_path,
        embedding_model=build_res.embedding_model,
        documents=[KnowledgeDocumentResponse.model_validate(d) for d in created_docs],
    )


def get_knowledge_base_status(db: Session, *, user: User) -> KnowledgeBaseStatusResponse:
    namespace = UserFaissVectorStore.namespace_for_user(str(user.id))
    docs = list(
        db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.user_id == user.id))
    )
    chunks = list(db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.user_id == user.id)))
    active_ver = max((d.index_version for d in docs), default=0)
    artifact_uri = chunks[0].faiss_artifact_uri if chunks else None
    emb_model = chunks[0].embedding_model if chunks else None
    return KnowledgeBaseStatusResponse(
        namespace=namespace,
        active_index_version=active_ver,
        total_documents=len(docs),
        total_chunks=len(chunks),
        faiss_artifact_uri=artifact_uri,
        embedding_model=emb_model,
        documents=[KnowledgeDocumentResponse.model_validate(d) for d in docs],
    )


def _format_answer_response(
    answer: GeneratedAnswer,
    question: ApplicationQuestion,
) -> GeneratedAnswerResponse:
    return GeneratedAnswerResponse(
        id=answer.id,
        question_id=question.id,
        discovered_job_id=answer.discovered_job_id,
        question_text=question.question_text,
        question_category=question.question_category,
        namespace=answer.namespace,
        answer_text=answer.answer_text,
        edited_answer_text=answer.edited_answer_text,
        final_answer_text=answer.edited_answer_text or answer.answer_text,
        approval_status=answer.approval_status,
        needs_user_input=answer.needs_user_input,
        missing_info_prompt=answer.missing_info_prompt,
        requires_confirmation=answer.requires_confirmation,
        confirmation_reason=answer.confirmation_reason,
        model_identifier=answer.model_identifier,
        generation_timestamp=answer.generation_timestamp,
        user_edited_at=answer.user_edited_at,
        sources=[AnswerSourceResponse.model_validate(s) for s in (answer.sources or [])],
        approvals=[AnswerApprovalResponse.model_validate(a) for a in (answer.approvals or [])],
    )


def ask_application_question(
    db: Session,
    *,
    user: User,
    question_text: str,
    storage: ResumeStorageBackend,
    discovered_job: DiscoveredJob | None = None,
    top_k: int = 5,
    use_gemini: bool = True,
    vector_store: UserFaissVectorStore | None = None,
    assistant: ApplicationRagAssistant | None = None,
) -> GeneratedAnswerResponse:
    """Retrieve verified user chunks from isolated FAISS namespace and generate a grounded answer."""
    store = vector_store or get_rag_vector_store()
    rag = assistant or get_rag_assistant()
    namespace = UserFaissVectorStore.namespace_for_user(str(user.id))

    kb_status = get_knowledge_base_status(db, user=user)
    if kb_status.active_index_version == 0:
        kb_status = rebuild_user_knowledge_base(db, user=user, storage=storage, vector_store=store)

    retrieved = []
    if kb_status.active_index_version > 0 and kb_status.total_chunks > 0:
        retrieved = store.search_user_namespace(
            user_id=str(user.id),
            index_version=kb_status.active_index_version,
            query=question_text,
            top_k=top_k,
        )

    job_context = None
    if discovered_job is not None:
        job_context = f"{discovered_job.title} at {discovered_job.company_name}"

    qa_out = rag.answer_question(
        question_text=question_text,
        retrieved_chunks=retrieved,
        job_context=job_context,
        use_gemini=use_gemini,
    )

    now = datetime.now(UTC)
    q_row = ApplicationQuestion(
        id=uuid4(),
        user_id=user.id,
        discovered_job_id=discovered_job.id if discovered_job else None,
        question_text=question_text.strip(),
        question_category=qa_out.question_category,
        requires_confirmation=qa_out.requires_confirmation,
        confirmation_reason=qa_out.confirmation_reason,
    )
    db.add(q_row)
    db.flush()

    ans_row = GeneratedAnswer(
        id=uuid4(),
        user_id=user.id,
        question_id=q_row.id,
        discovered_job_id=discovered_job.id if discovered_job else None,
        namespace=namespace,
        answer_text=qa_out.answer_text,
        edited_answer_text=None,
        approval_status=qa_out.approval_status,
        needs_user_input=qa_out.needs_user_input,
        missing_info_prompt=qa_out.missing_info_prompt,
        requires_confirmation=qa_out.requires_confirmation,
        confirmation_reason=qa_out.confirmation_reason,
        model_identifier=qa_out.model_identifier,
        generation_timestamp=now,
    )
    db.add(ans_row)
    db.flush()

    cited_set = set(qa_out.cited_chunk_ids)
    # Persist retrieved sources (prioritizing cited chunks when present)
    persisted_sources: list[AnswerSource] = []
    chunks_to_link = [c for c in retrieved if (not cited_set or c.chunk_id in cited_set)]
    if not chunks_to_link and retrieved and not qa_out.needs_user_input:
        chunks_to_link = list(retrieved[:3])

    for rank_idx, chunk in enumerate(chunks_to_link, start=1):
        src_row = AnswerSource(
            id=uuid4(),
            user_id=user.id,
            generated_answer_id=ans_row.id,
            knowledge_document_id=UUID(chunk.document_id),
            knowledge_chunk_id=UUID(chunk.chunk_id),
            source_type=chunk.source_type,
            source_title=chunk.title,
            source_snippet=chunk.content,
            similarity_score=Decimal(str(chunk.similarity_score)),
            rank_order=rank_idx,
        )
        db.add(src_row)
        persisted_sources.append(src_row)

    db.commit()
    db.refresh(ans_row)
    ans_row.sources = persisted_sources
    ans_row.approvals = []
    return _format_answer_response(ans_row, q_row)


def list_user_answers(db: Session, *, user: User, limit: int = 50) -> list[GeneratedAnswerResponse]:
    """Return user's own generated answers with question text, sources, and approvals."""
    answers = list(
        db.scalars(
            select(GeneratedAnswer)
            .where(GeneratedAnswer.user_id == user.id)
            .order_by(GeneratedAnswer.generation_timestamp.desc())
            .limit(limit)
        )
    )
    questions = {
        q.id: q
        for q in db.scalars(
            select(ApplicationQuestion).where(ApplicationQuestion.user_id == user.id)
        )
    }
    output: list[GeneratedAnswerResponse] = []
    for ans in answers:
        q = questions.get(ans.question_id)
        if q is not None:
            output.append(_format_answer_response(ans, q))
    return output


def review_generated_answer(
    db: Session,
    *,
    user: User,
    answer: GeneratedAnswer,
    decision: str,
    edited_answer_text: str | None = None,
    reviewer_note: str | None = None,
    confirmed_sensitive: bool = False,
) -> GeneratedAnswerResponse:
    """Record user edit / approval / rejection while enforcing confirmation on sensitive questions."""
    if decision == "APPROVED" and answer.requires_confirmation and not confirmed_sensitive:
        raise ValueError(
            "Sensitive, legal, demographic, salary, sponsorship, or subjective answers require "
            "explicit user confirmation (confirmed_sensitive=true) before approval."
        )

    now = datetime.now(UTC)
    if edited_answer_text is not None and edited_answer_text.strip():
        answer.edited_answer_text = edited_answer_text.strip()
        answer.user_edited_at = now

    if decision == "APPROVED":
        answer.approval_status = "APPROVED"
    elif decision == "REJECTED":
        answer.approval_status = "REJECTED"
    elif decision == "EDITED":
        answer.approval_status = (
            "REQUIRES_CONFIRMATION" if answer.requires_confirmation else "PENDING_REVIEW"
        )

    db.add(answer)
    approval_row = AnswerApproval(
        id=uuid4(),
        user_id=user.id,
        generated_answer_id=answer.id,
        decision=decision,
        edited_text=answer.edited_answer_text,
        reviewer_note=reviewer_note,
        confirmed_sensitive=confirmed_sensitive,
        decided_at=now,
    )
    db.add(approval_row)
    db.commit()
    db.refresh(answer)

    question = db.scalar(
        select(ApplicationQuestion).where(
            ApplicationQuestion.id == answer.question_id,
            ApplicationQuestion.user_id == user.id,
        )
    )
    assert question is not None
    return _format_answer_response(answer, question)
