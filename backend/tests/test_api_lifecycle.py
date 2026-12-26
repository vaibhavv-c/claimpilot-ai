from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.dependencies import (
    get_agent_orchestrator,
    get_app_settings,
    get_claim_store,
    get_eligibility_service,
    get_email_service,
    get_gemini_service,
    get_invoice_service,
    get_rate_limiter,
    get_tavily_service,
    get_warranty_service,
)
from app.exceptions import AppError
from app.main import create_app
from app.services.agent_orchestrator import ClaimPilotAgentOrchestrator
from app.services.eligibility_service import EligibilityService
from app.services.email_service import EmailService
from app.services.invoice_service import InvoiceService
from app.services.warranty_service import WarrantyService
from app.storage.claim_store import ClaimStore
from app.utils.rate_limit import InMemoryRateLimiter
from tests.conftest import make_minimal_pdf


def _make_client(*, demo_mode: bool = False, gemini_key: str = "", tavily_key: str = ""):
    settings = Settings(
        app_env="test",
        demo_mode=demo_mode,
        gemini_api_key=gemini_key,
        tavily_api_key=tavily_key,
    )
    store = ClaimStore(ttl_minutes=60)
    limiter = InMemoryRateLimiter()
    gemini = MagicMock()
    gemini.is_configured = bool(gemini_key)
    tavily = MagicMock()
    tavily.is_configured = bool(tavily_key)

    ws = WarrantyService(settings, tavily)
    inv_svc = InvoiceService(settings, gemini, store)
    elig_svc = EligibilityService(settings, ws, gemini, store)
    orch = ClaimPilotAgentOrchestrator(settings, tavily, gemini, store)
    email_svc = EmailService(settings, gemini, store)

    app = create_app()
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_claim_store] = lambda: store
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    app.dependency_overrides[get_gemini_service] = lambda: gemini
    app.dependency_overrides[get_tavily_service] = lambda: tavily
    app.dependency_overrides[get_warranty_service] = lambda: ws
    app.dependency_overrides[get_invoice_service] = lambda: inv_svc
    app.dependency_overrides[get_eligibility_service] = lambda: elig_svc
    app.dependency_overrides[get_agent_orchestrator] = lambda: orch
    app.dependency_overrides[get_email_service] = lambda: email_svc

    return TestClient(app), store, gemini, tavily


def test_health_missing_keys_live_mode():
    client, _, _, _ = _make_client(demo_mode=False)
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["services_ready"] is False
    assert body["gemini_configured"] is False
    assert body["tavily_configured"] is False
    assert body["demo_mode"] is False


def test_demo_endpoint_disabled_in_live_mode():
    client, _, _, _ = _make_client(demo_mode=False)
    res = client.post("/api/invoice/demo")
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "DEMO_MODE_DISABLED"


def test_full_demo_mode_lifecycle():
    client, _, _, _ = _make_client(demo_mode=True)

    # 1. Load demo invoice
    up = client.post("/api/invoice/demo")
    assert up.status_code == 200
    up_data = up.json()
    claim_id = up_data["claim_id"]
    assert up_data["is_demo"] is True
    assert len(up_data["product_candidates"]) == 2

    # 2. Report/Email before assessment must return 409
    assert client.get(f"/api/claim/{claim_id}/report").status_code == 409
    assert client.post(f"/api/claim/{claim_id}/email", json={"purpose": "warranty_claim"}).status_code == 409

    # 3. Assess claim
    assess_res = client.post(
        "/api/claim/assess",
        json={
            "claim_id": claim_id,
            "corrected_invoice": up_data["extracted_invoice"],
            "issue_description": "Battery drains unusually fast after normal charging and usage.",
            "issue_details": {
                "physical_damage": "no",
                "liquid_damage": "no",
                "previous_repair": "no",
                "modifications": "no",
            },
        },
    )
    assert assess_res.status_code == 200
    assess = assess_res.json()
    assert assess["claim_id"] == claim_id
    assert assess["is_demo"] is True
    assert assess["eligibility"]["status"] == "POTENTIALLY_ELIGIBLE"
    assert assess["warranty"]["status"] == "Active"

    # 4. Generate report
    rep_res = client.get(f"/api/claim/{claim_id}/report")
    assert rep_res.status_code == 200
    rep = rep_res.json()
    assert rep["claim_reference"] == assess["claim_reference"]

    # 5. Generate email drafts for all three purposes
    for purpose in ("warranty_claim", "warranty_clarification", "inspection_request"):
        em = client.post(f"/api/claim/{claim_id}/email", json={"purpose": purpose, "recipient": "support@example.com"})
        assert em.status_code == 200
        assert em.json()["purpose"] == purpose
        assert em.json()["recipient"] == "support@example.com"
        assert em.json()["subject"]

    # 6. Delete claim
    dele = client.delete(f"/api/claim/{claim_id}")
    assert dele.status_code == 200
    assert dele.json()["deleted"] is True

    # 7. Subsequent report returns 404
    assert client.get(f"/api/claim/{claim_id}/report").status_code == 404


def test_invalid_and_expired_claim_id():
    client, store, _, _ = _make_client(demo_mode=True)
    assert client.get("/api/claim/nonexistent-claim-id/report").status_code == 404
    assert client.delete("/api/claim/nonexistent-claim-id").status_code == 404

    # Create and artificially expire a claim
    up = client.post("/api/invoice/demo").json()
    cid = up["claim_id"]
    rec = store.get(cid)
    assert rec is not None
    rec.updated_at = datetime.now(timezone.utc) - timedelta(minutes=120)
    assert client.get(f"/api/claim/{cid}/report").status_code == 404


def test_upload_live_missing_gemini_returns_503():
    client, _, gemini, _ = _make_client(demo_mode=False, gemini_key="")
    gemini.generate_structured.side_effect = AppError(503, "GEMINI_NOT_CONFIGURED", "Key missing")
    pdf = make_minimal_pdf("Invoice #101 Samsung Galaxy S24 INR 74999 Date 2026-06-01 Seller Demo Electronics")
    res = client.post(
        "/api/invoice/upload",
        files={"file": ("invoice.pdf", pdf, "application/pdf")},
    )
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "GEMINI_NOT_CONFIGURED"


def test_upload_timeout_returns_502():
    client, _, gemini, _ = _make_client(demo_mode=False, gemini_key="fake-key")
    gemini.generate_structured.side_effect = AppError(502, "GEMINI_TIMEOUT", "AI service timed out")
    pdf = make_minimal_pdf("Invoice #102 Samsung Galaxy S24 INR 74999 Date 2026-06-01 Seller Demo Electronics")
    res = client.post(
        "/api/invoice/upload",
        files={"file": ("invoice.pdf", pdf, "application/pdf")},
    )
    assert res.status_code == 502
    assert res.json()["error"]["code"] == "GEMINI_TIMEOUT"


def test_upload_rejects_bad_format_and_empty():
    client, _, _, _ = _make_client(demo_mode=True)
    res_bad = client.post(
        "/api/invoice/upload",
        files={"file": ("malware.txt", b"not an invoice", "text/plain")},
    )
    assert res_bad.status_code == 415
    assert "error" in res_bad.json()
