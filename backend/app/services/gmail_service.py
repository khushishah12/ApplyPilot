"""Phase 9 Gmail API OAuth 2.0 notification service with Fernet token encryption."""

import base64
from datetime import UTC, datetime
from email.message import EmailMessage
import hashlib
from typing import Any
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security_logging import redact_sensitive_text
from app.models.phase9_models import NotificationLog, OAuthConnection
from app.models.user import User

GMAIL_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"


def _get_fernet() -> Fernet:
    """Derive symmetric Fernet key from OAUTH_TOKEN_ENCRYPTION_KEY or JWT_SECRET_KEY."""
    settings = get_settings()
    raw = (settings.OAUTH_TOKEN_ENCRYPTION_KEY or "").strip()
    if raw:
        try:
            return Fernet(raw.encode("utf-8"))
        except Exception:
            pass
    digest = hashlib.sha256(settings.JWT_SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_token(plain: str) -> str:
    return _get_fernet().encrypt(plain.encode("utf-8")).decode("utf-8")


def decrypt_token(cipher: str) -> str:
    try:
        return _get_fernet().decrypt(cipher.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Stored OAuth token could not be decrypted.") from exc


def _oauth_client_config() -> dict[str, Any]:
    settings = get_settings()
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise ValueError(
            "Gmail OAuth 2.0 is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET."
        )
    return {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_OAUTH_REDIRECT_URI],
        }
    }


def build_gmail_oauth_authorization_url(*, state: str) -> str:
    settings = get_settings()
    flow = Flow.from_client_config(
        _oauth_client_config(),
        scopes=[GMAIL_SEND_SCOPE],
        redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI,
    )
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=state,
    )
    return str(auth_url)


def exchange_gmail_oauth_code(
    db: Session,
    *,
    user: User,
    code: str,
) -> OAuthConnection:
    """Exchange OAuth 2.0 authorization code and store encrypted tokens in Neon."""
    settings = get_settings()
    flow = Flow.from_client_config(
        _oauth_client_config(),
        scopes=[GMAIL_SEND_SCOPE],
        redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI,
    )
    flow.fetch_token(code=code)
    creds = flow.credentials

    existing = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.user_id == user.id,
            OAuthConnection.provider == "gmail",
        )
    )
    enc_access = encrypt_token(creds.token or "")
    enc_refresh = encrypt_token(creds.refresh_token) if creds.refresh_token else None

    if existing is None:
        conn = OAuthConnection(
            id=uuid4(),
            user_id=user.id,
            provider="gmail",
            account_email=user.email,
            encrypted_access_token=enc_access,
            encrypted_refresh_token=enc_refresh,
            scopes=list(creds.scopes or [GMAIL_SEND_SCOPE]),
            token_expiry=creds.expiry,
        )
        db.add(conn)
    else:
        conn = existing
        conn.encrypted_access_token = enc_access
        if enc_refresh is not None:
            conn.encrypted_refresh_token = enc_refresh
        conn.scopes = list(creds.scopes or [GMAIL_SEND_SCOPE])
        conn.token_expiry = creds.expiry
        db.add(conn)

    db.commit()
    db.refresh(conn)
    return conn


def send_application_notification(
    db: Session,
    *,
    user: User,
    event_type: str,
    company_name: str,
    job_title: str,
    original_job_url: str | None,
    direct_application_url: str | None,
    resume_used: str | None,
    application_status: str,
    failure_reason: str | None = None,
    last_completed_step: str | None = None,
    screenshot_reference: str | None = None,
    application_id: UUID | None = None,
    application_run_id: UUID | None = None,
) -> NotificationLog:
    """Send structured email via Gmail API OAuth 2.0 (or persist fallback log if unconnected)."""
    subject = f"[ApplyPilot] {application_status}: {job_title} at {company_name}"
    lines = [
        f"Application Status: {application_status}",
        f"Company: {company_name}",
        f"Job Title: {job_title}",
        f"Original Job URL: {original_job_url or 'N/A'}",
        f"Direct Application URL: {direct_application_url or 'N/A'}",
        f"Resume Used: {resume_used or 'N/A'}",
        f"Last Completed Step: {last_completed_step or 'N/A'}",
        f"Exact Failure / Action Reason: {failure_reason or 'None'}",
        f"Screenshot Reference: {screenshot_reference or 'None'}",
    ]
    body_text = "\n".join(lines)

    conn = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.user_id == user.id,
            OAuthConnection.provider == "gmail",
        )
    )
    settings = get_settings()

    delivery_status = "SKIPPED_UNCONNECTED"
    channel = "in_app_fallback"
    gmail_msg_id: str | None = None
    error_msg: str | None = None
    sent_at: datetime | None = None

    if conn is not None:
        channel = "gmail_api"
        try:
            access_tok = decrypt_token(conn.encrypted_access_token)
            refresh_tok = (
                decrypt_token(conn.encrypted_refresh_token)
                if conn.encrypted_refresh_token
                else None
            )
            creds = Credentials(
                token=access_tok,
                refresh_token=refresh_tok,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=settings.GOOGLE_CLIENT_ID,
                client_secret=settings.GOOGLE_CLIENT_SECRET,
                scopes=conn.scopes or [GMAIL_SEND_SCOPE],
            )
            if creds.expired and creds.refresh_token:
                creds.refresh(GoogleAuthRequest())
                conn.encrypted_access_token = encrypt_token(creds.token or "")
                conn.token_expiry = creds.expiry
                db.add(conn)

            mime_msg = EmailMessage()
            mime_msg["To"] = user.email
            mime_msg["From"] = conn.account_email or user.email
            mime_msg["Subject"] = subject
            mime_msg.set_content(body_text)

            raw_b64 = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode("ascii")
            gmail_svc = build("gmail", "v1", credentials=creds, cache_discovery=False)
            sent_resp = gmail_svc.users().messages().send(
                userId="me", body={"raw": raw_b64}
            ).execute()
            gmail_msg_id = str(sent_resp.get("id") or "")
            delivery_status = "SENT"
            sent_at = datetime.now(UTC)
        except Exception as exc:
            delivery_status = "FAILED"
            error_msg = redact_sensitive_text(f"{type(exc).__name__}: {exc}")[:1000]

    notif = NotificationLog(
        id=uuid4(),
        user_id=user.id,
        application_id=application_id,
        application_run_id=application_run_id,
        event_type=event_type,
        recipient_email=user.email,
        subject=subject,
        body_text=body_text,
        channel=channel,
        delivery_status=delivery_status,
        gmail_message_id=gmail_msg_id,
        error_message=error_msg,
        sent_at=sent_at,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif
