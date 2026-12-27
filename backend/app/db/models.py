from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _new_uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    auth_provider: Mapped[str] = mapped_column(String(20), nullable=False, default="local")  # local | google | both
    google_sub: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True, index=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="India")
    theme_preference: Mapped[str] = mapped_column(String(20), nullable=False, default="system")
    notification_preferences_json: Mapped[str] = mapped_column(
        Text, nullable=False, default='{"expiry_7d":true,"expiry_30d":true,"expiry_90d":false}'
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    sessions: Mapped[list["AuthSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    products: Mapped[list["Product"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    documents: Mapped[list["Document"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    claims: Mapped[list["Claim"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    reminders: Mapped[list["Reminder"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    is_remembered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="sessions")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_user_brand", "user_id", "brand"),
        Index("ix_products_user_expiry", "user_id", "warranty_expiry_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_name: Mapped[str] = mapped_column(String(250), nullable=False)
    brand: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    serial_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    purchase_date: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    purchase_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, default="INR")
    seller_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    warranty_provider: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    warranty_start_date: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    warranty_duration_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    warranty_expiry_date: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    warranty_source: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    warranty_verification_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unverified")
    extended_warranty_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="products")
    documents: Mapped[list["Document"]] = relationship(back_populates="product")
    claims: Mapped[list["Claim"]] = relationship(back_populates="product")
    service_records: Mapped[list["ServiceRecord"]] = relationship(back_populates="product", cascade="all, delete-orphan")
    reminders: Mapped[list["Reminder"]] = relationship(back_populates="product", cascade="all, delete-orphan")


class ServiceRecord(Base):
    __tablename__ = "service_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    service_date: Mapped[str] = mapped_column(String(16), nullable=False)
    provider_name: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    cost: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    product: Mapped["Product"] = relationship(back_populates="service_records")


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_user_product", "user_id", "product_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    document_type: Mapped[str] = mapped_column(String(40), nullable=False, default="purchase_invoice")
    display_name: Mapped[str] = mapped_column(String(220), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(220), nullable=False)
    storage_identifier: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="documents")
    product: Mapped[Optional["Product"]] = relationship(back_populates="documents")


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (
        Index("ix_claims_user_status", "user_id", "claim_status"),
        Index("ix_claims_user_updated", "user_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    claim_reference: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)

    product_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    issue_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    affected_component: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    issue_start_date: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    reported_damage: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    liquid_damage: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    previous_repair_details: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    modifications: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    additional_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extended_warranty_provider: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)

    investigation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    warranty_status: Mapped[str] = mapped_column(String(40), nullable=False, default="Unknown")
    preliminary_eligibility: Mapped[str] = mapped_column(String(50), nullable=False, default="INSUFFICIENT_INFORMATION")
    assessment_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assessment_snapshot_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    missing_evidence_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recommended_actions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    action_plan_state_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    email_draft_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_analysis_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    manufacturer_correspondence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    claim_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    is_synthetic_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="claims")
    product: Mapped[Optional["Product"]] = relationship(back_populates="claims")
    sources: Mapped[list["ResearchSourceRow"]] = relationship(back_populates="claim", cascade="all, delete-orphan")
    activities: Mapped[list["AgentActivityRow"]] = relationship(back_populates="claim", cascade="all, delete-orphan")
    history: Mapped[list["ClaimHistoryEvent"]] = relationship(back_populates="claim", cascade="all, delete-orphan")
    report_versions: Mapped[list["ClaimReportVersion"]] = relationship(back_populates="claim", cascade="all, delete-orphan")


class ClaimDocument(Base):
    __tablename__ = "claim_documents"
    __table_args__ = (UniqueConstraint("claim_id", "document_id", name="uq_claim_document"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    claim_id: Mapped[str] = mapped_column(String(36), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    attached_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ClaimReportVersion(Base):
    __tablename__ = "claim_report_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    claim_id: Mapped[str] = mapped_column(String(36), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    report_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    claim: Mapped["Claim"] = relationship(back_populates="report_versions")


class ResearchSourceRow(Base):
    __tablename__ = "research_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    claim_id: Mapped[str] = mapped_column(String(36), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(32), nullable=False)
    citation_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    source_title: Mapped[str] = mapped_column(String(300), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_domain: Mapped[str] = mapped_column(String(180), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, default="unknown")
    relevant_finding: Mapped[str] = mapped_column(Text, nullable=False, default="")
    applicable_region: Mapped[str] = mapped_column(String(40), nullable=False, default="IN")
    applicable_product: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(120), nullable=False)
    retrieved_at: Mapped[str] = mapped_column(String(32), nullable=False)

    claim: Mapped["Claim"] = relationship(back_populates="sources")


class AgentActivityRow(Base):
    __tablename__ = "agent_activity"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    claim_id: Mapped[str] = mapped_column(String(36), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    tool_name: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    activity_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    result_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    sources_found: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    decision_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    completed_at: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    error_category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    claim: Mapped["Claim"] = relationship(back_populates="activities")


class ClaimHistoryEvent(Base):
    __tablename__ = "claim_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    claim_id: Mapped[str] = mapped_column(String(36), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    update_source: Mapped[str] = mapped_column(String(20), nullable=False, default="system")  # system | user
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    claim: Mapped["Claim"] = relationship(back_populates="history")


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    reminder_type: Mapped[str] = mapped_column(String(40), nullable=False, default="warranty_expiry")
    reminder_date: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")  # active | dismissed | completed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="reminders")
    product: Mapped["Product"] = relationship(back_populates="reminders")
