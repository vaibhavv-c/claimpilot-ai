from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from app.config import Settings
from app.schemas.claim import EvidenceRecord, ResearchSource, VerificationStatus
from app.schemas.invoice import ExtractedInvoice
from app.services.demo_fixtures import build_demo_research_evidence
from app.services.tavily_service import RawSearchResult, TavilyService
from app.utils.date_calculator import get_today_india
from app.utils.source_validator import (
    classify_source,
    get_official_domains_for_brand,
    sanitize_untrusted_text,
)

# Common product symptom keywords to enrich policy query safely (no PII sent!)
_TOPIC_KEYWORDS = (
    ("battery", "battery"),
    ("charg", "charging battery"),
    ("screen", "display screen"),
    ("display", "display screen"),
    ("motherboard", "motherboard"),
    ("speaker", "audio speaker"),
    ("audio", "audio"),
    ("mic", "microphone"),
    ("camera", "camera"),
    ("compressor", "compressor"),
    ("motor", "motor"),
    ("panel", "panel"),
    ("keyboard", "keyboard"),
    ("hinge", "hinge"),
    ("overheat", "overheating thermal"),
    ("power", "power not turning on"),
    ("adapter", "power adapter charger"),
)


@dataclass
class WarrantyResearchBundle:
    evidence: List[EvidenceRecord]
    sources: List[ResearchSource]
    search_queries: List[str]
    warnings: List[str]
    has_official_evidence: bool
    has_potential_conflict: bool
    is_demo: bool = False


def _extract_issue_topic(issue_description: str) -> str:
    lower = issue_description.lower()
    matched = []
    for needle, label in _TOPIC_KEYWORDS:
        if needle in lower and label not in matched:
            matched.append(label)
        if len(matched) >= 2:
            break
    return " ".join(matched) if matched else ""


def _build_queries(invoice: ExtractedInvoice, issue_description: str) -> List[str]:
    """
    Build PII-free, India-focused warranty policy search queries.
    NEVER includes invoice numbers, seller names, prices, or customer data.
    """
    brand = sanitize_untrusted_text(invoice.brand or "", max_length=60)
    product = sanitize_untrusted_text(invoice.product_name or "", max_length=80)
    # Strip bracketed RAM/storage specs that can over-constrain policy pages
    clean_product = re.sub(r"\([^)]*\)", "", product).strip()
    topic = _extract_issue_topic(issue_description)

    subject = " ".join(part for part in (brand, clean_product) if part).strip()
    if not subject:
        subject = "consumer electronics"
    # Avoid duplicating brand if product name already starts with it
    if brand and clean_product.lower().startswith(brand.lower()):
        subject = clean_product

    queries = [
        f"{subject} India standard warranty policy terms",
        f"{brand or subject} India {topic or 'product'} warranty coverage exclusions".strip(),
        f"{brand or subject} India warranty service claim requirements",
    ]
    return [q for q in queries if q][:4]


def _extract_policy_effective_date(text: str) -> Optional[str]:
    match = re.search(
        r"(?:effective|updated|last revised|as of)\s*[:\-]?\s*([A-Z][a-z]+\s+\d{1,2},?\s+20\d{2}|20\d{2}-\d{2}-\d{2})",
        text,
        re.IGNORECASE,
    )
    return match.group(1).strip() if match else None


def _detect_duration_conflict(evidence: List[EvidenceRecord]) -> bool:
    """Detect if official/relevant sources cite conflicting warranty durations."""
    found_months: set[int] = set()
    for rec in evidence:
        if rec.policy_type != "standard_manufacturer":
            continue
        lower = rec.excerpt.lower()
        for m in re.finditer(r"\b(\d+)\s*(?:-\s*)?(year|years|yr|yrs|month|months)\b", lower):
            val = int(m.group(1))
            unit = m.group(2)
            months = val * 12 if unit.startswith("y") else val
            if months in {3, 6, 12, 18, 24, 36, 60}:
                found_months.add(months)
    # Only flag conflict if multiple distinct full-product durations appear without component distinction
    full_durations = {m for m in found_months if m >= 12}
    return len(full_durations) > 1


def _determine_verification_status(
    is_official: bool,
    is_india_specific: bool,
    has_foreign_region_path: bool,
    policy_type: str,
    content_length: int,
) -> VerificationStatus:
    if content_length < 40:
        return "Insufficient evidence"
    if is_official:
        if has_foreign_region_path or not is_india_specific or policy_type == "extended":
            return "Official source — applicability uncertain"
        return "Official source — relevant evidence retrieved"
    return "Secondary source — unverified"


class WarrantyService:
    def __init__(self, settings: Settings, tavily_service: TavilyService) -> None:
        self._settings = settings
        self._tavily = tavily_service

    def research_warranty(
        self,
        invoice: ExtractedInvoice,
        issue_description: str,
        *,
        is_demo_claim: bool = False,
    ) -> WarrantyResearchBundle:
        if is_demo_claim or (self._settings.demo_mode and not self._tavily.is_configured):
            evidence, sources, queries = build_demo_research_evidence(
                invoice.brand, invoice.product_name
            )
            return WarrantyResearchBundle(
                evidence=evidence,
                sources=sources,
                search_queries=queries,
                warnings=[
                    "DEMO MODE: Warranty research uses clearly labelled synthetic fixtures, not live official web retrieval."
                ],
                has_official_evidence=False,
                has_potential_conflict=False,
                is_demo=True,
            )

        queries = _build_queries(invoice, issue_description)
        official_domains = get_official_domains_for_brand(invoice.brand)
        warnings: List[str] = []

        raw_results: List[RawSearchResult] = []
        seen_urls: set[str] = set()

        # Pass 1: Official manufacturer domain search where known
        if official_domains:
            for query in queries[:2]:
                hits = self._tavily.search(
                    query,
                    max_results=4,
                    include_domains=official_domains,
                    search_depth="advanced",
                )
                for hit in hits:
                    norm_url = hit.url.rstrip("/").lower()
                    if norm_url not in seen_urls:
                        seen_urls.add(norm_url)
                        raw_results.append(hit)

        # Pass 2: Safe general India discovery to fill gaps or support unknown brands
        if len(raw_results) < 3:
            for query in queries[1:] if official_domains else queries[:3]:
                hits = self._tavily.search(
                    query,
                    max_results=4,
                    include_domains=None,
                    search_depth="basic",
                )
                for hit in hits:
                    norm_url = hit.url.rstrip("/").lower()
                    if norm_url not in seen_urls:
                        seen_urls.add(norm_url)
                        raw_results.append(hit)
                if len(raw_results) >= 6:
                    break

        today_str = get_today_india().isoformat()
        evidence: List[EvidenceRecord] = []

        # Classify and keep only safe HTTP(S) URLs
        classified: List[Tuple[int, RawSearchResult, object]] = []
        for hit in raw_results:
            cls = classify_source(hit.url, hit.title, hit.content, invoice.brand)
            if not cls.safe_url:
                continue
            rank = 0
            if cls.is_official and cls.is_india_specific and not cls.has_foreign_region_path:
                rank = 4
            elif cls.is_official:
                rank = 3
            elif cls.is_india_specific and cls.policy_type == "standard_manufacturer":
                rank = 2
            else:
                rank = 1
            classified.append((rank, hit, cls))

        classified.sort(key=lambda item: (item[0], item[1].score), reverse=True)

        for idx, (_, hit, cls) in enumerate(classified[:6], start=1):
            source_id = f"EV-{idx:03d}"
            ver_status = _determine_verification_status(
                is_official=cls.is_official,
                is_india_specific=cls.is_india_specific,
                has_foreign_region_path=cls.has_foreign_region_path,
                policy_type=cls.policy_type,
                content_length=len(hit.content or ""),
            )
            evidence.append(
                EvidenceRecord(
                    source_id=source_id,
                    title=hit.title,
                    url=cls.safe_url,
                    domain=cls.domain,
                    manufacturer=invoice.brand,
                    region="IN" if cls.is_india_specific else ("Non-IN/Uncertain" if cls.has_foreign_region_path else "Global/Uncertain"),
                    retrieval_date=today_str,
                    excerpt=hit.content,
                    product_category=invoice.product_name,
                    policy_effective_date=_extract_policy_effective_date(hit.content),
                    verification_status=ver_status,
                    is_official=cls.is_official,
                    policy_type=cls.policy_type,
                    is_demo=False,
                )
            )

        has_official = any(
            ev.verification_status == "Official source — relevant evidence retrieved"
            for ev in evidence
        )
        has_any_official = any(ev.is_official for ev in evidence)
        has_conflict = _detect_duration_conflict(evidence)

        if not evidence:
            warnings.append(
                "No usable warranty policy evidence could be retrieved from web research. The assessment will reflect insufficient information."
            )
        elif not has_any_official:
            warnings.append(
                "No official manufacturer website policy was retrieved. Secondary sources are labelled unverified and cannot confirm manufacturer warranty terms."
            )
        elif not has_official:
            warnings.append(
                "Official manufacturer pages were retrieved, but India region or product-category applicability is uncertain."
            )

        if has_conflict:
            warnings.append(
                "Retrieved policy snippets mention multiple warranty durations (e.g., different product lines or periods). Confirm the exact duration for your model and purchase date."
            )

        warnings.append(
            "Current web policy pages may differ from terms in force on your original purchase date. Search snippets are not complete policy documents."
        )

        if invoice.warranty_information:
            warnings.append(
                "Warranty text printed on an invoice is treated as supporting context, not automatically a complete manufacturer warranty policy."
            )

        sources = [
            ResearchSource(
                source_id=ev.source_id,
                title=ev.title,
                url=ev.url,
                domain=ev.domain,
                verification_status=ev.verification_status,
                retrieval_date=ev.retrieval_date,
                summary=ev.excerpt[:380] + ("..." if len(ev.excerpt) > 380 else ""),
                is_official=ev.is_official,
                is_demo=ev.is_demo,
            )
            for ev in evidence
        ]

        return WarrantyResearchBundle(
            evidence=evidence,
            sources=sources,
            search_queries=queries,
            warnings=warnings,
            has_official_evidence=has_official,
            has_potential_conflict=has_conflict,
            is_demo=False,
        )
