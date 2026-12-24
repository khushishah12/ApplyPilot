"""File validation and Cloudflare R2 object storage service for resumes."""

from dataclasses import dataclass
import hashlib
import io
from pathlib import PurePosixPath
import re
from typing import Protocol
from uuid import UUID
import zipfile

import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings, get_settings

PDF_MIME_TYPES = {"application/pdf"}
DOCX_MIME_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",
    "application/zip",
}

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


class FileValidationError(ValueError):
    """Raised when an uploaded resume fails format, magic-byte, or size checks."""


class StorageError(RuntimeError):
    """Raised when Cloudflare R2 storage is misconfigured or rejects an operation."""


@dataclass(frozen=True)
class ValidatedResumeFile:
    """Normalized, verified resume file metadata and payload bytes."""

    file_name: str
    extension: str
    mime_type: str
    size_bytes: int
    checksum_sha256: str
    content: bytes


class ResumeStorageBackend(Protocol):
    """Protocol for resume object storage (Cloudflare R2 in production, fake in unit tests)."""

    def build_object_key(
        self,
        *,
        user_id: UUID,
        resume_id: UUID,
        version_number: int,
        file_name: str,
    ) -> str: ...

    def build_knowledge_object_key(
        self,
        *,
        user_id: UUID,
        document_id: UUID,
        version_number: int,
        file_name: str,
    ) -> str: ...

    def build_screenshot_object_key(
        self,
        *,
        user_id: UUID,
        run_id: UUID,
        stage: str,
    ) -> str: ...

    def upload_object(self, *, key: str, data: bytes, content_type: str) -> None: ...

    def download_object(self, *, key: str) -> bytes: ...

    def delete_object(self, *, key: str) -> None: ...

    def generate_presigned_download_url(
        self,
        *,
        key: str,
        file_name: str,
        expires_in: int = 300,
    ) -> str: ...


def sanitize_filename(raw_name: str) -> str:
    """Strip directory traversal segments and unsafe characters from an uploaded filename."""
    base = PurePosixPath(raw_name.replace("\\", "/")).name.strip()
    if not base:
        return "resume"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base)
    return cleaned[:180] or "resume"


def validate_resume_file(
    *,
    file_name: str,
    content_type: str | None,
    data: bytes,
    max_size_bytes: int,
) -> ValidatedResumeFile:
    """Validate uploaded PDF/DOCX file size, extension, MIME type, and binary signature."""
    safe_name = sanitize_filename(file_name)
    lowered = safe_name.lower()

    if lowered.endswith(".pdf"):
        ext = ".pdf"
        canonical_mime = "application/pdf"
    elif lowered.endswith(".docx"):
        ext = ".docx"
        canonical_mime = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
    else:
        raise FileValidationError(
            "Unsupported file type. Only PDF (.pdf) and Word (.docx) resumes are allowed."
        )

    size_bytes = len(data)
    if size_bytes == 0:
        raise FileValidationError("Uploaded resume file is empty.")
    if size_bytes > max_size_bytes:
        max_mb = round(max_size_bytes / (1024 * 1024), 1)
        raise FileValidationError(
            f"Resume file exceeds maximum allowed size of {max_mb} MB."
        )

    normalized_ct = (content_type or "").split(";")[0].strip().lower()
    if ext == ".pdf":
        if normalized_ct and normalized_ct not in PDF_MIME_TYPES and normalized_ct != "application/octet-stream":
            raise FileValidationError(f"Invalid MIME type '{normalized_ct}' for PDF file.")
        if not data.lstrip().startswith(b"%PDF-"):
            raise FileValidationError("Invalid PDF file signature.")
    else:
        if normalized_ct and normalized_ct not in DOCX_MIME_TYPES:
            raise FileValidationError(f"Invalid MIME type '{normalized_ct}' for DOCX file.")
        if not data.startswith(b"PK\x03\x04"):
            raise FileValidationError("Invalid DOCX archive signature.")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise FileValidationError(
                        "Uploaded ZIP archive is not a valid DOCX document."
                    )
        except zipfile.BadZipFile as exc:
            raise FileValidationError("Corrupted DOCX archive.") from exc

    checksum = hashlib.sha256(data).hexdigest()
    return ValidatedResumeFile(
        file_name=safe_name,
        extension=ext,
        mime_type=canonical_mime,
        size_bytes=size_bytes,
        checksum_sha256=checksum,
        content=data,
    )


class CloudflareR2StorageService:
    """Cloudflare R2 S3-compatible object storage service for resume binaries."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None

    def _get_client(self):
        if not self._settings.r2_is_configured:
            raise StorageError(
                "Cloudflare R2 storage is not configured. Set R2_ACCOUNT_ID (or R2_ENDPOINT_URL), "
                "R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, and R2_BUCKET_NAME."
            )
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=self._settings.effective_r2_endpoint_url,
                aws_access_key_id=self._settings.R2_ACCESS_KEY_ID,
                aws_secret_access_key=self._settings.R2_SECRET_ACCESS_KEY,
                region_name="auto",
                config=Config(signature_version="s3v4"),
            )
        return self._client

    def build_object_key(
        self,
        *,
        user_id: UUID,
        resume_id: UUID,
        version_number: int,
        file_name: str,
    ) -> str:
        safe_name = sanitize_filename(file_name)
        return f"users/{user_id}/resumes/{resume_id}/v{version_number}/{safe_name}"

    def build_knowledge_object_key(
        self,
        *,
        user_id: UUID,
        document_id: UUID,
        version_number: int,
        file_name: str,
    ) -> str:
        safe_name = sanitize_filename(file_name)
        return f"users/{user_id}/knowledge/{document_id}/v{version_number}/{safe_name}"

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
        client = self._get_client()
        try:
            client.put_object(
                Bucket=self._settings.R2_BUCKET_NAME,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Failed to upload resume object to Cloudflare R2: {type(exc).__name__}") from exc

    def download_object(self, *, key: str) -> bytes:
        client = self._get_client()
        try:
            resp = client.get_object(Bucket=self._settings.R2_BUCKET_NAME, Key=key)
            return bytes(resp["Body"].read())
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Failed to download object from Cloudflare R2: {type(exc).__name__}") from exc

    def delete_object(self, *, key: str) -> None:
        client = self._get_client()
        try:
            client.delete_object(
                Bucket=self._settings.R2_BUCKET_NAME,
                Key=key,
            )
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Failed to delete resume object from Cloudflare R2: {type(exc).__name__}") from exc

    def generate_presigned_download_url(
        self,
        *,
        key: str,
        file_name: str,
        expires_in: int = 300,
    ) -> str:
        client = self._get_client()
        safe_name = sanitize_filename(file_name)
        try:
            return client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self._settings.R2_BUCKET_NAME,
                    "Key": key,
                    "ResponseContentDisposition": f'attachment; filename="{safe_name}"',
                },
                ExpiresIn=expires_in,
            )
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Failed to generate R2 download URL: {type(exc).__name__}") from exc


def get_resume_storage() -> ResumeStorageBackend:
    """FastAPI dependency returning the configured Cloudflare R2 storage service."""
    return CloudflareR2StorageService(get_settings())
