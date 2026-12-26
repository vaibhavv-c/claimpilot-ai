from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth_deps import get_current_user
from app.db.database import get_db
from app.db.models import Claim, ClaimReportVersion, Document, Product, User
from app.routes.products import serialize_product

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    expiring_days: int = Query(default=90, ge=7, le=365),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    products = db.execute(
        select(Product).where(Product.user_id == user.id, Product.is_archived.is_(False))
    ).scalars().all()
    claims = db.execute(
        select(Claim).where(Claim.user_id == user.id).order_by(Claim.updated_at.desc())
    ).scalars().all()
    docs = db.execute(select(Document).where(Document.user_id == user.id)).scalars().all()

    claim_ids = [c.id for c in claims]
    reports_count = 0
    if claim_ids:
        reports_count = int(
            db.execute(
                select(func.count(ClaimReportVersion.id)).where(
                    ClaimReportVersion.claim_id.in_(claim_ids)
                )
            ).scalar_one()
            or 0
        )

    doc_counts = Counter(d.product_id for d in docs if d.product_id)
    claim_counts = Counter(c.product_id for c in claims if c.product_id)
    serialized_products = [
        serialize_product(p, doc_count=doc_counts.get(p.id, 0), claim_count=claim_counts.get(p.id, 0))
        for p in products
    ]

    expiring_soon = [
        p for p in serialized_products
        if p["warranty_status"] == "Active"
        and p["days_remaining"] is not None
        and 0 <= p["days_remaining"] <= expiring_days
    ]
    expiring_soon.sort(key=lambda x: x["days_remaining"])

    expiring_ids = {p["id"] for p in expiring_soon}
    active_healthy = sum(
        1 for p in serialized_products
        if p["warranty_status"] == "Active" and p["id"] not in expiring_ids
    )
    active_total = sum(1 for p in serialized_products if p["warranty_status"] == "Active")
    expired_count = sum(1 for p in serialized_products if p["warranty_status"] == "Expired")
    unknown_count = sum(1 for p in serialized_products if p["warranty_status"] == "Unknown")
    unverified_count = sum(
        1 for p in serialized_products
        if (p.get("warranty_verification_status") or "unverified") != "verified"
    )

    open_statuses = {
        "draft",
        "investigation_in_progress",
        "additional_evidence_required",
        "assessment_completed",
        "claim_package_prepared",
        "submitted_by_user",
        "awaiting_manufacturer_response",
        "rejected",
    }
    open_claims = sum(1 for c in claims if c.claim_status in open_statuses)
    resolved_claims = sum(1 for c in claims if c.claim_status in {"resolved", "accepted"})
    draft_claims = sum(1 for c in claims if c.claim_status == "draft")
    completed_investigations = sum(1 for c in claims if c.investigation_status == "completed")
    evidence_required_claims = sum(
        1 for c in claims if c.claim_status == "additional_evidence_required"
    )

    category_counts = Counter(p["category"] or "Other" for p in serialized_products)
    status_counts = Counter(c.claim_status for c in claims)

    warranty_distribution = [
        {"key": "active", "name": "Active", "count": active_healthy},
        {"key": "expiring_soon", "name": f"Expiring Soon (≤{expiring_days}d)", "count": len(expiring_soon)},
        {"key": "expired", "name": "Expired", "count": expired_count},
        {"key": "unknown", "name": "Unknown / Unverified", "count": unknown_count},
    ]

    # Actionable recommendations derived strictly from real user records
    recommendations = []
    for p in expiring_soon[:3]:
        recommendations.append({
            "type": "expiry",
            "title": f"{p['product_name']} expires in {p['days_remaining']} day(s)",
            "detail": f"Expiry date: {p['warranty_expiry_date']}. Check for pending issues before coverage ends.",
            "target": f"/products/{p['id']}",
        })
    for c in claims[:5]:
        if c.claim_status == "additional_evidence_required":
            recommendations.append({
                "type": "evidence",
                "title": f"Claim {c.claim_reference} needs additional information",
                "detail": "Review missing details or upload supporting evidence to strengthen your assessment.",
                "target": f"/claims/{c.id}",
            })
        elif c.claim_status == "draft":
            recommendations.append({
                "type": "draft",
                "title": f"Finish draft claim {c.claim_reference}",
                "detail": "Confirm issue details and launch warranty analysis.",
                "target": f"/claims/{c.id}",
            })
    for p in serialized_products:
        if p["document_count"] == 0:
            recommendations.append({
                "type": "document",
                "title": f"Missing invoice for {p['product_name']}",
                "detail": "Upload proof of purchase to keep documentation ready for future claims.",
                "target": f"/products/{p['id']}",
            })
            break
    for p in serialized_products:
        if p["warranty_status"] == "Unknown":
            recommendations.append({
                "type": "unverified",
                "title": f"Incomplete warranty details for {p['product_name']}",
                "detail": "Add purchase date or warranty duration to calculate expiry.",
                "target": f"/products/{p['id']}",
            })
            break

    # Chronological activity feed strictly from recorded DB timestamps
    recent_activity = []
    for p in products:
        recent_activity.append({
            "type": "product_added",
            "title": f"Added product: {p.product_name}",
            "detail": p.brand or p.category or "Product passport created",
            "timestamp": p.created_at.isoformat(),
            "target": f"/products/{p.id}",
        })
    for d in docs:
        recent_activity.append({
            "type": "document_uploaded",
            "title": f"Uploaded document: {d.display_name}",
            "detail": d.document_type.replace("_", " ").title(),
            "timestamp": d.uploaded_at.isoformat(),
            "target": "/vault",
        })
    for c in claims:
        label = (
            f"Completed investigation: {c.claim_reference}"
            if c.investigation_status == "completed"
            else f"Claim updated: {c.claim_reference}"
        )
        recent_activity.append({
            "type": "claim_event",
            "title": label,
            "detail": f"Status: {c.claim_status.replace('_', ' ')}",
            "timestamp": c.updated_at.isoformat(),
            "target": f"/claims/{c.id}",
        })
    recent_activity.sort(key=lambda item: item["timestamp"], reverse=True)

    recent_claims = [
        {
            "id": c.id,
            "claim_reference": c.claim_reference,
            "issue_description": c.issue_description[:140],
            "claim_status": c.claim_status,
            "warranty_status": c.warranty_status,
            "preliminary_eligibility": c.preliminary_eligibility,
            "updated_at": c.updated_at.isoformat(),
        }
        for c in claims[:5]
    ]

    return {
        "expiring_window_days": expiring_days,
        "counts": {
            "total_products": len(serialized_products),
            "active_warranties": active_total,
            "expiring_soon": len(expiring_soon),
            "expired_warranties": expired_count,
            "unknown_warranties": unknown_count,
            "unverified_warranties": unverified_count,
            "total_claims": len(claims),
            "draft_claims": draft_claims,
            "completed_investigations": completed_investigations,
            "evidence_required_claims": evidence_required_claims,
            "reports_generated": reports_count,
            "open_claims": open_claims,
            "resolved_claims": resolved_claims,
            "total_documents": len(docs),
        },
        "warranty_distribution": warranty_distribution,
        "expiring_products": expiring_soon[:6],
        "recent_claims": recent_claims,
        "recent_activity": recent_activity[:8],
        "category_distribution": [{"name": k, "count": v} for k, v in category_counts.most_common()],
        "claim_status_distribution": [{"name": k, "count": v} for k, v in status_counts.most_common()],
        "recommendations": recommendations[:6],
    }
