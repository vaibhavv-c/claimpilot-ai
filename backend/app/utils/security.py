from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from pathlib import Path
from typing import Tuple

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError

from app.exceptions import AppError

_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_session_tokens() -> Tuple[str, str, str]:
    """Return (raw_session_token, sha256_token_hash, csrf_token)."""
    raw = secrets.token_urlsafe(32)
    token_hash = hash_session_token(raw)
    csrf = secrets.token_urlsafe(24)
    return raw, token_hash, csrf


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_csrf_token(expected: str, provided: str | None) -> bool:
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided.strip())


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save_private_file(storage_dir: Path, data: bytes, extension: str) -> str:
    """Save validated bytes atomically outside public web root under an unpredictable UUID identifier."""
    safe_ext = "".join(ch for ch in extension.lower() if ch.isalnum() or ch == ".")[:10]
    if safe_ext and not safe_ext.startswith("."):
        safe_ext = f".{safe_ext}"
    identifier = f"{uuid.uuid4().hex}{safe_ext}"
    root = storage_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = (root / identifier).resolve()
    if root not in target.parents:
        raise AppError(400, "INVALID_PATH", "Invalid storage path.")
    tmp_target = (root / f".{identifier}.tmp").resolve()
    try:
        tmp_target.write_bytes(data)
        tmp_target.replace(target)
    except OSError:
        tmp_target.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise AppError(500, "STORAGE_WRITE_FAILED", "Could not store uploaded document safely.", retryable=True)
    return identifier


def resolve_private_file(storage_dir: Path, storage_identifier: str) -> Path:
    root = storage_dir.resolve()
    # Reject any traversal components
    if "/" in storage_identifier or "\\" in storage_identifier or ".." in storage_identifier:
        raise AppError(400, "INVALID_STORAGE_ID", "Invalid document identifier.")
    target = (root / storage_identifier).resolve()
    if root not in target.parents or not target.exists():
        raise AppError(404, "DOCUMENT_FILE_MISSING", "Stored document file could not be found.")
    return target


def delete_private_file(storage_dir: Path, storage_identifier: str) -> None:
    try:
        target = resolve_private_file(storage_dir, storage_identifier)
        target.unlink(missing_ok=True)
    except AppError:
        return
