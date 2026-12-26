from __future__ import annotations

import io
from pypdf import PdfReader

from app.config import Settings
from app.services.email_service import EmailService
from app.services.pdf_report_service import generate_claim_report_pdf
from app.services.report_service import build_claim_report
from app.storage.claim_store import ClaimStore
from app.utils.issue_validator import validate_issue_description
from tests.test_v5_refinements import _sample_assessment


def test_issue_validator_all_requested_cases():
    assess = _sample_assessment()

    assert validate_issue_description("", assess).classification == "empty"
    assert validate_issue_description("    \n\t ", assess).classification == "empty"
    assert validate_issue_description("asdfghjkl", assess).classification == "meaningless"
    assert validate_issue_description("Not working", assess).classification == "incomplete_details"
    assert validate_issue_description("My laptop is not working", assess).classification == "incomplete_details"
    assert (
        validate_issue_description("What is the capital of India and a biryani recipe", assess).classification
        == "irrelevant"
    )

    # Clear short & detailed issues
    short_clear = validate_issue_description("Phone screen stopped responding", assess)
    assert short_clear.classification == "clear_sufficient"
    assert short_clear.clarification_required is False

    dropped = validate_issue_description(
        "I dropped my phone yesterday and the display stopped working.", assess
    )
    assert dropped.classification == "clear_sufficient"
    assert any("Customer reports:" in f for f in dropped.user_reported_facts)
    assert any("NOT been independently verified" in u for u in dropped.unsupported_information)

    detailed = validate_issue_description(
        "After charging overnight with the original adapter, the battery drains from 100% to 15% in two hours.",
        assess,
    )
    assert detailed.classification == "clear_sufficient"

    # Typo tolerance
    typo = validate_issue_description("batery drian fast and scren flickring", assess)
    assert typo.classification == "clear_sufficient"
    assert typo.clarification_required is False


def test_email_service_blocks_unclear_issue_and_supports_cautious_draft():
    gemini_calls = {"n": 0}

    class SpyGemini:
        is_configured = True

        def generate_structured(self, **_kwargs):
            gemini_calls["n"] += 1
            raise AssertionError("Gemini must not be called for unclear/gibberish issue descriptions!")

    settings = Settings(app_env="test", demo_mode=False, gemini_api_key="fake")
    store = ClaimStore()
    svc = EmailService(settings, SpyGemini(), store)
    assess = _sample_assessment()

    # Unclear input returns clarification_required with ZERO Gemini calls
    res_gibberish = svc.generate_email(assess, "warranty_claim", None, issue_override="asdfghjkl")
    assert res_gibberish.clarification_required is True
    assert res_gibberish.body == ""
    assert gemini_calls["n"] == 0
    assert res_gibberish.issue_validation is not None
    assert len(res_gibberish.issue_validation.clarification_questions) >= 2

    # Explicit cautious preliminary draft does NOT invent symptoms or assert defect
    res_cautious = svc.generate_email(
        assess,
        "warranty_claim",
        None,
        issue_override="asdfghjkl",
        allow_cautious_draft=True,
    )
    assert res_cautious.clarification_required is False
    assert res_cautious.is_cautious_draft is True
    assert "Further details regarding the specific issue will be provided" in res_cautious.body
    assert "manufacturing defect" not in res_cautious.body.lower()
    assert gemini_calls["n"] == 0


def test_independent_white_page_pdf_contains_sections_a_to_g():
    report = build_claim_report(_sample_assessment())
    pdf_light = generate_claim_report_pdf(report, theme="light")
    pdf_dark = generate_claim_report_pdf(report, theme="dark")

    reader_light = PdfReader(io.BytesIO(pdf_light))
    reader_dark = PdfReader(io.BytesIO(pdf_dark))
    assert len(reader_light.pages) >= 1
    assert len(reader_light.pages) == len(reader_dark.pages)

    full_text = "\n".join(page.extract_text() or "" for page in reader_light.pages)
    dark_text = "\n".join(page.extract_text() or "" for page in reader_dark.pages)
    assert full_text == dark_text

    for section in (
        "A. Product and Purchase Information",
        "B. Reported Issue",
        "C. Warranty Status",
        "D. Preliminary Assessment",
        "E. Key Evidence and Citations",
        "F. Recommended Next Actions",
        "G. Important Limitations",
        "Page 1 of",
    ):
        assert section in full_text, f"Missing section in PDF: {section}"

    # Verify technical/UI clutter is excluded from default PDF
    assert "retry_count" not in full_text
    assert "gemini-3.5" not in full_text
