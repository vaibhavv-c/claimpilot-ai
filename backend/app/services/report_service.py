from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from app.schemas.claim import AssessmentResponse, ClaimReportResponse


def build_claim_report(assessment: AssessmentResponse, timezone_name: str = "Asia/Kolkata") -> ClaimReportResponse:
    """
    Deterministic structured claim report derived strictly from the stored assessment.
    Never introduces new policy facts, unsupported conclusions, or invented evidence.
    """
    today_str = datetime.now(ZoneInfo(timezone_name)).date().isoformat()
    inv = assessment.invoice

    purchase_info = {
        "purchase_date": inv.purchase_date,
        "purchase_price": inv.purchase_price,
        "currency": inv.currency,
        "seller_name": inv.seller_name,
    }
    invoice_info = {
        "invoice_number": inv.invoice_number,
        "printed_warranty_information": inv.warranty_information,
        "claim_reference": assessment.claim_reference,
        "assessment_date": assessment.assessment_date,
    }

    if assessment.evidence:
        official_count = sum(1 for ev in assessment.evidence if ev.is_official)
        if assessment.is_demo:
            summary = (
                f"DEMO MODE: {len(assessment.evidence)} simulated policy fixture(s) were referenced. "
                "Verify live official manufacturer terms before submitting any real claim."
            )
        elif official_count > 0:
            summary = (
                f"{len(assessment.evidence)} web source(s) retrieved ({official_count} from official "
                "manufacturer domain(s)). Always verify terms applicable on your original purchase date."
            )
        else:
            summary = (
                f"{len(assessment.evidence)} secondary source(s) retrieved; no official manufacturer "
                "policy page was confirmed. Warranty terms remain unverified."
            )
    else:
        summary = "No applicable manufacturer warranty policy evidence was retrieved."

    return ClaimReportResponse(
        claim_id=assessment.claim_id,
        claim_reference=assessment.claim_reference,
        report_generated_date=today_str,
        product_details=inv,
        purchase_information=purchase_info,
        invoice_information=invoice_info,
        reported_issue=assessment.issue,
        manufacturer_warranty_summary=summary,
        warranty_validity=assessment.warranty,
        preliminary_eligibility=assessment.eligibility,
        supporting_evidence=assessment.evidence,
        source_urls=assessment.sources,
        support_channels=assessment.support_channels,
        evidence_checklist=assessment.evidence_checklist,
        coverage_conditions=assessment.coverage_conditions,
        potential_exclusions=assessment.exclusions,
        missing_information=assessment.missing_information,
        warnings=assessment.warnings,
        recommended_next_steps=assessment.next_steps,
        disclaimer=assessment.eligibility.disclaimer,
        is_demo=assessment.is_demo,
        is_synthetic_sample=assessment.is_synthetic_sample,
    )
