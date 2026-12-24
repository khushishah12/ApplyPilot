"""Shared test fixtures for ApplyPilot Phase 1 & Phase 2 backend tests."""

from collections.abc import Generator
from datetime import UTC, datetime
import os
import threading
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql.elements import BinaryExpression, BooleanClauseList

if os.getenv("RUN_LIVE_NEON_TESTS") != "1":
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+psycopg://test_user:test_pass@ep-test-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require",
    )
    os.environ.setdefault(
        "DATABASE_URL_DIRECT",
        "postgresql+psycopg://test_user:test_pass@ep-test.us-east-2.aws.neon.tech/neondb?sslmode=require",
    )
    os.environ.setdefault(
        "JWT_SECRET_KEY",
        "test-only-jwt-secret-key-at-least-64-characters-long-0123456789abcdef",
    )
    os.environ.setdefault("ENVIRONMENT", "test")

from app.core.config import get_settings
from app.core.database import get_db
from app.main import create_app
from app.models.application import Application
from app.models.application_automation import (
    ApplicationAuditLog,
    ApplicationRun,
    ApplicationScreenshot,
)
from app.models.certification import Certification
from app.models.discovered_job import DiscoveredJob
from app.models.education import Education
from app.models.experience import Experience
from app.models.extracted_resume_data import ExtractedResumeData
from app.models.job_extraction_result import JobExtractionResult
from app.models.job_qualification import JobQualification
from app.models.job_requirement import JobRequirement
from app.models.job_responsibility import JobResponsibility
from app.models.job_scan_run import JobScanRun
from app.models.job_skill import JobSkill
from app.models.job_source import JobSource
from app.models.job_source_record import JobSourceRecord
from app.models.job_status_history import JobStatusHistory
from app.models.ml_models import (
    MLEvaluationSummary,
    MLModel,
    MLModelFeedback,
    MLModelVersion,
    MLTrainingRun,
    ResumeJobMatchScore,
)
from app.models.ml_recommendation import (
    EligibilityResult,
    JobSuitabilityPrediction,
    ModelVersion,
    RecommendationFeedback,
    ResumeJobScore,
    ResumeRecommendation,
)
from app.models.phase9_models import (
    NotificationLog,
    OAuthConnection,
    SystemMonitoringEvent,
    WorkerHeartbeat,
)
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
from app.models.resume_version import ResumeVersion
from app.models.skill import UserSkill
from app.models.skill_taxonomy import SkillTaxonomyEntry
from app.models.user import User
from app.models.user_job_match import UserJobMatch
from app.services.storage import sanitize_filename, get_resume_storage


class FakeResumeStorage:
    """In-memory Cloudflare R2 substitute for isolated API & concurrency tests."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self._lock = threading.Lock()

    def build_object_key(
        self,
        *,
        user_id: UUID,
        resume_id: UUID,
        version_number: int,
        file_name: str,
    ) -> str:
        safe = sanitize_filename(file_name)
        return f"users/{user_id}/resumes/{resume_id}/v{version_number}/{safe}"

    def build_knowledge_object_key(
        self,
        *,
        user_id: UUID,
        document_id: UUID,
        version_number: int,
        file_name: str,
    ) -> str:
        safe = sanitize_filename(file_name)
        return f"users/{user_id}/knowledge/{document_id}/v{version_number}/{safe}"

    def build_screenshot_object_key(
        self,
        *,
        user_id: UUID,
        run_id: UUID,
        stage: str,
    ) -> str:
        safe_stage = sanitize_filename(stage)
        return f"users/{user_id}/screenshots/{run_id}/{safe_stage}.png"

    def upload_object(self, *, key: str, data: bytes, content_type: str) -> None:
        with self._lock:
            self.objects[key] = (data, content_type)

    def download_object(self, *, key: str) -> bytes:
        with self._lock:
            item = self.objects.get(key)
            if item is None:
                from app.services.storage import StorageError
                raise StorageError(f"Object not found in fake R2: {key}")
            return item[0]

    def delete_object(self, *, key: str) -> None:
        with self._lock:
            self.objects.pop(key, None)

    def generate_presigned_download_url(
        self,
        *,
        key: str,
        file_name: str,
        expires_in: int = 300,
    ) -> str:
        return f"https://fake-r2.example.com/{key}?expires={expires_in}&file={sanitize_filename(file_name)}"


class InMemorySession:
    """Thread-safe in-memory ORM emulator supporting Phase 1 & Phase 2 routes."""

    def __init__(
        self,
        store: dict[type[Any], list[Any]],
        data_lock: threading.Lock,
        row_semaphore: threading.Semaphore,
    ) -> None:
        self.store = store
        self._data_lock = data_lock
        self._row_semaphore = row_semaphore
        self._pending: list[Any] = []
        self._to_delete: list[Any] = []
        self._holds_user_lock = False

    def add(self, instance: Any) -> None:
        if instance not in self._pending:
            self._pending.append(instance)

    def delete(self, instance: Any) -> None:
        if instance not in self._to_delete:
            self._to_delete.append(instance)

    def _ensure_defaults(self, obj: Any) -> None:
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        obj.updated_at = now

        if isinstance(obj, User):
            obj.is_active = True if obj.is_active is None else obj.is_active
            obj.is_verified = False if obj.is_verified is None else obj.is_verified
            obj.full_name = "" if obj.full_name is None else obj.full_name
        elif isinstance(obj, UserProfile):
            obj.skills = [] if obj.skills is None else obj.skills
            obj.achievements = [] if obj.achievements is None else obj.achievements
            obj.requires_sponsorship = bool(obj.requires_sponsorship)
            obj.is_verified = bool(obj.is_verified)
        elif isinstance(obj, ApplicationPreference):
            obj.target_roles = [] if obj.target_roles is None else obj.target_roles
            obj.preferred_locations = [] if obj.preferred_locations is None else obj.preferred_locations
            obj.remote_preference = obj.remote_preference or "hybrid"
            obj.employment_types = ["full_time"] if obj.employment_types is None else obj.employment_types
            obj.salary_currency = obj.salary_currency or "USD"
            obj.experience_levels = [] if obj.experience_levels is None else obj.experience_levels
            obj.excluded_companies = [] if obj.excluded_companies is None else obj.excluded_companies
            obj.auto_apply_enabled = bool(obj.auto_apply_enabled)
            obj.daily_application_limit = 10 if obj.daily_application_limit is None else obj.daily_application_limit
            obj.match_threshold = 75 if obj.match_threshold is None else obj.match_threshold
        elif isinstance(obj, Resume):
            obj.is_active = True if obj.is_active is None else obj.is_active
            obj.is_primary = bool(obj.is_primary)
            obj.current_version = 1 if obj.current_version is None else obj.current_version
            obj.parse_status = obj.parse_status or "pending"
            if getattr(obj, "versions", None) is None:
                obj.versions = []
        elif isinstance(obj, ExtractedResumeData):
            obj.extracted_json = {} if obj.extracted_json is None else obj.extracted_json
            obj.review_status = obj.review_status or "pending_review"
            obj.extraction_status = obj.extraction_status or "pending"
        elif isinstance(obj, UserSkill):
            obj.source = obj.source or "manual"
            obj.is_verified = bool(obj.is_verified)
        elif isinstance(obj, (Education, Project, Experience, Certification)):
            obj.source = obj.source or "manual"
            obj.is_verified = bool(obj.is_verified)
            if isinstance(obj, Project):
                obj.tech_stack = [] if obj.tech_stack is None else obj.tech_stack
                obj.highlights = [] if obj.highlights is None else obj.highlights
            if isinstance(obj, Experience):
                obj.achievements = [] if obj.achievements is None else obj.achievements
                obj.is_internship = bool(obj.is_internship)
                obj.is_current = bool(obj.is_current)
        elif isinstance(obj, JobSource):
            obj.is_enabled = True if obj.is_enabled is None else obj.is_enabled
            obj.respect_robots_txt = True if obj.respect_robots_txt is None else obj.respect_robots_txt
            obj.rate_limit_rpm = obj.rate_limit_rpm or 30
            obj.scan_frequency_minutes = obj.scan_frequency_minutes or 1440
            obj.health_status = obj.health_status or "healthy"
            obj.consecutive_failures = 0 if obj.consecutive_failures is None else obj.consecutive_failures
            obj.config_json = {} if obj.config_json is None else obj.config_json
        elif isinstance(obj, DiscoveredJob):
            obj.required_skills = [] if obj.required_skills is None else obj.required_skills
            obj.preferred_skills = [] if obj.preferred_skills is None else obj.preferred_skills
            obj.education_requirements = [] if obj.education_requirements is None else obj.education_requirements
            obj.status = obj.status or "DISCOVERED"
            obj.work_mode = obj.work_mode or "unknown"
            obj.employment_type = obj.employment_type or "full_time"
            obj.first_discovered_at = obj.first_discovered_at or now
            obj.last_seen_at = obj.last_seen_at or now
            if getattr(obj, "source_records", None) is None:
                obj.source_records = []
            if getattr(obj, "status_history", None) is None:
                obj.status_history = []
        elif isinstance(obj, JobSourceRecord):
            obj.last_seen_at = obj.last_seen_at or now
            obj.is_present_in_last_scan = True if obj.is_present_in_last_scan is None else obj.is_present_in_last_scan
        elif isinstance(obj, JobScanRun):
            obj.trigger_type = obj.trigger_type or "scheduled"
            obj.status = obj.status or "running"
            obj.jobs_fetched = obj.jobs_fetched or 0
            obj.jobs_created = obj.jobs_created or 0
            obj.jobs_updated = obj.jobs_updated or 0
            obj.jobs_deduplicated = obj.jobs_deduplicated or 0
            obj.jobs_expired_or_closed = obj.jobs_expired_or_closed or 0
            obj.started_at = obj.started_at or now
        elif isinstance(obj, JobStatusHistory):
            obj.changed_at = obj.changed_at or now
        elif isinstance(obj, UserJobMatch):
            obj.matched_criteria = {} if obj.matched_criteria is None else obj.matched_criteria
            obj.is_saved = bool(obj.is_saved)
            obj.is_dismissed = bool(obj.is_dismissed)
        elif isinstance(obj, SkillTaxonomyEntry):
            obj.aliases = [] if obj.aliases is None else obj.aliases
            obj.is_active = True if obj.is_active is None else obj.is_active
        elif isinstance(obj, JobExtractionResult):
            obj.is_latest = True if obj.is_latest is None else obj.is_latest
            obj.processed_at = obj.processed_at or now
            obj.structured_payload = {} if obj.structured_payload is None else obj.structured_payload
            if getattr(obj, "skills", None) is None:
                obj.skills = []
            if getattr(obj, "responsibilities", None) is None:
                obj.responsibilities = []
            if getattr(obj, "qualifications", None) is None:
                obj.qualifications = []
        elif isinstance(obj, JobRequirement):
            obj.degree_requirements = [] if obj.degree_requirements is None else obj.degree_requirements
            obj.location_restrictions = [] if obj.location_restrictions is None else obj.location_restrictions
            obj.hard_requirements = [] if obj.hard_requirements is None else obj.hard_requirements
            obj.preferred_summary = [] if obj.preferred_summary is None else obj.preferred_summary
            obj.processed_at = obj.processed_at or now
        elif isinstance(obj, MLModel):
            if getattr(obj, "versions", None) is None:
                obj.versions = []
        elif isinstance(obj, MLModelVersion):
            obj.is_active = bool(obj.is_active)
            obj.metrics_summary = {} if obj.metrics_summary is None else obj.metrics_summary
        elif isinstance(obj, MLTrainingRun):
            obj.hyperparameters = {} if obj.hyperparameters is None else obj.hyperparameters
            obj.started_at = obj.started_at or now
        elif isinstance(obj, ResumeJobMatchScore):
            obj.computed_at = obj.computed_at or now

    def _sync_resume_relations(self, resume: Resume) -> None:
        versions = [
            v for v in self.store[ResumeVersion] if v.resume_id == resume.id
        ]
        versions.sort(key=lambda v: v.version_number, reverse=True)
        resume.versions = versions
        resume.extracted_data = next(
            (e for e in self.store[ExtractedResumeData] if e.resume_id == resume.id),
            None,
        )

    def _sync_job_relations(self, job: DiscoveredJob) -> None:
        job.source_records = [
            r for r in self.store[JobSourceRecord] if r.discovered_job_id == job.id
        ]
        history = [
            h for h in self.store[JobStatusHistory] if h.discovered_job_id == job.id
        ]
        history.sort(key=lambda h: h.changed_at, reverse=True)
        job.status_history = history
        extractions = [
            e for e in self.store[JobExtractionResult] if e.discovered_job_id == job.id
        ]
        extractions.sort(key=lambda e: e.processed_at, reverse=True)
        job.extraction_results = extractions

    def _sync_extraction_relations(self, ext: JobExtractionResult) -> None:
        ext.requirements = next(
            (r for r in self.store[JobRequirement] if r.extraction_result_id == ext.id),
            None,
        )
        ext.skills = [s for s in self.store[JobSkill] if s.extraction_result_id == ext.id]
        resps = [r for r in self.store[JobResponsibility] if r.extraction_result_id == ext.id]
        resps.sort(key=lambda r: r.order_index)
        ext.responsibilities = resps
        quals = [q for q in self.store[JobQualification] if q.extraction_result_id == ext.id]
        quals.sort(key=lambda q: q.order_index)
        ext.qualifications = quals

    def _sync_ml_model_relations(self, model: MLModel) -> None:
        model.versions = [v for v in self.store[MLModelVersion] if v.model_id == model.id]

    def _sync_generated_answer_relations(self, ans: GeneratedAnswer) -> None:
        sources = [s for s in self.store[AnswerSource] if s.generated_answer_id == ans.id]
        sources.sort(key=lambda s: s.rank_order)
        ans.sources = sources
        approvals = [a for a in self.store[AnswerApproval] if a.generated_answer_id == ans.id]
        approvals.sort(key=lambda a: a.decided_at, reverse=True)
        ans.approvals = approvals

    def _sync_application_run_relations(self, run: ApplicationRun) -> None:
        shots = [s for s in self.store[ApplicationScreenshot] if s.application_run_id == run.id]
        shots.sort(key=lambda s: s.captured_at)
        run.screenshots = shots
        logs = [l for l in self.store[ApplicationAuditLog] if l.application_run_id == run.id]
        logs.sort(key=lambda l: l.logged_at)
        run.audit_logs = logs

    def flush(self) -> None:
        with self._data_lock:
            for obj in list(self._to_delete):
                model_cls = type(obj)
                if obj in self.store.get(model_cls, []):
                    self.store[model_cls].remove(obj)
                if isinstance(obj, KnowledgeDocument):
                    self.store[KnowledgeChunk] = [
                        c for c in self.store[KnowledgeChunk] if c.document_id != obj.id
                    ]
            for obj in list(self._pending):
                self._ensure_defaults(obj)
                if isinstance(
                    obj,
                    (
                        DiscoveredJob,
                        JobSourceRecord,
                        JobStatusHistory,
                        JobExtractionResult,
                        JobRequirement,
                        MLModel,
                        MLModelVersion,
                        MLTrainingRun,
                        ModelVersion,
                        EligibilityResult,
                        KnowledgeDocument,
                        KnowledgeChunk,
                        ApplicationQuestion,
                        GeneratedAnswer,
                        AnswerSource,
                        AnswerApproval,
                        Application,
                        ApplicationRun,
                        ApplicationScreenshot,
                        ApplicationAuditLog,
                        OAuthConnection,
                        NotificationLog,
                        SystemMonitoringEvent,
                        WorkerHeartbeat,
                    ),
                ):
                    cls = type(obj)
                    if obj not in self.store[cls]:
                        self.store[cls].append(obj)

    def commit(self) -> None:
        with self._data_lock:
            # Process deletions first
            for obj in list(self._to_delete):
                model_cls = type(obj)
                if obj in self.store.get(model_cls, []):
                    self.store[model_cls].remove(obj)
                if isinstance(obj, Resume):
                    self.store[ResumeVersion] = [
                        v for v in self.store[ResumeVersion] if v.resume_id != obj.id
                    ]
                    self.store[ExtractedResumeData] = [
                        e for e in self.store[ExtractedResumeData] if e.resume_id != obj.id
                    ]
            self._to_delete.clear()

            for obj in list(self._pending):
                self._ensure_defaults(obj)
                if isinstance(obj, User):
                    for existing in self.store[User]:
                        if existing is not obj and existing.email == obj.email:
                            raise IntegrityError("duplicate email", {}, Exception("unique"))
                    if obj not in self.store[User]:
                        self.store[User].append(obj)
                    if obj.profile is not None:
                        obj.profile.user_id = obj.id
                        self._ensure_defaults(obj.profile)
                        if obj.profile not in self.store[UserProfile]:
                            self.store[UserProfile].append(obj.profile)
                    if obj.preferences is not None:
                        obj.preferences.user_id = obj.id
                        self._ensure_defaults(obj.preferences)
                        if obj.preferences not in self.store[ApplicationPreference]:
                            self.store[ApplicationPreference].append(obj.preferences)
                elif isinstance(obj, Resume):
                    if obj.is_active:
                        for existing in self.store[Resume]:
                            if (
                                existing is not obj
                                and existing.is_active
                                and existing.user_id == obj.user_id
                                and existing.slot_number == obj.slot_number
                            ):
                                raise IntegrityError("duplicate active slot", {}, Exception("unique"))
                    if obj not in self.store[Resume]:
                        self.store[Resume].append(obj)
                elif isinstance(obj, UserSkill):
                    for existing in self.store[UserSkill]:
                        if (
                            existing is not obj
                            and existing.user_id == obj.user_id
                            and existing.normalized_name == obj.normalized_name
                        ):
                            raise IntegrityError("duplicate normalized skill", {}, Exception("unique"))
                    if obj not in self.store[UserSkill]:
                        self.store[UserSkill].append(obj)
                else:
                    model_cls = type(obj)
                    if obj not in self.store[model_cls]:
                        self.store[model_cls].append(obj)

            for r in self.store[Resume]:
                self._sync_resume_relations(r)
            for j in self.store[DiscoveredJob]:
                self._sync_job_relations(j)
            for ext in self.store[JobExtractionResult]:
                self._sync_extraction_relations(ext)
            for mlm in self.store[MLModel]:
                self._sync_ml_model_relations(mlm)
            for ans in self.store[GeneratedAnswer]:
                self._sync_generated_answer_relations(ans)
            for run in self.store[ApplicationRun]:
                self._sync_application_run_relations(run)

            self._pending.clear()

        if self._holds_user_lock:
            self._holds_user_lock = False
            self._row_semaphore.release()

    def rollback(self) -> None:
        self._pending.clear()
        self._to_delete.clear()
        if self._holds_user_lock:
            self._holds_user_lock = False
            self._row_semaphore.release()

    def refresh(self, instance: Any) -> None:
        with self._data_lock:
            self._ensure_defaults(instance)
            if isinstance(instance, Resume):
                self._sync_resume_relations(instance)

    def close(self) -> None:
        self._pending.clear()
        self._to_delete.clear()
        if self._holds_user_lock:
            self._holds_user_lock = False
            self._row_semaphore.release()

    def _matches_criterion(self, row: Any, criterion: Any) -> bool:
        if isinstance(criterion, BooleanClauseList):
            return all(self._matches_criterion(row, sub) for sub in criterion.clauses)
        if not isinstance(criterion, BinaryExpression):
            return True
        col_name = criterion.left.key
        row_val = getattr(row, col_name, None)
        op_name = getattr(criterion.operator, "__name__", "")
        right = criterion.right
        expected = getattr(right, "value", None)

        if op_name == "is_not":
            return row_val is not expected
        if op_name == "is_":
            if expected is None and hasattr(right, "__class__"):
                cls_name = right.__class__.__name__.lower()
                if "true" in cls_name:
                    expected = True
                elif "false" in cls_name:
                    expected = False
            return row_val is expected
        if op_name == "ne":
            return row_val != expected
        if op_name == "lt":
            return row_val is not None and row_val < expected
        if op_name == "le":
            return row_val is not None and row_val <= expected
        if op_name == "gt":
            return row_val is not None and row_val > expected
        if op_name == "in_op":
            return row_val in (expected or ())
        return row_val == expected

    def _query_rows(self, statement: Any) -> list[Any]:
        desc = statement.column_descriptions[0]
        entity = desc["entity"]
        expr = desc.get("expr")
        is_count = entity is None or getattr(expr, "name", None) == "count"

        if is_count:
            if entity is None:
                inner_col = list(expr.base_columns)[0]
                target_table = inner_col.table.name
                model_map = {m.__tablename__: m for m in self.store}
                model_cls = model_map[target_table]
            else:
                model_cls = entity
            rows = list(self.store.get(model_cls, []))
            criteria = getattr(statement, "_where_criteria", ())
            matched = [r for r in rows if all(self._matches_criterion(r, c) for c in criteria)]
            return [len(matched)]

        rows = list(self.store.get(entity, []))
        criteria = getattr(statement, "_where_criteria", ())
        matched = [r for r in rows if all(self._matches_criterion(r, c) for c in criteria)]
        if entity is Resume:
            for r in matched:
                self._sync_resume_relations(r)
        elif entity is DiscoveredJob:
            for j in matched:
                self._sync_job_relations(j)
        elif entity is JobExtractionResult:
            for ext in matched:
                self._sync_extraction_relations(ext)
        elif entity is MLModel:
            for mlm in matched:
                self._sync_ml_model_relations(mlm)
        elif entity is GeneratedAnswer:
            for ans in matched:
                self._sync_generated_answer_relations(ans)
        elif entity is ApplicationRun:
            for run in matched:
                self._sync_application_run_relations(run)
        return matched

    def scalars(self, statement: Any) -> list[Any]:
        with self._data_lock:
            return self._query_rows(statement)

    def scalar(self, statement: Any) -> Any:
        # Emulate PostgreSQL SELECT ... FOR UPDATE user row lock for concurrency tests
        if getattr(statement, "_for_update_arg", None) is not None and not self._holds_user_lock:
            self._row_semaphore.acquire()
            self._holds_user_lock = True
        with self._data_lock:
            rows = self._query_rows(statement)
            return rows[0] if rows else None


@pytest.fixture()
def db_store() -> dict[type[Any], list[Any]]:
    return {
        User: [],
        UserProfile: [],
        ApplicationPreference: [],
        Resume: [],
        ResumeVersion: [],
        ExtractedResumeData: [],
        UserSkill: [],
        Education: [],
        Project: [],
        Experience: [],
        Certification: [],
        JobSource: [],
        DiscoveredJob: [],
        JobSourceRecord: [],
        JobScanRun: [],
        JobStatusHistory: [],
        UserJobMatch: [],
        SkillTaxonomyEntry: [],
        JobExtractionResult: [],
        JobRequirement: [],
        JobSkill: [],
        JobResponsibility: [],
        JobQualification: [],
        MLModel: [],
        MLModelVersion: [],
        MLTrainingRun: [],
        MLEvaluationSummary: [],
        ResumeJobMatchScore: [],
        MLModelFeedback: [],
        ModelVersion: [],
        EligibilityResult: [],
        ResumeJobScore: [],
        JobSuitabilityPrediction: [],
        ResumeRecommendation: [],
        RecommendationFeedback: [],
        KnowledgeDocument: [],
        KnowledgeChunk: [],
        ApplicationQuestion: [],
        GeneratedAnswer: [],
        AnswerSource: [],
        AnswerApproval: [],
        Application: [],
        ApplicationRun: [],
        ApplicationScreenshot: [],
        ApplicationAuditLog: [],
        OAuthConnection: [],
        NotificationLog: [],
        SystemMonitoringEvent: [],
        WorkerHeartbeat: [],
    }


@pytest.fixture()
def db_data_lock() -> threading.Lock:
    return threading.Lock()


@pytest.fixture()
def db_row_semaphore() -> threading.Semaphore:
    return threading.Semaphore(1)


@pytest.fixture()
def fake_storage() -> FakeResumeStorage:
    return FakeResumeStorage()


@pytest.fixture()
def client(
    db_store: dict[type[Any], list[Any]],
    db_data_lock: threading.Lock,
    db_row_semaphore: threading.Semaphore,
    fake_storage: FakeResumeStorage,
) -> Generator[TestClient, None, None]:
    get_settings.cache_clear()
    app = create_app()

    def override_get_db() -> Generator[InMemorySession, None, None]:
        session = InMemorySession(db_store, db_data_lock, db_row_semaphore)
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_resume_storage] = lambda: fake_storage
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
