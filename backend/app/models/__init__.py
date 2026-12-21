"""SQLAlchemy model registry for ApplyPilot."""

from app.models.application import Application
from app.models.base import Base
from app.models.certification import Certification
from app.models.education import Education
from app.models.experience import Experience
from app.models.extracted_resume_data import ExtractedResumeData
from app.models.preference import ApplicationPreference
from app.models.profile import UserProfile
from app.models.project import Project
from app.models.resume import Resume
from app.models.resume_version import ResumeVersion
from app.models.skill import UserSkill
from app.models.user import User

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
]
