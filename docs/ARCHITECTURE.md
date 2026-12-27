# ClaimPilot AI — Architecture

## High-Level Flow

```text
React + Vite Frontend (127.0.0.1:5173)
        │  JSON / FormData (Fetch API)
        ▼
FastAPI Backend (127.0.0.1:8000)
        ├── /api/health
        ├── /api/invoice/upload  ──► File Validation ──► PyPDF / Pillow ──► Gemini Extraction
        ├── /api/invoice/demo    ──► Synthetic Fixture (DEMO_MODE=true only)
        ├── /api/claim/assess    ──► Tavily Research ──► Source Validation
        │                                  │
        │                                  ▼
        │                            Gemini Reasoning
        │                                  │
        │                                  ▼
        │                     Deterministic Date Calc (IST)
        │                     & Reference/Status Guardrails
        ├── /api/claim/{id}/report ──► Deterministic Report Builder
        ├── /api/claim/{id}/email  ──► Gemini / Demo Email Draft Builder
        └── DELETE /api/claim/{id} ──► In-Memory Session Removal
```

## Module Responsibilities

### 1. Security & File Validation (`utils/file_validation.py`)
- Enforces the 10 MB limit while streaming (`file.read(max_upload_bytes + 1)`).
- Detects true file type via magic bytes (`%PDF-`, JPEG `\xff\xd8\xff`, PNG `\x89PNG\r\n\x1a\n`).
- Rejects extension/content mismatches (e.g., PNG renamed `.pdf`).
- Rejects encrypted or empty/corrupted PDFs via `pypdf`.
- Protects against image decompression bombs (`Image.MAX_IMAGE_PIXELS` and 10,000 px dimension cap) and re-encodes images cleanly in memory with EXIF orientation normalization.
- Never persists uploaded invoices to disk.

### 2. Invoice Extraction (`services/invoice_service.py`)
- Uses `pypdf` text extraction first; falls back to sending PDF bytes directly via `types.Part.from_bytes` to Gemini when selectable text is under 80 characters (scanned PDFs).
- Images are sent via `types.Part.from_bytes` with Gemini structured JSON output matching `_GeminiInvoiceExtractionPayload`.
- Invoice content is wrapped in `<UNTRUSTED_INVOICE_TEXT>` tags with explicit prompt-injection defenses.
- Missing or uncertain values remain `null`; multi-product invoices populate `product_candidates`.

### 3. Warranty Research & Source Validation (`services/warranty_service.py`, `utils/source_validator.py`)
- Generates PII-free search queries (never sends invoice numbers, prices, seller names, or customer names).
- Pass 1 searches known official manufacturer domains (`samsung.com`, `apple.com`, `lg.com`, `sony.co.in`, `dell.com`, `hp.com`, `lenovo.com`, etc.).
- Pass 2 performs broader India discovery when fewer than 3 unique results are returned.
- Validates URL safety (`http`/`https` only, rejects bare IP literals, localhost, `javascript:`).
- Classifies each hit by domain authenticity, India-specific path/domain signals, foreign region paths, and policy type (`standard_manufacturer`, `extended`, `seller`, `unknown`).
- Flags conflicting full-product warranty durations across retrieved sources.

### 4. Deterministic Date Calculation (`utils/date_calculator.py`)
- Pure Python calendar-aware month arithmetic (`add_months_calendar_aware`) preserving month-end clamping and leap years (e.g., `2024-02-29 + 12 months = 2025-02-28`, `2024-02-29 + 48 months = 2028-02-29`).
- Evaluates current date strictly in `Asia/Kolkata` (`ZoneInfo("Asia/Kolkata")`).
- Never assumes a default 1-year warranty when duration is unknown.

### 5. Evidence-Backed Eligibility (`services/eligibility_service.py`)
- Combines verified invoice facts, issue description, retrieved evidence snippets, and reference date.
- Validates every evidence ID returned by Gemini against actual retrieved `source_id`s and strips fabricated references.
- Strips fake approval percentages/probabilities via regex.
- Applies deterministic guardrails:
  - No retrieved evidence → `INSUFFICIENT_INFORMATION`.
  - No official India manufacturer evidence (in live mode) → cannot be `POTENTIALLY_ELIGIBLE`.
  - Conflicting policy durations → cannot be `POTENTIALLY_ELIGIBLE`.
  - Missing purchase date → cannot be `POTENTIALLY_ELIGIBLE`.
  - `physical_damage` or `liquid_damage` marked `unknown` → cannot be `POTENTIALLY_ELIGIBLE`.
  - Deterministically expired window (no policy conflict) → downgrades `POTENTIALLY_ELIGIBLE` to `POTENTIALLY_NOT_COVERED`.

### 6. Temporary Claim Storage (`storage/claim_store.py`)
- Thread-safe, bounded (`max_claims_in_memory = 200`), TTL-expiring (`CLAIM_TTL_MINUTES = 120`) in-memory store.
- Automatically invalidates stored reports and email drafts whenever a claim is re-assessed.
- Supports explicit deletion via `DELETE /api/claim/{claim_id}`.
