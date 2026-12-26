from __future__ import annotations

from typing import List, Optional, Tuple

from app.agents.validation import _CoverageItemAI, _GeminiEligibilityPayload
from app.schemas.claim import (
    ClaimAssessRequest,
    EligibilityStatus,
    EvidenceRecord,
    SupportChannel,
)
from app.schemas.invoice import ExtractedInvoice
from app.services.tavily_service import RawSearchResult
from app.services.warranty_service import (
    _determine_verification_status,
    _extract_issue_topic,
    _extract_policy_effective_date,
)
from app.utils.date_calculator import get_today_india, parse_duration_months
from app.utils.product_context import detect_product_context, evaluate_source_relevance
from app.utils.source_format import format_source_title
from app.utils.source_validator import classify_source


def extract_quick_duration_months(evidence: List[EvidenceRecord]) -> Tuple[Optional[int], List[str], bool]:
    """Deterministically detect explicit duration mentions from retrieved official snippets."""
    for ev in evidence:
        if ev.policy_type != "standard_manufacturer":
            continue
        parsed = parse_duration_months(ev.excerpt)
        if parsed and 3 <= parsed <= 120:
            is_off = ev.verification_status == "Official source — relevant evidence retrieved"
            return parsed, [ev.source_id], is_off
    return None, [], False


def extract_support_channels(evidence: List[EvidenceRecord]) -> List[SupportChannel]:
    """Extract official support links ONLY from actually retrieved official URLs."""
    channels: List[SupportChannel] = []
    seen_urls: set[str] = set()
    for ev in evidence:
        if not (ev.is_official or ev.is_demo):
            continue
        u = ev.url.strip()
        if u.lower() in seen_urls:
            continue
        if any(k in u.lower() for k in ("support", "warranty", "service", "contact")):
            seen_urls.add(u.lower())
            channels.append(
                SupportChannel(
                    label=format_source_title(ev.title, u, ev.domain),
                    url=u,
                    domain=ev.domain,
                    source_id=ev.source_id,
                    note="Demo fixture link (not live verification)" if ev.is_demo else "Retrieved official manufacturer page",
                )
            )
        if len(channels) >= 3:
            break
    return channels


def classify_evidence(
    raw_results: List[RawSearchResult],
    invoice: ExtractedInvoice,
) -> List[EvidenceRecord]:
    today_str = get_today_india().isoformat()
    prod_ctx = detect_product_context(
        invoice.product_name,
        invoice.product_category,
        invoice.brand or invoice.manufacturer,
    )
    classified = []
    for hit in raw_results:
        cls = classify_source(hit.url, hit.title, hit.content, invoice.brand or invoice.manufacturer)
        if not cls.safe_url:
            continue
        relevance, rel_note = evaluate_source_relevance(prod_ctx, hit.title, cls.safe_url, hit.content)
        rank = 1
        if cls.is_official and cls.is_india_specific and not cls.has_foreign_region_path and relevance == "relevant":
            rank = 5
        elif cls.is_official and cls.is_india_specific and not cls.has_foreign_region_path and relevance != "unrelated_product_line":
            rank = 4
        elif cls.is_official and relevance != "unrelated_product_line":
            rank = 3
        elif cls.is_india_specific and cls.policy_type == "standard_manufacturer" and relevance != "unrelated_product_line":
            rank = 2
        elif relevance == "unrelated_product_line":
            rank = 0
        classified.append((rank, hit, cls, relevance, rel_note))

    classified.sort(key=lambda item: (item[0], item[1].score), reverse=True)
    evidence: List[EvidenceRecord] = []
    for idx, (_, hit, cls, relevance, rel_note) in enumerate(classified[:8], start=1):
        ver_status = _determine_verification_status(
            is_official=cls.is_official,
            is_india_specific=cls.is_india_specific,
            has_foreign_region_path=cls.has_foreign_region_path,
            policy_type=cls.policy_type,
            content_length=len(hit.content or ""),
        )
        # Never promote an unrelated product-line page (e.g. TV warranty for a washing machine) as confirmed relevant evidence!
        if relevance == "unrelated_product_line" and ver_status == "Official source — relevant evidence retrieved":
            ver_status = "Official source — applicability uncertain"

        if rel_note:
            limitation = rel_note
        elif not cls.is_official:
            limitation = "Secondary/third-party webpage — cannot confirm official manufacturer policy."
        elif cls.has_foreign_region_path:
            limitation = "Official manufacturer page, but URL path appears non-India; verify regional applicability."
        elif not cls.is_india_specific:
            limitation = "India-specific applicability not confirmed from snippet alone."
        else:
            limitation = "Based on search-result snippet; verify full policy version applicable on original purchase date."

        evidence.append(
            EvidenceRecord(
                source_id=f"EV-{idx:03d}",
                citation_index=idx,
                title=format_source_title(hit.title, cls.safe_url, cls.domain),
                url=cls.safe_url,
                domain=cls.domain,
                manufacturer=invoice.manufacturer or invoice.brand,
                region="IN" if cls.is_india_specific else ("Non-IN/Uncertain" if cls.has_foreign_region_path else "Global/Uncertain"),
                retrieval_date=hit.retrieval_date or today_str,
                excerpt=hit.content,
                product_category=invoice.product_category or invoice.product_name,
                policy_effective_date=_extract_policy_effective_date(hit.content),
                verification_status=ver_status,
                is_official=cls.is_official,
                policy_type=cls.policy_type,  # type: ignore[arg-type]
                source_limitation=limitation,
                from_cache=hit.from_cache,
                is_demo=False,
            )
        )
    return evidence


def build_demo_payload(request: ClaimAssessRequest, evidence: List[EvidenceRecord]) -> _GeminiEligibilityPayload:
    det = request.issue_details
    valid_ids = [ev.source_id for ev in evidence]
    confirmed_excl = det.physical_damage == "yes" or det.liquid_damage == "yes"
    dur = parse_duration_months(request.corrected_invoice.warranty_information) or 12

    if not request.corrected_invoice.purchase_date:
        status: EligibilityStatus = "INSUFFICIENT_INFORMATION"
        summary = "DEMO MODE: Purchase date is missing, so warranty validity cannot be determined."
        reasoning = "DEMO ASSESSMENT (simulated fixtures): Add a purchase date to evaluate the illustrative warranty window."
    elif confirmed_excl:
        status = "POTENTIALLY_EXCLUDED"
        summary = "DEMO MODE: Reported physical or liquid damage may fall under standard manufacturer warranty exclusions."
        reasoning = "DEMO ASSESSMENT (simulated fixtures): Accidental physical or liquid damage is typically excluded unless a separate protection plan applies."
    elif det.physical_damage == "unknown" or det.liquid_damage == "unknown":
        status = "INSUFFICIENT_INFORMATION"
        summary = "DEMO MODE: Warranty appears within the illustrative period, but damage status is uncertain."
        reasoning = "DEMO ASSESSMENT (simulated fixtures): Damage status is marked 'Not sure', so an authorised inspection is required."
    else:
        status = "POTENTIALLY_ELIGIBLE"
        summary = "DEMO MODE: Based on synthetic invoice dates and simulated policy fixtures, the issue may qualify for diagnostic inspection."
        reasoning = "DEMO ASSESSMENT (simulated fixtures): The purchase date falls within the illustrative 12-month handset period and no exclusion was confirmed."

    return _GeminiEligibilityPayload(
        preliminary_status=status,
        summary=summary,
        reasoning=reasoning,
        affected_component=_extract_issue_topic(request.issue_description) or "Handset / Battery",
        symptom_summary="User-reported symptom requiring authorised diagnostic verification.",
        detected_warranty_duration_months=dur,
        duration_source_ids=valid_ids[:1],
        component_warranty_note="Simulated fixture notes battery/accessory periods may differ from the main handset warranty.",
        supporting_evidence_ids=valid_ids,
        policy_conditions=[
            "Valid proof of purchase (invoice matching product/serial number) is typically required.",
            "Device must be within the applicable standard warranty period for India.",
            "Defect must be confirmed during authorised service-centre diagnostics.",
        ],
        coverage_conditions=[
            _CoverageItemAI(statement="Manufacturing defects in materials and workmanship under normal use (demo fixture).", evidence_ids=valid_ids[:1]),
            _CoverageItemAI(statement="Diagnostic check for abnormal battery drain vs normal consumable wear (demo fixture).", evidence_ids=valid_ids[1:2]),
        ],
        exclusions=[
            _CoverageItemAI(statement="Accidental physical damage or liquid ingress (demo fixture).", evidence_ids=valid_ids[2:3]),
            _CoverageItemAI(statement="Unauthorised repairs or unapproved modifications (demo fixture).", evidence_ids=valid_ids[2:3]),
        ],
        uncertainties=[
            "DEMO MODE: Policy excerpts are synthetic fixtures and do NOT represent live official manufacturer terms.",
        ],
        next_steps=[
            "Keep the original invoice and serial/IMEI handy.",
            "Back up data before submitting the product for inspection.",
            "Contact an authorised India service centre for a diagnostic job sheet.",
            "Review the PDF report and customise the email draft before sending.",
        ],
        physical_inspection_required=True,
    )
