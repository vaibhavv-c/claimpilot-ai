from __future__ import annotations

import io
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.agents.decisions import classify_evidence
from app.config import Settings
from app.db.database import configure_database
from app.dependencies import get_app_settings, get_rate_limiter
from app.main import create_app
from app.schemas.claim import ResearchSource
from app.schemas.invoice import ExtractedInvoice
from app.services.pdf_report_service import generate_claim_report_pdf
from app.services.report_service import build_claim_report
from app.services.tavily_service import RawSearchResult
from app.utils.product_context import detect_product_context, evaluate_source_relevance
from app.utils.rate_limit import InMemoryRateLimiter
from app.utils.source_format import format_source_title, is_safe_http_url
from tests.test_v5_refinements import _sample_assessment


def test_jbl_headphones_context_and_clarification():
    ctx = detect_product_context("JBL Tune 760NC Wireless Headphones", "Audio", "JBL")
    assert ctx.kind == "headphones_audio"
    assert ctx.is_service is False
    q_joined = " ".join(ctx.clarification_questions).lower()
    assert "bluetooth" in q_joined
    assert "sound" in q_joined
    assert "sim card" not in q_joined
    assert "camera" not in q_joined


def test_lg_washing_machine_downgrades_unrelated_tv_source():
    ctx = detect_product_context("LG Front Load Washing Machine 7kg", "Home Appliance", "LG")
    assert ctx.kind == "washing_machine"
    q_joined = " ".join(ctx.clarification_questions).lower()
    assert "drum" in q_joined
    assert "error code" in q_joined

    rel, note = evaluate_source_relevance(
        ctx,
        "LG OLED Smart TV Warranty Terms India",
        "https://www.lg.com/in/support/warranty/oled-tv",
        "Limited warranty covering OLED television panel for 12 months.",
    )
    assert rel == "unrelated_product_line"
    assert note is not None and "washing machine" in note.lower()

    inv = ExtractedInvoice(
        product_name="LG Front Load Washing Machine 7kg",
        brand="LG",
        product_category="Home Appliance",
        country_region="India",
    )
    ev = classify_evidence(
        [
            RawSearchResult(
                title="LG OLED Smart TV Warranty Terms India",
                url="https://www.lg.com/in/support/warranty/oled-tv",
                content="Limited warranty covering OLED television panel for 12 months in India.",
                score=0.95,
            ),
            RawSearchResult(
                title="LG India Washing Machine Warranty Policy",
                url="https://www.lg.com/in/support/warranty/washing-machine",
                content="LG India standard warranty for washing machine drum and motor.",
                score=0.70,
            ),
        ],
        inv,
    )
    assert len(ev) == 2
    # Relevant washing machine page MUST rank ahead of unrelated TV page!
    assert "washing machine" in ev[0].title.lower()
    tv_ev = next(e for e in ev if "tv" in e.url.lower())
    assert tv_ev.verification_status == "Official source — applicability uncertain"
    assert tv_ev.source_limitation is not None


def test_consulting_service_disables_physical_damage_questions():
    ctx = detect_product_context("Monthly IT Consulting Services Retainer", "Professional Service")
    assert ctx.kind == "service_consulting"
    assert ctx.is_service is True
    assert ctx.show_physical_damage is False
    assert ctx.show_liquid_damage is False
    assert ctx.unsupported_notice is not None


def test_source_title_formatter_avoids_raw_urls():
    raw_url = "https://support.jbl.com/in/en/warranty/docs/JBL-India-Limited-Warranty.pdf?ref=123&lang=en"
    assert format_source_title(raw_url, raw_url) != raw_url
    assert "Warranty" in format_source_title(raw_url, raw_url)
    assert format_source_title("JBL Customer Support", raw_url) == "JBL Customer Support"
    assert is_safe_http_url(raw_url) is True
    assert is_safe_http_url("javascript:alert(1)") is False


def test_pdf_unicode_embedded_font_and_pagination_1_8_22_citations():
    for count in (1, 8, 22):
        assess = _sample_assessment()
        assess.invoice.product_name = "Café Pro “Elite” — Headphones ₹7,999 (Model É-20)"
        assess.issue.description = "User reported audio dropout — intermit’tent buzz on left side."
        assess.sources = [
            ResearchSource(
                source_id=f"EV-{i:03d}",
                citation_index=i,
                title=f"https://support.example.com/in/warranty/doc-{i}.pdf?region=in&model=X{i}"
                if i % 3 == 0
                else f"Official Warranty Terms Part {i}",
                url=f"https://support.example.com/in/warranty/doc-{i}.pdf?region=in&model=X{i}",
                domain="support.example.com",
                verification_status="Official source — relevant evidence retrieved",
                retrieval_date="2026-12-26",
                summary=f"Warranty snippet {i}.",
                is_official=True,
            )
            for i in range(1, count + 1)
        ]
        report = build_claim_report(assess)
        pdf_bytes = generate_claim_report_pdf(report)
        assert pdf_bytes.startswith(b"%PDF-")
        # Zero-width space MUST NOT appear anywhere inside generated PDF text/streams
        assert b"\xe2\x80\x8b" not in pdf_bytes
        reader = PdfReader(io.BytesIO(pdf_bytes))
        assert len(reader.pages) >= (2 if count >= 22 else 1)

        # Verify clickable /URI annotations preserve full original URLs including query parameters
        uris = []
        for page in reader.pages:
            for annot in (page.get("/Annots") or []):
                obj = annot.get_object()
                action = obj.get("/A")
                if action and action.get("/URI"):
                    uris.append(str(action.get("/URI")))
        assert "https://support.example.com/in/warranty/doc-1.pdf?region=in&model=X1" in uris
        assert f"https://support.example.com/in/warranty/doc-{count}.pdf?region=in&model=X{count}" in uris

        full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        assert "View Source" in full_text
        assert "INR 7,999" in full_text
        assert "Page 1 of" in full_text


def test_product_ownership_isolation_across_users():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_v7_own.db"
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

        with TestClient(app) as client_a, TestClient(app) as client_b:
            ra = client_a.post(
                "/api/auth/register",
                json={
                    "full_name": "Alice User",
                    "email": "alice7@example.com",
                    "password": "Password123",
                    "confirm_password": "Password123",
                    "country": "India",
                    "privacy_acknowledged": True,
                },
            )
            rb = client_b.post(
                "/api/auth/register",
                json={
                    "full_name": "Bob User",
                    "email": "bob7@example.com",
                    "password": "Password123",
                    "confirm_password": "Password123",
                    "country": "India",
                    "privacy_acknowledged": True,
                },
            )
            assert ra.status_code == 201 and rb.status_code == 201
            csrf_a = ra.json()["csrf_token"]
            csrf_b = rb.json()["csrf_token"]

            prod_a = client_a.post(
                "/api/products",
                headers={"X-CSRF-Token": csrf_a},
                json={"product_name": "JBL Live 660NC", "brand": "JBL", "category": "Headphones"},
            )
            assert prod_a.status_code == 201
            pid_a = prod_a.json()["id"]

            # Bob must NOT be able to view Alice's product or create a claim referencing it
            assert client_b.get(f"/api/products/{pid_a}").status_code == 404
            cross_claim = client_b.post(
                "/api/v2/claims",
                headers={"X-CSRF-Token": csrf_b},
                json={"product_id": pid_a, "issue_description": "Left side audio stopped working."},
            )
            assert cross_claim.status_code == 404
