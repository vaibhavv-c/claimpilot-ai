from __future__ import annotations

from decimal import Decimal
import math
from typing import Optional, Union

import anyio
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth_deps import get_current_user
from app.config import Settings
from app.db.database import get_db
from app.db.models import Claim, Document, Product, Reminder, ServiceRecord, User
from app.dependencies import get_app_settings, get_invoice_service
from app.exceptions import AppError
from app.schemas.v2 import ProductCreateRequest, ProductUpdateRequest, ServiceRecordCreateRequest
from app.services.invoice_service import InvoiceService
from app.utils.date_calculator import add_months_calendar_aware, get_today_india, parse_iso_date
from app.utils.file_validation import validate_and_inspect_upload
from app.utils.security import compute_sha256, delete_private_file, save_private_file

router = APIRouter(prefix="/api/products", tags=["Products"])


def _compute_dynamic_warranty(product: Product) -> dict:
    today = get_today_india()
    expiry_str = product.warranty_expiry_date
    start_str = product.warranty_start_date or product.purchase_date
    if not expiry_str and start_str and product.warranty_duration_months:
        parsed = parse_iso_date(start_str)
        if parsed:
            expiry_str = add_months_calendar_aware(parsed, product.warranty_duration_months).isoformat()

    if not expiry_str:
        return {
            "status": "Unknown",
            "expiry_date": None,
            "days_remaining": None,
            "days_expired": None,
            "expiring_bucket": "unknown",
        }
    exp = parse_iso_date(expiry_str)
    if not exp:
        return {
            "status": "Unknown",
            "expiry_date": None,
            "days_remaining": None,
            "days_expired": None,
            "expiring_bucket": "unknown",
        }
    delta = (exp - today).days
    if delta < 0:
        return {
            "status": "Expired",
            "expiry_date": exp.isoformat(),
            "days_remaining": None,
            "days_expired": abs(delta),
            "expiring_bucket": "expired",
        }
    bucket = "active"
    if delta <= 7:
        bucket = "expiring_7d"
    elif delta <= 30:
        bucket = "expiring_30d"
    elif delta <= 90:
        bucket = "expiring_90d"
    return {
        "status": "Active",
        "expiry_date": exp.isoformat(),
        "days_remaining": delta,
        "days_expired": None,
        "expiring_bucket": bucket,
    }


def _mask_serial(serial: Optional[str]) -> Optional[str]:
    if not serial:
        return None
    s = serial.strip()
    if len(s) <= 4:
        return s
    return f"{'*' * max(2, len(s) - 4)}{s[-4:]}"


def serialize_product(p: Product, *, doc_count: int = 0, claim_count: int = 0) -> dict:
    dyn = _compute_dynamic_warranty(p)
    return {
        "id": p.id,
        "product_name": p.product_name,
        "brand": p.brand,
        "manufacturer": p.manufacturer,
        "model_number": p.model_number,
        "serial_number": p.serial_number,
        "serial_masked": _mask_serial(p.serial_number),
        "category": p.category,
        "purchase_date": p.purchase_date,
        "purchase_price": float(p.purchase_price) if p.purchase_price is not None else None,
        "currency": p.currency or "INR",
        "seller_name": p.seller_name,
        "invoice_number": p.invoice_number,
        "warranty_provider": p.warranty_provider,
        "warranty_start_date": p.warranty_start_date or p.purchase_date,
        "warranty_duration_months": p.warranty_duration_months,
        "warranty_expiry_date": dyn["expiry_date"],
        "warranty_status": dyn["status"],
        "days_remaining": dyn["days_remaining"],
        "days_expired": dyn["days_expired"],
        "expiring_bucket": dyn["expiring_bucket"],
        "warranty_source": p.warranty_source,
        "warranty_verification_status": p.warranty_verification_status,
        "extended_warranty_details": p.extended_warranty_details,
        "notes": p.notes,
        "is_archived": p.is_archived,
        "document_count": doc_count,
        "claim_count": claim_count,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
    }


@router.get("")
def list_products(
    search: Optional[str] = Query(default=None),
    brand: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    warranty_status: Optional[str] = Query(default=None),
    include_archived: bool = Query(default=False),
    sort: str = Query(default="updated_desc"),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Union[list[dict], dict]:
    stmt = select(Product).where(Product.user_id == user.id)
    if not include_archived:
        stmt = stmt.where(Product.is_archived.is_(False))
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Product.product_name.ilike(like),
                Product.brand.ilike(like),
                Product.model_number.ilike(like),
                Product.invoice_number.ilike(like),
            )
        )
    if brand:
        stmt = stmt.where(Product.brand.ilike(brand.strip()))
    if category:
        stmt = stmt.where(Product.category.ilike(category.strip()))

    rows = db.execute(stmt.order_by(Product.updated_at.desc(), Product.id.desc())).scalars().all()

    # Eliminate N+1 queries with two aggregated GROUP BY queries
    doc_counts = dict(
        db.execute(
            select(Document.product_id, func.count(Document.id))
            .where(Document.user_id == user.id, Document.product_id.is_not(None))
            .group_by(Document.product_id)
        ).all()
    )
    claim_counts = dict(
        db.execute(
            select(Claim.product_id, func.count(Claim.id))
            .where(Claim.user_id == user.id, Claim.product_id.is_not(None))
            .group_by(Claim.product_id)
        ).all()
    )

    items = []
    for p in rows:
        data = serialize_product(
            p,
            doc_count=int(doc_counts.get(p.id, 0)),
            claim_count=int(claim_counts.get(p.id, 0)),
        )
        if warranty_status and data["warranty_status"].lower() != warranty_status.lower():
            continue
        items.append(data)

    if sort == "purchase_desc":
        items.sort(key=lambda x: x["purchase_date"] or "", reverse=True)
    elif sort == "purchase_asc":
        items.sort(key=lambda x: x["purchase_date"] or "9999")
    elif sort == "expiry_asc":
        items.sort(key=lambda x: x["warranty_expiry_date"] or "9999")
    elif sort == "expiry_desc":
        items.sort(key=lambda x: x["warranty_expiry_date"] or "", reverse=True)

    if page is not None:
        total_items = len(items)
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        start = (page - 1) * page_size
        return {
            "items": items[start : start + page_size],
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
        }
    return items


@router.post("/extract-invoice")
async def extract_and_store_product_invoice(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    invoice_service: InvoiceService = Depends(get_invoice_service),
) -> dict:
    try:
        raw_bytes = await file.read(settings.max_upload_bytes + 1)
    finally:
        await file.close()

    # Validate & call Gemini off the async event loop
    validated = await anyio.to_thread.run_sync(
        lambda: validate_and_inspect_upload(
            filename=file.filename,
            declared_content_type=file.content_type,
            data=raw_bytes,
            max_upload_bytes=settings.max_upload_bytes,
        )
    )
    extraction = await anyio.to_thread.run_sync(invoice_service.process_uploaded_invoice, validated)

    # CRITICAL FIX: store validated/processed bytes, hash & extension (NOT raw uploaded bytes)
    stored_bytes = validated.raw_bytes
    ext = validated.output_extension
    digest = await anyio.to_thread.run_sync(compute_sha256, stored_bytes)
    storage_id = await anyio.to_thread.run_sync(save_private_file, settings.resolved_upload_dir, stored_bytes, ext)

    doc = Document(
        user_id=user.id,
        product_id=None,
        document_type="purchase_invoice",
        display_name=validated.filename,
        original_filename=validated.filename,
        storage_identifier=storage_id,
        mime_type=validated.mime_type,
        file_size=len(stored_bytes),
        sha256_hash=digest,
    )
    try:
        db.add(doc)
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        delete_private_file(settings.resolved_upload_dir, storage_id)
        raise

    return {
        "document_id": doc.id,
        "document_name": doc.display_name,
        "extraction": extraction.model_dump(),
    }


@router.post("", status_code=201)
def create_product(
    payload: ProductCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    # Duplicate detection on invoice_number or serial_number or exact brand+model+purchase_date
    if not payload.confirm_duplicate:
        dup = None
        if payload.invoice_number:
            dup = db.execute(
                select(Product).where(
                    Product.user_id == user.id,
                    Product.invoice_number == payload.invoice_number.strip(),
                    Product.is_archived.is_(False),
                )
            ).scalar_one_or_none()
        if dup is None and payload.serial_number:
            dup = db.execute(
                select(Product).where(
                    Product.user_id == user.id,
                    Product.serial_number == payload.serial_number.strip(),
                    Product.is_archived.is_(False),
                )
            ).scalar_one_or_none()
        if dup is not None:
            raise AppError(
                409,
                "DUPLICATE_PRODUCT",
                f"A similar product ('{dup.product_name}') is already registered. Confirm if you still want to add this product.",
            )

    expiry_str = payload.warranty_expiry_date
    start_str = payload.warranty_start_date or payload.purchase_date
    if not expiry_str and start_str and payload.warranty_duration_months:
        parsed = parse_iso_date(start_str)
        if parsed:
            expiry_str = add_months_calendar_aware(parsed, payload.warranty_duration_months).isoformat()

    product = Product(
        user_id=user.id,
        product_name=payload.product_name.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        manufacturer=payload.manufacturer.strip() if payload.manufacturer else None,
        model_number=payload.model_number.strip() if payload.model_number else None,
        serial_number=payload.serial_number.strip() if payload.serial_number else None,
        category=payload.category.strip() if payload.category else None,
        purchase_date=payload.purchase_date,
        purchase_price=Decimal(str(payload.purchase_price)) if payload.purchase_price is not None else None,
        currency=(payload.currency or "INR").upper(),
        seller_name=payload.seller_name,
        invoice_number=payload.invoice_number,
        warranty_provider=payload.warranty_provider,
        warranty_start_date=start_str,
        warranty_duration_months=payload.warranty_duration_months,
        warranty_expiry_date=expiry_str,
        warranty_source=payload.warranty_source,
        warranty_verification_status=payload.warranty_verification_status,
        extended_warranty_details=payload.extended_warranty_details,
        notes=payload.notes,
    )
    db.add(product)
    db.flush()

    if payload.document_id:
        doc = db.execute(
            select(Document).where(Document.id == payload.document_id, Document.user_id == user.id)
        ).scalar_one_or_none()
        if doc is not None:
            doc.product_id = product.id

    if expiry_str:
        db.add(
            Reminder(
                user_id=user.id,
                product_id=product.id,
                reminder_type="warranty_expiry",
                reminder_date=expiry_str,
                title=f"Warranty expiry check: {product.product_name}",
                status="active",
            )
        )

    db.commit()
    db.refresh(product)
    return serialize_product(product, doc_count=len(product.documents), claim_count=0)


@router.get("/{product_id}")
def get_product_passport(
    product_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    p = db.execute(
        select(Product).where(Product.id == product_id, Product.user_id == user.id)
    ).scalar_one_or_none()
    if p is None:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")

    docs = db.execute(
        select(Document).where(Document.product_id == p.id, Document.user_id == user.id).order_by(Document.uploaded_at.desc())
    ).scalars().all()
    claims = db.execute(
        select(Claim).where(Claim.product_id == p.id, Claim.user_id == user.id).order_by(Claim.updated_at.desc())
    ).scalars().all()
    services = db.execute(
        select(ServiceRecord).where(ServiceRecord.product_id == p.id, ServiceRecord.user_id == user.id).order_by(ServiceRecord.service_date.desc())
    ).scalars().all()

    timeline = []
    if p.purchase_date:
        timeline.append({"date": p.purchase_date, "type": "purchase", "title": "Product purchased", "detail": p.seller_name or "Invoice purchase"})
    timeline.append({"date": p.created_at.isoformat()[:10], "type": "registration", "title": "Registered in ClaimPilot", "detail": p.product_name})
    for d in docs:
        timeline.append({"date": d.uploaded_at.isoformat()[:10], "type": "document", "title": f"Document uploaded: {d.display_name}", "detail": d.document_type.replace("_", " ")})
    for s in services:
        timeline.append({"date": s.service_date, "type": "service", "title": f"Service record: {s.provider_name or 'Service'}", "detail": s.summary})
    for c in claims:
        timeline.append({"date": c.created_at.isoformat()[:10], "type": "claim", "title": f"Claim {c.claim_reference} ({c.claim_status.replace('_', ' ')})", "detail": c.issue_description[:140]})
    timeline.sort(key=lambda x: x["date"], reverse=True)

    return {
        "product": serialize_product(p, doc_count=len(docs), claim_count=len(claims)),
        "documents": [
            {
                "id": d.id,
                "display_name": d.display_name,
                "original_filename": d.original_filename,
                "document_type": d.document_type,
                "mime_type": d.mime_type,
                "file_size": d.file_size,
                "uploaded_at": d.uploaded_at.isoformat(),
            }
            for d in docs
        ],
        "claims": [
            {
                "id": c.id,
                "claim_reference": c.claim_reference,
                "issue_description": c.issue_description,
                "claim_status": c.claim_status,
                "warranty_status": c.warranty_status,
                "preliminary_eligibility": c.preliminary_eligibility,
                "updated_at": c.updated_at.isoformat(),
            }
            for c in claims
        ],
        "service_records": [
            {
                "id": s.id,
                "service_date": s.service_date,
                "provider_name": s.provider_name,
                "summary": s.summary,
                "cost": float(s.cost) if s.cost is not None else None,
                "currency": s.currency,
            }
            for s in services
        ],
        "timeline": timeline,
    }


@router.patch("/{product_id}")
def update_product(
    product_id: str,
    payload: ProductUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    p = db.execute(select(Product).where(Product.id == product_id, Product.user_id == user.id)).scalar_one_or_none()
    if p is None:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if k == "purchase_price" and v is not None:
            setattr(p, k, Decimal(str(v)))
        else:
            setattr(p, k, v)
    if (
        ("warranty_duration_months" in data or "warranty_start_date" in data or "purchase_date" in data)
        and "warranty_expiry_date" not in data
        and (p.warranty_start_date or p.purchase_date)
        and p.warranty_duration_months
    ):
        parsed = parse_iso_date(p.warranty_start_date or p.purchase_date)
        if parsed:
            p.warranty_expiry_date = add_months_calendar_aware(parsed, p.warranty_duration_months).isoformat()

    db.commit()
    db.refresh(p)
    return serialize_product(p, doc_count=len(p.documents), claim_count=len(p.claims))


@router.post("/{product_id}/service-records", status_code=201)
def add_service_record(
    product_id: str,
    payload: ServiceRecordCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    p = db.execute(select(Product).where(Product.id == product_id, Product.user_id == user.id)).scalar_one_or_none()
    if p is None:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")
    rec = ServiceRecord(
        user_id=user.id,
        product_id=p.id,
        service_date=payload.service_date,
        provider_name=payload.provider_name,
        summary=payload.summary.strip(),
        cost=Decimal(str(payload.cost)) if payload.cost is not None else None,
        currency=payload.currency.upper(),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "service_date": rec.service_date,
        "provider_name": rec.provider_name,
        "summary": rec.summary,
        "cost": float(rec.cost) if rec.cost is not None else None,
        "currency": rec.currency,
    }


@router.delete("/{product_id}")
def delete_product(
    product_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    p = db.execute(select(Product).where(Product.id == product_id, Product.user_id == user.id)).scalar_one_or_none()
    if p is None:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")
    db.delete(p)
    db.commit()
    return {"deleted": True, "product_id": product_id}
