from __future__ import annotations

import json
import re
from typing import List, Optional
from pydantic import BaseModel, Field

from app.config import Settings
from app.prompts.eligibility_prompt import ELIGIBILITY_SYSTEM_PROMPT, ELIGIBILITY_USER_TEMPLATE
from app.schemas.claim import (
    AssessmentResponse,
    ClaimAssessRequest,
    CoverageItem,
    EligibilityResult,
    EligibilityStatus,
    IssueRecord,
)
from app.services.gemini_service import GeminiService
from app.services.warranty_service import WarrantyResearchBundle, WarrantyService
from app.storage.claim_store import ClaimStore
from app.utils.date_calculator import (
    calculate_warranty_validity,
    get_today_india,
    parse_duration_months,
)


class _CoverageItemAI(BaseModel):
    statement: str = Field(max_length=500)
    evidence_ids: List[str] = Field(default_factory=list)
    source_note: Optional[str] = Field(default=None, max_length=250)


class _GeminiEligibilityPayload(BaseModel):
    preliminary_status: EligibilityStatus
    summary: str = Field(max_length=600)
    reasoning: str = Field(max_length=2500)
    detected_warranty_duration_months: Optional[int] = Field(default=None, ge=1, le=240)
    duration_source_ids: List[str] = Field(default_factory=list)
    component_warranty_note: Optional[str] = Field(default=None, max_length=400)
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    policy_conditions: List[str] = Field(default_factory=list)
    coverage_conditions: List[_CoverageItemAI] = Field(default_factory=list)
    exclusions: List[_CoverageItemAI] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    next_steps: List[str] = Field(default_factory=list)
    physical_inspection_required: bool = True


_PROBABILITY_PATTERN = re.compile(
    r"\b\d{1,3}\s*%\s*(?:chance|probability|likely|likelihood|approval)\b",
    re.IGNORECASE,
)


def _strip_fake_probabilities(text: str) -> str:
    return _PROBABILITY_PATTERN.sub("unquantified preliminary assessment", text)


def _filter_valid_ids(ids: List[str], valid_ids: set[str]) -> List[str]:
    seen: set[str] = set()
    cleaned: List[str] = []
    for raw in ids:
        sid = str(raw).strip()
        if sid in valid_ids and sid not in seen:
            seen.add(sid)
            cleaned.append(sid)
    return cleaned


def _build_invoice_fact_references(request: ClaimAssessRequest) -> List[str]:
    inv = request.corrected_invoice
    facts: List[str] = []
    if inv.product_name:
        facts.append(f"Product: {inv.product_name}")
    if inv.brand:
        facts.append(f"Brand: {inv.brand}")
    if inv.model_number:
        facts.append(f"Model: {inv.model_number}")
    if inv.purchase_date:
        facts.append(f"Purchase date: {inv.purchase_date}")
    if inv.purchase_price is not None:
        curr = f"{inv.currency} " if inv.currency else ""
        facts.append(f"Purchase price: {curr}{inv.purchase_price:,.2f}")
    if inv.seller_name:
        facts.append(f"Seller: {inv.seller_name}")
    if inv.invoice_number:
        facts.append(f"Invoice number: {inv.invoice_number}")
    if inv.warranty_information:
        facts.append(f"Printed invoice warranty text: {inv.warranty_information}")
    return facts


def _collect_missing_inputs(request: ClaimAssessRequest) -> List[str]:
    inv = request.corrected_invoice
    det = request.issue_details
    missing: List[str] = []
    if not inv.product_name:
        missing.append("Product name was not confirmed.")
    if not inv.brand:
        missing.append("Manufacturer/brand was not confirmed.")
    if not inv.model_number:
        missing.append("Model number is missing (may affect exact policy applicability).")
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


def _build_demo_ai_payload(
    request: ClaimAssessRequest,
    bundle: WarrantyResearchBundle,
) -> _GeminiEligibilityPayload:
    det = request.issue_details
    valid_ids = [ev.source_id for ev in bundle.evidence]
    confirmed_exclusion = det.physical_damage == "yes" or det.liquid_damage == "yes"
    duration_months = parse_duration_months(request.corrected_invoice.warranty_information) or 12

    if not request.corrected_invoice.purchase_date:
        status: EligibilityStatus = "INSUFFICIENT_INFORMATION"
        summary = (
            "DEMO MODE: Purchase date is missing, so preliminary eligibility cannot be determined reliably."
        )
        reasoning = (
            "DEMO ASSESSMENT (simulated policy fixtures): Without a verified purchase date, ClaimPilot "
            "cannot calculate whether the device is within the illustrative 12-month standard warranty period."
        )
    elif confirmed_exclusion:
        status = "POTENTIALLY_NOT_COVERED"
        summary = (
            "DEMO MODE: Confirmed physical or liquid damage may fall outside standard manufacturer warranty exclusions."
        )
        reasoning = (
            "DEMO ASSESSMENT (simulated policy fixtures): Because physical or liquid damage was explicitly "
            "reported as 'Yes', typical limited warranty exclusions may apply unless separate accidental damage "
            "protection exists. An authorised service centre should inspect the device to confirm cause and repair options."
        )
    elif det.physical_damage == "unknown" or det.liquid_damage == "unknown":
        status = "INSUFFICIENT_INFORMATION"
        summary = (
            "DEMO MODE: Warranty appears within the illustrative period, but damage status is uncertain."
        )
        reasoning = (
            "DEMO ASSESSMENT (simulated policy fixtures): The reported symptom could warrant inspection under "
            "typical defect coverage, but physical/liquid damage status is marked 'Not sure'. Because exclusions "
            "depend on inspection findings, the preliminary status is INSUFFICIENT_INFORMATION."
        )
    else:
        status = "POTENTIALLY_ELIGIBLE"
        summary = (
            "DEMO MODE: Based on the synthetic invoice date and simulated warranty fixtures, the reported "
            "issue may qualify for authorised diagnostic inspection under standard warranty."
        )
        reasoning = (
            "DEMO ASSESSMENT (simulated policy fixtures): The purchase date falls within the illustrative "
            "12-month handset period, and no physical damage, liquid ingress, or unauthorised repair was confirmed. "
            "Note that battery wear versus abnormal defect drain is confirmed only after manufacturer diagnostics."
        )

    return _GeminiEligibilityPayload(
        preliminary_status=status,
        summary=summary,
        reasoning=reasoning,
        detected_warranty_duration_months=duration_months,
        duration_source_ids=valid_ids[:1],
        component_warranty_note="Demo fixture notes that battery/accessory warranty rules may differ from the main handset warranty.",
        supporting_evidence_ids=valid_ids,
        policy_conditions=[
            "Valid proof of purchase (tax invoice matching product/serial number) is typically required.",
            "Device must be within the applicable standard warranty period for India.",
            "Defect must be confirmed during authorised service-centre diagnostic inspection.",
        ],
        coverage_conditions=[
            _CoverageItemAI(
                statement="Manufacturing defects in materials and workmanship under normal usage (illustrative demo fixture).",
                evidence_ids=valid_ids[:1],
                source_note="Demo fixture",
            ),
            _CoverageItemAI(
                statement="Diagnostic evaluation for abnormal battery drain versus normal consumable wear (illustrative demo fixture).",
                evidence_ids=valid_ids[1:2],
                source_note="Demo fixture",
            ),
        ],
        exclusions=[
            _CoverageItemAI(
                statement="Accidental physical damage or liquid/moisture ingress (illustrative demo fixture).",
                evidence_ids=valid_ids[2:3],
                source_note="Demo fixture",
            ),
            _CoverageItemAI(
                statement="Unauthorised third-party repairs or unapproved modifications (illustrative demo fixture).",
                evidence_ids=valid_ids[2:3],
                source_note="Demo fixture",
            ),
        ],
        missing_information=[],
        uncertainties=[
            "DEMO MODE: Policy excerpts are synthetic fixtures and do NOT represent live official manufacturer terms.",
            "Exact battery health diagnostic result and serial/IMEI verification are pending physical inspection.",
        ],
        next_steps=[
            "Locate the original purchase invoice and note the device serial number / IMEI.",
            "Back up personal data before submitting the product for service diagnostics.",
            "Visit or contact an authorised service centre in India to request a formal inspection and job sheet.",
            "Review the claim report and customise the drafted email before sending (if emailing support).",
        ],
        physical_inspection_required=True,
    )


class EligibilityService:
    def __init__(
        self,
        settings: Settings,
        warranty_service: WarrantyService,
        gemini_service: GeminiService,
        store: ClaimStore,
    ) -> None:
        self._settings = settings
        self._warranty = warranty_service
        self._gemini = gemini_service
        self._store = store

    def assess_claim(self, claim_id: str, claim_reference: str, request: ClaimAssessRequest, *, is_demo_claim: bool = False) -> AssessmentResponse:
        today = get_today_india()
        bundle = self._warranty.research_warranty(
            request.corrected_invoice,
            request.issue_description,
            is_demo_claim=is_demo_claim,
        )

        valid_evidence_ids = {ev.source_id for ev in bundle.evidence}
        use_demo_reasoning = is_demo_claim or bundle.is_demo or (self._settings.demo_mode and not self._gemini.is_configured)

        if use_demo_reasoning:
            ai_payload = _build_demo_ai_payload(request, bundle)
        else:
            evidence_payload = [
                {
                    "source_id": ev.source_id,
                    "title": ev.title,
                    "domain": ev.domain,
                    "region": ev.region,
                    "verification_status": ev.verification_status,
                    "policy_type": ev.policy_type,
                    "policy_effective_date": ev.policy_effective_date,
                    "excerpt": ev.excerpt,
                }
                for ev in bundle.evidence
            ]
            user_prompt = ELIGIBILITY_USER_TEMPLATE.format(
                invoice_json=json.dumps(request.corrected_invoice.model_dump(), indent=2),
                issue_json=json.dumps(
                    {
                        "description": request.issue_description,
                        **request.issue_details.model_dump(),
                    },
                    indent=2,
                ),
                evidence_json=json.dumps(evidence_payload, indent=2),
                reference_date=today.isoformat(),
            )
            ai_payload = self._gemini.generate_structured(
                system_prompt=ELIGIBILITY_SYSTEM_PROMPT,
                user_parts=[user_prompt],
                response_schema=_GeminiEligibilityPayload,
                temperature=0.1,
                max_output_tokens=2500,
            )

        # Validate & strip any fabricated evidence IDs returned by the LLM
        all_cited_valid = _filter_valid_ids(ai_payload.supporting_evidence_ids, valid_evidence_ids)
        duration_source_ids = _filter_valid_ids(ai_payload.duration_source_ids, valid_evidence_ids)
        dropped_refs = [
            rid for rid in ai_payload.supporting_evidence_ids if rid not in valid_evidence_ids
        ]

        warnings = list(bundle.warnings)
        if dropped_refs:
            warnings.append(
                f"Removed {len(dropped_refs)} unverified evidence reference(s) generated outside retrieved sources."
            )

        # Determine duration strictly from AI-cited evidence OR explicit invoice text (never invent 12 months)
        duration_months: Optional[int] = None
        duration_verified_official = False

        if ai_payload.detected_warranty_duration_months and (duration_source_ids or bundle.is_demo):
            duration_months = ai_payload.detected_warranty_duration_months
            duration_verified_official = any(
                ev.source_id in duration_source_ids
                and ev.verification_status == "Official source — relevant evidence retrieved"
                for ev in bundle.evidence
            )
        elif request.corrected_invoice.warranty_information:
            parsed_from_inv = parse_duration_months(request.corrected_invoice.warranty_information)
            if parsed_from_inv:
                duration_months = parsed_from_inv
                duration_verified_official = False
                warnings.append(
                    "Warranty duration was parsed from the invoice's printed text as a provisional estimate; confirm against official manufacturer policy."
                )

        warranty_calc = calculate_warranty_validity(
            purchase_date_str=request.corrected_invoice.purchase_date,
            duration_months=duration_months,
            duration_source_ids=duration_source_ids,
            component_note=ai_payload.component_warranty_note,
            duration_verified_official=duration_verified_official,
            reference_date=today,
            timezone_name=self._settings.timezone,
        )
        warnings.extend([w for w in warranty_calc.warnings if w not in warnings])

        # Filter coverage & exclusion evidence references deterministically
        coverage_items = [
            CoverageItem(
                statement=_strip_fake_probabilities(item.statement),
                evidence_ids=_filter_valid_ids(item.evidence_ids, valid_evidence_ids),
                source_note=item.source_note,
            )
            for item in ai_payload.coverage_conditions
            if item.statement.strip()
        ]
        exclusion_items = [
            CoverageItem(
                statement=_strip_fake_probabilities(item.statement),
                evidence_ids=_filter_valid_ids(item.evidence_ids, valid_evidence_ids),
                source_note=item.source_note,
            )
            for item in ai_payload.exclusions
            if item.statement.strip()
        ]

        # Collect deterministic missing info + AI missing info (deduplicated)
        missing_info = _collect_missing_inputs(request)
        for item in ai_payload.missing_information:
            cleaned = item.strip()
            if cleaned and cleaned.lower() not in {m.lower() for m in missing_info}:
                missing_info.append(cleaned)

        uncertainties = [_strip_fake_probabilities(u) for u in ai_payload.uncertainties if u.strip()]

        # Deterministic backend eligibility guardrails
        final_status: EligibilityStatus = ai_payload.preliminary_status
        summary = _strip_fake_probabilities(ai_payload.summary)
        reasoning = _strip_fake_probabilities(ai_payload.reasoning)

        if warranty_calc.status == "Expired" and not bundle.has_potential_conflict:
            if final_status == "POTENTIALLY_ELIGIBLE":
                final_status = "POTENTIALLY_NOT_COVERED"
                summary = (
                    f"Warranty appears to have expired on {warranty_calc.end_date} "
                    f"({warranty_calc.days_expired} day(s) ago) based on the calculated duration."
                )
                uncertainties.append(
                    "Deterministic date calculation indicated the standard warranty has expired; "
                    "verify whether an extended warranty, consumer protection scheme, or later activation date applies."
                )

        if not bundle.evidence:
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Insufficient retrieved manufacturer warranty evidence to reach a preliminary eligibility assessment."
        elif not bundle.is_demo and not bundle.has_official_evidence and final_status == "POTENTIALLY_ELIGIBLE":
            final_status = "INSUFFICIENT_INFORMATION"
            summary = (
                "Official India-specific manufacturer warranty policy could not be confirmed. "
                "The claim is marked INSUFFICIENT_INFORMATION until official policy terms are verified."
            )
            uncertainties.append(
                "ClaimPilot will not classify a claim as potentially eligible without verified official manufacturer evidence for India."
            )

        if bundle.has_potential_conflict and final_status == "POTENTIALLY_ELIGIBLE":
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Retrieved policy snippets show potentially conflicting warranty durations; manual verification is recommended."

        if not request.corrected_invoice.purchase_date and final_status == "POTENTIALLY_ELIGIBLE":
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Purchase date is missing, so active warranty coverage cannot be confirmed."

        if (
            (request.issue_details.physical_damage == "unknown" or request.issue_details.liquid_damage == "unknown")
            and final_status == "POTENTIALLY_ELIGIBLE"
        ):
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Warranty coverage may depend on damage status, which is currently marked 'Not sure'."

        # Require at least one valid supporting evidence ID if marking eligible in live mode
        if not bundle.is_demo and final_status == "POTENTIALLY_ELIGIBLE" and not all_cited_valid:
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "No verified evidence reference was linked to support preliminary eligibility."

        next_steps = [s.strip() for s in ai_payload.next_steps if s.strip()]
        if not next_steps:
            next_steps = [
                "Keep your original purchase invoice and product serial number ready.",
                "Back up data or settings if applicable before requesting service.",
                "Contact the manufacturer's authorised India service centre for diagnostic inspection.",
            ]

        eligibility = EligibilityResult(
            status=final_status,
            summary=summary,
            reasoning=reasoning,
            supporting_evidence_ids=all_cited_valid,
            invoice_fact_references=_build_invoice_fact_references(request),
            policy_conditions=[c.strip() for c in ai_payload.policy_conditions if c.strip()],
            uncertainties=uncertainties,
            physical_inspection_required=ai_payload.physical_inspection_required,
        )

        assessment = AssessmentResponse(
            claim_id=claim_id,
            claim_reference=claim_reference,
            assessment_date=today.isoformat(),
            invoice=request.corrected_invoice,
            issue=IssueRecord(
                description=request.issue_description.strip(),
                **request.issue_details.model_dump(),
            ),
            warranty=warranty_calc,
            eligibility=eligibility,
            coverage_conditions=coverage_items,
            exclusions=exclusion_items,
            evidence=bundle.evidence,
            sources=bundle.sources,
            search_queries=bundle.search_queries,
            missing_information=missing_info,
            warnings=warnings,
            next_steps=next_steps,
            is_demo=bundle.is_demo or is_demo_claim,
        )

        self._store.save_assessment(claim_id, request.corrected_invoice, assessment)
        return assessment
