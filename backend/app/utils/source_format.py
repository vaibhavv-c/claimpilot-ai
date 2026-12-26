from __future__ import annotations

import re
from urllib.parse import urlparse


def extract_clean_domain(url: str) -> str:
    try:
        parsed = urlparse(str(url or "").strip())
        host = (parsed.hostname or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def is_safe_http_url(url: str) -> bool:
    try:
        parsed = urlparse(str(url or "").strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname)
    except Exception:
        return False


def format_source_title(raw_title: str | None, url: str, domain: str | None = None) -> str:
    """
    Produce a clean human-readable source title following strict priority:
      1. Meaningful existing webpage/document title
      2. Human-readable filename from URL path (if document URL)
      3. Clean domain-based fallback label
    Never returns a lengthy raw URL as the visible title.
    """
    clean_domain = (domain or extract_clean_domain(url) or "Source").strip()
    t = re.sub(r"\s+", " ", str(raw_title or "").strip())

    # Reject titles that are literally raw URLs or empty
    looks_like_url = (
        not t
        or t.lower().startswith(("http://", "https://", "www."))
        or (len(t) > 40 and "/" in t and " " not in t)
    )
    if not looks_like_url:
        # Remove trailing noisy site markers if overly long, keep concise & readable
        return t[:140] + ("…" if len(t) > 140 else "")

    # Try human-readable filename from URL path (e.g. Warranty-Terms-India.pdf)
    try:
        path = urlparse(str(url or "").strip()).path or ""
        last_seg = path.rstrip("/").split("/")[-1]
        if last_seg and len(last_seg) > 3 and ("." in last_seg or "-" in last_seg or "_" in last_seg):
            pretty = re.sub(r"\.(pdf|html?|aspx?|php)$", "", last_seg, flags=re.IGNORECASE)
            pretty = re.sub(r"[-_]+", " ", pretty).strip()
            if pretty and len(pretty) >= 4 and not pretty.isdigit():
                acronyms = {"jbl", "lg", "hp", "tv", "ac", "usb", "pdf", "led", "oled", "qled", "in", "us", "uk"}
                words = [w.upper() if w.lower() in acronyms else w.capitalize() for w in pretty.split()]
                return " ".join(words)[:100]
    except Exception:
        pass

    # Clean domain fallback label
    label = clean_domain.split(".")[0].upper() if len(clean_domain.split(".")[0]) <= 3 else clean_domain.split(".")[0].title()
    return f"{label} Warranty / Support Page" if any(k in str(url).lower() for k in ("warranty", "support", "service")) else f"{clean_domain}"
