from __future__ import annotations

import tempfile
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.agents.orchestrator import ClaimPilotAgentOrchestrator
from app.agents.validation import _GeminiEligibilityPayload
from app.config import Settings
from app.db.database import configure_database
from app.dependencies import get_app_settings, get_rate_limiter
from app.exceptions import AppError
from app.main import create_app
from app.schemas.claim import (
    AssessmentResponse,
    ClaimAssessRequest,
    EligibilityResult,
    EvidenceChecklistItem,
    EvidenceRecord,
    IssueDetails,
    IssueRecord,
    ResearchSource,
    WarrantyCalculation,
)
from app.schemas.invoice import ExtractedInvoice, InvoiceUploadResponse
from app.services.pdf_report_service import generate_claim_report_pdf
from app.services.report_service import build_claim_report
from app.services.tavily_service import RawSearchResult
from app.storage.claim_store import ClaimStore
from app.utils.filename import build_report_filename
from app.utils.rate_limit import InMemoryRateLimiter
from app.utils.retry import (
    classify_gemini_error,
    classify_tavily_error,
    run_with_retries,
)


def _sample_assessment() -> AssessmentResponse:
    inv = ExtractedInvoice(
        product_name="Galaxy S24",
        brand="Samsung",
        manufacturer="Samsung Electronics",
        model_number="SM-S921B",
        purchase_date="2026-01-10",
        purchase_price=74999.0,
        currency="INR",
        seller_name="Example Retail",
        invoice_number="INV-1001",
        country_region="India",
    )
    ev = EvidenceRecord(
        source_id="SRC-1",
        citation_index=1,
        title="Samsung India Warranty Terms",
        url="https://www.samsung.com/in/support/warranty/",
        domain="samsung.com",
        region="IN",
        retrieval_date="2026-12-26",
        excerpt="Standard limited warranty is 12 months from date of purchase.",
        verification_status="Official source — relevant evidence retrieved",
        is_official=True,
    )
    return AssessmentResponse(
        claim_id="12345678-1234-1234-1234-1234567890ab",
        claim_reference="CP-20261226-12345678",
        assessment_date="2026-12-26",
        invoice=inv,
        issue=IssueRecord(
            description="Battery drains from 100% to 20% within 2 hours under normal use.",
            physical_damage="no",
            liquid_damage="no",
        ),
        warranty=WarrantyCalculation(
            start_date="2026-01-10",
            duration_months=12,
            duration_label="12 months",
            end_date="2027-01-09",
            reference_date="2026-12-26",
            days_remaining=14,
            status="Active",
            is_provisional=False,
        ),
        eligibility=EligibilityResult(
            status="POTENTIALLY_ELIGIBLE",
            summary="Issue appears within standard warranty period and no accidental damage was reported.",
            reasoning="Based on verified purchase date and official 12-month policy excerpt [SRC-1].",
            supporting_evidence_ids=["SRC-1"],
        ),
        evidence=[ev],
        sources=[
            ResearchSource(
                source_id="SRC-1",
                citation_index=1,
                title=ev.title,
                url=ev.url,
                domain=ev.domain,
                verification_status=ev.verification_status,
                retrieval_date=ev.retrieval_date,
                summary=ev.excerpt,
                is_official=True,
            )
        ],
        evidence_checklist=[
            EvidenceChecklistItem(
                id="purchase_invoice",
                label="Purchase invoice",
                status="available",
                source_type="invoice",
                why_it_matters="Proof of purchase.",
            )
        ],
        completeness_completed=1,
        completeness_total=1,
        next_steps=["Contact authorised service centre."],
    )


def test_build_report_filename_formats_safely():
    normal = build_report_filename(
        brand="Samsung",
        product_name="Samsung Galaxy S24",
        report_date="2026-12-26",
        claim_reference="CP-20261226-ABCD1234",
    )
    assert normal.startswith("Warranty_Claim_Report_Samsung_Galaxy_S24_2026-12-26_")
    assert normal.endswith(".pdf")
    assert "Samsung_Samsung" not in normal

    # Unicode, path traversal, and missing fields
    tricky = build_report_filename(
        brand="../../etc/passwd",
        product_name="Café Pro Laptop " * 10,
        report_date="bad/date",
        claim_reference="CP-20261226-XYZ9",
    )
    assert ".." not in tricky
    assert "/" not in tricky
    assert "\\" not in tricky
    assert tricky.endswith(".pdf")
    assert len(tricky) < 120

    fallback = build_report_filename(brand=None, product_name=None, report_date="2026-12-26", claim_reference=None)
    assert fallback.startswith("Warranty_Claim_Report_")
    assert fallback.endswith(".pdf")


def test_generate_pdf_light_and_dark_themes():
    report = build_claim_report(_sample_assessment())
    light_pdf = generate_claim_report_pdf(report, theme="light")
    dark_pdf = generate_claim_report_pdf(report, theme="dark")

    assert light_pdf.startswith(b"%PDF-")
    assert dark_pdf.startswith(b"%PDF-")
    assert len(light_pdf) > 2000
    assert len(dark_pdf) > 2000
    # Independent professional PDF export ALWAYS uses the same white-page document styling
    assert b"0.043137 0.070588 0.062745 rg" not in dark_pdf  # no #0B1210 dark background fill


def test_retry_transient_succeeds_and_exhausts_at_max():
    events = []
    sleeps = []
    calls = {"n": 0}

    def flaky(_attempt: int):
        calls["n"] += 1
        if calls["n"] < 2:
            err = RuntimeError("503 service unavailable")
            err.code = 503  # type: ignore[attr-defined]
            raise err
        return "ok"

    val, retries = run_with_retries(
        flaky,
        classify_error=classify_gemini_error,
        max_attempts=3,
        base_delay=0.5,
        service_name="gemini-test",
        on_retry=lambda nxt, total, delay, dec: events.append((nxt, total, dec.reason)),
        sleep_fn=sleeps.append,
    )
    assert val == "ok"
    assert retries == 1
    assert calls["n"] == 2
    assert len(events) == 1
    assert events[0][0] == 2
    assert events[0][1] == 3

    # Exhausts at 3 total attempts
    calls2 = {"n": 0}

    def always_fail(_attempt: int):
        calls2["n"] += 1
        err = TimeoutError("timed out")
        raise err

    with pytest.raises(TimeoutError):
        run_with_retries(
            always_fail,
            classify_error=classify_gemini_error,
            max_attempts=3,
            base_delay=0.1,
            sleep_fn=lambda _d: None,
        )
    assert calls2["n"] == 3


def test_retry_respects_non_retryable_and_retry_after():
    for status in (400, 401, 403):
        calls = {"n": 0}

        def bad(_attempt: int, st=status):
            calls["n"] += 1
            err = RuntimeError("bad")
            err.code = st  # type: ignore[attr-defined]
            raise err

        with pytest.raises(RuntimeError):
            run_with_retries(bad, classify_error=classify_gemini_error, max_attempts=3, sleep_fn=lambda _d: None)
        assert calls["n"] == 1

    # Tavily error NEVER eligible for Gemini fallback
    t_err = RuntimeError("429 rate limit")
    t_err.code = 429  # type: ignore[attr-defined]
    t_dec = classify_tavily_error(t_err)
    assert t_dec.retryable is True
    assert t_dec.fallback_eligible is False

    # Retry-After header honored and capped
    ra_err = RuntimeError("rate limited")
    ra_err.code = 429  # type: ignore[attr-defined]
    ra_err.response = SimpleNamespace(headers={"Retry-After": "12"})  # type: ignore[attr-defined]
    sleeps = []
    with pytest.raises(RuntimeError):
        run_with_retries(
            lambda _a: (_ for _ in ()).throw(ra_err),
            classify_error=classify_gemini_error,
            max_attempts=2,
            max_delay=5.0,
            sleep_fn=sleeps.append,
        )
    assert sleeps == [5.0]


def test_orchestrator_checkpoint_resume_and_fallback_model():
    settings = Settings(
        app_env="test",
        demo_mode=False,
        gemini_api_key="test-key",
        gemini_model="gemini-3.5-flash-lite",
        gemini_fallback_model="gemini-2.5-flash-lite",
        tavily_api_key="test-tavily-key",
        retry_backoff_base_seconds=0.0,
    )
    store = ClaimStore()
    claim_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    inv = ExtractedInvoice(
        product_name="Galaxy S24",
        brand="Samsung",
        model_number="SM-S921B",
        purchase_date=date.today().isoformat(),
        warranty_information="12 months standard warranty",
        country_region="India",
    )
    store.create(
        InvoiceUploadResponse(claim_id=claim_id, filename="inv.pdf", extracted_invoice=inv),
        is_demo=False,
    )

    tavily_calls = {"n": 0}
    gemini_models_seen = []

    class FakeTavily:
        is_configured = True

        def search(self, query, **_kwargs):
            tavily_calls["n"] += 1
            return [
                RawSearchResult(
                    title="Samsung India Standard Warranty",
                    url="https://www.samsung.com/in/support/warranty/",
                    content="Samsung India provides 12 months standard warranty on smartphones.",
                    score=0.95,
                    query=query,
                    retrieval_date="2026-12-26",
                )
            ]

    class FakeGemini:
        is_configured = True
        primary_model = "gemini-3.5-flash-lite"
        fallback_model = "gemini-2.5-flash-lite"

        def generate_structured(self, *, model_override=None, **_kwargs):
            gemini_models_seen.append(model_override or self.primary_model)
            if not model_override:
                raise AppError(
                    503,
                    "GEMINI_SERVICE_ERROR",
                    "Primary model temporarily overloaded.",
                    retryable=True,
                    fallback_eligible=True,
                )
            return _GeminiEligibilityPayload(
                preliminary_status="POTENTIALLY_ELIGIBLE",
                summary="Eligible under standard warranty based on retrieved policy.",
                reasoning="12-month policy retrieved [SRC-1].",
                supporting_evidence_ids=["SRC-1"],
                duration_source_ids=["SRC-1"],
                detected_warranty_duration_months=12,
                physical_inspection_required=True,
            )

    orch = ClaimPilotAgentOrchestrator(settings, FakeTavily(), FakeGemini(), store)
    req = ClaimAssessRequest(
        claim_id=claim_id,
        corrected_invoice=inv,
        issue_description="Battery drains very rapidly during normal everyday use.",
        issue_details=IssueDetails(physical_damage="no", liquid_damage="no"),
    )

    with pytest.raises(AppError) as exc_info:
        orch.run_investigation(claim_id, "CP-TEST-1", req, emit_progress=True)
    assert exc_info.value.fallback_eligible is True
    first_tavily_count = tavily_calls["n"]
    assert first_tavily_count >= 1
    assert gemini_models_seen == ["gemini-3.5-flash-lite"]

    # Retry with lighter fallback model — should skip Tavily and reuse checkpoint!
    fallback_req = req.model_copy(update={"use_fallback_model": True})
    assessment = orch.run_investigation(claim_id, "CP-TEST-1", fallback_req, emit_progress=True)
    assert assessment is not None
    assert tavily_calls["n"] == first_tavily_count
    assert gemini_models_seen == ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]
    st = store.get(claim_id).agent_status
    assert st.run_state == "completed"
    assert st.fallback_used is True
    assert st.model_used == "gemini-2.5-flash-lite"


def test_dashboard_summary_extended_fields():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_v5_dash.db"
        vault_dir = Path(tmpdir) / "vault"
        vault_dir.mkdir(parents=True, exist_ok=True)
        configure_database(f"sqlite:///{db_path}")

        settings = Settings(
            app_env="test",
            demo_mode=True,
            database_url=f"sqlite:///{db_path}",
            upload_storage_dir=str(vault_dir),
            cookie_secure=False,
        )
        limiter = InMemoryRateLimiter()
        app = create_app()
        app.dependency_overrides[get_app_settings] = lambda: settings
        app.dependency_overrides[get_rate_limiter] = lambda: limiter

        with TestClient(app) as client:
            reg = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Dash User",
                    "email": "dashv5@example.com",
                    "password": "Password123",
                    "confirm_password": "Password123",
                    "country": "India",
                    "privacy_acknowledged": True,
                },
            )
            assert reg.status_code == 201
            csrf = reg.json()["csrf_token"]
            soon = (date.today() + timedelta(days=20)).isoformat()
            prod = client.post(
                "/api/products",
                headers={"X-CSRF-Token": csrf},
                json={
                    "product_name": "ThinkPad X1",
                    "brand": "Lenovo",
                    "category": "Laptop",
                    "purchase_date": (date.today() - timedelta(days=300)).isoformat(),
                    "warranty_expiry_date": soon,
                },
            )
            assert prod.status_code == 201

            res30 = client.get("/api/dashboard/summary?expiring_days=30")
            assert res30.status_code == 200
            data = res30.json()
            assert data["expiring_window_days"] == 30
            assert data["counts"]["total_products"] == 1
            assert data["counts"]["expiring_soon"] == 1
            assert "warranty_distribution" in data
            assert "reports_generated" in data["counts"]
            assert isinstance(data["recent_activity"], list)
