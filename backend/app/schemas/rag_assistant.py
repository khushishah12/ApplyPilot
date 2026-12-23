"""Pydantic schemas for Phase 7 RAG Knowledge Base, Question Answering, Sources, and Approvals."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    namespace: str
    source_type: str
    source_ref_id: UUID | None
    title: str
    r2_object_key: str | None
    content_sha256: str
    is_verified: bool
    index_version: int
    chunk_count: int
    created_at: datetime


class KnowledgeBaseStatusResponse(BaseModel):
    namespace: str
    active_index_version: int
    total_documents: int
    total_chunks: int
    faiss_artifact_uri: str | None
    embedding_model: str | None
    documents: list[KnowledgeDocumentResponse]


class AskQuestionRequest(BaseModel):
    question_text: str = Field(min_length=3, max_length=2000)
    discovered_job_id: UUID | None = None
    top_k: int = Field(default=5, ge=1, le=10)
    use_gemini: bool = True


class AnswerSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    knowledge_document_id: UUID | None
    knowledge_chunk_id: UUID | None
    source_type: str
    source_title: str
    source_snippet: str
    similarity_score: float
    rank_order: int


class AnswerApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    decision: str
    edited_text: str | None
    reviewer_note: str | None
    confirmed_sensitive: bool
    decided_at: datetime


class GeneratedAnswerResponse(BaseModel):
    id: UUID
    question_id: UUID
    discovered_job_id: UUID | None
    question_text: str
    question_category: str
    namespace: str
    answer_text: str
    edited_answer_text: str | None
    final_answer_text: str
    approval_status: str
    needs_user_input: bool
    missing_info_prompt: str | None
    requires_confirmation: bool
    confirmation_reason: str | None
    model_identifier: str
    generation_timestamp: datetime
    user_edited_at: datetime | None
    sources: list[AnswerSourceResponse]
    approvals: list[AnswerApprovalResponse]


class ReviewAnswerRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED", "EDITED"]
    edited_answer_text: str | None = Field(default=None, max_length=10000)
    reviewer_note: str | None = Field(default=None, max_length=2000)
    confirmed_sensitive: bool = False
