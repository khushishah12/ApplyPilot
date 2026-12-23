"""FastAPI endpoints for Phase 7 RAG Knowledge Base, Grounded QA, Source Inspection, and Answer Approvals."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.discovered_job import DiscoveredJob
from app.models.rag_assistant import GeneratedAnswer
from app.models.user import User
from app.schemas.rag_assistant import (
    AskQuestionRequest,
    GeneratedAnswerResponse,
    KnowledgeBaseStatusResponse,
    ReviewAnswerRequest,
)
from app.services.rag_service import (
    ask_application_question,
    get_knowledge_base_status,
    list_user_answers,
    rebuild_user_knowledge_base,
    review_generated_answer,
)
from app.services.storage import ResumeStorageBackend, get_resume_storage

router = APIRouter(prefix="/assistant", tags=["RAG Application Assistant"])


@router.get(
    "/knowledge-base",
    response_model=KnowledgeBaseStatusResponse,
    summary="Inspect current user's verified knowledge base and FAISS namespace status",
)
def read_knowledge_base_status(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> KnowledgeBaseStatusResponse:
    return get_knowledge_base_status(db, user=current_user)


@router.post(
    "/knowledge-base/rebuild",
    response_model=KnowledgeBaseStatusResponse,
    summary="Rebuild current user's isolated FAISS index from verified Neon records & R2 sources",
)
def trigger_knowledge_base_rebuild(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
) -> KnowledgeBaseStatusResponse:
    return rebuild_user_knowledge_base(db, user=current_user, storage=storage)


@router.post(
    "/ask",
    response_model=GeneratedAnswerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Answer an application question grounded strictly in verified user sources",
)
def ask_question(
    payload: AskQuestionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
) -> GeneratedAnswerResponse:
    job = None
    if payload.discovered_job_id is not None:
        job = db.scalar(select(DiscoveredJob).where(DiscoveredJob.id == payload.discovered_job_id))
        if job is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    return ask_application_question(
        db,
        user=current_user,
        question_text=payload.question_text,
        storage=storage,
        discovered_job=job,
        top_k=payload.top_k,
        use_gemini=payload.use_gemini,
    )


@router.get(
    "/answers",
    response_model=list[GeneratedAnswerResponse],
    summary="List generated answers, retrieved sources, edits, and approvals for current user",
)
def read_user_answers(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[GeneratedAnswerResponse]:
    return list_user_answers(db, user=current_user, limit=limit)


@router.patch(
    "/answers/{answer_id}",
    response_model=GeneratedAnswerResponse,
    summary="Edit, approve, or reject a generated application answer",
)
def update_and_review_answer(
    answer_id: UUID,
    payload: ReviewAnswerRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> GeneratedAnswerResponse:
    answer = db.scalar(
        select(GeneratedAnswer).where(
            GeneratedAnswer.id == answer_id,
            GeneratedAnswer.user_id == current_user.id,
        )
    )
    if answer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Answer not found.")

    try:
        return review_generated_answer(
            db,
            user=current_user,
            answer=answer,
            decision=payload.decision,
            edited_answer_text=payload.edited_answer_text,
            reviewer_note=payload.reviewer_note,
            confirmed_sensitive=payload.confirmed_sensitive,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
