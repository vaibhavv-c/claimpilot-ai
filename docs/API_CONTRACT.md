# ClaimPilot AI — API Contract

Base URL (local dev): `http://127.0.0.1:8000`
Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

All error responses use the consistent structure:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message"
  }
}
```

---

## GET `/api/health`

Returns backend health and service configuration status (never exposes API keys).

```json
{
  "status": "ok",
  "app_env": "development",
  "demo_mode": false,
  "gemini_configured": false,
  "tavily_configured": false,
  "services_ready": false,
  "message": "...",
  "max_upload_mb": 10,
  "timezone": "Asia/Kolkata"
}
```

---

## POST `/api/invoice/upload`

Uploads a single invoice (`multipart/form-data`, field name `file`).
Supported types: PDF, JPG, JPEG, PNG (max 10 MB).

Response (`200 OK`):

```json
{
  "claim_id": "uuid",
  "filename": "invoice.pdf",
  "extracted_invoice": {
    "product_name": null,
    "brand": null,
    "model_number": null,
    "purchase_date": null,
    "purchase_price": null,
    "currency": null,
    "seller_name": null,
    "invoice_number": null,
    "warranty_information": null
  },
  "confidence": "high",
  "field_confidence": [],
  "field_warnings": [],
  "warnings": [],
  "product_candidates": [],
  "extraction_method": "pdf_text_gemini",
  "is_demo": false
}
```

Common error codes: `400` (`EMPTY_FILE`, `CORRUPTED_PDF`, `ENCRYPTED_PDF`, `CORRUPTED_IMAGE`), `413` (`FILE_TOO_LARGE`), `415` (`UNSUPPORTED_FILE_FORMAT`, `FILE_CONTENT_MISMATCH`), `429` (`RATE_LIMIT_EXCEEDED`), `502` (`GEMINI_SERVICE_ERROR`, `GEMINI_TIMEOUT`, `GEMINI_INVALID_OUTPUT`), `503` (`GEMINI_NOT_CONFIGURED`).

---

## POST `/api/invoice/demo`

Available **only** when `DEMO_MODE=true`. Creates a temporary claim populated with the synthetic Samsung Galaxy S24 demo invoice. Returns `403 DEMO_MODE_DISABLED` in live mode.

---

## POST `/api/claim/assess`

Runs warranty research, deterministic date calculation, and preliminary eligibility reasoning.

Request:

```json
{
  "claim_id": "uuid",
  "corrected_invoice": {
    "product_name": "Samsung Galaxy S24 5G",
    "brand": "Samsung",
    "model_number": "SM-S921B/DS",
    "purchase_date": "2026-06-26",
    "purchase_price": 74999,
    "currency": "INR",
    "seller_name": "Example Store",
    "invoice_number": "INV-001",
    "warranty_information": "12 months limited warranty"
  },
  "issue_description": "My Samsung Galaxy S24 battery drains unusually fast.",
  "issue_details": {
    "issue_start_date": null,
    "physical_damage": "no",
    "liquid_damage": "no",
    "previous_repair": "no",
    "modifications": "no",
    "additional_details": null
  }
}
```

Response (`200 OK`): includes `claim_id`, `claim_reference`, `assessment_date`, `invoice`, `issue`, `warranty`, `eligibility`, `coverage_conditions`, `exclusions`, `evidence`, `sources`, `search_queries`, `missing_information`, `warnings`, `next_steps`, and `is_demo`.

---

## GET `/api/claim/{claim_id}/report`

Returns the structured claim report derived strictly from the completed assessment.
Returns `404 CLAIM_NOT_FOUND` if missing/expired, or `409 ASSESSMENT_REQUIRED` if called before `/api/claim/assess`.

---

## POST `/api/claim/{claim_id}/email`

Request:

```json
{
  "purpose": "warranty_claim",
  "recipient": null
}
```

Valid `purpose` values: `warranty_claim`, `warranty_clarification`, `inspection_request`.

Response (`200 OK`):

```json
{
  "claim_id": "uuid",
  "purpose": "warranty_claim",
  "recipient": null,
  "subject": "...",
  "body": "...",
  "warnings": [],
  "is_demo": false
}
```

---

## DELETE `/api/claim/{claim_id}`

Deletes the temporary claim session from in-memory storage. Returns `{ "deleted": true, "claim_id": "..." }` or `404 CLAIM_NOT_FOUND`.
