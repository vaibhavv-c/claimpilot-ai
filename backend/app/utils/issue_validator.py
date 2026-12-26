from __future__ import annotations

import re
from typing import List, Literal, Optional, Tuple

from app.schemas.claim import AssessmentResponse, IssueValidationResult
from app.utils.product_context import detect_product_context

IssueClassification = Literal[
    "clear_sufficient",
    "incomplete_details",
    "ambiguous",
    "irrelevant",
    "meaningless",
    "empty",
]

# Common product-issue symptom roots (tolerates typos & informal phrasing)
_SYMPTOM_KEYWORDS = {
    "screen", "scren", "scrn", "display", "disp", "touch", "pixel", "flicker", "flickering",
    "black", "blank", "dead", "cracked", "crack", "broken", "broke", "shattered", "line", "lines",
    "battery", "batery", "batt", "drain", "draining", "drian", "charging", "charge", "chrg",
    "charger", "adapter", "power", "turn", "turning", "boot", "booting", "restart", "restarting",
    "reboot", "shutdown", "shutting", "switch", "switching", "overheat", "overheating", "heating",
    "hot", "heat", "speaker", "sound", "audio", "mic", "microphone", "volume", "noise", "buzzing",
    "static", "crackling", "bluetooth", "wifi", "network", "signal", "connectivity", "connect",
    "pair", "pairing", "camera", "lens", "blur", "blurry", "focus", "button", "key", "keyboard",
    "trackpad", "touchpad", "hinge", "port", "usb", "hdmi", "fan", "freeze", "freezing", "frozen",
    "lag", "lagging", "hang", "hanging", "slow", "crash", "crashing", "error", "code", "leak",
    "leaking", "water", "liquid", "wet", "spill", "spilled", "drop", "dropped", "fell", "fall",
    "damage", "damaged", "dent", "smell", "smoke", "spark", "cooling", "cool", "ice", "compressor",
    "motor", "drum", "spin", "heating", "stopped", "stop", "respond", "responding", "unresponsive",
    "stuck", "dim", "bright", "software", "update", "glitch", "sensor", "fingerprint", "face",
    "charging", "discharge", "swell", "swelling", "bulge", "bulging", "dead", "corrupt", "noice",
    "band", "strap", "wheel", "door", "seal", "filter", "pump", "remote", "pcb", "motherboard",
    "ram", "ssd", "disk", "drive", "memory", "storage", "brightness", "backlight", "green", "pink",
    "burning", "vibrat", "vibrating", "vibration", "earbud", "earphone", "headphone", "anc",
    "band", "chalu", "nahi", "kaam", "kharab", "bandh", "awaz", "toot",  # common Hinglish hints
}

_NEGATIVE_ACTION_TERMS = {
    "not", "won't", "wont", "doesn't", "doesnt", "stopped", "stop", "fail", "failed", "failing",
    "dead", "broken", "crack", "cracked", "drain", "draining", "freeze", "frozen", "flicker",
    "flickering", "unresponsive", "leak", "leaking", "overheat", "overheating", "dropped", "fell",
    "no", "issue", "problem", "fault", "defect", "malfunction", "error", "glitch", "damage",
    "damaged", "heating", "hot", "slow", "lag", "blank", "black", "buzzing", "crackling",
    "nahi", "kharab", "band", "bandh",
}

_IRRELEVANT_PATTERNS = [
    r"\b(recipe|cooking|pasta|biryani|weather|forecast|capital of|cricket|football|movie|song|poem|joke)\b",
    r"\b(hello|hi there|hey there|good morning|good evening|how are you|who are you|what are you)\b",
    r"\b(test|testing|testing 123|just checking|sample text|lorem ipsum|hello world|abc|xyz)\b",
    r"\b(nice product|good product|great product|love this|best product|thank you|thanks)\b",
    r"\b(refund money now|send me money|where is my order|cancel order|track delivery|late delivery)\b",
]

_VAGUE_ONLY_PHRASES = {
    "not working", "not work", "doesnt work", "doesn't work", "broken", "bad", "issue",
    "problem", "faulty", "defective", "damaged", "help", "fix", "repair", "warranty",
    "claim", "not good", "stopped working", "dead", "its broken", "it is broken",
    "my product is not working", "product not working", "device not working",
    "item not working", "it is not working", "not working properly", "not functioning",
    "it stopped", "having issue", "facing issue", "facing problem",
}

_KEYBOARD_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")


def _looks_like_gibberish_token(tok: str) -> bool:
    t = tok.lower()
    if len(t) < 4:
        return False
    # Repeated single character or tiny loop (e.g. aaaaa, asasas)
    if len(set(t)) <= 2:
        return True
    # Direct keyboard row sequence of length >= 5
    for row in _KEYBOARD_ROWS:
        for i in range(len(row) - 4):
            seq = row[i : i + 5]
            if seq in t or seq[::-1] in t:
                return True
    # Zero vowels in a long alphabetic token (e.g. bcdfgh, xkcdz)
    if t.isalpha() and len(t) >= 5 and not re.search(r"[aeiouy]", t):
        return True
    # Very low vowel ratio on long alpha token (e.g. sjdhfkjshdf)
    vowels = len(re.findall(r"[aeiouy]", t))
    if t.isalpha() and len(t) >= 7 and (vowels / len(t)) < 0.16:
        return True
    return False


def _product_domain_prompts(product_name: str, category: str) -> Tuple[List[str], List[str]]:
    ctx = detect_product_context(product_name, category)
    return ctx.clarification_questions, ctx.examples


def _fuzzy_has_symptom(tokens: List[str]) -> bool:
    for t in tokens:
        if t in _SYMPTOM_KEYWORDS:
            return True
        # Prefix root match for simple typos/inflections (length >= 5)
        if len(t) >= 5:
            for root in ("scren", "screen", "displ", "bater", "batter", "charg", "flick", "overh", "speak", "bluet", "camer", "keybo", "track", "touch", "power", "freez", "unres", "crack", "brok", "drain", "leaki", "nois"):
                if t.startswith(root):
                    return True
    return False


def _extract_facts(assessment: AssessmentResponse, normalized_issue: str) -> Tuple[List[str], List[str], List[str]]:
    inv = assessment.invoice
    verified: List[str] = []
    if inv.product_name:
        verified.append(f"Product on record: {inv.product_name}")
    if inv.brand or inv.manufacturer:
        verified.append(f"Brand/Manufacturer: {inv.manufacturer or inv.brand}")
    if inv.model_number:
        verified.append(f"Model number: {inv.model_number}")
    if inv.purchase_date:
        verified.append(f"Purchase date on invoice: {inv.purchase_date}")
    if inv.invoice_number:
        verified.append(f"Invoice reference: {inv.invoice_number}")
    if inv.seller_name:
        verified.append(f"Seller: {inv.seller_name}")
    if assessment.warranty.end_date:
        verified.append(
            f"Estimated warranty status: {assessment.warranty.status} (until {assessment.warranty.end_date}"
            + (", provisional)" if assessment.warranty.is_provisional else ")")
        )
    elif assessment.warranty.status:
        verified.append(f"Warranty status: {assessment.warranty.status}")

    user_reported: List[str] = []
    if normalized_issue:
        user_reported.append(f"Customer reports: {normalized_issue}")
    if assessment.issue.issue_start_date:
        user_reported.append(f"User-reported onset date: {assessment.issue.issue_start_date}")
    if assessment.issue.physical_damage in ("yes", "no"):
        user_reported.append(f"User-reported physical damage: {assessment.issue.physical_damage}")
    if assessment.issue.liquid_damage in ("yes", "no"):
        user_reported.append(f"User-reported liquid damage: {assessment.issue.liquid_damage}")

    unsupported: List[str] = [
        "Cause of failure (e.g. manufacturing defect) has NOT been independently verified.",
        "Physical/diagnostic inspection by an authorised service centre has NOT been performed.",
    ]
    if assessment.issue.physical_damage == "unknown":
        unsupported.append("Physical damage status is unconfirmed.")
    if assessment.issue.liquid_damage == "unknown":
        unsupported.append("Liquid damage status is unconfirmed.")
    return verified, user_reported, unsupported


def validate_issue_description(
    description: Optional[str],
    assessment: AssessmentResponse,
) -> IssueValidationResult:
    """
    Intelligently classify a user-reported product issue WITHOUT relying solely on character count.
    Distinguishes verified facts from user-reported symptoms and protects against fabricated claims.
    """
    raw = (description or "").strip()
    normalized = re.sub(r"\s+", " ", raw)
    product_name = assessment.invoice.product_name or "your product"
    category = assessment.invoice.product_category or ""
    questions, examples = _product_domain_prompts(product_name, category)
    verified, user_reported, unsupported = _extract_facts(assessment, normalized)

    # 1. Empty / whitespace-only
    if not normalized:
        return IssueValidationResult(
            classification="empty",
            normalized_description="",
            clarification_required=True,
            is_meaningful=False,
            cautious_draft_allowed=True,
            clarification_message=(
                "We couldn't understand the reported issue. Please describe the problem with your product "
                "so we can prepare an accurate warranty claim."
            ),
            clarification_questions=questions,
            examples=examples,
            verified_facts=verified,
            user_reported_facts=[],
            unsupported_information=unsupported,
        )

    lower = normalized.lower()
    alpha_tokens = re.findall(r"[a-zA-Z]+", lower)
    stripped_phrase = re.sub(r"[^a-z0-9\s']", "", lower).strip()

    # 2. Meaningless / punctuation-only / numeric-only / gibberish
    if not alpha_tokens or len("".join(alpha_tokens)) < 3:
        return IssueValidationResult(
            classification="meaningless",
            normalized_description=normalized,
            clarification_required=True,
            is_meaningful=False,
            cautious_draft_allowed=True,
            clarification_message=(
                "We couldn't understand the reported issue. Please describe the problem with your product "
                "so we can prepare an accurate warranty claim."
            ),
            clarification_questions=questions,
            examples=examples,
            verified_facts=verified,
            user_reported_facts=[],
            unsupported_information=unsupported,
        )

    gibberish_count = sum(1 for tok in alpha_tokens if _looks_like_gibberish_token(tok))
    has_symptom = _fuzzy_has_symptom(alpha_tokens)
    has_neg = any(tok in _NEGATIVE_ACTION_TERMS for tok in alpha_tokens)

    if gibberish_count > 0 and (gibberish_count / len(alpha_tokens)) >= 0.5 and not has_symptom:
        return IssueValidationResult(
            classification="meaningless",
            normalized_description=normalized,
            clarification_required=True,
            is_meaningful=False,
            cautious_draft_allowed=True,
            clarification_message=(
                "We couldn't understand the reported issue. Please describe the problem with your product "
                "so we can prepare an accurate warranty claim."
            ),
            clarification_questions=questions,
            examples=examples,
            verified_facts=verified,
            user_reported_facts=[],
            unsupported_information=unsupported,
        )

    # Single random short word like "abcd", "blah", "xyz"
    if len(alpha_tokens) == 1 and not has_symptom and alpha_tokens[0] not in _NEGATIVE_ACTION_TERMS:
        return IssueValidationResult(
            classification="meaningless" if _looks_like_gibberish_token(alpha_tokens[0]) or len(alpha_tokens[0]) <= 3 else "ambiguous",
            normalized_description=normalized,
            clarification_required=True,
            is_meaningful=False,
            cautious_draft_allowed=True,
            clarification_message=(
                "We couldn't understand the reported issue. Please describe the problem with your product "
                "so we can prepare an accurate warranty claim."
            ),
            clarification_questions=questions,
            examples=examples,
            verified_facts=verified,
            user_reported_facts=[],
            unsupported_information=unsupported,
        )

    # 3. Irrelevant non-claim text
    if any(re.search(pat, lower) for pat in _IRRELEVANT_PATTERNS) and not has_symptom:
        return IssueValidationResult(
            classification="irrelevant",
            normalized_description=normalized,
            clarification_required=True,
            is_meaningful=False,
            cautious_draft_allowed=True,
            clarification_message=(
                "This description doesn't appear to describe a product defect or warranty issue. "
                "Please describe what is happening with your product so we can prepare an accurate claim email."
            ),
            clarification_questions=questions,
            examples=examples,
            verified_facts=verified,
            user_reported_facts=[],
            unsupported_information=unsupported,
        )

    # 4. Vague generic phrases ("not working", "my laptop is not working")
    generic_cleaned = re.sub(
        r"\b(my|the|this|a|an|is|are|was|laptop|phone|mobile|product|device|item|unit|gadget|it|its|it's|very|really)\b",
        "",
        stripped_phrase,
    )
    generic_cleaned = re.sub(r"\s+", " ", generic_cleaned).strip()
    if stripped_phrase in _VAGUE_ONLY_PHRASES or (
        generic_cleaned in _VAGUE_ONLY_PHRASES and not has_symptom
    ):
        return IssueValidationResult(
            classification="incomplete_details",
            normalized_description=normalized,
            clarification_required=True,
            is_meaningful=True,
            cautious_draft_allowed=True,
            clarification_message=f"Could you describe what happens when you try to use {product_name}?",
            clarification_questions=questions,
            examples=examples,
            verified_facts=verified,
            user_reported_facts=user_reported,
            unsupported_information=unsupported,
        )

    # 5. Clear & sufficient: contains an identifiable product symptom/component (even if short, like "Screen stopped working.")
    if has_symptom and (len(alpha_tokens) >= 2 or has_neg):
        return IssueValidationResult(
            classification="clear_sufficient",
            normalized_description=normalized,
            clarification_required=False,
            is_meaningful=True,
            cautious_draft_allowed=True,
            clarification_message=None,
            clarification_questions=[],
            examples=[],
            verified_facts=verified,
            user_reported_facts=user_reported,
            unsupported_information=unsupported,
        )

    # 6. Ambiguous: readable English words without any clear symptom or failure description
    if len(alpha_tokens) >= 3 and has_neg and not has_symptom:
        return IssueValidationResult(
            classification="incomplete_details",
            normalized_description=normalized,
            clarification_required=True,
            is_meaningful=True,
            cautious_draft_allowed=True,
            clarification_message=f"Your description notes a problem, but lacks specific symptoms for {product_name}.",
            clarification_questions=questions,
            examples=examples,
            verified_facts=verified,
            user_reported_facts=user_reported,
            unsupported_information=unsupported,
        )

    return IssueValidationResult(
        classification="ambiguous",
        normalized_description=normalized,
        clarification_required=True,
        is_meaningful=False,
        cautious_draft_allowed=True,
        clarification_message=(
            "We couldn't understand the reported issue clearly enough to draft a specific warranty claim. "
            "Please add a brief description of what is happening with the product."
        ),
        clarification_questions=questions,
        examples=examples,
        verified_facts=verified,
        user_reported_facts=user_reported,
        unsupported_information=unsupported,
    )
