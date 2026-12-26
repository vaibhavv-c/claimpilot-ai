from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Tuple

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth_deps import get_current_session
from app.config import Settings
from app.db.database import get_db
from app.db.models import AuthSession, Claim, Document, Product, Reminder, User
from app.dependencies import get_app_settings, get_rate_limiter
from app.exceptions import AppError
from app.schemas.v2 import LoginRequest, ProfileUpdateRequest, RegisterRequest, UserProfileResponse
from app.utils.rate_limit import InMemoryRateLimiter, get_client_key
from app.utils.security import delete_private_file, generate_session_tokens, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user: User, csrf_token: str | None = None) -> UserProfileResponse:
    try:
        prefs = json.loads(user.notification_preferences_json or "{}")
    except json.JSONDecodeError:
        prefs = {"expiry_7d": True, "expiry_30d": True, "expiry_90d": False}
    return UserProfileResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        country=user.country,
        theme_preference=user.theme_preference if user.theme_preference in {"light", "dark", "system"} else "system",
        notification_preferences=prefs,
        csrf_token=csrf_token,
        created_at=user.created_at.isoformat(),
        last_login_at=user.last_login_at.isoformat() if user.last_login_at else None,
    )


def _create_session_cookie(
    response: Response,
    db: Session,
    user: User,
    settings: Settings,
    *,
    remember_me: bool = False,
) -> str:
    raw_token, token_hash, csrf_token = generate_session_tokens()
    now = datetime.now(timezone.utc)
    max_age_sec = (
        settings.remember_me_ttl_days * 86400
        if remember_me
        else settings.session_ttl_hours * 3600
    )
    sess = AuthSession(
        user_id=user.id,
        token_hash=token_hash,
        csrf_token=csrf_token,
        is_remembered=remember_me,
        expires_at=now + timedelta(seconds=max_age_sec),
    )
    db.add(sess)
    user.last_login_at = now
    db.commit()

    samesite_val = settings.cookie_samesite if settings.cookie_samesite in {"lax", "strict", "none"} else "lax"
    secure_val = settings.cookie_secure or (samesite_val == "none")
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=secure_val,
        samesite=samesite_val,
        max_age=max_age_sec,
        path="/",
    )
    return csrf_token


@router.post("/register", response_model=UserProfileResponse, status_code=201)
def register(
    request: Request,
    response: Response,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> UserProfileResponse:
    rate_limiter.check(get_client_key(request, "auth_register"), settings.rate_limit_auth_per_minute)

    if not payload.privacy_acknowledged:
        raise AppError(400, "PRIVACY_REQUIRED", "Please acknowledge the privacy information before creating an account.")
    if payload.password != payload.confirm_password:
        raise AppError(400, "PASSWORD_MISMATCH", "Password and confirm password do not match.")

    existing = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    if existing is not None:
        raise AppError(409, "EMAIL_EXISTS", "An account with this email address already exists.")

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        country=payload.country.strip() or "India",
        theme_preference="system",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    csrf = _create_session_cookie(response, db, user, settings, remember_me=False)
    return _serialize_user(user, csrf_token=csrf)


@router.post("/login", response_model=UserProfileResponse)
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> UserProfileResponse:
    rate_limiter.check(get_client_key(request, "auth_login"), settings.rate_limit_auth_per_minute)

    user = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    if user is None or not verify_password(user.password_hash, payload.password):
        raise AppError(401, "INVALID_CREDENTIALS", "Incorrect email address or password.")

    csrf = _create_session_cookie(response, db, user, settings, remember_me=payload.remember_me)
    return _serialize_user(user, csrf_token=csrf)


@router.post("/logout")
def logout(
    response: Response,
    pair: Tuple[User, AuthSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> dict:
    _, sess = pair
    sess.revoked_at = datetime.now(timezone.utc)
    db.commit()
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return {"logged_out": True}


@router.get("/me", response_model=UserProfileResponse)
def me(pair: Tuple[User, AuthSession] = Depends(get_current_session)) -> UserProfileResponse:
    user, sess = pair
    return _serialize_user(user, csrf_token=sess.csrf_token)


@router.patch("/profile", response_model=UserProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    pair: Tuple[User, AuthSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    user, sess = pair
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        user.phone = payload.phone.strip() or None
    if payload.country is not None:
        user.country = payload.country.strip() or "India"
    if payload.theme_preference is not None:
        user.theme_preference = payload.theme_preference
    if payload.notification_preferences is not None:
        user.notification_preferences_json = json.dumps(payload.notification_preferences)
    db.commit()
    db.refresh(user)
    return _serialize_user(user, csrf_token=sess.csrf_token)


@router.get("/export")
def export_user_data(
    pair: Tuple[User, AuthSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> dict:
    user, _ = pair
    products = db.execute(select(Product).where(Product.user_id == user.id)).scalars().all()
    claims = db.execute(select(Claim).where(Claim.user_id == user.id)).scalars().all()
    docs = db.execute(select(Document).where(Document.user_id == user.id)).scalars().all()
    rems = db.execute(select(Reminder).where(Reminder.user_id == user.id)).scalars().all()

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": {
            "full_name": user.full_name,
            "email": user.email,
            "country": user.country,
            "theme_preference": user.theme_preference,
            "created_at": user.created_at.isoformat(),
        },
        "products": [
            {
                "id": p.id,
                "product_name": p.product_name,
                "brand": p.brand,
                "model_number": p.model_number,
                "purchase_date": p.purchase_date,
                "warranty_expiry_date": p.warranty_expiry_date,
            }
            for p in products
        ],
        "claims": [
            {
                "claim_reference": c.claim_reference,
                "issue_description": c.issue_description,
                "claim_status": c.claim_status,
                "warranty_status": c.warranty_status,
                "preliminary_eligibility": c.preliminary_eligibility,
                "created_at": c.created_at.isoformat(),
            }
            for c in claims
        ],
        "documents": [
            {"id": d.id, "display_name": d.display_name, "document_type": d.document_type, "file_size": d.file_size}
            for d in docs
        ],
        "reminders": [
            {"id": r.id, "title": r.title, "reminder_date": r.reminder_date, "status": r.status}
            for r in rems
        ],
    }


@router.delete("/account")
def delete_account(
    response: Response,
    pair: Tuple[User, AuthSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> dict:
    user, _ = pair
    docs = db.execute(select(Document).where(Document.user_id == user.id)).scalars().all()
    storage_ids = [d.storage_identifier for d in docs]
    db.delete(user)
    db.commit()
    for storage_id in storage_ids:
        still_used = db.execute(
            select(Document.id).where(Document.storage_identifier == storage_id).limit(1)
        ).scalar_one_or_none()
        if still_used is None:
            delete_private_file(settings.resolved_upload_dir, storage_id)
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return {"deleted": True}
