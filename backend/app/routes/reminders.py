from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth_deps import get_current_user
from app.db.database import get_db
from app.db.models import Product, Reminder, User
from app.exceptions import AppError
from app.routes.products import serialize_product
from app.schemas.v2 import ReminderCreateRequest, ReminderUpdateRequest

router = APIRouter(prefix="/api/reminders", tags=["Reminders"])


@router.get("")
def list_reminders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    products = db.execute(
        select(Product).where(Product.user_id == user.id, Product.is_archived.is_(False))
    ).scalars().all()
    serialized = [serialize_product(p) for p in products]

    buckets = {
        "expiring_7d": [p for p in serialized if p["expiring_bucket"] == "expiring_7d"],
        "expiring_30d": [p for p in serialized if p["expiring_bucket"] == "expiring_30d"],
        "expiring_90d": [p for p in serialized if p["expiring_bucket"] == "expiring_90d"],
        "expired": [p for p in serialized if p["expiring_bucket"] == "expired"],
        "unknown": [p for p in serialized if p["expiring_bucket"] == "unknown"],
    }

    rows = db.execute(
        select(Reminder).where(Reminder.user_id == user.id).order_by(Reminder.reminder_date.asc())
    ).scalars().all()
    prod_name_map = {p.id: p.product_name for p in products}

    return {
        "buckets": buckets,
        "reminders": [
            {
                "id": r.id,
                "product_id": r.product_id,
                "product_name": prod_name_map.get(r.product_id, "Product"),
                "reminder_type": r.reminder_type,
                "reminder_date": r.reminder_date,
                "title": r.title,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.post("", status_code=201)
def create_reminder(
    payload: ReminderCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    p = db.execute(
        select(Product).where(Product.id == payload.product_id, Product.user_id == user.id)
    ).scalar_one_or_none()
    if p is None:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")
    rem = Reminder(
        user_id=user.id,
        product_id=p.id,
        reminder_type=payload.reminder_type,
        reminder_date=payload.reminder_date,
        title=payload.title.strip(),
        status="active",
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)
    return {
        "id": rem.id,
        "product_id": rem.product_id,
        "product_name": p.product_name,
        "reminder_type": rem.reminder_type,
        "reminder_date": rem.reminder_date,
        "title": rem.title,
        "status": rem.status,
    }


@router.patch("/{reminder_id}")
def update_reminder(
    reminder_id: str,
    payload: ReminderUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rem = db.execute(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user.id)
    ).scalar_one_or_none()
    if rem is None:
        raise AppError(404, "REMINDER_NOT_FOUND", "Reminder not found.")
    rem.status = payload.status
    db.commit()
    return {"id": rem.id, "status": rem.status}


@router.get("/{reminder_id}/export.ics")
def export_reminder_ics(
    reminder_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    rem = db.execute(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user.id)
    ).scalar_one_or_none()
    if rem is None:
        raise AppError(404, "REMINDER_NOT_FOUND", "Reminder not found.")
    try:
        dt = date.fromisoformat(rem.reminder_date[:10])
    except ValueError:
        raise AppError(400, "INVALID_DATE", "Reminder date is invalid.")
    dt_start = dt.strftime("%Y%m%d")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ics = "\r\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ClaimPilot AI//Warranty Reminder//EN",
        "BEGIN:VEVENT",
        f"UID:{rem.id}@claimpilot.local",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{dt_start}",
        f"SUMMARY:{rem.title}",
        "DESCRIPTION:Reminder created in ClaimPilot AI.",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ])
    return Response(
        content=ics.encode("utf-8"),
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="ClaimPilot_Reminder_{dt_start}.ics"'},
    )
