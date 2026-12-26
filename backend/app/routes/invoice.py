from __future__ import annotations

import anyio
from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import Response

from app.config import Settings
from app.dependencies import get_app_settings, get_invoice_service, get_rate_limiter
from app.exceptions import AppError
from app.schemas.invoice import InvoiceUploadResponse
from app.services.invoice_service import InvoiceService
from app.utils.file_validation import validate_and_inspect_upload
from app.utils.rate_limit import InMemoryRateLimiter, get_client_key
from app.utils.sample_invoice import generate_synthetic_samsung_invoice_pdf

router = APIRouter(prefix="/api/invoice", tags=["Invoice"])


@router.post(
    "/upload",
    response_model=InvoiceUploadResponse,
    summary="Upload and extract invoice details",
)
async def upload_invoice(
    request: Request,
    file: UploadFile = File(...),
    settings: Settings = Depends(get_app_settings),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> InvoiceUploadResponse:
    rate_limiter.check(get_client_key(request, "upload"), settings.rate_limit_upload_per_minute)

    try:
        # Read at most max_upload_bytes + 1 so huge payloads don't exhaust memory
        raw_bytes = await file.read(settings.max_upload_bytes + 1)
    finally:
        await file.close()

    validated = await anyio.to_thread.run_sync(
        lambda: validate_and_inspect_upload(
            filename=file.filename,
            declared_content_type=file.content_type,
            data=raw_bytes,
            max_upload_bytes=settings.max_upload_bytes,
        )
    )
    return await anyio.to_thread.run_sync(invoice_service.process_uploaded_invoice, validated)


@router.get(
    "/sample-pdf",
    summary="Download synthetic sample Samsung Galaxy S24 invoice PDF",
)
def download_sample_invoice_pdf() -> Response:
    pdf_bytes = generate_synthetic_samsung_invoice_pdf()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="SYNTHETIC_SAMPLE_Samsung_S24_Invoice.pdf"'
        },
    )


@router.post(
    "/sample-live",
    response_model=InvoiceUploadResponse,
    summary="Run LIVE Gemini extraction on the synthetic sample invoice PDF",
)
def load_sample_live_invoice(
    request: Request,
    settings: Settings = Depends(get_app_settings),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> InvoiceUploadResponse:
    rate_limiter.check(get_client_key(request, "upload"), settings.rate_limit_upload_per_minute)
    return invoice_service.process_synthetic_sample_live()


@router.post(
    "/demo",
    response_model=InvoiceUploadResponse,
    summary="Load synthetic sample invoice (DEMO_MODE only)",
)
def load_demo_invoice(
    settings: Settings = Depends(get_app_settings),
    invoice_service: InvoiceService = Depends(get_invoice_service),
) -> InvoiceUploadResponse:
    if not settings.demo_mode:
        raise AppError(
            403,
            "DEMO_MODE_DISABLED",
            "Demonstration mode is disabled on this server. Upload a real invoice or enable DEMO_MODE=true in backend/.env.",
        )
    return invoice_service.create_demo_claim()
