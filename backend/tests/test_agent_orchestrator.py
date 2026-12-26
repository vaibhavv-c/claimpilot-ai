from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.config import Settings
from app.exceptions import AppError
from app.schemas.claim import ClaimAssessRequest, IssueDetails
from app.schemas.invoice import ExtractedInvoice
from app.services.agent_orchestrator import ClaimPilotAgentOrchestrator, _CoverageItemAI, _GeminiEligibilityPayload
from app.services.pdf_report_service import generate_claim_report_pdf
from app.services.rejection_service import RejectionAssistService
from app.services.report_service import build_claim_report
from app.services.tavily_service import RawSearchResult
from app.storage.claim_store import ClaimStore
from app.storage.policy_cache import PolicyResearchCache


def _build_orchestrator(*, search_side_effect=None, search_return=None, ai_payload=None, demo_mode=False):
    settings = Settings(gemini_api_key="test", tavily_api_key="test", demo_mode=demo_mode)
    store = ClaimStore()
    tavily = MagicMock()
    tavily.is_configured = True
    if search_side_effect is not None:
        tavily.search.side_effect = search_side_effect
    else:
        tavily.search.return_value = search_return or []

    gemini = MagicMock()
    gemini.is_configured = True
    gemini.generate_structured.return_value = ai_payload or _GeminiEligibilityPayload(
        preliminary_status="POTENTIALLY_ELIGIBLE",
        summary="Issue appears within standard coverage pending inspection.",
        reasoning="Based on official source EV-001.",
        detected_warranty_duration_months=12,
        duration_source_ids=["EV-001"],
        supporting_evidence_ids=["EV-001"],
        coverage_conditions=[_CoverageItemAI(statement="Manufacturing defects", evidence_ids=["EV-001"])],
    )
    orch = ClaimPilotAgentOrchestrator(settings, tavily, gemini, store)
    return orch, store, tavily, gemini


def _seed_claim(store: ClaimStore, claim_id: str, inv: ExtractedInvoice, is_demo=False):
    from app.schemas.invoice import InvoiceUploadResponse
    up = InvoiceUploadResponse(claim_id=claim_id, filename="inv.pdf", extracted_invoice=inv, is_demo=is_demo)
    return store.create(up, is_demo=is_demo)


def test_scenario_b_missing_duration_triggers_followup():
    orch, store, tavily, _ = _build_orchestrator(
        search_return=[
            RawSearchResult(
                title="Dell India Support Warranty",
                url="https://www.dell.com/en-in/lp/warranty",
                content="Official Dell India support policy overview without duration numbers.",
                score=0.9,
            )
        ]
    )
    inv = ExtractedInvoice(product_name="Dell Inspiron 15", brand="Dell", purchase_date="2026-08-01", warranty_information=None)
    rec = _seed_claim(store, "11111111-1111-1111-1111-111111111111", inv)
    req = ClaimAssessRequest(
        claim_id=rec.claim_id,
        corrected_invoice=inv,
        issue_description="Laptop hinge feels loose and screen flickers intermittently.",
        issue_details=IssueDetails(physical_damage="no", liquid_damage="no"),
    )
    res = orch.run_investigation(rec.claim_id, rec.claim_reference, req, emit_progress=True)
    assert res is not None
    assert any("duration" in d.lower() for d in res.adaptive_decisions)
    followup = next(s for s in res.agent_trace if s.step_id == "adaptive_followup")
    assert followup.status == "completed"


def test_scenario_c_missing_brand_pauses_for_clarification():
    orch, store, _, _ = _build_orchestrator()
    inv = ExtractedInvoice(product_name="Wireless Earbuds", brand=None, purchase_date="2026-08-01")
    rec = _seed_claim(store, "22222222-2222-2222-2222-222222222222", inv)
    req = ClaimAssessRequest(
        claim_id=rec.claim_id,
        corrected_invoice=inv,
        issue_description="Left earbud stops charging inside the case.",
    )
    res = orch.run_investigation(rec.claim_id, rec.claim_reference, req, emit_progress=True)
    assert res is None
    st = store.get(rec.claim_id).agent_status
    assert st.run_state == "requires_user_input"
    assert len(st.clarification_questions) == 1
    assert st.clarification_questions[0].field == "brand"


def test_scenario_d_accidental_damage_branches_to_exclusion():
    orch, store, _, _ = _build_orchestrator(
        search_return=[
            RawSearchResult(
                title="Apple India Limited Warranty",
                url="https://www.apple.com/in/legal/warranty/",
                content="Apple India 1 year limited warranty excludes accidental damage and liquid contact.",
                score=0.95,
            )
        ]
    )
    inv = ExtractedInvoice(product_name="iPhone 15", brand="Apple", purchase_date="2026-08-01")
    rec = _seed_claim(store, "33333333-3333-3333-3333-333333333333", inv)
    req = ClaimAssessRequest(
        claim_id=rec.claim_id,
        corrected_invoice=inv,
        issue_description="Screen cracked after dropping on tile floor.",
        issue_details=IssueDetails(physical_damage="yes", liquid_damage="no"),
    )
    res = orch.run_investigation(rec.claim_id, rec.claim_reference, req, emit_progress=True)
    assert res is not None
    assert res.eligibility.status == "POTENTIALLY_EXCLUDED"
    assert "damage" in (res.active_scenario or "").lower()


def test_scenario_f_expired_warranty_keeps_status_separate():
    orch, store, _, _ = _build_orchestrator(
        search_return=[
            RawSearchResult(
                title="HP India Warranty Policy",
                url="https://support.hp.com/in-en/warranty",
                content="HP India offers a 1 year standard limited warranty on laptops.",
                score=0.95,
            )
        ]
    )
    inv = ExtractedInvoice(product_name="HP Pavilion 14", brand="HP", purchase_date="2024-01-15")
    rec = _seed_claim(store, "44444444-4444-4444-4444-444444444444", inv)
    req = ClaimAssessRequest(
        claim_id=rec.claim_id,
        corrected_invoice=inv,
        issue_description="Keyboard backlight stopped working during normal typing.",
        issue_details=IssueDetails(physical_damage="no", liquid_damage="no", extended_warranty_provider="OneAssist"),
    )
    res = orch.run_investigation(rec.claim_id, rec.claim_reference, req, emit_progress=True)
    assert res is not None
    assert res.warranty.status == "Expired"
    assert res.eligibility.status == "POTENTIALLY_NOT_COVERED"
    assert len(res.extended_warranty_notes) == 1
    assert any(i.id == "extended_warranty_doc" for i in res.evidence_checklist)


def test_scenario_h_tavily_failure_records_failed_step():
    orch, store, _, _ = _build_orchestrator(
        search_side_effect=AppError(502, "TAVILY_SERVICE_ERROR", "Search provider down")
    )
    inv = ExtractedInvoice(product_name="LG Refrigerator", brand="LG", purchase_date="2026-08-01")
    rec = _seed_claim(store, "55555555-5555-5555-5555-555555555555", inv)
    req = ClaimAssessRequest(
        claim_id=rec.claim_id,
        corrected_invoice=inv,
        issue_description="Cooling stopped in lower compartment.",
    )
    with pytest.raises(AppError):
        orch.run_investigation(rec.claim_id, rec.claim_reference, req, emit_progress=True)
    st = store.get(rec.claim_id).agent_status
    live_step = next(s for s in st.steps if s.step_id == "live_research")
    assert live_step.status == "failed"


def test_pdf_report_checklist_toggle_and_rejection_demo():
    orch, store, _, _ = _build_orchestrator(demo_mode=True)
    inv = ExtractedInvoice(
        product_name="Samsung Galaxy S24",
        brand="Samsung",
        model_number="SM-S921B/DS",
        purchase_date="2026-06-25",
        purchase_price=74999.0,
        currency="INR",
        warranty_information="12 months limited warranty",
    )
    rec = _seed_claim(store, "66666666-6666-6666-6666-666666666666", inv, is_demo=True)
    req = ClaimAssessRequest(
        claim_id=rec.claim_id,
        corrected_invoice=inv,
        issue_description="Battery drains very fast after normal usage.",
        issue_details=IssueDetails(physical_damage="no", liquid_damage="no"),
    )
    assessment = orch.run_investigation(rec.claim_id, rec.claim_reference, req, is_demo_claim=True, emit_progress=True)
    assert assessment is not None

    # Checklist toggle
    updated = store.toggle_checklist_item(rec.claim_id, "issue_evidence", True)
    assert updated is not None
    item = next(i for i in updated.evidence_checklist if i.id == "issue_evidence")
    assert item.status == "user_confirmed"

    # PDF generation
    report = build_claim_report(updated)
    pdf_bytes = generate_claim_report_pdf(report)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 2000

    # Rejection assist demo
    rej_svc = RejectionAssistService(Settings(demo_mode=True), MagicMock())
    rej = rej_svc.analyze_rejection(updated, "Service centre claimed normal battery wear without sharing diagnostics.")
    assert rej.followup_email_subject
    assert len(rej.clarification_questions) >= 2


def test_policy_cache_stores_and_retrieves_non_pii():
    cache = PolicyResearchCache(ttl_minutes=60)
    cache.set("Samsung India warranty", ["samsung.com"], "advanced", "2026-12-25", [{"title": "T", "url": "https://samsung.com/in/", "content": "12 months", "score": 0.9}])
    hit = cache.get("Samsung India warranty", ["samsung.com"], "advanced")
    assert hit is not None
    assert hit[0] == "2026-12-25"
    assert len(hit[1]) == 1
