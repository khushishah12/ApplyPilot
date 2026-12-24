"""FastAPI endpoints for Phase 9 Gmail API OAuth 2.0 connection and application notifications."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_access_token, decode_access_token
from app.models.phase9_models import NotificationLog, OAuthConnection
from app.models.user import User
from app.schemas.phase9 import GmailStatusResponse, NotificationLogResponse
from app.services.gmail_service import (
    build_gmail_oauth_authorization_url,
    exchange_gmail_oauth_code,
)

router = APIRouter(prefix="/notifications", tags=["Notifications & Gmail OAuth"])


@router.get(
    "",
    response_model=list[NotificationLogResponse],
    summary="List application status notifications for current user",
)
def list_user_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[NotificationLogResponse]:
    rows = list(
        db.scalars(
            select(NotificationLog)
            .where(NotificationLog.user_id == current_user.id)
            .order_by(NotificationLog.created_at.desc())
            .limit(limit)
        )
    )
    return [NotificationLogResponse.model_validate(r) for r in rows]


@router.get(
    "/gmail/status",
    response_model=GmailStatusResponse,
    summary="Check whether Gmail OAuth 2.0 is connected for current user",
)
def get_gmail_status(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> GmailStatusResponse:
    settings = get_settings()
    conn = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.user_id == current_user.id,
            OAuthConnection.provider == "gmail",
        )
    )
    oauth_configured = bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)
    if conn is None:
        return GmailStatusResponse(
            connected=False,
            account_email=None,
            scopes=[],
            oauth_configured=oauth_configured,
        )
    return GmailStatusResponse(
        connected=True,
        account_email=conn.account_email,
        scopes=list(conn.scopes or []),
        oauth_configured=oauth_configured,
    )


@router.get(
    "/gmail/connect-url",
    summary="Generate Google OAuth 2.0 authorization URL for Gmail notification sending",
)
def get_gmail_connect_url(
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str]:
    state = create_access_token(subject=str(current_user.id))
    try:
        url = build_gmail_oauth_authorization_url(state=state)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return {"authorization_url": url}


@router.get(
    "/gmail/callback",
    summary="OAuth 2.0 callback exchanging Google authorization code for encrypted tokens",
)
def gmail_oauth_callback(
    code: str,
    state: str,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    try:
        payload = decode_access_token(state)
        user_id = payload.get("sub")
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state.") from exc

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    try:
        conn = exchange_gmail_oauth_code(db, user=user, code=code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return {"status": "connected", "account_email": conn.account_email or user.email}


@router.delete(
    "/gmail/disconnect",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect Gmail OAuth tokens for current user",
)
def disconnect_gmail(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    conn = db.scalar(
        select(OAuthConnection).where(
            OAuthConnection.user_id == current_user.id,
            OAuthConnection.provider == "gmail",
        )
    )
    if conn is not None:
        db.delete(conn)
        db.commit()
