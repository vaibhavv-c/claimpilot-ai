from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    app_env: str
    demo_mode: bool
    gemini_configured: bool
    tavily_configured: bool
    services_ready: bool
    message: str
    max_upload_mb: int = Field(default=10)
    timezone: str = Field(default="Asia/Kolkata")
