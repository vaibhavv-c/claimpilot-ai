from datetime import date

from app.utils.date_calculator import add_months_calendar_aware, calculate_warranty_validity, parse_duration_months


def test_active_warranty():
    res = calculate_warranty_validity(
        "2026-06-25",
        12,
        duration_verified_official=True,
        reference_date=date(2026, 12, 25),
    )
    assert res.status == "Active"
    assert res.end_date == "2027-06-25"
    assert res.days_remaining == 182
    assert res.days_expired is None


def test_expired_warranty():
    res = calculate_warranty_validity(
        "2025-01-10",
        12,
        duration_verified_official=True,
        reference_date=date(2026, 12, 25),
    )
    assert res.status == "Expired"
    assert res.end_date == "2026-01-10"
    assert res.days_expired == 349
    assert res.days_remaining is None


def test_expiry_boundary_inclusive_day():
    res = calculate_warranty_validity(
        "2025-12-25",
        12,
        duration_verified_official=True,
        reference_date=date(2026, 12, 25),
        inclusive_end_day=True,
    )
    assert res.status == "Active"
    assert res.days_remaining == 0


def test_expiry_boundary_exclusive_day_prior():
    res = calculate_warranty_validity(
        "2025-12-25",
        12,
        duration_verified_official=True,
        reference_date=date(2026, 12, 25),
        inclusive_end_day=False,
    )
    assert res.status == "Expired"
    assert res.end_date == "2026-12-24"
    assert res.days_expired == 1


def test_unknown_duration_never_assumes_one_year():
    res = calculate_warranty_validity(
        "2026-06-01",
        None,
        reference_date=date(2026, 12, 25),
    )
    assert res.status == "Unknown"
    assert res.end_date is None
    assert res.duration_months is None
    assert res.is_provisional is True


def test_missing_purchase_date():
    res = calculate_warranty_validity(
        None,
        12,
        reference_date=date(2026, 12, 25),
    )
    assert res.status == "Unknown"
    assert res.start_date is None
    assert res.end_date is None


def test_leap_year_and_month_end():
    assert add_months_calendar_aware(date(2024, 2, 29), 12) == date(2025, 2, 28)
    assert add_months_calendar_aware(date(2024, 2, 29), 48) == date(2028, 2, 29)
    assert add_months_calendar_aware(date(2026, 1, 31), 1) == date(2026, 2, 28)


def test_parse_duration_months():
    assert parse_duration_months("1 year standard warranty") == 12
    assert parse_duration_months("24 months limited warranty") == 24
    assert parse_duration_months("No warranty info") is None
