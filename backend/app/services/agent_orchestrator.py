"""Compatibility shim re-exporting modular ClaimPilot agents package."""

from app.agents.decisions import (
    build_demo_payload,
    classify_evidence,
    extract_quick_duration_months as _extract_quick_duration_months,
    extract_support_channels as _extract_support_channels,
)
from app.agents.orchestrator import ClaimPilotAgentOrchestrator
from app.agents.state import (
    build_evidence_checklist as _build_evidence_checklist,
    build_invoice_fact_references as _build_invoice_fact_references,
    collect_missing_inputs as _collect_missing_inputs,
    initial_steps as _initial_steps,
    now_iso as _now_iso,
)
from app.agents.validation import (
    _CoverageItemAI,
    _GeminiEligibilityPayload,
    filter_valid_ids as _filter_valid_ids,
    strip_fake_probabilities as _strip_fake_probabilities,
)

__all__ = [
    "ClaimPilotAgentOrchestrator",
    "_CoverageItemAI",
    "_GeminiEligibilityPayload",
    "_build_evidence_checklist",
    "_build_invoice_fact_references",
    "_collect_missing_inputs",
    "_extract_quick_duration_months",
    "_extract_support_channels",
    "_filter_valid_ids",
    "_initial_steps",
    "_now_iso",
    "_strip_fake_probabilities",
    "build_demo_payload",
    "classify_evidence",
]
