from __future__ import annotations

from datetime import timedelta
from typing import List

from app.schemas.claim import EvidenceRecord, ResearchSource
from app.schemas.invoice import (
    ExtractedInvoice,
    FieldConfidenceItem,
    InvoiceProductCandidate,
    InvoiceUploadResponse,
)
from app.utils.date_calculator import get_today_india


def build_demo_invoice_response(claim_id: str, filename: str = "demo_samsung_s24_invoice.pdf") -> InvoiceUploadResponse:
    """
    Synthetic invoice fixture strictly for explicitly enabled DEMO_MODE.
    Uses fictional seller details and a purchase date ~6 months prior to today (Asia/Kolkata).
    """
    today = get_today_india()
    purchase_date = (today - timedelta(days=182)).isoformat()

    extracted = ExtractedInvoice(
        product_name="Samsung Galaxy S24 5G (8GB RAM, 256GB Storage)",
        brand="Samsung",
        model_number="SM-S921B/DS",
        purchase_date=purchase_date,
        purchase_price=74999.0,
        currency="INR",
        seller_name="Deccan Electronics Pvt. Ltd. (Fictional Demo Seller)",
        invoice_number="DEMO-INV-2026-0418",
        warranty_information="12 months manufacturer limited warranty on handset (verify applicable official terms).",
    )

    candidates: List[InvoiceProductCandidate] = [
        InvoiceProductCandidate(
            product_name=extracted.product_name,
            brand=extracted.brand,
            model_number=extracted.model_number,
            purchase_price=extracted.purchase_price,
            currency=extracted.currency,
            warranty_information=extracted.warranty_information,
        ),
        InvoiceProductCandidate(
            product_name="Samsung 25W USB-C Power Adapter",
            brand="Samsung",
            model_number="EP-T2510NBEGIN",
            purchase_price=1299.0,
            currency="INR",
            warranty_information="6 months limited warranty on inbox/separate accessories (confirm official policy).",
        ),
    ]

    field_confidence = [
        FieldConfidenceItem(field="product_name", status="high", note="Demo fixture"),
        FieldConfidenceItem(field="brand", status="high", note="Demo fixture"),
        FieldConfidenceItem(field="model_number", status="high", note="Demo fixture"),
        FieldConfidenceItem(field="purchase_date", status="high", note="Synthetic date relative to current India date"),
        FieldConfidenceItem(field="purchase_price", status="high", note="Demo fixture"),
        FieldConfidenceItem(field="currency", status="high", note="Demo fixture"),
        FieldConfidenceItem(field="seller_name", status="high", note="Fictional seller name"),
        FieldConfidenceItem(field="invoice_number", status="high", note="Fictional invoice number"),
        FieldConfidenceItem(field="warranty_information", status="medium", note="Printed summary only; official policy must still be checked"),
    ]

    return InvoiceUploadResponse(
        claim_id=claim_id,
        filename=filename,
        extracted_invoice=extracted,
        confidence="high",
        field_confidence=field_confidence,
        field_warnings=[
            "DEMO MODE: Values above are synthetic demonstration data for evaluating the ClaimPilot AI workflow.",
            "Multiple line items were simulated on this invoice so you can preview product selection.",
        ],
        warnings=[
            "DEMO MODE is active. No external Gemini API call was made for this invoice.",
            "Warranty note on an invoice is not automatically a complete official manufacturer policy.",
        ],
        product_candidates=candidates,
        extraction_method="demo_fixture",
        is_demo=True,
    )


def build_demo_research_evidence(brand: str | None, product_name: str | None) -> tuple[List[EvidenceRecord], List[ResearchSource], List[str]]:
    """
    Synthetic research fixtures strictly labelled as DEMO fixtures.
    Never presented as verified live manufacturer policy.
    """
    today_str = get_today_india().isoformat()
    label_brand = brand or "Manufacturer"
    label_product = product_name or "Electronic Device"

    queries = [
        f"{label_brand} {label_product} India standard warranty policy",
        f"{label_brand} India smartphone battery warranty terms",
        f"{label_brand} India warranty exclusions physical liquid damage",
        f"{label_brand} India authorised service centre claim requirements",
    ]

    status_label = "Demo fixture — simulated policy (not live official research)"

    evidence = [
        EvidenceRecord(
            source_id="EV-DEMO-001",
            title=f"[DEMO FIXTURE] {label_brand} India — Simulated Standard Limited Warranty Summary",
            url="https://www.samsung.com/in/support/warranty/",
            domain="samsung.com",
            manufacturer=label_brand,
            region="IN",
            retrieval_date=today_str,
            excerpt=(
                "SIMULATED DEMO EVIDENCE (NOT LIVE RETRIEVAL): Illustrative standard limited warranty "
                "period of 12 months from date of purchase covering manufacturing defects in materials "
                "and workmanship for mobile handsets purchased in India. Actual policy terms on the "
                "original purchase date must be verified on the official manufacturer website."
            ),
            product_category="Smartphone / Consumer Electronics",
            policy_effective_date=None,
            verification_status=status_label,
            is_official=False,
            policy_type="standard_manufacturer",
            is_demo=True,
        ),
        EvidenceRecord(
            source_id="EV-DEMO-002",
            title=f"[DEMO FIXTURE] {label_brand} India — Simulated Battery & Accessory Coverage Terms",
            url="https://www.samsung.com/in/support/warranty/",
            domain="samsung.com",
            manufacturer=label_brand,
            region="IN",
            retrieval_date=today_str,
            excerpt=(
                "SIMULATED DEMO EVIDENCE (NOT LIVE RETRIEVAL): Illustrates how component warranties "
                "may differ between built-in batteries, removable batteries, and accessories, and that "
                "normal consumable capacity wear may be evaluated differently from abnormal defect drain "
                "during authorised diagnostic testing."
            ),
            product_category="Battery / Accessory",
            policy_effective_date=None,
            verification_status=status_label,
            is_official=False,
            policy_type="standard_manufacturer",
            is_demo=True,
        ),
        EvidenceRecord(
            source_id="EV-DEMO-003",
            title=f"[DEMO FIXTURE] {label_brand} India — Simulated Warranty Exclusions & Inspection",
            url="https://www.samsung.com/in/support/",
            domain="samsung.com",
            manufacturer=label_brand,
            region="IN",
            retrieval_date=today_str,
            excerpt=(
                "SIMULATED DEMO EVIDENCE (NOT LIVE RETRIEVAL): Illustrates common warranty exclusions "
                "such as accidental physical damage, liquid/moisture ingress, unauthorised repairs, "
                "or unapproved hardware/software modifications. Valid invoice proof and physical "
                "inspection at an authorised service centre are typically required."
            ),
            product_category="Warranty Exclusions & Service",
            policy_effective_date=None,
            verification_status=status_label,
            is_official=False,
            policy_type="standard_manufacturer",
            is_demo=True,
        ),
    ]

    sources = [
        ResearchSource(
            source_id=ev.source_id,
            title=ev.title,
            url=ev.url,
            domain=ev.domain,
            verification_status=ev.verification_status,
            retrieval_date=ev.retrieval_date,
            summary=ev.excerpt,
            is_official=ev.is_official,
            is_demo=True,
        )
        for ev in evidence
    ]
    return evidence, sources, queries
