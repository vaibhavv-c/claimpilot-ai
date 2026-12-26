from __future__ import annotations

import json
from typing import List, Optional
from pydantic import BaseModel, Field

from app.config import Settings
from app.prompts.email_prompt import EMAIL_SYSTEM_PROMPT, EMAIL_USER_TEMPLATE
from app.schemas.claim import (
    AssessmentResponse,
    ClaimEmailResponse,
    EmailPurpose,
    IssueValidationResult,
)
from app.services.gemini_service import GeminiService
from app.storage.claim_store import ClaimStore
from app.utils.issue_validator import validate_issue_description


class _GeminiEmailPayload(BaseModel):
    subject: str = Field(max_length=200)
    body: str = Field(max_length=4500)
    warnings: List[str] = Field(default_factory=list)


def _build_cautious_preliminary_email(
    assessment: AssessmentResponse,
    purpose: EmailPurpose,
    recipient: Optional[str],
    validation: IssueValidationResult,
) -> ClaimEmailResponse:
    """Draft a strictly cautious enquiry that NEVER invents symptoms or asserts a defect."""
    inv = assessment.invoice
    product = inv.product_name or "Product (name to be confirmed)"
    model_line = f"Model Number: {inv.model_number}" if inv.model_number else "Model Number: [Insert model number if available]"
    date_line = inv.purchase_date or "[Insert purchase date]"
    inv_line = inv.invoice_number or "[Insert invoice number]"
    brand = inv.brand or inv.manufacturer or "Customer Support"

    subject = f"Warranty Support Enquiry – {product} | Ref: {assessment.claim_reference}"
    warranty_line = (
        f"Based on available purchase records, the estimated standard warranty end date is {assessment.warranty.end_date} "
        f"(status: {assessment.warranty.status}; provisional: {'Yes' if assessment.warranty.is_provisional else 'No'})."
        if assessment.warranty.end_date
        else "I would appreciate confirmation of the warranty validity period applicable to my purchase date."
    )
    body = (
        f"Dear {brand} Support Team,\n\n"
        "I would like to enquire about the warranty support available for my product. "
        "Further details regarding the specific issue will be provided once they have been clarified.\n\n"
        "Verified Product & Purchase Details:\n"
        f"- Product: {product}\n"
        f"- {model_line}\n"
        f"- Serial Number / IMEI: {inv.serial_number or '[Insert serial number or IMEI if applicable]'}\n"
        f"- Purchase Date: {date_line}\n"
        f"- Invoice Number: {inv_line}\n"
        f"- Seller: {inv.seller_name or '[Insert seller name]'}\n"
        f"- Claim Reference (personal tracking): {assessment.claim_reference}\n\n"
        "Reported Issue (Pending Clarification):\n"
        "[Please add a clear description of the symptoms, when the problem started, and whether any physical or liquid damage occurred.]\n\n"
        f"Warranty Context:\n{warranty_line}\n\n"
        "Could you please share the recommended warranty enquiry or authorised service-centre inspection "
        "procedure and confirm what details/documents I should provide?\n\n"
        "Thank you for your assistance.\n\n"
        "Sincerely,\n"
        "[Your Full Name]\n"
        "[Your Phone Number]\n"
        "[City, State]\n"
    )
    warnings = [
        "Cautious preliminary draft: The specific product issue has not been sufficiently described yet.",
        "Replace the bracketed issue description placeholder with accurate symptoms before sending.",
        "Attach your purchase invoice manually; ClaimPilot does not send emails or attach files.",
    ]
    if not recipient:
        warnings.append("No recipient email address was supplied. Verify the official India support email on the manufacturer website.")
    return ClaimEmailResponse(
        claim_id=assessment.claim_id,
        purpose=purpose,
        recipient=recipient,
        subject=subject,
        body=body,
        warnings=warnings,
        is_demo=assessment.is_demo,
        clarification_required=False,
        is_cautious_draft=True,
        issue_validation=validation,
    )


def _build_deterministic_email(
    assessment: AssessmentResponse,
    purpose: EmailPurpose,
    recipient: Optional[str],
    validation: IssueValidationResult,
) -> ClaimEmailResponse:
    inv = assessment.invoice
    product = inv.product_name or "Product (name to be confirmed)"
    model_line = f"Model Number: {inv.model_number}" if inv.model_number else "Model Number: [Insert model number if available]"
    date_line = inv.purchase_date or "[Insert purchase date]"
    inv_line = inv.invoice_number or "[Insert invoice number]"
    brand = inv.brand or inv.manufacturer or "Customer Support"
    reported_issue = validation.normalized_description or assessment.issue.description

    if purpose == "warranty_claim":
        subject = f"Warranty Inspection Request – {product} | Invoice {inv_line}"
        opening_request = (
            f"I am writing to request assistance and warranty review for a reported issue involving my {product}."
        )
    elif purpose == "warranty_clarification":
        subject = f"Request for Warranty Terms Clarification — {product} (India)"
        opening_request = (
            "I am writing to request clarification on the applicable standard manufacturer warranty terms, "
            "coverage period, and exclusions in India for the product detailed below."
        )
    elif purpose == "rejection_followup":
        subject = f"Follow-Up Clarification on Warranty Decision — {product} (Ref: {assessment.claim_reference})"
        opening_request = (
            "I am writing to politely request clarification regarding the warranty decision for the product "
            "detailed below, including the applicable policy clause and written diagnostic findings."
        )
    else:
        subject = f"Diagnostic Inspection Request — {product} (Invoice: {inv_line})"
        opening_request = (
            "I am writing to request an authorised service-centre diagnostic inspection and written service "
            "job sheet for the issue reported below."
        )

    warranty_line = (
        f"Based on available purchase records, the estimated standard warranty end date is {assessment.warranty.end_date} "
        f"(status: {assessment.warranty.status}; provisional: {'Yes' if assessment.warranty.is_provisional else 'No'})."
        if assessment.warranty.end_date
        else "I would appreciate confirmation of the exact warranty validity period applicable to my purchase date."
    )

    uncertainty_note = ""
    if assessment.eligibility.status == "INSUFFICIENT_INFORMATION":
        uncertainty_note = (
            "\nNote: I understand that final eligibility depends on verification of applicable terms "
            "and physical/diagnostic inspection, and I would appreciate guidance on next steps.\n"
        )
    elif assessment.eligibility.status == "POTENTIALLY_NOT_COVERED":
        uncertainty_note = (
            "\nNote: I understand that this issue may fall outside standard warranty coverage. Please let me know "
            "the inspection procedure and any available repair or out-of-warranty service options.\n"
        )

    damage_notes = []
    if assessment.issue.physical_damage in ("yes", "no"):
        damage_notes.append(f"Customer-reported physical damage: {assessment.issue.physical_damage}")
    if assessment.issue.liquid_damage in ("yes", "no"):
        damage_notes.append(f"Customer-reported liquid damage: {assessment.issue.liquid_damage}")

    body = (
        f"Dear {brand} Support Team,\n\n"
        f"{opening_request}\n\n"
        "Product & Purchase Details (from invoice/record):\n"
        f"- Product: {product}\n"
        f"- {model_line}\n"
        f"- Serial Number / IMEI: {inv.serial_number or '[Insert serial number or IMEI if applicable]'}\n"
        f"- Purchase Date: {date_line}\n"
        f"- Invoice Number: {inv_line}\n"
        f"- Seller: {inv.seller_name or '[Insert seller name]'}\n"
        f"- Claim Reference (personal tracking): {assessment.claim_reference}\n\n"
        "Customer-Reported Issue (subject to authorised inspection):\n"
        f"The customer reports: {reported_issue}\n"
        + (f"Reported onset date: {assessment.issue.issue_start_date}\n" if assessment.issue.issue_start_date else "")
        + ("\n".join(damage_notes) + "\n" if damage_notes else "")
        + f"\nWarranty Context:\n{warranty_line}\n"
        f"{uncertainty_note}\n"
        "Supporting Documents:\n"
        "- [Attach purchase invoice PDF/image before sending]\n"
        "- [Attach clear photos/video of the issue if helpful before sending]\n\n"
        "Could you please confirm the recommended authorised service centre procedure, any additional details "
        "required, and whether a diagnostic appointment can be scheduled?\n\n"
        "Thank you for your time and assistance.\n\n"
        "Sincerely,\n"
        "[Your Full Name]\n"
        "[Your Phone Number]\n"
        "[City, State]\n"
    )

    warnings = [
        "Replace bracketed placeholders (name, phone number, serial/IMEI, city) before sending.",
        "Attach your purchase invoice manually before sending; ClaimPilot does not send emails or attach files.",
    ]
    if not recipient:
        warnings.append("No recipient email address was supplied. Look up the official India support email from the manufacturer website.")
    if assessment.is_demo:
        warnings.append("DEMO MODE: This draft uses synthetic demonstration details.")

    return ClaimEmailResponse(
        claim_id=assessment.claim_id,
        purpose=purpose,
        recipient=recipient,
        subject=subject,
        body=body,
        warnings=warnings,
        is_demo=assessment.is_demo,
        clarification_required=False,
        is_cautious_draft=False,
        issue_validation=validation,
    )


class EmailService:
    def __init__(self, settings: Settings, gemini_service: GeminiService, store: ClaimStore) -> None:
        self._settings = settings
        self._gemini = gemini_service
        self._store = store

    def generate_email(
        self,
        assessment: AssessmentResponse,
        purpose: EmailPurpose,
        recipient: Optional[str],
        *,
        issue_override: Optional[str] = None,
        allow_cautious_draft: bool = False,
    ) -> ClaimEmailResponse:
        # Step 1: Validate issue description on the backend before calling Gemini or building a definitive draft
        effective_issue = issue_override if issue_override is not None else assessment.issue.description
        validation = validate_issue_description(effective_issue, assessment)

        if validation.clarification_required:
            if allow_cautious_draft:
                draft = _build_cautious_preliminary_email(assessment, purpose, recipient, validation)
                self._store.save_email(assessment.claim_id, draft)
                return draft
            return ClaimEmailResponse(
                claim_id=assessment.claim_id,
                purpose=purpose,
                recipient=recipient,
                subject="",
                body="",
                warnings=[
                    validation.clarification_message
                    or "Please clarify the product issue before generating a warranty claim email."
                ],
                is_demo=assessment.is_demo,
                clarification_required=True,
                is_cautious_draft=False,
                issue_validation=validation,
            )

        # Step 2: Demo mode / unconfigured offline fallback
        if assessment.is_demo or (self._settings.demo_mode and not self._gemini.is_configured):
            draft = _build_deterministic_email(assessment, purpose, recipient, validation)
            self._store.save_email(assessment.claim_id, draft)
            return draft

        # Step 3: Live Gemini generation with explicit VERIFIED vs USER-REPORTED fact separation
        context = {
            "claim_reference": assessment.claim_reference,
            "verified_facts": validation.verified_facts,
            "user_reported_facts": validation.user_reported_facts,
            "unsupported_or_unconfirmed": validation.unsupported_information,
            "invoice": assessment.invoice.model_dump(),
            "warranty": {
                "status": assessment.warranty.status,
                "start_date": assessment.warranty.start_date,
                "end_date": assessment.warranty.end_date,
                "duration_label": assessment.warranty.duration_label,
                "is_provisional": assessment.warranty.is_provisional,
            },
            "preliminary_eligibility_status": assessment.eligibility.status,
            "preliminary_eligibility_summary": assessment.eligibility.summary,
            "missing_information": assessment.missing_information,
        }

        prompt = EMAIL_USER_TEMPLATE.format(
            purpose=purpose,
            context_json=json.dumps(context, indent=2),
            recipient=recipient or "null",
        )

        payload = self._gemini.generate_structured(
            system_prompt=EMAIL_SYSTEM_PROMPT,
            user_parts=[prompt],
            response_schema=_GeminiEmailPayload,
            temperature=0.2,
            max_output_tokens=1500,
        )

        warnings = list(payload.warnings)
        warnings.append("Review and customise all details before sending. ClaimPilot does not send emails automatically.")
        if not recipient:
            warnings.append("No recipient supplied. Verify the official India support email from the manufacturer's website.")

        draft = ClaimEmailResponse(
            claim_id=assessment.claim_id,
            purpose=purpose,
            recipient=recipient,
            subject=payload.subject.strip(),
            body=payload.body.strip(),
            warnings=warnings[:8],
            is_demo=False,
            clarification_required=False,
            is_cautious_draft=False,
            issue_validation=validation,
        )
        self._store.save_email(assessment.claim_id, draft)
        return draft
