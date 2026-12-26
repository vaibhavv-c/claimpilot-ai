from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from app.schemas.claim import (
    AgentStepTrace,
    ClaimAssessRequest,
    EvidenceChecklistItem,
    EvidenceRecord,
)
from app.schemas.invoice import ExtractedInvoice


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_evidence_checklist(
    invoice: ExtractedInvoice,
    request: ClaimAssessRequest,
    evidence: List[EvidenceRecord],
    warranty_status: str,
) -> List[EvidenceChecklistItem]:
    """Transparent checklist-based completeness items (NOT an approval probability)."""
    has_official = any(ev.is_official for ev in evidence) or any(ev.is_demo for ev in evidence)
    has_damage_clarity = (
        request.issue_details.physical_damage in {"yes", "no"}
        and request.issue_details.liquid_damage in {"yes", "no"}
    )
    items: List[EvidenceChecklistItem] = [
        EvidenceChecklistItem(
            id="purchase_invoice",
            label="Purchase invoice & invoice reference",
            category="required",
            status="available" if invoice.invoice_number else ("uncertain" if invoice.purchase_date else "missing"),
            source_type="invoice",
            why_it_matters="Service centres require proof of purchase and invoice number to validate warranty coverage.",
        ),
        EvidenceChecklistItem(
            id="product_identity",
            label="Confirmed product brand & model number",
            category="required",
            status="available" if (invoice.brand and invoice.model_number) else ("uncertain" if invoice.brand else "missing"),
            source_type="invoice",
            why_it_matters="Warranty terms and component periods can vary across model variants.",
        ),
        EvidenceChecklistItem(
            id="purchase_date",
            label="Verified purchase date",
            category="required",
            status="available" if invoice.purchase_date else "missing",
            source_type="invoice",
            why_it_matters="Required for deterministic calculation of whether the warranty period is active.",
        ),
        EvidenceChecklistItem(
            id="serial_number",
            label="Product serial number / IMEI",
            category="recommended",
            status="available" if invoice.serial_number else "missing",
            source_type="invoice",
            why_it_matters="Manufacturers use the serial/IMEI to verify manufacturing batch, region, and warranty start.",
        ),
        EvidenceChecklistItem(
            id="policy_source",
            label="Applicable manufacturer warranty policy located",
            category="required",
            status="available" if has_official else ("uncertain" if evidence else "missing"),
            source_type="research",
            why_it_matters="Coverage and exclusion findings must be grounded in official regional policy terms.",
        ),
        EvidenceChecklistItem(
            id="damage_history",
            label="Physical & liquid damage status clarified",
            category="required",
            status="available" if has_damage_clarity else "uncertain",
            source_type="user_input",
            why_it_matters="Most standard manufacturer warranties exclude accidental physical or liquid damage.",
        ),
        EvidenceChecklistItem(
            id="issue_evidence",
            label="Photos, video, or diagnostic log of the issue",
            category="recommended",
            status="missing",
            source_type="user_input",
            why_it_matters="Clear observable evidence (e.g., battery usage graph, error screen) helps technicians diagnose faster.",
        ),
    ]
    if warranty_status == "Expired" and (invoice.extended_warranty_info or request.issue_details.extended_warranty_provider):
        items.append(
            EvidenceChecklistItem(
                id="extended_warranty_doc",
                label="Extended warranty / protection plan certificate",
                category="required",
                status="uncertain",
                source_type="user_input",
                why_it_matters="Standard warranty appears expired; separate plan terms are needed to assess extended coverage.",
            )
        )
    return items


def build_invoice_fact_references(request: ClaimAssessRequest) -> List[str]:
    inv = request.corrected_invoice
    facts: List[str] = []
    if inv.product_name:
        facts.append(f"Product: {inv.product_name}")
    if inv.manufacturer or inv.brand:
        facts.append(f"Brand/Manufacturer: {inv.manufacturer or inv.brand}")
    if inv.model_number:
        facts.append(f"Model: {inv.model_number}")
    if inv.product_category:
        facts.append(f"Category: {inv.product_category}")
    if inv.serial_number:
        facts.append(f"Serial/IMEI: {inv.serial_number}")
    if inv.purchase_date:
        facts.append(f"Purchase date: {inv.purchase_date}")
    if inv.purchase_price is not None:
        curr = f"{inv.currency} " if inv.currency else ""
        facts.append(f"Purchase price: {curr}{inv.purchase_price:,.2f}")
    if inv.seller_name:
        facts.append(f"Seller: {inv.seller_name}")
    if inv.invoice_number:
        facts.append(f"Invoice number: {inv.invoice_number}")
    if inv.country_region:
        facts.append(f"Region: {inv.country_region}")
    if inv.warranty_information:
        facts.append(f"Printed invoice warranty text: {inv.warranty_information}")
    if inv.extended_warranty_info or request.issue_details.extended_warranty_provider:
        facts.append(
            f"Extended warranty info: {inv.extended_warranty_info or ''} {request.issue_details.extended_warranty_provider or ''}".strip()
        )
    return facts


def collect_missing_inputs(request: ClaimAssessRequest) -> List[str]:
    inv = request.corrected_invoice
    det = request.issue_details
    missing: List[str] = []
    if not inv.product_name:
        missing.append("Product name was not confirmed.")
    if not (inv.brand or inv.manufacturer):
        missing.append("Manufacturer/brand was not confirmed.")
    if not inv.model_number:
        missing.append("Model number is missing (may affect exact policy applicability).")
    if not inv.serial_number:
        missing.append("Serial number / IMEI is missing (usually required for service-centre lookup).")
    if not inv.purchase_date:
        missing.append("Purchase date is missing (warranty period cannot be deterministically calculated).")
    if not inv.invoice_number:
        missing.append("Invoice number is missing (typically needed by service centres to validate purchase).")
    if det.physical_damage == "unknown":
        missing.append("Physical damage status is marked 'Not sure' — authorised inspection is needed to confirm.")
    if det.liquid_damage == "unknown":
        missing.append("Liquid damage status is marked 'Not sure' — authorised inspection is needed to confirm.")
    if det.previous_repair == "unknown":
        missing.append("Previous repair history is marked 'Not sure'.")
    if det.modifications == "unknown":
        missing.append("Modification status is marked 'Not sure'.")
    return missing


def initial_steps() -> List[AgentStepTrace]:
    return [
        AgentStepTrace(
            step_id="product_identity",
            tool_name="product_identity_resolution",
            title="Identify product & detect ambiguities",
            action_summary="Verifying manufacturer, model, category, region, and missing essential fields.",
        ),
        AgentStepTrace(
            step_id="live_research",
            tool_name="live_warranty_research",
            title="Research manufacturer warranty policies",
            action_summary="Planning context-aware, PII-free search queries for the target region.",
        ),
        AgentStepTrace(
            step_id="source_verification",
            tool_name="source_verification",
            title="Verify source reliability & detect conflicts",
            action_summary="Classifying official domains, regional applicability, and policy contradictions.",
        ),
        AgentStepTrace(
            step_id="adaptive_followup",
            tool_name="live_warranty_research",
            title="Adaptive follow-up investigation",
            action_summary="Triggered only when duration is missing, exclusions need checks, or conflicts appear.",
        ),
        AgentStepTrace(
            step_id="warranty_calculator",
            tool_name="warranty_calculator",
            title="Calculate deterministic warranty window",
            action_summary="Computing start, expiry, and remaining/expired days in Asia/Kolkata.",
        ),
        AgentStepTrace(
            step_id="coverage_assessment",
            tool_name="coverage_exclusion_assessment",
            title="Evaluate coverage & exclusion evidence",
            action_summary="Matching reported symptoms against retrieved evidence and guardrails.",
        ),
        AgentStepTrace(
            step_id="evidence_auditor",
            tool_name="evidence_auditor",
            title="Audit evidence completeness & checklist",
            action_summary="Checking available vs. missing documents and extracting official support links.",
        ),
        AgentStepTrace(
            step_id="package_generator",
            tool_name="claim_package_generator",
            title="Finalize structured claim package",
            action_summary="Assembling traceable assessment record ready for PDF report and email draft.",
        ),
    ]
