from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.db.database import init_db
from app.db.migrations import run_safe_migrations
from app.exceptions import AppError
from app.routes import auth, claim, claims_v2, dashboard, documents, health, invoice, products, reminders

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("claimpilot")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Initialize SQLite tables non-destructively and align Alembic baseline
    init_db()
    try:
        run_safe_migrations(create_backup=False)
    except Exception as exc:
        logger.warning("Alembic startup check skipped: %s", type(exc).__name__)
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="ClaimPilot AI V2 API",
        description=(
            "Autonomous AI-powered warranty lifecycle management and claim investigation API. "
            "Supports authenticated persistent SQLite accounts and isolated guest demonstrations."
        ),
        version="2.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    def _error_response(
        request: Request,
        status_code: int,
        code: str,
        message: str,
        *,
        retryable: bool = False,
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex[:16]
        return JSONResponse(
            status_code=status_code,
            headers={"X-Request-ID": req_id},
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "retryable": retryable,
                    "request_id": req_id,
                }
            },
        )

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return _error_response(request, exc.status_code, exc.code, exc.message, retryable=exc.retryable)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        msg = first.get("msg", "Invalid request payload.")
        friendly = f"Validation failed for '{loc}': {msg}" if loc else f"Validation failed: {msg}"
        return _error_response(request, 422, "VALIDATION_ERROR", friendly, retryable=False)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "NOT_FOUND" if exc.status_code == 404 else f"HTTP_{exc.status_code}"
        message = str(exc.detail) if exc.detail else "Request could not be completed."
        return _error_response(
            request,
            exc.status_code,
            code,
            message,
            retryable=exc.status_code in (429, 502, 503, 504),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled exception: %s", type(exc).__name__)
        return _error_response(
            request,
            500,
            "INTERNAL_SERVER_ERROR",
            "An unexpected server error occurred. Please try again.",
            retryable=True,
        )

    # Core & guest routes
    app.include_router(health.router)
    app.include_router(invoice.router)
    app.include_router(claim.router)

    # V2 Authenticated persistent routes
    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(products.router)
    app.include_router(documents.router)
    app.include_router(claims_v2.router)
    app.include_router(reminders.router)

    @app.get("/", tags=["Root"])
    def root() -> dict:
        return {
            "name": "ClaimPilot AI V2 API",
            "tagline": "Warranty claims, without the guesswork.",
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
