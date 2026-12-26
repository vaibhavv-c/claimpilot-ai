from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class ProductContext:
    kind: str
    display_label: str
    is_service: bool
    show_physical_damage: bool
    show_liquid_damage: bool
    show_previous_repair: bool
    show_modifications: bool
    clarification_questions: List[str] = field(default_factory=list)
    examples: List[str] = field(default_factory=list)
    unsupported_notice: Optional[str] = None
    include_terms: Tuple[str, ...] = ()
    mismatch_terms: Tuple[str, ...] = ()


def detect_product_context(
    product_name: Optional[str],
    category: Optional[str],
    brand: Optional[str] = None,
    invoice_notes: Optional[str] = None,
) -> ProductContext:
    """
    Determine product/service context from product name, category, and invoice metadata.
    Never infers category solely from brand name alone.
    """
    name_cat = f"{product_name or ''} {category or ''} {invoice_notes or ''}".lower()
    _ = brand  # Intentionally NOT used alone to avoid brand-only misclassification

    # Service / consulting / subscription invoices — no physical/liquid damage questions!
    if any(
        re.search(pat, name_cat)
        for pat in (
            r"\b(consulting|consultancy|advisory|retainer|professional service|software service|saas|subscription)\b",
            r"\b(digital service|web development|design service|audit service|legal fee|training service|installation service|repair service)\b",
            r"\b(labour charge|labor charge|maintenance contract|service fee|man-hours|billable hours)\b",
        )
    ):
        return ProductContext(
            kind="service_consulting",
            display_label="Service / Consulting Invoice",
            is_service=True,
            show_physical_damage=False,
            show_liquid_damage=False,
            show_previous_repair=False,
            show_modifications=False,
            clarification_questions=[
                "What specific deliverable or service commitment was not completed as agreed?",
                "What is the service agreement / SLA reference date?",
                "Have you shared written notice with the service provider describing the discrepancy?",
            ],
            examples=[
                "Monthly consulting deliverable listed on the invoice was not delivered by the agreed date.",
            ],
            unsupported_notice=(
                "This appears to be a service or consulting invoice rather than a physical consumer product. "
                "ClaimPilot focuses on manufacturer hardware warranties and cannot establish physical product warranty "
                "coverage for professional or digital services. Review your service agreement or SLA terms directly."
            ),
        )

    # Headphones / Earbuds / Bluetooth Audio
    if any(
        re.search(pat, name_cat)
        for pat in (
            r"\b(headphone|headphones|headset|earbud|earbuds|earphone|earphones|airpods|buds|tws|neckband|soundbar|speaker|speakers|bluetooth audio)\b",
            r"\b(tune\s*\d+|live\s*\d+|wave\s*\d+|wh-\d+|wf-\d+|quietcomfort|flip\s*\d+|charge\s*\d+)\b",
        )
    ):
        return ProductContext(
            kind="headphones_audio",
            display_label="Headphones / Audio Device",
            is_service=False,
            show_physical_damage=True,
            show_liquid_damage=True,
            show_previous_repair=True,
            show_modifications=False,
            clarification_questions=[
                "Are the headphones/earbuds powering on?",
                "Are they connecting properly over Bluetooth?",
                "Is sound missing or distorted on one side or both sides?",
                "Is the issue related to charging or battery life?",
                "When did the problem begin, and is there any visible physical or moisture damage?",
            ],
            examples=[
                "Left earbud stopped producing sound and no longer pairs via Bluetooth.",
                "Headphones won't charge past 20% with the included USB cable.",
            ],
            include_terms=("headphone", "earbud", "earphone", "audio", "speaker", "sound", "jbl", "portable", "wearable", "accessory"),
            mismatch_terms=("washing machine", "refrigerator", "fridge", "television", "smart tv", "oled tv", "air conditioner", "microwave", "smartphone display"),
        )

    # Washing Machine
    if any(
        re.search(pat, name_cat)
        for pat in (r"\b(washing machine|washer|front load|top load|laundry|washer dryer)\b",)
    ):
        return ProductContext(
            kind="washing_machine",
            display_label="Washing Machine",
            is_service=False,
            show_physical_damage=True,
            show_liquid_damage=False,  # Appliance operates with water; ask about leaks specifically!
            show_previous_repair=True,
            show_modifications=False,
            clarification_questions=[
                "Is the machine filling with water and draining properly?",
                "Is there an error code shown on the display panel?",
                "Is water leaking from the door, inlet hose, or outlet hose?",
                "Is the drum rotating during wash and spin cycles?",
                "When did the issue start?",
            ],
            examples=[
                "Washing machine shows error E4 and fails to drain or complete the spin cycle.",
                "Front-load washer drum does not rotate and makes a humming noise during wash cycle.",
            ],
            include_terms=("washing machine", "washer", "laundry", "drum", "home appliance", "appliance", "front load", "top load"),
            mismatch_terms=("television", "smart tv", "oled tv", "qled", "monitor", "gaming monitor", "laptop", "smartphone", "mobile phone", "earbud", "soundbar"),
        )

    # Laptop / Computer / Monitor
    if any(
        re.search(pat, name_cat)
        for pat in (r"\b(laptop|notebook|macbook|ultrabook|thinkpad|ideapad|vivobook|zenbook|desktop|computer|pc|chromebook)\b",)
    ):
        return ProductContext(
            kind="laptop_computer",
            display_label="Laptop / Computer",
            is_service=False,
            show_physical_damage=True,
            show_liquid_damage=True,
            show_previous_repair=True,
            show_modifications=True,
            clarification_questions=[
                "Does the laptop power on or show any indicator lights?",
                "Is the display functioning properly?",
                "Is the charging indicator active when connected to the original adapter?",
                "Is any error message or beep code displayed?",
                "When did the issue begin, and is there any physical or liquid damage?",
            ],
            examples=[
                "Laptop powers on with indicator lights, but the display remains completely black.",
                "Battery stops charging past 40% even with the original power adapter connected.",
            ],
            include_terms=("laptop", "notebook", "computer", "pc", "desktop", "macbook", "workstation", "battery"),
            mismatch_terms=("washing machine", "refrigerator", "air conditioner", "microwave", "television", "smart tv"),
        )

    # Smartphone / Tablet
    if any(
        re.search(pat, name_cat)
        for pat in (r"\b(phone|smartphone|mobile|handset|iphone|galaxy s|galaxy a|galaxy m|pixel \d|oneplus|redmi|poco|realme|vivo|oppo|ipad|tablet)\b",)
    ):
        return ProductContext(
            kind="smartphone",
            display_label="Smartphone / Tablet",
            is_service=False,
            show_physical_damage=True,
            show_liquid_damage=True,
            show_previous_repair=True,
            show_modifications=True,
            clarification_questions=[
                "Does the device power on and charge normally?",
                "Which area is affected (display/touch, battery, charging port, camera, audio, or network)?",
                "When did the problem begin, and did any drop or liquid contact occur?",
            ],
            examples=[
                "Phone screen stopped responding to touch after a normal restart.",
                "Battery drains from 100% to 20% within 2 hours of light use.",
            ],
            include_terms=("phone", "smartphone", "mobile", "handset", "galaxy", "tablet", "battery", "charger"),
            mismatch_terms=("washing machine", "refrigerator", "air conditioner", "microwave", "television", "smart tv"),
        )

    # Television / Monitor
    if any(re.search(pat, name_cat) for pat in (r"\b(television|smart tv|oled tv|qled|led tv|\btv\b|monitor)\b",)):
        return ProductContext(
            kind="television",
            display_label="Television / Monitor",
            is_service=False,
            show_physical_damage=True,
            show_liquid_damage=True,
            show_previous_repair=True,
            show_modifications=False,
            clarification_questions=[
                "Does the screen power on or show any standby light?",
                "Are there vertical/horizontal lines, flickering, dead pixels, or no picture?",
                "Is sound working properly?",
                "When did the issue start?",
            ],
            examples=[
                "TV powers on with sound, but the screen remains completely black.",
            ],
            include_terms=("tv", "television", "monitor", "display", "panel", "oled", "qled", "led"),
            mismatch_terms=("washing machine", "refrigerator", "air conditioner", "earbud", "smartphone"),
        )

    # Refrigerator / AC / Kitchen Appliance
    if any(re.search(pat, name_cat) for pat in (r"\b(fridge|refrigerator|air conditioner|\bac\b|split ac|microwave|oven|dishwasher|purifier|geyser|heater|mixer|grinder|iron)\b",)):
        return ProductContext(
            kind="appliance",
            display_label="Home Appliance",
            is_service=False,
            show_physical_damage=True,
            show_liquid_damage=False,
            show_previous_repair=True,
            show_modifications=False,
            clarification_questions=[
                "Does the appliance power on and show any error code?",
                "Which function is affected (cooling, heating, motor/noise, door seal, or leaking)?",
                "When did the problem start, and has it been repaired previously?",
            ],
            examples=[
                "Refrigerator light turns on, but the cooling compartment no longer stays cold.",
            ],
            include_terms=("refrigerator", "fridge", "air conditioner", "appliance", "compressor", "cooling", "microwave", "home appliance"),
            mismatch_terms=("television", "smart tv", "monitor", "laptop", "smartphone", "earbud"),
        )

    # Unknown / unclassified
    return ProductContext(
        kind="unknown",
        display_label="General Product",
        is_service=False,
        show_physical_damage=True,
        show_liquid_damage=True,
        show_previous_repair=True,
        show_modifications=True,
        clarification_questions=[
            "What type of product or service is this (e.g., phone, laptop, headphones, appliance, or service)?",
            "What exact symptom or issue occurs when using it?",
            "When did the problem begin, and is there any visible damage?",
        ],
        examples=[
            "Device stopped powering on two days ago during normal everyday use.",
        ],
    )


def evaluate_source_relevance(
    ctx: ProductContext,
    title: str,
    url: str,
    excerpt: str,
) -> Tuple[str, Optional[str]]:
    """
    Evaluate whether a retrieved source actually relates to the investigated product category.
    Returns `(relevance_label, optional_limitation_note)`.
    Never deletes evidence — only tags applicability honestly.
    """
    if ctx.kind == "unknown" or ctx.is_service:
        return "uncertain", None

    haystack = f"{title} {url} {excerpt}".lower()
    has_match = any(term in haystack for term in ctx.include_terms)
    matched_mismatch = next((term for term in ctx.mismatch_terms if term in haystack), None)

    if matched_mismatch and not has_match:
        return (
            "unrelated_product_line",
            f"Source appears to describe '{matched_mismatch}' rather than {ctx.display_label.lower()}; do not treat as verified coverage terms for this claim.",
        )
    if has_match:
        return "relevant", None
    return (
        "general_policy",
        f"General warranty page retrieved; confirm whether terms specifically cover {ctx.display_label.lower()}.",
    )
