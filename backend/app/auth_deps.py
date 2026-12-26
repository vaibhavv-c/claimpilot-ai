from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Tuple

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.database import get_db
from app.db.models import AuthSession, User
from app.dependencies import get_app_settings
from app.exceptions import AppError
from app.utils.security import hash_session_token, verify_csrf_token

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _resolve_session(
    request: Request, db: Session, settings: Settings
) -> Optional[Tuple[User, AuthSession]]:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        return None
    token_hash = hash_session_token(raw_token)
    now = datetime.now(timezone.utc)
    sess = db.execute(
        select(AuthSession).where(
            AuthSession.token_hash == token_hash,
            AuthSession.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if sess is None:
        return None
    exp = sess.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= now:
        return None
    user = db.execute(select(User).where(User.id == sess.user_id)).scalar_one_or_none()
    if user is None:
        return None
    return user, sess


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> Tuple[User, AuthSession]:
    pair = _resolve_session(request, db, settings)
    if pair is None:
        raise AppError(
            401,
            "AUTHENTICATION_REQUIRED",
            "Please sign in to access this resource.",
        )
    user, sess = pair
    # Enforce CSRF token header for state-changing cookie-authenticated requests
    if request.method.upper() not in SAFE_METHODS:
        csrf_header = request.headers.get("X-CSRF-Token")
        if not verify_csrf_token(sess.csrf_token, csrf_header):
            raise AppError(
                403,
                "CSRF_VALIDATION_FAILED",
                "Security token mismatch. Please refresh the page and try again.",
            )
    return user, sess


def get_current_user(
    pair: Tuple[User, AuthSession] = Depends(get_current_session),
) -> User:
    return pair[0]


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> Optional[User]:
    pair = _resolve_session(request, db, settings)
    return pair[0] if pair else None
