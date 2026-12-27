from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.invoice import ExtractedInvoice

TriStateAnswer = Literal["yes", "no", "unknown"]
EligibilityStatus = Literal[
    "POTENTIALLY_ELIGIBLE",
    "POTENTIALLY_NOT_COVERED",
    "POTENTIALLY_EXCLUDED",
    "INSUFFICIENT_INFORMATION",
    "MANUFACTURER_INSPECTION_REQUIRED",
]
WarrantyStatusLabel = Literal["Active", "Expired", "Unknown", "Requires verification"]
VerificationStatus = Literal[
    "Official source — relevant evidence retrieved",
    "Official source — applicability uncertain",
    "Secondary source — unverified",
    "Insufficient evidence",
    "Demo fixture — simulated policy (not live official research)",
]
EmailPurpose = Literal[
    "warranty_claim",
    "warranty_clarification",
    "inspection_request",
    "rejection_followup",
]
AgentStepStatus = Literal[
    "pending",
    "running",
    "completed",
    "requires_user_input",
    "failed",
    "retrying",
    "skipped",
]
AgentRunState = Literal[
    "idle",
    "running",
    "requires_user_input",
    "completed",
    "failed",
    "cancelled",
]


class IssueDetails(BaseModel):
    issue_start_date: Optional[str] = Field(default=None, max_length=32)
    physical_damage: TriStateAnswer = "unknown"
    liquid_damage: TriStateAnswer = "unknown"
    previous_repair: TriStateAnswer = "unknown"
    modifications: TriStateAnswer = "unknown"
    additional_details: Optional[str] = Field(default=None, max_length=1500)
    extended_warranty_provider: Optional[str] = Field(default=None, max_length=150)

    @field_validator("issue_start_date", "additional_details", "extended_warranty_provider", mode="before")
    @classmethod
    def clean_empty(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator(
        "physical_damage",
        "liquid_damage",
        "previous_repair",
        "modifications",
        mode="before",
    )
    @classmethod
    def normalize_tristate(cls, value: object) -> str:
        if value is None:
            return "unknown"
        text = str(value).strip().lower()
        if text in {"yes", "no", "unknown"}:
            return text
        if text in {"not sure", "unsure", "not_sure"}:
            return "unknown"
        return "unknown"


class ClaimAssessRequest(BaseModel):
    claim_id: str = Field(min_length=8, max_length=80)
    corrected_invoice: ExtractedInvoice
    issue_description: str = Field(min_length=10, max_length=2000)
    issue_details: IssueDetails = Field(default_factory=IssueDetails)
    user_modified_fields: List[str] = Field(default_factory=list)
    use_fallback_model: bool = False

    @field_validator("issue_description")
    @classmethod
    def check_issue_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Issue description must contain at least 10 non-whitespace characters.")
        return cleaned


class ClarificationQuestion(BaseModel):
    id: str
    field: str
    question: str
    reason: str
    options: List[str] = Field(default_factory=list)
    required: bool = True


class ClarificationSubmitRequest(BaseModel):
    answers: Dict[str, str] = Field(default_factory=dict)


class AgentStepTrace(BaseModel):
    step_id: str
    tool_name: str
    title: str
    status: AgentStepStatus = "pending"
    action_summary: str = ""
    result_summary: Optional[str] = None
    sources_found: Optional[int] = None
    decision_note: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    retry_count: int = 0


class AgentStatusResponse(BaseModel):
    claim_id: str
    run_state: AgentRunState = "idle"
    current_objective: str = (
        "Investigate warranty claim, verify official policies, evaluate eligibility, and prepare documentation."
    )
    active_scenario: Optional[str] = None
    adaptive_decisions: List[str] = Field(default_factory=list)
    iterations_used: int = 0
    max_iterations: int = 12
    steps: List[AgentStepTrace] = Field(default_factory=list)
    clarification_questions: List[ClarificationQuestion] = Field(default_factory=list)
    error_message: Optional[str] = None
    can_retry: bool = False
    can_retry_fallback: bool = False
    model_used: Optional[str] = None
    fallback_used: bool = False
    assessment_ready: bool = False


class EvidenceChecklistItem(BaseModel):
    id: str
    label: str
    category: Literal["required", "recommended"] = "required"
    status: Literal["available", "missing", "user_confirmed", "uncertain"] = "missing"
    source_type: Literal["invoice", "research", "user_input", "system"] = "user_input"
    why_it_matters: str


class SupportChannel(BaseModel):
    label: str
    url: str
    domain: str
    source_id: str
    note: Optional[str] = None


class IssueRecord(BaseModel):
    description: str
    issue_start_date: Optional[str] = None
    physical_damage: TriStateAnswer = "unknown"
    liquid_damage: TriStateAnswer = "unknown"
    previous_repair: TriStateAnswer = "unknown"
    modifications: TriStateAnswer = "unknown"
    additional_details: Optional[str] = None
    extended_warranty_provider: Optional[str] = None
    affected_component: Optional[str] = None
    symptom_summary: Optional[str] = None


class EvidenceRecord(BaseModel):
    source_id: str
    citation_index: int = 1
    title: str
    url: str
    domain: str
    manufacturer: Optional[str] = None
    region: str = "IN"
    retrieval_date: str
    excerpt: str
    product_category: Optional[str] = None
    policy_effective_date: Optional[str] = None
    verification_status: VerificationStatus
    is_official: bool = False
    policy_type: Literal["standard_manufacturer", "extended", "seller", "unknown"] = "unknown"
    source_limitation: Optional[str] = None
    from_cache: bool = False
    is_demo: bool = False


class ResearchSource(BaseModel):
    source_id: str
    citation_index: int = 1
    title: str
    url: str
    domain: str
    verification_status: VerificationStatus
    retrieval_date: str
    summary: str
    region: str = "IN"
    policy_type: str = "unknown"
    source_limitation: Optional[str] = None
    is_official: bool = False
    is_demo: bool = False


class WarrantyCalculation(BaseModel):
    start_date: Optional[str] = None
    duration_months: Optional[int] = None
    duration_label: Optional[str] = None
    component_note: Optional[str] = None
    end_date: Optional[str] = None
    reference_date: str
    timezone: str = "Asia/Kolkata"
    days_remaining: Optional[int] = None
    days_expired: Optional[int] = None
    status: WarrantyStatusLabel = "Unknown"
    is_provisional: bool = True
    start_rule: str = "Assumed purchase date (subject to manufacturer policy confirmation)"
    assumptions: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    duration_source_ids: List[str] = Field(default_factory=list)


class EligibilityResult(BaseModel):
    status: EligibilityStatus
    summary: str
    reasoning: str
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    invoice_fact_references: List[str] = Field(default_factory=list)
    policy_conditions: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    physical_inspection_required: bool = True
    disclaimer: str = (
        "This is an AI-prepared preliminary, evidence-based warranty assessment — not a binding "
        "warranty decision or guarantee of approval. Final eligibility is determined by the manufacturer "
        "or warranty provider following applicable terms and inspection."
    )


class CoverageItem(BaseModel):
    statement: str
    evidence_ids: List[str] = Field(default_factory=list)
    source_note: Optional[str] = None


class AssessmentResponse(BaseModel):
    claim_id: str
    claim_reference: str
    assessment_date: str
    invoice: ExtractedInvoice
    user_modified_fields: List[str] = Field(default_factory=list)
    issue: IssueRecord
    warranty: WarrantyCalculation
    eligibility: EligibilityResult
    coverage_conditions: List[CoverageItem] = Field(default_factory=list)
    exclusions: List[CoverageItem] = Field(default_factory=list)
    evidence: List[EvidenceRecord] = Field(default_factory=list)
    sources: List[ResearchSource] = Field(default_factory=list)
    support_channels: List[SupportChannel] = Field(default_factory=list)
    evidence_checklist: List[EvidenceChecklistItem] = Field(default_factory=list)
    completeness_completed: int = 0
    completeness_total: int = 0
    agent_trace: List[AgentStepTrace] = Field(default_factory=list)
    adaptive_decisions: List[str] = Field(default_factory=list)
    active_scenario: Optional[str] = None
    extended_warranty_notes: List[str] = Field(default_factory=list)
    search_queries: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    next_steps: List[str] = Field(default_factory=list)
    is_demo: bool = False
    is_synthetic_sample: bool = False


class ClaimReportResponse(BaseModel):
    claim_id: str
    claim_reference: str
    report_generated_date: str
    product_details: ExtractedInvoice
    purchase_information: dict
    invoice_information: dict
    reported_issue: IssueRecord
    manufacturer_warranty_summary: str
    warranty_validity: WarrantyCalculation
    preliminary_eligibility: EligibilityResult
    supporting_evidence: List[EvidenceRecord]
    source_urls: List[ResearchSource]
    support_channels: List[SupportChannel] = Field(default_factory=list)
    evidence_checklist: List[EvidenceChecklistItem] = Field(default_factory=list)
    coverage_conditions: List[CoverageItem]
    potential_exclusions: List[CoverageItem]
    missing_information: List[str]
    warnings: List[str]
    recommended_next_steps: List[str]
    disclaimer: str
    is_demo: bool = False
    is_synthetic_sample: bool = False


class IssueValidationResult(BaseModel):
    classification: Literal[
        "clear_sufficient",
        "incomplete_details",
        "ambiguous",
        "irrelevant",
        "meaningless",
        "empty",
    ]
    normalized_description: str = ""
    clarification_required: bool = False
    is_meaningful: bool = True
    cautious_draft_allowed: bool = True
    clarification_message: Optional[str] = None
    clarification_questions: List[str] = Field(default_factory=list)
    examples: List[str] = Field(default_factory=list)
    verified_facts: List[str] = Field(default_factory=list)
    user_reported_facts: List[str] = Field(default_factory=list)
    unsupported_information: List[str] = Field(default_factory=list)


class ClaimEmailRequest(BaseModel):
    purpose: EmailPurpose = "warranty_claim"
    recipient: Optional[str] = Field(default=None, max_length=254)
    rejection_context: Optional[str] = Field(default=None, max_length=2000)
    issue_override: Optional[str] = Field(default=None, max_length=2000)
    allow_cautious_draft: bool = False

    @field_validator("recipient", "rejection_context", "issue_override", mode="before")
    @classmethod
    def clean_recipient(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        return text or None


class ClaimEmailResponse(BaseModel):
    claim_id: str
    purpose: EmailPurpose
    recipient: Optional[str] = None
    subject: str
    body: str
    warnings: List[str] = Field(default_factory=list)
    is_demo: bool = False
    clarification_required: bool = False
    is_cautious_draft: bool = False
    issue_validation: Optional[IssueValidationResult] = None


class ChecklistToggleRequest(BaseModel):
    item_id: str = Field(min_length=1, max_length=80)
    confirmed: bool


class RejectionAssistRequest(BaseModel):
    rejection_reason: str = Field(min_length=10, max_length=3000)
    manufacturer_response_date: Optional[str] = Field(default=None, max_length=32)


class RejectionAssistResponse(BaseModel):
    claim_id: str
    summary: str
    policy_comparison: str
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)
    followup_email_subject: str
    followup_email_body: str
    warnings: List[str] = Field(default_factory=list)
    disclaimer: str = (
        "ClaimPilot provides objective clarification suggestions only. Do not misrepresent "
        "damage, purchase history, or product condition. Reversal of a rejected claim is never guaranteed."
    )
