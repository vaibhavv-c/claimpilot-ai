from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from app.config import Settings
from app.dependencies import (
    get_agent_orchestrator,
    get_app_settings,
    get_claim_store,
    get_email_service,
    get_rate_limiter,
    get_rejection_service,
)
from app.exceptions import AppError
from app.schemas.claim import (
    AgentStatusResponse,
    AssessmentResponse,
    ChecklistToggleRequest,
    ClaimAssessRequest,
    ClaimEmailRequest,
    ClaimEmailResponse,
    ClaimReportResponse,
    ClarificationSubmitRequest,
    RejectionAssistRequest,
    RejectionAssistResponse,
)
from app.services.agent_orchestrator import ClaimPilotAgentOrchestrator
from app.services.email_service import EmailService
from app.services.pdf_report_service import generate_claim_report_pdf
from app.services.rejection_service import RejectionAssistService
from app.services.report_service import build_claim_report
from app.storage.claim_store import ClaimStore
from app.utils.filename import build_report_filename
from app.utils.rate_limit import InMemoryRateLimiter, get_client_key

router = APIRouter(prefix="/api/claim", tags=["Claim"])


@router.post(
    "/assess",
    response_model=AssessmentResponse,
    summary="Run adaptive agent investigation synchronously and return assessment",
)
def assess_claim(
    request: Request,
    payload: ClaimAssessRequest,
    settings: Settings = Depends(get_app_settings),
    store: ClaimStore = Depends(get_claim_store),
    orchestrator: ClaimPilotAgentOrchestrator = Depends(get_agent_orchestrator),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> AssessmentResponse:
    rate_limiter.check(get_client_key(request, "assess"), settings.rate_limit_requests_per_minute)

    record = store.get(payload.claim_id)
    if record is None:
        raise AppError(
            404,
            "CLAIM_NOT_FOUND",
            "Claim session was not found or has expired. Please upload your invoice again to start a new claim.",
        )

    assessment = orchestrator.run_investigation(
        claim_id=record.claim_id,
        claim_reference=record.claim_reference,
        request=payload,
        is_demo_claim=record.is_demo,
        is_synthetic_sample=record.is_synthetic_sample,
        emit_progress=True,
    )
    if assessment is None:
        raise AppError(
            409,
            "CLARIFICATION_REQUIRED",
            "The agent paused because essential product details are missing. Please provide clarification to continue.",
        )
    return assessment


@router.post(
    "/agent/start",
    response_model=AgentStatusResponse,
    summary="Start adaptive ClaimPilot AI agent investigation asynchronously for live progress",
)
def start_agent_investigation(
    request: Request,
    payload: ClaimAssessRequest,
    settings: Settings = Depends(get_app_settings),
    store: ClaimStore = Depends(get_claim_store),
    orchestrator: ClaimPilotAgentOrchestrator = Depends(get_agent_orchestrator),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> AgentStatusResponse:
    rate_limiter.check(get_client_key(request, "assess"), settings.rate_limit_requests_per_minute)
    record = store.get(payload.claim_id)
    if record is None:
        raise AppError(
            404,
            "CLAIM_NOT_FOUND",
            "Claim session was not found or has expired. Please upload your invoice again.",
        )
    return orchestrator.start_background_investigation(
        claim_id=record.claim_id,
        claim_reference=record.claim_reference,
        request=payload,
        is_demo_claim=record.is_demo,
        is_synthetic_sample=record.is_synthetic_sample,
    )


@router.get(
    "/{claim_id}/agent/status",
    response_model=AgentStatusResponse,
    summary="Poll real-time agent tool execution trace and decisions",
)
def get_agent_status(
    claim_id: str,
    store: ClaimStore = Depends(get_claim_store),
) -> AgentStatusResponse:
    record = store.get(claim_id)
    if record is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session was not found or has expired.")
    if record.agent_status is None:
        return AgentStatusResponse(claim_id=claim_id)
    return record.agent_status


@router.post(
    "/{claim_id}/agent/clarify",
    response_model=AgentStatusResponse,
    summary="Submit targeted clarification answers and resume the agent investigation",
)
def submit_agent_clarification(
    claim_id: str,
    payload: ClarificationSubmitRequest,
    store: ClaimStore = Depends(get_claim_store),
    orchestrator: ClaimPilotAgentOrchestrator = Depends(get_agent_orchestrator),
) -> AgentStatusResponse:
    record = store.get(claim_id)
    if record is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session was not found or has expired.")
    if record.last_assess_request is None:
        raise AppError(409, "NO_PENDING_INVESTIGATION", "No paused investigation found for this claim.")

    updated_req = record.last_assess_request.model_copy(deep=True)
    for field, val in payload.answers.items():
        clean = val.strip()
        if clean and hasattr(updated_req.corrected_invoice, field):
            setattr(updated_req.corrected_invoice, field, clean)
            if field not in updated_req.user_modified_fields:
                updated_req.user_modified_fields.append(field)

    return orchestrator.start_background_investigation(
        claim_id=record.claim_id,
        claim_reference=record.claim_reference,
        request=updated_req,
        is_demo_claim=record.is_demo,
        is_synthetic_sample=record.is_synthetic_sample,
    )


@router.post(
    "/{claim_id}/agent/cancel",
    summary="Request cancellation of an in-flight agent investigation",
)
def cancel_agent_investigation(
    claim_id: str,
    store: ClaimStore = Depends(get_claim_store),
) -> dict:
    ok = store.request_cancel(claim_id)
    if not ok:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session was not found or has expired.")
    return {"cancelled": True, "claim_id": claim_id}


@router.get(
    "/{claim_id}/assessment",
    response_model=AssessmentResponse,
    summary="Fetch completed assessment after agent run finishes",
)
def get_assessment(
    claim_id: str,
    store: ClaimStore = Depends(get_claim_store),
) -> AssessmentResponse:
    record = store.get(claim_id)
    if record is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session was not found or has expired.")
    if record.assessment is None:
        raise AppError(409, "ASSESSMENT_REQUIRED", "Warranty assessment has not completed yet.")
    return record.assessment


@router.post(
    "/{claim_id}/checklist",
    response_model=AssessmentResponse,
    summary="Toggle user confirmation on an evidence readiness checklist item",
)
def toggle_checklist(
    claim_id: str,
    payload: ChecklistToggleRequest,
    store: ClaimStore = Depends(get_claim_store),
) -> AssessmentResponse:
    updated = store.toggle_checklist_item(claim_id, payload.item_id, payload.confirmed)
    if updated is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session or assessment was not found.")
    return updated


@router.get(
    "/{claim_id}/report",
    response_model=ClaimReportResponse,
    summary="Generate structured claim report from completed assessment",
)
def get_claim_report(
    claim_id: str,
    settings: Settings = Depends(get_app_settings),
    store: ClaimStore = Depends(get_claim_store),
) -> ClaimReportResponse:
    record = store.get(claim_id)
    if record is None:
        raise AppError(
            404,
            "CLAIM_NOT_FOUND",
            "Claim session was not found or has expired. Please upload your invoice again.",
        )
    if record.assessment is None:
        raise AppError(
            409,
            "ASSESSMENT_REQUIRED",
            "Warranty assessment has not been completed yet. Complete the assessment step before requesting a report.",
        )

    report = build_claim_report(record.assessment, timezone_name=settings.timezone)
    store.save_report(claim_id, report)
    return report


@router.get(
    "/{claim_id}/report.pdf",
    summary="Download theme-aware Warranty Claim Report PDF",
)
def download_claim_report_pdf(
    claim_id: str,
    theme: str = Query(default="light"),
    settings: Settings = Depends(get_app_settings),
    store: ClaimStore = Depends(get_claim_store),
) -> Response:
    record = store.get(claim_id)
    if record is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session was not found or has expired.")
    if record.assessment is None:
        raise AppError(409, "ASSESSMENT_REQUIRED", "Complete the assessment before downloading the PDF report.")

    report = build_claim_report(record.assessment, timezone_name=settings.timezone)
    store.save_report(claim_id, report)
    pdf_bytes = generate_claim_report_pdf(report, theme=theme)
    filename = build_report_filename(
        brand=report.product_details.brand or report.product_details.manufacturer,
        product_name=report.product_details.product_name,
        report_date=report.report_generated_date,
        claim_reference=report.claim_reference,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/{claim_id}/warranty.ics",
    summary="Download warranty expiry calendar reminder (.ics) when expiry date is known",
)
def download_warranty_calendar_reminder(
    claim_id: str,
    store: ClaimStore = Depends(get_claim_store),
) -> Response:
    record = store.get(claim_id)
    if record is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session was not found or has expired.")
    if record.assessment is None or not record.assessment.warranty.end_date:
        raise AppError(
            409,
            "EXPIRY_DATE_UNKNOWN",
            "Warranty expiry date is not reliably known for this claim, so a calendar reminder cannot be generated.",
        )

    end_date = date.fromisoformat(record.assessment.warranty.end_date)
    reminder_day = end_date - timedelta(days=14)
    if reminder_day < date.today():
        reminder_day = end_date

    product = (record.assessment.invoice.product_name or "Product").replace(",", " ")
    ref = record.assessment.claim_reference
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dt_start = reminder_day.strftime("%Y%m%d")
    dt_end = (reminder_day + timedelta(days=1)).strftime("%Y%m%d")

    ics = "\r\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ClaimPilot AI//Warranty Reminder//EN",
        "BEGIN:VEVENT",
        f"UID:{claim_id}@claimpilot.local",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{dt_start}",
        f"DTEND;VALUE=DATE:{dt_end}",
        f"SUMMARY:Warranty Expiry Check: {product}",
        f"DESCRIPTION:Estimated standard warranty ends {end_date.isoformat()} (Ref: {ref}). Verify exact manufacturer policy terms.",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ])
    return Response(
        content=ics.encode("utf-8"),
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="ClaimPilot_Warranty_{ref}.ics"'},
    )


@router.post(
    "/{claim_id}/email",
    response_model=ClaimEmailResponse,
    summary="Generate editable claim email draft from completed assessment",
)
def generate_claim_email(
    request: Request,
    claim_id: str,
    payload: ClaimEmailRequest,
    settings: Settings = Depends(get_app_settings),
    store: ClaimStore = Depends(get_claim_store),
    email_service: EmailService = Depends(get_email_service),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> ClaimEmailResponse:
    rate_limiter.check(get_client_key(request, "email"), settings.rate_limit_requests_per_minute)

    record = store.get(claim_id)
    if record is None:
        raise AppError(
            404,
            "CLAIM_NOT_FOUND",
            "Claim session was not found or has expired. Please upload your invoice again.",
        )
    if record.assessment is None:
        raise AppError(
            409,
            "ASSESSMENT_REQUIRED",
            "Warranty assessment has not been completed yet. Complete the assessment step before drafting an email.",
        )

    return email_service.generate_email(
        assessment=record.assessment,
        purpose=payload.purpose,
        recipient=payload.recipient,
        issue_override=payload.issue_override,
        allow_cautious_draft=payload.allow_cautious_draft,
    )


@router.post(
    "/{claim_id}/rejection-assist",
    response_model=RejectionAssistResponse,
    summary="Analyze a manufacturer rejection reason and draft a factual follow-up email",
)
def analyze_rejection(
    request: Request,
    claim_id: str,
    payload: RejectionAssistRequest,
    settings: Settings = Depends(get_app_settings),
    store: ClaimStore = Depends(get_claim_store),
    rejection_service: RejectionAssistService = Depends(get_rejection_service),
    rate_limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> RejectionAssistResponse:
    rate_limiter.check(get_client_key(request, "rejection"), settings.rate_limit_requests_per_minute)

    record = store.get(claim_id)
    if record is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim session was not found or has expired.")
    if record.assessment is None:
        raise AppError(409, "ASSESSMENT_REQUIRED", "Complete the warranty assessment before analyzing a rejection.")

    return rejection_service.analyze_rejection(
        assessment=record.assessment,
        rejection_reason=payload.rejection_reason,
        manufacturer_response_date=payload.manufacturer_response_date,
    )


@router.delete(
    "/{claim_id}",
    summary="Delete temporary claim data from memory",
)
def delete_claim(
    claim_id: str,
    store: ClaimStore = Depends(get_claim_store),
) -> dict:
    deleted = store.delete(claim_id)
    if not deleted:
        raise AppError(
            404,
            "CLAIM_NOT_FOUND",
            "Claim session was not found or has already been removed.",
        )
    return {"deleted": True, "claim_id": claim_id}
