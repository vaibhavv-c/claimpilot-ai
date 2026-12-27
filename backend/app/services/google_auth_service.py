from __future__ import annotations

import hashlib
import logging
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional

from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import Settings
from app.exceptions import AppError

logger = logging.getLogger("claimpilot.google_auth")

_VALID_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
_MAX_CLOCK_SKEW_SECONDS = 60
_DEFAULT_REPLAY_TTL_SECONDS = 3600
_MAX_REPLAY_CACHE_ENTRIES = 10000

_replay_lock = threading.Lock()
_seen_token_exp: Dict[str, float] = {}


def clear_replay_cache() -> None:
    """Clear the in-memory ID token replay cache (used by tests)."""
    with _replay_lock:
        _seen_token_exp.clear()


def _check_and_record_replay(key: str, expires_at: float) -> None:
    """Reject previously seen Google ID tokens within their validity window."""
    now = time.time()
    with _replay_lock:
        # Prune expired entries first
        if len(_seen_token_exp) >= _MAX_REPLAY_CACHE_ENTRIES:
            expired = [k for k, exp in _seen_token_exp.items() if exp <= now]
            for k in expired:
                _seen_token_exp.pop(k, None)
            # If still at capacity, evict the soonest-to-expire entry
            if len(_seen_token_exp) >= _MAX_REPLAY_CACHE_ENTRIES:
                oldest_key = min(_seen_token_exp, key=_seen_token_exp.__getitem__)
                _seen_token_exp.pop(oldest_key, None)

        prev_exp = _seen_token_exp.get(key)
        if prev_exp is not None and prev_exp > now:
            logger.warning("Replayed Google ID token rejected")
            raise AppError(
                401,
                "REPLAYED_GOOGLE_TOKEN",
                "This Google sign-in token has already been used. Please sign in again.",
                retryable=False,
            )
        _seen_token_exp[key] = max(expires_at, now + 60)


@dataclass(frozen=True)
class VerifiedGoogleIdentity:
    sub: str
    email: str
    email_verified: bool
    name: str
    picture: Optional[str] = None


def verify_google_id_token(raw_credential: str, settings: Settings) -> VerifiedGoogleIdentity:
    """
    Cryptographically verify a Google Identity Services ID token.
    Validates signature, audience (GOOGLE_CLIENT_ID), issuer, expiration,
    issued-at skew, email_verified, and per-process replay protection.
    Never logs raw tokens.
    """
    if not settings.google_auth_configured:
        raise AppError(
            503,
            "GOOGLE_AUTH_NOT_CONFIGURED",
            "Google Sign-In is not configured on the server yet.",
            retryable=False,
        )

    token = (raw_credential or "").strip()
    if not token or len(token) > 4096:
        raise AppError(
            401,
            "INVALID_GOOGLE_TOKEN",
            "Invalid or missing Google sign-in token.",
            retryable=False,
        )

    try:
        claims = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            audience=settings.google_client_id,
        )
    except ValueError:
        logger.warning("Google ID token verification rejected (ValueError)")
        raise AppError(
            401,
            "INVALID_GOOGLE_TOKEN",
            "Your Google sign-in token is invalid or expired. Please try again.",
            retryable=False,
        )
    except GoogleAuthError as exc:
        logger.warning("Google auth transport error: %s", type(exc).__name__)
        raise AppError(
            503,
            "GOOGLE_AUTH_UNAVAILABLE",
            "Unable to verify your Google sign-in right now. Please try again.",
            retryable=True,
        )

    iss = str(claims.get("iss") or "").strip()
    if iss not in _VALID_ISSUERS:
        raise AppError(
            401,
            "INVALID_GOOGLE_TOKEN",
            "Google sign-in token issuer is not valid.",
            retryable=False,
        )

    now = time.time()
    raw_iat = claims.get("iat")
    if raw_iat is not None:
        try:
            iat = float(raw_iat)
        except (TypeError, ValueError):
            raise AppError(
                401,
                "INVALID_GOOGLE_TOKEN",
                "Google sign-in token has an invalid issue timestamp.",
                retryable=False,
            )
        if iat > now + _MAX_CLOCK_SKEW_SECONDS:
            raise AppError(
                401,
                "INVALID_GOOGLE_TOKEN",
                "Google sign-in token issue timestamp is invalid.",
                retryable=False,
            )

    raw_exp = claims.get("exp")
    if raw_exp is not None:
        try:
            exp = float(raw_exp)
        except (TypeError, ValueError):
            raise AppError(
                401,
                "INVALID_GOOGLE_TOKEN",
                "Google sign-in token has an invalid expiration timestamp.",
                retryable=False,
            )
    else:
        exp = now + _DEFAULT_REPLAY_TTL_SECONDS

    sub = str(claims.get("sub") or "").strip()
    email = str(claims.get("email") or "").strip().lower()
    email_verified = bool(claims.get("email_verified"))
    if not sub or not email:
        raise AppError(
            401,
            "INVALID_GOOGLE_TOKEN",
            "Google sign-in token is missing required account identity details.",
            retryable=False,
        )
    if not email_verified:
        raise AppError(
            403,
            "GOOGLE_EMAIL_UNVERIFIED",
            "Your Google account email address must be verified before signing in.",
            retryable=False,
        )

    # Replay protection: prefer JWT ID (`jti`) if supplied, else SHA-256 of the raw token
    jti = str(claims.get("jti") or "").strip()
    replay_key = f"jti:{jti}" if jti else f"sha256:{hashlib.sha256(token.encode('utf-8')).hexdigest()}"
    _check_and_record_replay(replay_key, exp)

    name = str(claims.get("name") or email.split("@")[0]).strip()[:120] or "ClaimPilot User"
    raw_pic = str(claims.get("picture") or "").strip()
    picture = raw_pic[:500] if raw_pic.startswith("https://") else None

    return VerifiedGoogleIdentity(
        sub=sub,
        email=email,
        email_verified=email_verified,
        name=name,
        picture=picture,
    )
