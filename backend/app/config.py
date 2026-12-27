from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | None) -> List[str]:
    raw = value or "http://localhost:5173,http://127.0.0.1:5173"
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


class Settings(BaseModel):
    app_env: str = Field(default="development")
    demo_mode: bool = Field(default=False)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-3.5-flash-lite")
    gemini_fallback_model: str = Field(default="gemini-2.5-flash-lite")
    google_client_id: str = Field(default="")
    tavily_api_key: str = Field(default="")
    allowed_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    claim_ttl_minutes: int = Field(default=120, ge=5, le=1440)
    max_upload_mb: int = Field(default=10, ge=1, le=25)
    max_claims_in_memory: int = Field(default=200, ge=10, le=2000)
    gemini_timeout_seconds: float = Field(default=45.0)
    tavily_timeout_seconds: float = Field(default=20.0)
    max_retries: int = Field(default=2)
    retry_backoff_base_seconds: float = Field(default=1.0)
    rate_limit_requests_per_minute: int = Field(default=60)
    rate_limit_upload_per_minute: int = Field(default=20)
    policy_cache_ttl_minutes: int = Field(default=60, ge=5, le=720)
    agent_max_iterations: int = Field(default=12, ge=4, le=20)
    persistent_data_dir: str = Field(default="")
    database_url: str = Field(default="")
    upload_storage_dir: str = Field(default="")
    session_cookie_name: str = Field(default="cp_session")
    session_ttl_hours: int = Field(default=24, ge=1, le=168)
    remember_me_ttl_days: int = Field(default=14, ge=1, le=90)
    cookie_secure: bool = Field(default=False)
    cookie_samesite: str = Field(default="lax")
    rate_limit_auth_per_minute: int = Field(default=15)
    timezone: str = Field(default="Asia/Kolkata")

    @property
    def _base_data_dir(self) -> Path:
        if self.persistent_data_dir.strip():
            base = Path(self.persistent_data_dir.strip())
        else:
            base = BACKEND_DIR / "data"
        base.mkdir(parents=True, exist_ok=True)
        return base

    @property
    def resolved_database_url(self) -> str:
        if self.database_url.strip():
            return self.database_url.strip()
        default_path = self._base_data_dir / "claimpilot.db"
        default_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{default_path}"

    @property
    def resolved_upload_dir(self) -> Path:
        path = Path(self.upload_storage_dir.strip()) if self.upload_storage_dir.strip() else (self._base_data_dir / "vault")
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def tavily_configured(self) -> bool:
        return bool(self.tavily_api_key.strip())

    @property
    def google_auth_configured(self) -> bool:
        return bool(self.google_client_id.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    ttl_raw = os.getenv("CLAIM_TTL_MINUTES", "120").strip()
    upload_raw = os.getenv("MAX_UPLOAD_MB", "10").strip()
    return Settings(
        app_env=os.getenv("APP_ENV", "development").strip() or "development",
        demo_mode=_parse_bool(os.getenv("DEMO_MODE"), default=False),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        gemini_fallback_model=os.getenv("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash-lite").strip() or "gemini-2.5-flash-lite",
        google_client_id=os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        tavily_api_key=os.getenv("TAVILY_API_KEY", "").strip(),
        allowed_origins=_parse_origins(os.getenv("ALLOWED_ORIGINS")),
        claim_ttl_minutes=int(ttl_raw) if ttl_raw.isdigit() else 120,
        max_upload_mb=int(upload_raw) if upload_raw.isdigit() else 10,
        persistent_data_dir=os.getenv("PERSISTENT_DATA_DIR", "").strip(),
        database_url=os.getenv("DATABASE_URL", "").strip(),
        upload_storage_dir=os.getenv("UPLOAD_STORAGE_DIR", "").strip(),
        cookie_secure=_parse_bool(os.getenv("COOKIE_SECURE"), default=False),
        cookie_samesite=(os.getenv("COOKIE_SAMESITE", "lax").strip().lower() or "lax"),
    )
