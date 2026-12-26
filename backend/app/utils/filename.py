from __future__ import annotations

import re
import unicodedata
from typing import Optional


def _slug_part(value: Optional[str], max_len: int = 28) -> str:
    if not value:
        return ""
    norm = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", norm).strip("_")
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip("_")
    return cleaned


def build_report_filename(
    *,
    brand: Optional[str] = None,
    product_name: Optional[str] = None,
    report_date: Optional[str] = None,
    claim_reference: Optional[str] = None,
) -> str:
    """
    Build a safe, meaningful downloaded PDF filename without exposing PII
    (never includes full names, email addresses, phone numbers, or serial numbers).

    Example: Warranty_Claim_Report_Samsung_Galaxy_S24_2026-12-26_CP-12AB34.pdf
    Fallback: Warranty_Claim_Report_<ClaimRef>.pdf
    """
    brand_slug = _slug_part(brand, max_len=20)
    prod_slug = _slug_part(product_name, max_len=28)
    # Avoid repeating brand prefix inside product slug
    if brand_slug and prod_slug.lower().startswith(brand_slug.lower() + "_"):
        prod_slug = prod_slug[len(brand_slug) + 1 :]
    elif brand_slug and prod_slug.lower() == brand_slug.lower():
        prod_slug = ""

    date_part = ""
    if report_date:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", str(report_date).strip())
        if m:
            date_part = m.group(1)

    ref_slug = _slug_part(claim_reference, max_len=20)

    parts = ["Warranty_Claim_Report"]
    if brand_slug:
        parts.append(brand_slug)
    if prod_slug:
        parts.append(prod_slug)
    if brand_slug or prod_slug:
        if date_part:
            parts.append(date_part)
        if ref_slug:
            parts.append(ref_slug)
    else:
        parts.append(ref_slug or "Report")

    filename = "_".join(parts) + ".pdf"
    # Final traversal/safety guarantee
    filename = filename.replace("..", "_").replace("/", "_").replace("\\", "_")
    if len(filename) > 120:
        filename = f"Warranty_Claim_Report_{ref_slug or 'Report'}.pdf"
    return filename
