from __future__ import annotations

import re
from typing import Dict, Literal, Optional
from pydantic import BaseModel, Field, field_validator

ThemePreference = Literal["light", "dark", "system"]

DOCUMENT_TYPES = Literal[
    "purchase_invoice",
    "warranty_certificate",
    "extended_warranty_document",
    "product_photograph",
    "defect_photograph",
    "diagnostic_report",
    "service_record",
    "claim_report",
    "manufacturer_correspondence",
    "other",
]

CLAIM_STATUSES = Literal[
    "draft",
    "investigation_in_progress",
    "additional_evidence_required",
    "assessment_completed",
    "claim_package_prepared",
    "submitted_by_user",
    "awaiting_manufacturer_response",
    "accepted",
    "rejected",
    "resolved",
    "archived",
]


def _normalize_email(value: str) -> str:
    email = value.strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise ValueError("Please enter a valid email address.")
    return email


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    country: str = Field(default="India", max_length=80)
    privacy_acknowledged: bool

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _normalize_email(v)

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _normalize_email(v)


class GoogleAuthRequest(BaseModel):
    credential: str = Field(min_length=20, max_length=4096)
    remember_me: bool = False
    privacy_acknowledged: bool = True


class GoogleLinkRequest(BaseModel):
    credential: str = Field(min_length=20, max_length=4096)
    current_password: str = Field(min_length=1, max_length=128)


class GoogleUnlinkRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)


class UserProfileResponse(BaseModel):
    id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    country: str = "India"
    auth_provider: str = "local"
    google_linked: bool = False
    email_verified: bool = False
    avatar_url: Optional[str] = None
    theme_preference: ThemePreference = "system"
    notification_preferences: Dict[str, bool] = Field(default_factory=dict)
    csrf_token: Optional[str] = None
    created_at: str
    last_login_at: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    country: Optional[str] = Field(default=None, max_length=80)
    theme_preference: Optional[ThemePreference] = None
    notification_preferences: Optional[Dict[str, bool]] = None


class ProductCreateRequest(BaseModel):
    product_name: str = Field(min_length=2, max_length=250)

    @field_validator("product_name")
    @classmethod
    def check_product_name_not_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Product name must contain at least 2 characters.")
        return cleaned
    brand: Optional[str] = Field(default=None, max_length=120)
    manufacturer: Optional[str] = Field(default=None, max_length=120)
    model_number: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default=None, max_length=120)
    purchase_date: Optional[str] = Field(default=None, max_length=16)
    purchase_price: Optional[float] = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=10)
    seller_name: Optional[str] = Field(default=None, max_length=200)
    invoice_number: Optional[str] = Field(default=None, max_length=120)
    warranty_provider: Optional[str] = Field(default=None, max_length=150)
    warranty_start_date: Optional[str] = Field(default=None, max_length=16)
    warranty_duration_months: Optional[int] = Field(default=None, ge=1, le=240)
    warranty_expiry_date: Optional[str] = Field(default=None, max_length=16)
    warranty_source: Optional[str] = Field(default=None, max_length=500)
    warranty_verification_status: str = Field(default="unverified", max_length=40)
    extended_warranty_details: Optional[str] = Field(default=None, max_length=1000)
    notes: Optional[str] = Field(default=None, max_length=1500)
    document_id: Optional[str] = None
    confirm_duplicate: bool = False


class ProductUpdateRequest(BaseModel):
    product_name: Optional[str] = Field(default=None, min_length=2, max_length=250)
    brand: Optional[str] = Field(default=None, max_length=120)
    manufacturer: Optional[str] = Field(default=None, max_length=120)
    model_number: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default=None, max_length=120)
    purchase_date: Optional[str] = Field(default=None, max_length=16)
    purchase_price: Optional[float] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, max_length=10)
    seller_name: Optional[str] = Field(default=None, max_length=200)
    invoice_number: Optional[str] = Field(default=None, max_length=120)
    warranty_provider: Optional[str] = Field(default=None, max_length=150)
    warranty_start_date: Optional[str] = Field(default=None, max_length=16)
    warranty_duration_months: Optional[int] = Field(default=None, ge=1, le=240)
    warranty_expiry_date: Optional[str] = Field(default=None, max_length=16)
    warranty_source: Optional[str] = Field(default=None, max_length=500)
    warranty_verification_status: Optional[str] = Field(default=None, max_length=40)
    extended_warranty_details: Optional[str] = Field(default=None, max_length=1000)
    notes: Optional[str] = Field(default=None, max_length=1500)
    is_archived: Optional[bool] = None


class ServiceRecordCreateRequest(BaseModel):
    service_date: str = Field(min_length=8, max_length=16)
    provider_name: Optional[str] = Field(default=None, max_length=180)
    summary: str = Field(min_length=3, max_length=1500)
    cost: Optional[float] = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=10)


    @field_validator("summary")
    @classmethod
    def check_summary_not_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Service summary must contain at least 3 characters.")
        return cleaned


class DocumentRenameRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=220)


class PersistentClaimCreateRequest(BaseModel):
    product_id: Optional[str] = None
    product_snapshot: Optional[Dict] = None
    issue_description: str = Field(default="", max_length=2000)
    issue_start_date: Optional[str] = Field(default=None, max_length=16)
    reported_damage: Literal["yes", "no", "unknown"] = "unknown"
    liquid_damage: Literal["yes", "no", "unknown"] = "unknown"
    previous_repair_details: Literal["yes", "no", "unknown"] = "unknown"
    modifications: Literal["yes", "no", "unknown"] = "unknown"
    additional_details: Optional[str] = Field(default=None, max_length=1500)
    extended_warranty_provider: Optional[str] = Field(default=None, max_length=150)
    is_synthetic_sample: bool = False


class PersistentClaimUpdateRequest(BaseModel):
    issue_description: Optional[str] = Field(default=None, max_length=2000)
    issue_start_date: Optional[str] = Field(default=None, max_length=16)
    reported_damage: Optional[Literal["yes", "no", "unknown"]] = None
    liquid_damage: Optional[Literal["yes", "no", "unknown"]] = None
    previous_repair_details: Optional[Literal["yes", "no", "unknown"]] = None
    modifications: Optional[Literal["yes", "no", "unknown"]] = None
    additional_details: Optional[str] = Field(default=None, max_length=1500)
    extended_warranty_provider: Optional[str] = Field(default=None, max_length=150)
    claim_status: Optional[CLAIM_STATUSES] = None
    status_note: Optional[str] = Field(default=None, max_length=1000)
    manufacturer_correspondence: Optional[str] = Field(default=None, max_length=4000)
    action_plan_state: Optional[Dict[str, bool]] = None
    email_draft: Optional[Dict] = None


class ReminderCreateRequest(BaseModel):
    product_id: str
    reminder_type: Literal["warranty_expiry", "follow_up", "inspection", "custom"] = "warranty_expiry"
    reminder_date: str = Field(min_length=8, max_length=16)
    title: str = Field(min_length=2, max_length=220)


class ReminderUpdateRequest(BaseModel):
    status: Literal["active", "dismissed", "completed"]
