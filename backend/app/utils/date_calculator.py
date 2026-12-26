from __future__ import annotations

import calendar
import re
from datetime import date, datetime
from typing import List, Optional
from zoneinfo import ZoneInfo

from app.schemas.claim import WarrantyCalculation

INDIA_TZ = ZoneInfo("Asia/Kolkata")


def get_today_india() -> date:
    return datetime.now(INDIA_TZ).date()


def parse_iso_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def add_months_calendar_aware(start: date, months: int) -> date:
    """Add calendar months preserving month-end and leap-year rules."""
    total_months = (start.month - 1) + months
    target_year = start.year + total_months // 12
    target_month = total_months % 12 + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    target_day = min(start.day, last_day)
    return date(target_year, target_month, target_day)


def parse_duration_months(text: Optional[str]) -> Optional[int]:
    """Extract warranty duration in months from explicit text such as '12 months' or '1 year'."""
    if not text:
        return None
    lower = text.lower()
    year_match = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:year|years|yr|yrs)\b", lower)
    if year_match:
        years = float(year_match.group(1))
        if 0 < years <= 25:
            months = round(years * 12)
            return months if months > 0 else None
    month_match = re.search(r"\b(\d+)\s*(?:month|months|mo|mos)\b", lower)
    if month_match:
        months = int(month_match.group(1))
        if 0 < months <= 300:
            return months
    return None


def format_duration_label(months: Optional[int]) -> Optional[str]:
    if months is None or months <= 0:
        return None
    if months % 12 == 0:
        years = months // 12
        return f"{years} year" if years == 1 else f"{years} years"
    if months > 12:
        years = months // 12
        rem = months % 12
        y_str = f"{years} year" if years == 1 else f"{years} years"
        m_str = f"{rem} month" if rem == 1 else f"{rem} months"
        return f"{y_str} {m_str}"
    return f"{months} month" if months == 1 else f"{months} months"


def calculate_warranty_validity(
    purchase_date_str: Optional[str],
    duration_months: Optional[int],
    *,
    duration_source_ids: Optional[List[str]] = None,
    start_date_override: Optional[str] = None,
    start_rule: Optional[str] = None,
    inclusive_end_day: bool = True,
    component_note: Optional[str] = None,
    duration_verified_official: bool = False,
    reference_date: Optional[date] = None,
    timezone_name: str = "Asia/Kolkata",
) -> WarrantyCalculation:
    """
    Deterministic warranty date calculator using calendar-aware arithmetic.
    Never invents missing dates or assumes a default 1-year warranty.
    """
    today = reference_date or datetime.now(ZoneInfo(timezone_name)).date()
    assumptions: List[str] = []
    warnings: List[str] = []
    sources = list(duration_source_ids or [])

    parsed_start = parse_iso_date(start_date_override) if start_date_override else parse_iso_date(purchase_date_str)

    if start_date_override:
        applied_rule = start_rule or "Custom warranty start date supplied by verified policy/record"
    else:
        applied_rule = start_rule or "Purchase date from verified invoice (confirm if manufacturer uses activation/delivery date)"

    if not purchase_date_str and not start_date_override:
        warnings.append("Purchase date is missing or invalid; warranty period cannot be calculated.")
    elif parsed_start is None:
        warnings.append("Purchase date could not be parsed as a valid ISO date (YYYY-MM-DD).")

    if parsed_start and parsed_start > today:
        warnings.append(
            f"Purchase/start date ({parsed_start.isoformat()}) is in the future relative to reference date ({today.isoformat()})."
        )

    if duration_months is None or duration_months <= 0:
        warnings.append(
            "Applicable warranty duration could not be verified from the available policy evidence or invoice. No default warranty period was assumed."
        )
        return WarrantyCalculation(
            start_date=parsed_start.isoformat() if parsed_start else None,
            duration_months=None,
            duration_label=None,
            component_note=component_note,
            end_date=None,
            reference_date=today.isoformat(),
            timezone=timezone_name,
            days_remaining=None,
            days_expired=None,
            status="Unknown",
            is_provisional=True,
            start_rule=applied_rule,
            assumptions=assumptions,
            warnings=warnings,
            duration_source_ids=sources,
        )

    duration_label = format_duration_label(duration_months)

    if not duration_verified_official:
        warnings.append(
            "Warranty duration is provisional because it has not been fully verified against an official purchase-date manufacturer policy."
        )
    if component_note:
        assumptions.append(f"Component-specific note: {component_note}")

    if parsed_start is None:
        return WarrantyCalculation(
            start_date=None,
            duration_months=duration_months,
            duration_label=duration_label,
            component_note=component_note,
            end_date=None,
            reference_date=today.isoformat(),
            timezone=timezone_name,
            days_remaining=None,
            days_expired=None,
            status="Unknown",
            is_provisional=True,
            start_rule=applied_rule,
            assumptions=assumptions,
            warnings=warnings,
            duration_source_ids=sources,
        )

    end_date = add_months_calendar_aware(parsed_start, duration_months)
    if not inclusive_end_day:
        # Some manufacturers count N months ending the day prior to the anniversary.
        end_date = date.fromordinal(end_date.toordinal() - 1)
        assumptions.append("Calculated end date is exclusive of the anniversary day (ends one day prior).")
    else:
        assumptions.append(
            "Calculated end date uses calendar-aware month arithmetic from the start date; exact manufacturer cut-off (inclusive vs. day-prior) may vary."
        )

    if not start_date_override:
        assumptions.append(
            "Assumes standard warranty began on the invoice purchase date; some brands start on delivery or device activation date."
        )

    delta_days = (end_date - today).days

    if delta_days >= 0:
        status = "Active"
        days_remaining = delta_days
        days_expired = None
    else:
        status = "Expired"
        days_remaining = None
        days_expired = abs(delta_days)

    is_provisional = not duration_verified_official or not start_date_override

    return WarrantyCalculation(
        start_date=parsed_start.isoformat(),
        duration_months=duration_months,
        duration_label=duration_label,
        component_note=component_note,
        end_date=end_date.isoformat(),
        reference_date=today.isoformat(),
        timezone=timezone_name,
        days_remaining=days_remaining,
        days_expired=days_expired,
        status=status,
        is_provisional=is_provisional,
        start_rule=applied_rule,
        assumptions=assumptions,
        warnings=warnings,
        duration_source_ids=sources,
    )
