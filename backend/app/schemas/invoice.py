from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class ExtractedInvoice(BaseModel):
    product_name: Optional[str] = Field(default=None, max_length=250)
    brand: Optional[str] = Field(default=None, max_length=120)
    manufacturer: Optional[str] = Field(default=None, max_length=120)
    model_number: Optional[str] = Field(default=None, max_length=120)
    product_category: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    purchase_date: Optional[str] = Field(
        default=None,
        description="ISO date string YYYY-MM-DD or null",
        max_length=32,
    )
    purchase_price: Optional[float] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, max_length=10)
    seller_name: Optional[str] = Field(default=None, max_length=200)
    invoice_number: Optional[str] = Field(default=None, max_length=120)
    warranty_information: Optional[str] = Field(default=None, max_length=1000)
    warranty_provider: Optional[str] = Field(default=None, max_length=150)
    extended_warranty_info: Optional[str] = Field(default=None, max_length=500)
    country_region: Optional[str] = Field(default="India", max_length=80)
    customer_note: Optional[str] = Field(default=None, max_length=300)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip().upper()
        if not text:
            return None
        return text[:10]

    @field_validator(
        "product_name",
        "brand",
        "manufacturer",
        "model_number",
        "product_category",
        "serial_number",
        "purchase_date",
        "seller_name",
        "invoice_number",
        "warranty_information",
        "warranty_provider",
        "extended_warranty_info",
        "country_region",
        "customer_note",
        mode="before",
    )
    @classmethod
    def clean_empty_strings(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() in {"null", "none", "n/a", "unknown"}:
            return None
        return text


class InvoiceProductCandidate(BaseModel):
    product_name: Optional[str] = None
    brand: Optional[str] = None
    model_number: Optional[str] = None
    purchase_price: Optional[float] = None
    currency: Optional[str] = None
    warranty_information: Optional[str] = None


class FieldConfidenceItem(BaseModel):
    field: str
    status: Literal["high", "medium", "low", "missing"]
    note: Optional[str] = None


class InvoiceUploadResponse(BaseModel):
    claim_id: str
    filename: str
    extracted_invoice: ExtractedInvoice
    confidence: Optional[Literal["high", "medium", "low"]] = None
    field_confidence: List[FieldConfidenceItem] = Field(default_factory=list)
    field_warnings: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    product_candidates: List[InvoiceProductCandidate] = Field(default_factory=list)
    extraction_method: Literal["pdf_text_gemini", "pdf_document_gemini", "image_gemini", "demo_fixture"] = "pdf_text_gemini"
    is_demo: bool = False
    is_synthetic_sample: bool = False
