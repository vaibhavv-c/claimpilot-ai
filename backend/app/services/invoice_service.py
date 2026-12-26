from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field

from app.config import Settings
from app.prompts.invoice_prompt import (
    INVOICE_EXTRACTION_MEDIA_USER_PROMPT,
    INVOICE_EXTRACTION_SYSTEM_PROMPT,
    INVOICE_EXTRACTION_TEXT_USER_TEMPLATE,
)
from app.schemas.invoice import (
    ExtractedInvoice,
    FieldConfidenceItem,
    InvoiceProductCandidate,
    InvoiceUploadResponse,
)
from app.services.demo_fixtures import build_demo_invoice_response
from app.services.gemini_service import GeminiService
from app.storage.claim_store import ClaimStore
from app.utils.file_validation import MIN_USABLE_PDF_TEXT_CHARS, ValidatedInvoiceFile, validate_and_inspect_upload
from app.utils.sample_invoice import generate_synthetic_samsung_invoice_pdf


class _GeminiInvoiceExtractionPayload(BaseModel):
    extracted_invoice: ExtractedInvoice
    confidence: Optional[Literal["high", "medium", "low"]] = None
    field_confidence: List[FieldConfidenceItem] = Field(default_factory=list)
    field_warnings: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    product_candidates: List[InvoiceProductCandidate] = Field(default_factory=list)


def _compute_missing_field_warnings(invoice: ExtractedInvoice) -> List[str]:
    warnings: List[str] = []
    labels = {
        "product_name": "Product name",
        "brand": "Brand",
        "model_number": "Model number",
        "purchase_date": "Purchase date",
        "purchase_price": "Purchase price",
        "currency": "Currency",
        "seller_name": "Seller name",
        "invoice_number": "Invoice number",
        "warranty_information": "Printed warranty information",
    }
    for field_name, label in labels.items():
        if getattr(invoice, field_name) is None:
            warnings.append(f"{label} could not be confirmed from the invoice; please review or enter it if known.")
    return warnings


class InvoiceService:
    def __init__(self, settings: Settings, gemini_service: GeminiService, store: ClaimStore) -> None:
        self._settings = settings
        self._gemini = gemini_service
        self._store = store

    def process_uploaded_invoice(
        self,
        validated: ValidatedInvoiceFile,
        *,
        is_synthetic_sample: bool = False,
    ) -> InvoiceUploadResponse:
        claim_id = ClaimStore.generate_claim_id()

        if self._settings.demo_mode and not self._gemini.is_configured:
            response = build_demo_invoice_response(claim_id, filename=validated.filename)
            self._store.create(response, is_demo=True)
            return response

        extraction_method: Literal["pdf_text_gemini", "pdf_document_gemini", "image_gemini", "demo_fixture"]

        if validated.kind == "pdf" and validated.pdf_text and len(validated.pdf_text.strip()) >= MIN_USABLE_PDF_TEXT_CHARS:
            extraction_method = "pdf_text_gemini"
            truncated_text = validated.pdf_text[:20_000]
            prompt = INVOICE_EXTRACTION_TEXT_USER_TEMPLATE.format(invoice_text=truncated_text)
            payload = self._gemini.generate_structured(
                system_prompt=INVOICE_EXTRACTION_SYSTEM_PROMPT,
                user_parts=[prompt],
                response_schema=_GeminiInvoiceExtractionPayload,
                temperature=0.0,
                max_output_tokens=2048,
            )
        elif validated.kind == "pdf":
            extraction_method = "pdf_document_gemini"
            pdf_part = self._gemini.build_bytes_part(validated.raw_bytes, "application/pdf")
            payload = self._gemini.generate_structured(
                system_prompt=INVOICE_EXTRACTION_SYSTEM_PROMPT,
                user_parts=[INVOICE_EXTRACTION_MEDIA_USER_PROMPT, pdf_part],
                response_schema=_GeminiInvoiceExtractionPayload,
                temperature=0.0,
                max_output_tokens=2048,
            )
        else:
            extraction_method = "image_gemini"
            image_part = self._gemini.build_bytes_part(validated.raw_bytes, validated.mime_type)
            payload = self._gemini.generate_structured(
                system_prompt=INVOICE_EXTRACTION_SYSTEM_PROMPT,
                user_parts=[INVOICE_EXTRACTION_MEDIA_USER_PROMPT, image_part],
                response_schema=_GeminiInvoiceExtractionPayload,
                temperature=0.0,
                max_output_tokens=2048,
            )

        warnings = list(payload.warnings)
        field_warnings = list(payload.field_warnings)

        # Ensure essential uncertainty warnings are always present for missing fields
        existing_lower = " ".join(field_warnings).lower()
        for auto_w in _compute_missing_field_warnings(payload.extracted_invoice):
            first_word = auto_w.split(" ")[0].lower()
            if first_word not in existing_lower:
                field_warnings.append(auto_w)

        if len(payload.product_candidates) > 1:
            warnings.append(
                f"Multiple products ({len(payload.product_candidates)}) were detected on this invoice. "
                "Please select the exact product you are filing this claim for."
            )

        if extraction_method == "pdf_document_gemini":
            warnings.append(
                "PDF contained limited selectable text; Gemini document processing was used. Please double-check all extracted numbers and dates."
            )

        response = InvoiceUploadResponse(
            claim_id=claim_id,
            filename=validated.filename,
            extracted_invoice=payload.extracted_invoice,
            confidence=payload.confidence,
            field_confidence=payload.field_confidence,
            field_warnings=field_warnings[:15],
            warnings=warnings[:10],
            product_candidates=payload.product_candidates[:10],
            extraction_method=extraction_method,
            is_demo=False,
            is_synthetic_sample=is_synthetic_sample,
        )
        self._store.create(response, is_demo=False, is_synthetic_sample=is_synthetic_sample)
        return response

    def process_synthetic_sample_live(self) -> InvoiceUploadResponse:
        """Run REAL live Gemini extraction on a visibly labelled synthetic sample PDF."""
        pdf_bytes = generate_synthetic_samsung_invoice_pdf()
        validated = validate_and_inspect_upload(
            filename="SYNTHETIC_SAMPLE_Samsung_S24_Invoice.pdf",
            declared_content_type="application/pdf",
            data=pdf_bytes,
            max_upload_bytes=self._settings.max_upload_bytes,
        )
        resp = self.process_uploaded_invoice(validated, is_synthetic_sample=True)
        resp.warnings.insert(
            0,
            "SYNTHETIC SAMPLE INPUT: This invoice is a fictional sample PDF processed live by Gemini AI.",
        )
        return resp

    def create_demo_claim(self) -> InvoiceUploadResponse:
        claim_id = ClaimStore.generate_claim_id()
        response = build_demo_invoice_response(claim_id)
        self._store.create(response, is_demo=True)
        return response
