from __future__ import annotations

import json
import math
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional, Union

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth_deps import get_current_user
from app.config import Settings
from app.db.database import get_db, get_session_factory
from app.db.models import (
    AgentActivityRow,
    Claim,
    ClaimDocument,
    ClaimHistoryEvent,
    ClaimReportVersion,
    Document,
    Product,
    ResearchSourceRow,
    User,
)
from app.dependencies import (
    get_agent_orchestrator,
    get_app_settings,
    get_claim_store,
    get_email_service,
    get_rejection_service,
)
from app.exceptions import AppError
from app.schemas.claim import (
    AgentStatusResponse,
    AssessmentResponse,
    ClaimAssessRequest,
    ClaimEmailRequest,
    IssueDetails,
    RejectionAssistRequest,
)
from app.schemas.invoice import ExtractedInvoice, InvoiceUploadResponse
from app.schemas.v2 import PersistentClaimCreateRequest, PersistentClaimUpdateRequest
from app.services.agent_orchestrator import ClaimPilotAgentOrchestrator
from app.services.email_service import EmailService
from app.services.pdf_report_service import generate_claim_report_pdf
from app.services.rejection_service import RejectionAssistService
from app.services.report_service import build_claim_report
from app.storage.claim_store import ClaimStore
from app.utils.filename import build_report_filename

router = APIRouter(prefix="/api/v2/claims", tags=["Persistent Claims"])


def _safe_json(raw: Optional[str], fallback):
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return fallback


def _serialize_claim_summary(c: Claim) -> dict:
    snap = _safe_json(c.product_snapshot_json, {})
    return {
        "id": c.id,
        "claim_reference": c.claim_reference,
        "product_id": c.product_id,
        "product_name": snap.get("product_name") or "Product",
        "brand": snap.get("brand"),
        "model_number": snap.get("model_number"),
        "issue_description": c.issue_description,
        "affected_component": c.affected_component,
        "investigation_status": c.investigation_status,
        "warranty_status": c.warranty_status,
        "preliminary_eligibility": c.preliminary_eligibility,
        "assessment_summary": c.assessment_summary,
        "claim_status": c.claim_status,
        "is_synthetic_sample": c.is_synthetic_sample,
        "submitted_at": c.submitted_at.isoformat() if c.submitted_at else None,
        "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
    }


def _serialize_claim_detail(c: Claim, db: Session) -> dict:
    base = _serialize_claim_summary(c)
    doc_links = db.execute(select(ClaimDocument).where(ClaimDocument.claim_id == c.id)).scalars().all()
    doc_ids = [dl.document_id for dl in doc_links]
    docs = (
        db.execute(select(Document).where(Document.id.in_(doc_ids), Document.user_id == c.user_id)).scalars().all()
        if doc_ids
        else []
    )
    sources = db.execute(select(ResearchSourceRow).where(ResearchSourceRow.claim_id == c.id).order_by(ResearchSourceRow.citation_index)).scalars().all()
    activities = db.execute(select(AgentActivityRow).where(AgentActivityRow.claim_id == c.id)).scalars().all()
    history = db.execute(select(ClaimHistoryEvent).where(ClaimHistoryEvent.claim_id == c.id).order_by(ClaimHistoryEvent.created_at.desc())).scalars().all()
    versions = db.execute(select(ClaimReportVersion).where(ClaimReportVersion.claim_id == c.id).order_by(ClaimReportVersion.version_number.desc())).scalars().all()

    base.update({
        "product_snapshot": _safe_json(c.product_snapshot_json, {}),
        "issue_start_date": c.issue_start_date,
        "reported_damage": c.reported_damage,
        "liquid_damage": c.liquid_damage,
        "previous_repair_details": c.previous_repair_details,
        "modifications": c.modifications,
        "additional_details": c.additional_details,
        "extended_warranty_provider": c.extended_warranty_provider,
        "assessment": _safe_json(c.assessment_snapshot_json, None),
        "missing_evidence": _safe_json(c.missing_evidence_json, []),
        "recommended_actions": _safe_json(c.recommended_actions_json, []),
        "action_plan_state": _safe_json(c.action_plan_state_json, {}),
        "email_draft": _safe_json(c.email_draft_json, None),
        "rejection_analysis": _safe_json(c.rejection_analysis_json, None),
        "manufacturer_correspondence": c.manufacturer_correspondence,
        "attached_documents": [
            {
                "id": d.id,
                "display_name": d.display_name,
                "document_type": d.document_type,
                "mime_type": d.mime_type,
                "file_size": d.file_size,
                "uploaded_at": d.uploaded_at.isoformat(),
            }
            for d in docs
        ],
        "research_sources": [
            {
                "source_id": s.source_id,
                "citation_index": s.citation_index,
                "title": s.source_title,
                "url": s.source_url,
                "domain": s.source_domain,
                "source_type": s.source_type,
                "relevant_finding": s.relevant_finding,
                "applicable_region": s.applicable_region,
                "verification_status": s.verification_status,
                "retrieved_at": s.retrieved_at,
            }
            for s in sources
        ],
        "agent_activity": [
            {
                "execution_id": a.execution_id,
                "tool_name": a.tool_name,
                "title": a.title,
                "activity_summary": a.activity_summary,
                "result_summary": a.result_summary,
                "status": a.status,
                "sources_found": a.sources_found,
                "decision_note": a.decision_note,
                "started_at": a.started_at,
                "completed_at": a.completed_at,
                "error_category": a.error_category,
            }
            for a in activities
        ],
        "history": [
            {
                "id": h.id,
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "update_source": h.update_source,
                "note": h.note,
                "created_at": h.created_at.isoformat(),
            }
            for h in history
        ],
        "report_versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
    })
    return base


def _product_to_snapshot(p: Product) -> dict:
    return {
        "product_name": p.product_name,
        "brand": p.brand,
        "manufacturer": p.manufacturer,
        "model_number": p.model_number,
        "product_category": p.category,
        "serial_number": p.serial_number,
        "purchase_date": p.purchase_date,
        "purchase_price": float(p.purchase_price) if p.purchase_price is not None else None,
        "currency": p.currency or "INR",
        "seller_name": p.seller_name,
        "invoice_number": p.invoice_number,
        "warranty_provider": p.warranty_provider,
        "warranty_information": (
            f"{p.warranty_duration_months} months standard warranty"
            if p.warranty_duration_months
            else None
        ),
        "extended_warranty_info": p.extended_warranty_details,
        "country_region": "India",
    }


def _persist_assessment_to_db(claim_id: str, user_id: str, assessment: AssessmentResponse, settings: Settings) -> None:
    session_factory = get_session_factory()
    db = session_factory()
    try:
        claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user_id)).scalar_one_or_none()
        if claim is None:
            return
        prev_status = claim.claim_status
        claim.product_snapshot_json = json.dumps(assessment.invoice.model_dump())
        claim.affected_component = assessment.issue.affected_component
        claim.investigation_status = "completed"
        claim.warranty_status = assessment.warranty.status
        claim.preliminary_eligibility = assessment.eligibility.status
        claim.assessment_summary = assessment.eligibility.summary
        claim.assessment_snapshot_json = json.dumps(assessment.model_dump())
        claim.missing_evidence_json = json.dumps(assessment.missing_information)
        claim.recommended_actions_json = json.dumps(assessment.next_steps)

        if assessment.eligibility.status == "INSUFFICIENT_INFORMATION":
            new_status = "additional_evidence_required"
        else:
            new_status = "assessment_completed"
        if claim.claim_status in {"draft", "investigation_in_progress", "additional_evidence_required"}:
            claim.claim_status = new_status

        # Replace sources for this execution cleanly
        for old_s in db.execute(select(ResearchSourceRow).where(ResearchSourceRow.claim_id == claim.id)).scalars().all():
            db.delete(old_s)
        for src in assessment.evidence:
            db.add(
                ResearchSourceRow(
                    claim_id=claim.id,
                    source_id=src.source_id,
                    citation_index=src.citation_index,
                    source_title=src.title,
                    source_url=src.url,
                    source_domain=src.domain,
                    source_type=src.policy_type,
                    relevant_finding=src.excerpt,
                    applicable_region=src.region,
                    applicable_product=src.product_category,
                    verification_status=src.verification_status,
                    retrieved_at=src.retrieval_date,
                )
            )

        exec_id = str(uuid.uuid4())
        for step in assessment.agent_trace:
            db.add(
                AgentActivityRow(
                    claim_id=claim.id,
                    execution_id=exec_id,
                    tool_name=step.tool_name,
                    title=step.title,
                    activity_summary=step.action_summary,
                    result_summary=step.result_summary,
                    status=step.status,
                    sources_found=step.sources_found,
                    decision_note=step.decision_note,
                    started_at=step.started_at,
                    completed_at=step.completed_at,
                    error_category=step.error_message[:75] if step.error_message else None,
                )
            )

        # Save report snapshot version
        existing_versions = db.execute(
            select(ClaimReportVersion).where(ClaimReportVersion.claim_id == claim.id)
        ).scalars().all()
        next_ver = len(existing_versions) + 1
        rep = build_claim_report(assessment, timezone_name=settings.timezone)
        db.add(
            ClaimReportVersion(
                claim_id=claim.id,
                version_number=next_ver,
                report_snapshot_json=json.dumps(rep.model_dump()),
            )
        )

        # Sync warranty dates back to linked product if previously unverified/missing
        if claim.product_id and assessment.warranty.end_date:
            prod = db.execute(select(Product).where(Product.id == claim.product_id, Product.user_id == user_id)).scalar_one_or_none()
            if prod and not prod.warranty_expiry_date:
                prod.warranty_expiry_date = assessment.warranty.end_date
                prod.warranty_duration_months = assessment.warranty.duration_months
                prod.warranty_start_date = assessment.warranty.start_date
                prod.warranty_verification_status = "provisional" if assessment.warranty.is_provisional else "verified"

        db.add(
            ClaimHistoryEvent(
                claim_id=claim.id,
                previous_status=prev_status,
                new_status=claim.claim_status,
                update_source="system",
                note=f"Agent investigation completed ({assessment.active_scenario or 'standard'}). {len(assessment.evidence)} source(s) reviewed.",
            )
        )
        db.commit()
    finally:
        db.close()


@router.get("")
def list_claims(
    search: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Union[list[dict], dict]:
    stmt = select(Claim).where(Claim.user_id == user.id)
    if status:
        stmt = stmt.where(Claim.claim_status == status)
    if product_id:
        stmt = stmt.where(Claim.product_id == product_id)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Claim.claim_reference.ilike(like),
                Claim.issue_description.ilike(like),
                Claim.product_snapshot_json.ilike(like),
            )
        )

    if page is not None:
        total_items = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        rows = db.execute(
            stmt.order_by(Claim.updated_at.desc(), Claim.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars().all()
        return {
            "items": [_serialize_claim_summary(c) for c in rows],
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
        }

    rows = db.execute(stmt.order_by(Claim.updated_at.desc(), Claim.id.desc())).scalars().all()
    return [_serialize_claim_summary(c) for c in rows]


@router.post("", status_code=201)
def create_persistent_claim(
    payload: PersistentClaimCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    snapshot = dict(payload.product_snapshot or {})
    linked_product: Optional[Product] = None

    if payload.product_id:
        linked_product = db.execute(
            select(Product).where(Product.id == payload.product_id, Product.user_id == user.id)
        ).scalar_one_or_none()
        if linked_product is None:
            raise AppError(404, "PRODUCT_NOT_FOUND", "Selected product was not found.")
        if not snapshot:
            snapshot = _product_to_snapshot(linked_product)

    claim_id = str(uuid.uuid4())
    claim_ref = ClaimStore.generate_claim_reference(claim_id)
    claim = Claim(
        id=claim_id,
        claim_reference=claim_ref,
        user_id=user.id,
        product_id=linked_product.id if linked_product else None,
        product_snapshot_json=json.dumps(snapshot),
        issue_description=payload.issue_description.strip(),
        issue_start_date=payload.issue_start_date,
        reported_damage=payload.reported_damage,
        liquid_damage=payload.liquid_damage,
        previous_repair_details=payload.previous_repair_details,
        modifications=payload.modifications,
        additional_details=payload.additional_details,
        extended_warranty_provider=payload.extended_warranty_provider,
        claim_status="draft",
        investigation_status="draft",
        is_synthetic_sample=payload.is_synthetic_sample,
    )
    db.add(claim)
    db.flush()

    # Automatically attach product's existing invoice documents (Case I reuse!)
    if linked_product is not None:
        docs = db.execute(
            select(Document).where(Document.product_id == linked_product.id, Document.user_id == user.id)
        ).scalars().all()
        for d in docs:
            db.add(ClaimDocument(claim_id=claim.id, document_id=d.id))

    db.add(
        ClaimHistoryEvent(
            claim_id=claim.id,
            previous_status=None,
            new_status="draft",
            update_source="user",
            note=(
                f"Claim created from registered product '{linked_product.product_name}' (existing records reused)."
                if linked_product
                else "New claim draft created."
            ),
        )
    )
    db.commit()
    db.refresh(claim)
    return _serialize_claim_detail(claim, db)


@router.get("/{claim_id}")
def get_persistent_claim(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim not found.")
    return _serialize_claim_detail(claim, db)


@router.patch("/{claim_id}")
def update_persistent_claim(
    claim_id: str,
    payload: PersistentClaimUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim not found.")

    data = payload.model_dump(exclude_unset=True)
    if "issue_description" in data and data["issue_description"] is not None:
        claim.issue_description = data["issue_description"].strip()
    for field in (
        "issue_start_date",
        "reported_damage",
        "liquid_damage",
        "previous_repair_details",
        "modifications",
        "additional_details",
        "extended_warranty_provider",
        "manufacturer_correspondence",
    ):
        if field in data:
            setattr(claim, field, data[field])

    if "action_plan_state" in data and data["action_plan_state"] is not None:
        claim.action_plan_state_json = json.dumps(data["action_plan_state"])

    if "email_draft" in data and data["email_draft"] is not None:
        claim.email_draft_json = json.dumps(data["email_draft"])

    if "claim_status" in data and data["claim_status"] and data["claim_status"] != claim.claim_status:
        prev = claim.claim_status
        new_st = data["claim_status"]
        claim.claim_status = new_st
        now = datetime.now(timezone.utc)
        if new_st == "submitted_by_user" and claim.submitted_at is None:
            claim.submitted_at = now
        if new_st in {"resolved", "accepted"} and claim.resolved_at is None:
            claim.resolved_at = now
        db.add(
            ClaimHistoryEvent(
                claim_id=claim.id,
                previous_status=prev,
                new_status=new_st,
                update_source="user",
                note=(data.get("status_note") or f"Status updated to {new_st.replace('_', ' ')}.").strip(),
            )
        )

    db.commit()
    db.refresh(claim)
    return _serialize_claim_detail(claim, db)


@router.post("/{claim_id}/investigate", response_model=AgentStatusResponse)
def start_persistent_investigation(
    claim_id: str,
    use_fallback_model: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    store: ClaimStore = Depends(get_claim_store),
    orchestrator: ClaimPilotAgentOrchestrator = Depends(get_agent_orchestrator),
) -> AgentStatusResponse:
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim not found.")
    if len((claim.issue_description or "").strip()) < 10:
        raise AppError(400, "ISSUE_TOO_SHORT", "Please describe the product issue in at least 10 characters before starting the agent.")

    snap = _safe_json(claim.product_snapshot_json, {})
    invoice = ExtractedInvoice(**{k: v for k, v in snap.items() if k in ExtractedInvoice.model_fields})

    # Ensure in-memory runtime record exists for live polling
    if store.get(claim.id) is None:
        up = InvoiceUploadResponse(
            claim_id=claim.id,
            filename="registered_product_record",
            extracted_invoice=invoice,
            is_demo=settings.demo_mode and not settings.tavily_configured,
            is_synthetic_sample=claim.is_synthetic_sample,
        )
        rec = store.create(up, is_demo=up.is_demo, is_synthetic_sample=claim.is_synthetic_sample)
        rec.claim_reference = claim.claim_reference

    req = ClaimAssessRequest(
        claim_id=claim.id,
        corrected_invoice=invoice,
        issue_description=claim.issue_description,
        issue_details=IssueDetails(
            issue_start_date=claim.issue_start_date,
            physical_damage=claim.reported_damage,  # type: ignore[arg-type]
            liquid_damage=claim.liquid_damage,  # type: ignore[arg-type]
            previous_repair=claim.previous_repair_details,  # type: ignore[arg-type]
            modifications=claim.modifications,  # type: ignore[arg-type]
            additional_details=claim.additional_details,
            extended_warranty_provider=claim.extended_warranty_provider,
        ),
        use_fallback_model=use_fallback_model,
    )

    prev = claim.claim_status
    claim.claim_status = "investigation_in_progress"
    claim.investigation_status = "running"
    db.add(
        ClaimHistoryEvent(
            claim_id=claim.id,
            previous_status=prev,
            new_status="investigation_in_progress",
            update_source="system",
            note="Autonomous AI agent investigation launched.",
        )
    )
    db.commit()

    is_demo = settings.demo_mode and not settings.tavily_configured
    status = AgentStatusResponse(claim_id=claim.id, run_state="running")
    store.set_agent_status(claim.id, status)
    store.reset_cancel(claim.id)
    store.save_pending_request(claim.id, req)

    def _worker() -> None:
        try:
            assessment = orchestrator.run_investigation(
                claim.id,
                claim.claim_reference,
                req,
                is_demo_claim=is_demo,
                is_synthetic_sample=claim.is_synthetic_sample,
                emit_progress=True,
            )
            if assessment is not None:
                _persist_assessment_to_db(claim.id, user.id, assessment, settings)
        except Exception as exc:
            err_msg = getattr(exc, "message", "Agent investigation failed. Your draft is preserved; please retry.")
            err_code = str(getattr(exc, "code", "") or "")
            fallback_eligible = bool(getattr(exc, "fallback_eligible", False))
            can_fallback = bool(fallback_eligible and not use_fallback_model and not err_code.startswith("TAVILY_"))
            store.update_agent_status(
                claim.id,
                run_state="failed",
                error_message=err_msg,
                can_retry=True,
                can_retry_fallback=can_fallback,
            )
            s_db = get_session_factory()()
            try:
                c_row = s_db.execute(select(Claim).where(Claim.id == claim.id)).scalar_one_or_none()
                if c_row:
                    c_row.investigation_status = "failed"
                    s_db.commit()
            finally:
                s_db.close()

    threading.Thread(target=_worker, daemon=True, name=f"cp-v2-agent-{claim.id[:8]}").start()
    return store.get(claim.id).agent_status or status


@router.get("/{claim_id}/report.pdf")
def download_persistent_claim_pdf(
    claim_id: str,
    theme: str = Query(default="light"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None or not claim.assessment_snapshot_json:
        raise AppError(404, "REPORT_NOT_READY", "Complete the agent investigation before downloading the PDF report.")

    assessment = AssessmentResponse.model_validate_json(claim.assessment_snapshot_json)
    report = build_claim_report(assessment, timezone_name=settings.timezone)
    pdf_bytes = generate_claim_report_pdf(
        report,
        claimant={
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "country": user.country,
        },
        version_number=max(1, len(claim.report_versions)),
        theme=theme,
    )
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


@router.post("/{claim_id}/email")
def generate_persistent_claim_email(
    claim_id: str,
    payload: ClaimEmailRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> dict:
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None or not claim.assessment_snapshot_json:
        raise AppError(409, "ASSESSMENT_REQUIRED", "Complete the investigation before generating an email draft.")

    assessment = AssessmentResponse.model_validate_json(claim.assessment_snapshot_json)
    draft = email_service.generate_email(
        assessment,
        payload.purpose,
        payload.recipient,
        issue_override=payload.issue_override,
        allow_cautious_draft=payload.allow_cautious_draft,
    )
    result = draft.model_dump()
    if not draft.clarification_required:
        claim.email_draft_json = json.dumps(result)
        if claim.claim_status == "assessment_completed":
            prev = claim.claim_status
            claim.claim_status = "claim_package_prepared"
            db.add(
                ClaimHistoryEvent(
                    claim_id=claim.id,
                    previous_status=prev,
                    new_status="claim_package_prepared",
                    update_source="system",
                    note="Claim email draft prepared for user review.",
                )
            )
        db.commit()
    return result


@router.post("/{claim_id}/rejection-assist")
def analyze_persistent_rejection(
    claim_id: str,
    payload: RejectionAssistRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rejection_service: RejectionAssistService = Depends(get_rejection_service),
) -> dict:
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None or not claim.assessment_snapshot_json:
        raise AppError(409, "ASSESSMENT_REQUIRED", "Complete the initial assessment before analyzing rejection correspondence.")

    assessment = AssessmentResponse.model_validate_json(claim.assessment_snapshot_json)
    analysis = rejection_service.analyze_rejection(
        assessment,
        payload.rejection_reason,
        payload.manufacturer_response_date,
    )
    prev = claim.claim_status
    claim.claim_status = "rejected"
    claim.manufacturer_correspondence = payload.rejection_reason
    claim.rejection_analysis_json = json.dumps(analysis.model_dump())
    db.add(
        ClaimHistoryEvent(
            claim_id=claim.id,
            previous_status=prev,
            new_status="rejected",
            update_source="user",
            note="Rejection correspondence recorded; AI recovery analysis generated.",
        )
    )
    db.commit()
    return analysis.model_dump()


@router.delete("/{claim_id}")
def delete_persistent_claim(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = db.execute(select(Claim).where(Claim.id == claim_id, Claim.user_id == user.id)).scalar_one_or_none()
    if claim is None:
        raise AppError(404, "CLAIM_NOT_FOUND", "Claim not found.")
    db.delete(claim)
    db.commit()
    return {"deleted": True, "claim_id": claim_id}
