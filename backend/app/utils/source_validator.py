from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

# Configurable mapping of canonical brand names to verified official domains
OFFICIAL_BRAND_DOMAINS: Dict[str, Tuple[str, ...]] = {
    "samsung": ("samsung.com",),
    "apple": ("apple.com", "support.apple.com"),
    "lg": ("lg.com",),
    "sony": ("sony.co.in", "sony.com"),
    "dell": ("dell.com",),
    "hp": ("hp.com", "support.hp.com"),
    "lenovo": ("lenovo.com", "support.lenovo.com"),
    "oneplus": ("oneplus.in", "oneplus.com"),
    "xiaomi": ("mi.com", "xiaomi.com"),
    "redmi": ("mi.com", "xiaomi.com"),
    "realme": ("realme.com",),
    "asus": ("asus.com",),
    "acer": ("acer.com",),
    "bosch": ("bosch-home.in", "bosch-home.com"),
    "whirlpool": ("whirlpoolindia.com", "whirlpool.com"),
    "motorola": ("motorola.in", "motorola.com"),
    "google": ("support.google.com", "store.google.com"),
    "nothing": ("intl.nothing.tech", "nothing.tech"),
    "vivo": ("vivo.com",),
    "oppo": ("oppo.com",),
    "bose": ("bose.in", "bose.com"),
    "jbl": ("in.jbl.com", "jbl.com"),
    "boat": ("boat-lifestyle.com",),
    "philips": ("philips.co.in", "philips.com"),
    "panasonic": ("panasonic.com",),
    "godrej": ("godrej.com",),
    "ifb": ("ifbappliances.com",),
    "haier": ("haier.com",),
    "voltas": ("voltas.com",),
}

# India-specific URL path or ccTLD signals
INDIA_PATH_SIGNALS = ("/in/", "/in-", "/en-in/", "/in_en/", "/india/", ".co.in", ".in")
FOREIGN_REGION_PATHS = (
    "/us/", "/en-us/", "/uk/", "/en-gb/", "/ca/", "/en-ca/", "/au/", "/en-au/",
    "/sg/", "/en-sg/", "/de/", "/fr/", "/jp/", "/eu/", "/ae/", "/en-ae/",
)


@dataclass
class SourceClassification:
    safe_url: Optional[str]
    domain: str
    is_official: bool
    is_india_specific: bool
    has_foreign_region_path: bool
    policy_type: str  # standard_manufacturer | extended | seller | unknown


def normalize_brand(brand: Optional[str]) -> str:
    if not brand:
        return ""
    cleaned = re.sub(r"[^a-z0-9 ]", " ", brand.lower()).strip()
    tokens = cleaned.split()
    for key in OFFICIAL_BRAND_DOMAINS:
        if key in cleaned or (tokens and tokens[0] == key):
            return key
    return cleaned


def get_official_domains_for_brand(brand: Optional[str]) -> List[str]:
    canonical = normalize_brand(brand)
    if canonical in OFFICIAL_BRAND_DOMAINS:
        return list(OFFICIAL_BRAND_DOMAINS[canonical])
    return []


def is_safe_http_url(url: Optional[str]) -> bool:
    if not url:
        return False
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").lower()
    if not host or host in {"localhost", "127.0.0.1", "0.0.0.0"}:
        return False
    # Reject bare IP literals to reduce SSRF/unsafe link risk
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    if "." not in host:
        return False
    return True


def _domain_matches(host: str, official_domain: str) -> bool:
    host = host.lower().rstrip(".")
    official_domain = official_domain.lower().rstrip(".")
    return host == official_domain or host.endswith(f".{official_domain}")


def detect_policy_type(title: str, content: str, url: str) -> str:
    text = f"{title} {content} {url}".lower()
    if any(k in text for k in ("extended warranty", "care+", "applecare", "samsung care", "accidental damage", "adp", "protection plan")):
        return "extended"
    if any(k in text for k in ("amazon.in", "flipkart.com", "croma.com", "reliance digital", "seller warranty", "dealer warranty")):
        return "seller"
    if any(k in text for k in ("standard warranty", "limited warranty", "manufacturer warranty", "warranty policy", "warranty information", "warranty terms")):
        return "standard_manufacturer"
    return "unknown"


def classify_source(url: str, title: str, content: str, brand: Optional[str]) -> SourceClassification:
    if not is_safe_http_url(url):
        return SourceClassification(
            safe_url=None,
            domain="invalid",
            is_official=False,
            is_india_specific=False,
            has_foreign_region_path=False,
            policy_type="unknown",
        )

    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()

    official_domains = get_official_domains_for_brand(brand)
    is_official = any(_domain_matches(host, od) for od in official_domains)

    is_india_specific = (
        host.endswith(".in")
        or host.endswith(".co.in")
        or any(sig in path for sig in INDIA_PATH_SIGNALS)
        or "india" in f"{title} {content[:400]}".lower()
    )

    has_foreign_region_path = (
        not is_india_specific
        and any(seg in path for seg in FOREIGN_REGION_PATHS)
    )

    policy_type = detect_policy_type(title, content, url)
    if policy_type == "seller":
        is_official = False

    return SourceClassification(
        safe_url=url.strip(),
        domain=host,
        is_official=is_official,
        is_india_specific=is_india_specific,
        has_foreign_region_path=has_foreign_region_path,
        policy_type=policy_type,
    )


def sanitize_untrusted_text(text: str, max_length: int = 1200) -> str:
    """Strip control characters and truncate untrusted external content."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_length]
