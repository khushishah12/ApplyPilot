"""SQLAlchemy model registry for ApplyPilot."""

from app.models.application import Application
from app.models.application_automation import (
    ApplicationAuditLog,
    ApplicationRun,
    ApplicationScreenshot,
)
from app.models.base import Base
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

__all__ = [
    "Base",
    "User",
    "UserProfile",
    "ApplicationPreference",
    "Resume",
    "ResumeVersion",
    "ExtractedResumeData",
    "UserSkill",
    "Education",
    "Project",
    "Experience",
    "Certification",
    "Application",
    "JobSource",
    "DiscoveredJob",
    "JobSourceRecord",
    "JobScanRun",
    "JobStatusHistory",
    "UserJobMatch",
    "SkillTaxonomyEntry",
    "JobExtractionResult",
    "JobRequirement",
    "JobSkill",
    "JobResponsibility",
    "JobQualification",
    "MLModel",
    "MLModelVersion",
    "MLTrainingRun",
    "MLEvaluationSummary",
    "ResumeJobMatchScore",
    "MLModelFeedback",
    "ModelVersion",
    "EligibilityResult",
    "ResumeJobScore",
    "JobSuitabilityPrediction",
    "ResumeRecommendation",
    "RecommendationFeedback",
    "KnowledgeDocument",
    "KnowledgeChunk",
    "ApplicationQuestion",
    "GeneratedAnswer",
    "AnswerSource",
    "AnswerApproval",
    "ApplicationRun",
    "ApplicationScreenshot",
    "ApplicationAuditLog",
    "OAuthConnection",
    "NotificationLog",
    "SystemMonitoringEvent",
    "WorkerHeartbeat",
]
