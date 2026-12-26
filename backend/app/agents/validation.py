from __future__ import annotations

import re
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.claim import EligibilityStatus


class _CoverageItemAI(BaseModel):
    statement: str = Field(max_length=500)
    evidence_ids: List[str] = Field(default_factory=list)
    source_note: Optional[str] = Field(default=None, max_length=250)


class _GeminiEligibilityPayload(BaseModel):
    preliminary_status: EligibilityStatus
    summary: str = Field(max_length=600)
    reasoning: str = Field(max_length=2500)
    affected_component: Optional[str] = Field(default=None, max_length=120)
    symptom_summary: Optional[str] = Field(default=None, max_length=300)
    detected_warranty_duration_months: Optional[int] = Field(default=None, ge=1, le=240)
    duration_source_ids: List[str] = Field(default_factory=list)
    component_warranty_note: Optional[str] = Field(default=None, max_length=400)
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    policy_conditions: List[str] = Field(default_factory=list)
    coverage_conditions: List[_CoverageItemAI] = Field(default_factory=list)
    exclusions: List[_CoverageItemAI] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    next_steps: List[str] = Field(default_factory=list)
    physical_inspection_required: bool = True


_PROBABILITY_PATTERN = re.compile(
    r"\b\d{1,3}\s*%\s*(?:chance|probability|likely|likelihood|approval)\b",
    re.IGNORECASE,
)


def strip_fake_probabilities(text: str) -> str:
    """Remove unsupported model-invented approval percentages."""
    return _PROBABILITY_PATTERN.sub("unquantified preliminary assessment", text)


def filter_valid_ids(ids: List[str], valid_ids: set[str]) -> List[str]:
    """Keep only unique evidence IDs present in the actually retrieved evidence set."""
    seen: set[str] = set()
    cleaned: List[str] = []
    for raw in ids:
        sid = str(raw).strip()
        if sid in valid_ids and sid not in seen:
            seen.add(sid)
            cleaned.append(sid)
    return cleaned
