from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings
from app.dependencies import get_app_settings
from app.schemas.common import HealthResponse

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Backend health and configuration status")
def health_check(settings: Settings = Depends(get_app_settings)) -> HealthResponse:
    services_ready = settings.gemini_configured and settings.tavily_configured
    if settings.demo_mode and not services_ready:
        message = "Running in DEMO MODE with synthetic fixtures (live API keys not configured)."
    elif settings.demo_mode and services_ready:
        message = "Demo mode enabled; live Gemini and Tavily keys are also configured."
    elif services_ready:
        message = "All required AI and research services are configured."
    else:
        missing = []
        if not settings.gemini_configured:
            missing.append("GEMINI_API_KEY")
        if not settings.tavily_configured:
            missing.append("TAVILY_API_KEY")
        message = (
            f"Missing required backend configuration: {', '.join(missing)}. "
            "Add them to backend/.env or set DEMO_MODE=true for synthetic demonstration."
        )

    return HealthResponse(
        status="ok",
        app_env=settings.app_env,
        demo_mode=settings.demo_mode,
        gemini_configured=settings.gemini_configured,
        tavily_configured=settings.tavily_configured,
        services_ready=services_ready,
        message=message,
        max_upload_mb=settings.max_upload_mb,
        timezone=settings.timezone,
    )
