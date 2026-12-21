"""Resume management (3 active slots, R2 storage), parsing, and confirmation APIs."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.certification import Certification
from app.models.education import Education
from app.models.experience import Experience
from app.models.extracted_resume_data import ExtractedResumeData
from app.models.profile import UserProfile
from app.models.project import Project
from app.models.resume import Resume
from app.models.resume_version import ResumeVersion
from app.models.skill import UserSkill
from app.models.user import User
from app.schemas.resume import (
    ExtractedResumeDataResponse,
    ExtractedResumeReviewUpdate,
    ResumeConfirmRequest,
    ResumeConfirmResponse,
    ResumeDownloadUrlResponse,
    ResumeMetadataUpdate,
    ResumePortfolioResponse,
    ResumeResponse,
)
from app.services.resume_parser import ResumeParseError, parse_resume_bytes
from app.services.skill_taxonomy import normalize_skill
from app.services.storage import (
    FileValidationError,
    ResumeStorageBackend,
    StorageError,
    get_resume_storage,
    validate_resume_file,
)

router = APIRouter(prefix="/resumes", tags=["Resumes"])

MAX_ACTIVE_RESUMES = 3


def _lock_user_for_resume_mutation(db: Session, user_id: UUID) -> None:
    """Serialize concurrent resume uploads/replacements/deletes for a single user."""
    db.scalar(select(User).where(User.id == user_id).with_for_update())


def _get_owned_resume(db: Session, resume_id: UUID, user_id: UUID) -> Resume:
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
            Resume.is_active.is_(True),
        )
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )
    return resume


def _run_parse(data: bytes, extension: str) -> tuple[str, str, str | None, dict, str | None]:
    try:
        parsed = parse_resume_bytes(data=data, extension=extension)
        return (
            "parsed",
            parsed.parser_engine,
            parsed.raw_text,
            parsed.extracted_json,
            None,
        )
    except ResumeParseError as exc:
        return ("failed", "pymupdf+spacy", None, {}, str(exc))


@router.get("", response_model=ResumePortfolioResponse, summary="List user's 3-slot resume portfolio")
def list_resumes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumePortfolioResponse:
    resumes = list(
        db.scalars(
            select(Resume)
            .where(Resume.user_id == current_user.id, Resume.is_active.is_(True))
            .order_by(Resume.slot_number.asc(), Resume.created_at.asc())
        )
    )
    active_count = len(resumes)
    return ResumePortfolioResponse(
        resumes=[ResumeResponse.model_validate(r) for r in resumes],
        active_count=active_count,
        required_count=MAX_ACTIVE_RESUMES,
        max_active_resumes=MAX_ACTIVE_RESUMES,
        is_complete=active_count == MAX_ACTIVE_RESUMES,
    )


@router.post(
    "",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and parse a PDF/DOCX resume into one of 3 active slots",
)
def upload_resume(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    slot_number: int | None = Form(default=None),
    is_primary: bool = Form(default=False),
) -> ResumeResponse:
    settings = get_settings()
    if slot_number is not None and slot_number not in {1, 2, 3}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="slot_number must be 1, 2, or 3.",
        )

    raw_bytes = file.file.read()
    try:
        validated = validate_resume_file(
            file_name=file.filename or "resume.pdf",
            content_type=file.content_type,
            data=raw_bytes,
            max_size_bytes=settings.MAX_RESUME_SIZE_BYTES,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    # Parse content before persisting
    parse_status, parser_engine, raw_text, extracted_json, error_message = _run_parse(
        validated.content,
        validated.extension,
    )
    if parse_status == "failed":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=error_message or "Resume document could not be parsed.",
        )

    # Lock the user's row to prevent race conditions across concurrent uploads
    _lock_user_for_resume_mutation(db, current_user.id)

    active_resumes = list(
        db.scalars(
            select(Resume).where(
                Resume.user_id == current_user.id,
                Resume.is_active.is_(True),
            )
        )
    )
    if len(active_resumes) >= MAX_ACTIVE_RESUMES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Maximum limit of 3 active resumes reached. Replace or delete an existing resume slot.",
        )

    occupied_slots = {r.slot_number for r in active_resumes}
    if slot_number is not None:
        if slot_number in occupied_slots:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Resume slot {slot_number} is already occupied. Use replace or choose another slot.",
            )
        target_slot = slot_number
    else:
        available_slots = [s for s in (1, 2, 3) if s not in occupied_slots]
        target_slot = available_slots[0]

    resume_id = uuid4()
    version_number = 1
    r2_key = storage.build_object_key(
        user_id=current_user.id,
        resume_id=resume_id,
        version_number=version_number,
        file_name=validated.file_name,
    )

    try:
        storage.upload_object(
            key=r2_key,
            data=validated.content,
            content_type=validated.mime_type,
        )
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    # Clear previous primary if this upload is marked primary (or default first resume to primary)
    make_primary = is_primary or len(active_resumes) == 0
    if make_primary:
        for existing in active_resumes:
            if existing.is_primary:
                existing.is_primary = False
                db.add(existing)

    clean_title = (title or "").strip() or validated.file_name.rsplit(".", 1)[0][:200]
    resume = Resume(
        id=resume_id,
        user_id=current_user.id,
        slot_number=target_slot,
        title=clean_title,
        file_name=validated.file_name,
        r2_object_key=r2_key,
        file_size_bytes=validated.size_bytes,
        mime_type=validated.mime_type,
        checksum_sha256=validated.checksum_sha256,
        is_active=True,
        is_primary=make_primary,
        current_version=version_number,
        parse_status=parse_status,
        parsed_data=extracted_json,
    )
    version = ResumeVersion(
        id=uuid4(),
        resume_id=resume_id,
        user_id=current_user.id,
        version_number=version_number,
        file_name=validated.file_name,
        mime_type=validated.mime_type,
        file_size_bytes=validated.size_bytes,
        r2_object_key=r2_key,
        checksum_sha256=validated.checksum_sha256,
        parse_status=parse_status,
    )
    extracted = ExtractedResumeData(
        id=uuid4(),
        resume_id=resume_id,
        resume_version_id=version.id,
        user_id=current_user.id,
        extraction_status="completed" if parse_status == "parsed" else "failed",
        parser_engine=parser_engine,
        raw_text=raw_text,
        extracted_json=extracted_json,
        review_status="pending_review",
        error_message=error_message,
    )

    db.add(resume)
    db.add(version)
    db.add(extracted)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        try:
            storage.delete_object(key=r2_key)
        except StorageError:
            pass
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Concurrent upload conflict detected for this resume slot.",
        )

    db.refresh(resume)
    return ResumeResponse.model_validate(resume)


@router.put(
    "/{resume_id}/replace",
    response_model=ResumeResponse,
    summary="Replace an existing resume slot with a new PDF/DOCX version",
)
def replace_resume(
    resume_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
) -> ResumeResponse:
    settings = get_settings()
    raw_bytes = file.file.read()
    try:
        validated = validate_resume_file(
            file_name=file.filename or "resume.pdf",
            content_type=file.content_type,
            data=raw_bytes,
            max_size_bytes=settings.MAX_RESUME_SIZE_BYTES,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    parse_status, parser_engine, raw_text, extracted_json, error_message = _run_parse(
        validated.content,
        validated.extension,
    )
    if parse_status == "failed":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=error_message or "Resume document could not be parsed.",
        )

    _lock_user_for_resume_mutation(db, current_user.id)
    resume = _get_owned_resume(db, resume_id, current_user.id)

    next_version = resume.current_version + 1
    r2_key = storage.build_object_key(
        user_id=current_user.id,
        resume_id=resume.id,
        version_number=next_version,
        file_name=validated.file_name,
    )

    try:
        storage.upload_object(
            key=r2_key,
            data=validated.content,
            content_type=validated.mime_type,
        )
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    if title and title.strip():
        resume.title = title.strip()[:200]
    resume.file_name = validated.file_name
    resume.mime_type = validated.mime_type
    resume.file_size_bytes = validated.size_bytes
    resume.r2_object_key = r2_key
    resume.checksum_sha256 = validated.checksum_sha256
    resume.current_version = next_version
    resume.parse_status = parse_status
    resume.parsed_data = extracted_json

    version = ResumeVersion(
        id=uuid4(),
        resume_id=resume.id,
        user_id=current_user.id,
        version_number=next_version,
        file_name=validated.file_name,
        mime_type=validated.mime_type,
        file_size_bytes=validated.size_bytes,
        r2_object_key=r2_key,
        checksum_sha256=validated.checksum_sha256,
        parse_status=parse_status,
    )

    extracted = db.scalar(
        select(ExtractedResumeData).where(ExtractedResumeData.resume_id == resume.id)
    )
    if extracted is None:
        extracted = ExtractedResumeData(
            id=uuid4(),
            resume_id=resume.id,
            user_id=current_user.id,
        )
    extracted.resume_version_id = version.id
    extracted.extraction_status = "completed"
    extracted.parser_engine = parser_engine
    extracted.raw_text = raw_text
    extracted.extracted_json = extracted_json
    extracted.review_status = "pending_review"
    extracted.reviewed_at = None
    extracted.error_message = None

    db.add(resume)
    db.add(version)
    db.add(extracted)
    db.commit()
    db.refresh(resume)
    return ResumeResponse.model_validate(resume)


@router.patch("/{resume_id}", response_model=ResumeResponse, summary="Update resume metadata")
def update_resume_metadata(
    resume_id: UUID,
    payload: ResumeMetadataUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeResponse:
    _lock_user_for_resume_mutation(db, current_user.id)
    resume = _get_owned_resume(db, resume_id, current_user.id)

    if payload.title is not None:
        resume.title = payload.title.strip()

    if payload.is_primary is True and not resume.is_primary:
        others = list(
            db.scalars(
                select(Resume).where(
                    Resume.user_id == current_user.id,
                    Resume.is_active.is_(True),
                    Resume.id != resume.id,
                    Resume.is_primary.is_(True),
                )
            )
        )
        for other in others:
            other.is_primary = False
            db.add(other)
        resume.is_primary = True
    elif payload.is_primary is False:
        resume.is_primary = False

    db.add(resume)
    db.commit()
    db.refresh(resume)
    return ResumeResponse.model_validate(resume)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a resume slot")
def delete_resume(
    resume_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
) -> None:
    _lock_user_for_resume_mutation(db, current_user.id)
    resume = _get_owned_resume(db, resume_id, current_user.id)

    object_keys = {v.r2_object_key for v in resume.versions if v.r2_object_key}
    if resume.r2_object_key:
        object_keys.add(resume.r2_object_key)

    was_primary = resume.is_primary
    db.delete(resume)
    db.commit()

    # Promote another active resume to primary if the deleted one was primary
    if was_primary:
        remaining = db.scalar(
            select(Resume)
            .where(Resume.user_id == current_user.id, Resume.is_active.is_(True))
            .order_by(Resume.slot_number.asc())
        )
        if remaining is not None:
            remaining.is_primary = True
            db.add(remaining)
            db.commit()

    for key in object_keys:
        try:
            storage.delete_object(key=key)
        except StorageError:
            pass


@router.get(
    "/{resume_id}/download",
    response_model=ResumeDownloadUrlResponse,
    summary="Generate short-lived Cloudflare R2 download URL",
)
def get_resume_download_url(
    resume_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[ResumeStorageBackend, Depends(get_resume_storage)],
) -> ResumeDownloadUrlResponse:
    resume = _get_owned_resume(db, resume_id, current_user.id)
    if not resume.r2_object_key or not resume.file_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored resume file key not found.",
        )

    settings = get_settings()
    try:
        url = storage.generate_presigned_download_url(
            key=resume.r2_object_key,
            file_name=resume.file_name,
            expires_in=settings.R2_PRESIGNED_URL_TTL_SECONDS,
        )
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    return ResumeDownloadUrlResponse(
        resume_id=resume.id,
        file_name=resume.file_name,
        download_url=url,
        expires_in=settings.R2_PRESIGNED_URL_TTL_SECONDS,
    )


@router.get(
    "/{resume_id}/extracted",
    response_model=ExtractedResumeDataResponse,
    summary="Get extracted resume data for user review",
)
def get_extracted_resume_data(
    resume_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ExtractedResumeDataResponse:
    resume = _get_owned_resume(db, resume_id, current_user.id)
    extracted = db.scalar(
        select(ExtractedResumeData).where(
            ExtractedResumeData.resume_id == resume.id,
            ExtractedResumeData.user_id == current_user.id,
        )
    )
    if extracted is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Extracted data not found for this resume.",
        )
    return ExtractedResumeDataResponse.model_validate(extracted)


@router.patch(
    "/{resume_id}/extracted",
    response_model=ExtractedResumeDataResponse,
    summary="Edit extracted resume data during review",
)
def update_extracted_resume_data(
    resume_id: UUID,
    payload: ExtractedResumeReviewUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ExtractedResumeDataResponse:
    resume = _get_owned_resume(db, resume_id, current_user.id)
    extracted = db.scalar(
        select(ExtractedResumeData).where(
            ExtractedResumeData.resume_id == resume.id,
            ExtractedResumeData.user_id == current_user.id,
        )
    )
    if extracted is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Extracted data not found for this resume.",
        )

    extracted.extracted_json = payload.extracted_json
    extracted.review_status = payload.review_status
    extracted.reviewed_at = datetime.now(UTC)
    resume.parsed_data = payload.extracted_json
    db.add(extracted)
    db.add(resume)
    db.commit()
    db.refresh(extracted)
    return ExtractedResumeDataResponse.model_validate(extracted)


@router.post(
    "/{resume_id}/confirm",
    response_model=ResumeConfirmResponse,
    summary="Import reviewed resume sections into structured profile tables",
)
def confirm_extracted_resume_data(
    resume_id: UUID,
    payload: ResumeConfirmRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeConfirmResponse:
    resume = _get_owned_resume(db, resume_id, current_user.id)
    extracted = db.scalar(
        select(ExtractedResumeData).where(
            ExtractedResumeData.resume_id == resume.id,
            ExtractedResumeData.user_id == current_user.id,
        )
    )

    verified_at = datetime.now(UTC) if payload.mark_verified else None
    skills_imported = 0
    for item in payload.skills:
        canonical = normalize_skill(item.name)
        existing_skill = db.scalar(
            select(UserSkill).where(
                UserSkill.user_id == current_user.id,
                UserSkill.normalized_name == canonical.canonical_name,
            )
        )
        if existing_skill is None:
            skill_obj = UserSkill(
                user_id=current_user.id,
                name=item.name,
                normalized_name=canonical.canonical_name,
                category=item.category or canonical.category,
                proficiency=item.proficiency,
                source="resume_parsed",
                source_resume_id=resume.id,
                is_verified=payload.mark_verified,
                verified_at=verified_at,
            )
            db.add(skill_obj)
            skills_imported += 1
        elif payload.mark_verified and not existing_skill.is_verified:
            existing_skill.is_verified = True
            existing_skill.verified_at = verified_at
            db.add(existing_skill)

    for edu in payload.education:
        data = edu.model_dump(exclude={"is_verified"})
        db.add(
            Education(
                user_id=current_user.id,
                source="resume_parsed",
                source_resume_id=resume.id,
                is_verified=payload.mark_verified,
                verified_at=verified_at,
                **data,
            )
        )

    for proj in payload.projects:
        data = proj.model_dump(exclude={"is_verified"})
        db.add(
            Project(
                user_id=current_user.id,
                source="resume_parsed",
                source_resume_id=resume.id,
                is_verified=payload.mark_verified,
                verified_at=verified_at,
                **data,
            )
        )

    for exp in payload.experience:
        data = exp.model_dump(exclude={"is_verified"})
        if data.get("experience_type") == "internship":
            data["is_internship"] = True
        db.add(
            Experience(
                user_id=current_user.id,
                source="resume_parsed",
                source_resume_id=resume.id,
                is_verified=payload.mark_verified,
                verified_at=verified_at,
                **data,
            )
        )

    for cert in payload.certifications:
        data = cert.model_dump(exclude={"is_verified"})
        db.add(
            Certification(
                user_id=current_user.id,
                source="resume_parsed",
                source_resume_id=resume.id,
                is_verified=payload.mark_verified,
                verified_at=verified_at,
                **data,
            )
        )

    achievements_imported = 0
    if payload.achievements:
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
        if profile is None:
            profile = UserProfile(user_id=current_user.id, achievements=[])
        existing_ach = list(profile.achievements or [])
        seen = {a.lower() for a in existing_ach}
        for ach in payload.achievements:
            cleaned = ach.strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                existing_ach.append(cleaned)
                achievements_imported += 1
        profile.achievements = existing_ach
        db.add(profile)

    review_status = "verified" if payload.mark_verified else "reviewed"
    if extracted is not None:
        extracted.review_status = review_status
        extracted.reviewed_at = datetime.now(UTC)
        db.add(extracted)

    db.commit()

    return ResumeConfirmResponse(
        resume_id=resume.id,
        review_status=review_status,
        skills_imported=skills_imported,
        education_imported=len(payload.education),
        projects_imported=len(payload.projects),
        experience_imported=len(payload.experience),
        certifications_imported=len(payload.certifications),
        achievements_imported=achievements_imported,
    )
