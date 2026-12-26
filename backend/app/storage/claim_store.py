from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from app.schemas.claim import (
    AgentStatusResponse,
    AgentStepTrace,
    AssessmentResponse,
    ClaimAssessRequest,
    ClaimEmailResponse,
    ClaimReportResponse,
    ClarificationQuestion,
    EvidenceRecord,
)
from app.schemas.invoice import ExtractedInvoice, InvoiceUploadResponse


@dataclass
class ResearchCheckpoint:
    fingerprint: str
    evidence: List[EvidenceRecord] = field(default_factory=list)
    queries: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    adaptive_decisions: List[str] = field(default_factory=list)
    extended_warranty_notes: List[str] = field(default_factory=list)
    has_potential_conflict: bool = False
    has_official_evidence: bool = False


@dataclass
class ClaimRecord:
    claim_id: str
    claim_reference: str
    created_at: datetime
    updated_at: datetime
    upload_result: InvoiceUploadResponse
    verified_invoice: Optional[ExtractedInvoice] = None
    last_assess_request: Optional[ClaimAssessRequest] = None
    research_checkpoint: Optional[ResearchCheckpoint] = None
    assessment: Optional[AssessmentResponse] = None
    report: Optional[ClaimReportResponse] = None
    email_drafts: Dict[str, ClaimEmailResponse] = field(default_factory=dict)
    agent_status: Optional[AgentStatusResponse] = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    is_demo: bool = False
    is_synthetic_sample: bool = False


class ClaimStore:
    """Bounded, TTL-expiring, thread-safe in-memory claim store for the MVP."""

    def __init__(self, ttl_minutes: int = 120, max_entries: int = 200) -> None:
        self._ttl = timedelta(minutes=ttl_minutes)
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._claims: Dict[str, ClaimRecord] = {}

    def _utcnow(self) -> datetime:
        return datetime.now(timezone.utc)

    def _purge_expired_locked(self, now: datetime) -> None:
        expired_ids = [
            cid for cid, rec in self._claims.items() if (now - rec.updated_at) > self._ttl
        ]
        for cid in expired_ids:
            self._claims.pop(cid, None)

        if len(self._claims) >= self._max_entries:
            ordered = sorted(self._claims.items(), key=lambda item: item[1].updated_at)
            overflow = len(self._claims) - self._max_entries + 1
            for cid, _ in ordered[:overflow]:
                self._claims.pop(cid, None)

    @staticmethod
    def generate_claim_id() -> str:
        return str(uuid.uuid4())

    @staticmethod
    def generate_claim_reference(claim_id: str, date_str: Optional[str] = None) -> str:
        short = claim_id.replace("-", "")[:8].upper()
        day = (date_str or datetime.now(timezone.utc).strftime("%Y%m%d")).replace("-", "")
        return f"CP-{day}-{short}"

    def create(
        self,
        upload_result: InvoiceUploadResponse,
        is_demo: bool = False,
        is_synthetic_sample: bool = False,
    ) -> ClaimRecord:
        now = self._utcnow()
        with self._lock:
            self._purge_expired_locked(now)
            claim_ref = self.generate_claim_reference(upload_result.claim_id)
            record = ClaimRecord(
                claim_id=upload_result.claim_id,
                claim_reference=claim_ref,
                created_at=now,
                updated_at=now,
                upload_result=upload_result,
                agent_status=AgentStatusResponse(claim_id=upload_result.claim_id),
                is_demo=is_demo,
                is_synthetic_sample=is_synthetic_sample,
            )
            self._claims[upload_result.claim_id] = record
            return record

    def get(self, claim_id: str) -> Optional[ClaimRecord]:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None:
                return None
            if (now - rec.updated_at) > self._ttl:
                self._claims.pop(claim_id, None)
                return None
            return rec

    def set_agent_status(self, claim_id: str, status: AgentStatusResponse) -> None:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is not None:
                rec.agent_status = status.model_copy(deep=True)
                rec.updated_at = now

    def update_agent_status(
        self,
        claim_id: str,
        *,
        run_state: Optional[str] = None,
        active_scenario: Optional[str] = None,
        decision: Optional[str] = None,
        iterations_used: Optional[int] = None,
        step_update: Optional[AgentStepTrace] = None,
        clarification_questions: Optional[List[ClarificationQuestion]] = None,
        error_message: Optional[str] = None,
        can_retry: Optional[bool] = None,
        can_retry_fallback: Optional[bool] = None,
        model_used: Optional[str] = None,
        fallback_used: Optional[bool] = None,
        assessment_ready: Optional[bool] = None,
    ) -> Optional[AgentStatusResponse]:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None:
                return None
            if rec.agent_status is None:
                rec.agent_status = AgentStatusResponse(claim_id=claim_id)
            st = rec.agent_status
            if run_state is not None:
                st.run_state = run_state  # type: ignore[assignment]
            if active_scenario is not None:
                st.active_scenario = active_scenario
            if decision is not None and decision not in st.adaptive_decisions:
                st.adaptive_decisions.append(decision)
            if iterations_used is not None:
                st.iterations_used = iterations_used
            if step_update is not None:
                replaced = False
                for idx, existing in enumerate(st.steps):
                    if existing.step_id == step_update.step_id:
                        st.steps[idx] = step_update.model_copy(deep=True)
                        replaced = True
                        break
                if not replaced:
                    st.steps.append(step_update.model_copy(deep=True))
            if clarification_questions is not None:
                st.clarification_questions = [q.model_copy(deep=True) for q in clarification_questions]
            if error_message is not None:
                st.error_message = error_message
            if can_retry is not None:
                st.can_retry = can_retry
            if can_retry_fallback is not None:
                st.can_retry_fallback = can_retry_fallback
            if model_used is not None:
                st.model_used = model_used
            if fallback_used is not None:
                st.fallback_used = fallback_used
            if assessment_ready is not None:
                st.assessment_ready = assessment_ready
            rec.updated_at = now
            return st.model_copy(deep=True)

    def save_research_checkpoint(self, claim_id: str, checkpoint: ResearchCheckpoint) -> None:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is not None:
                rec.research_checkpoint = checkpoint
                rec.updated_at = now

    def get_research_checkpoint(self, claim_id: str) -> Optional[ResearchCheckpoint]:
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None:
                return None
            return rec.research_checkpoint

    def save_pending_request(self, claim_id: str, request: ClaimAssessRequest) -> None:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is not None:
                rec.last_assess_request = request.model_copy(deep=True)
                rec.verified_invoice = request.corrected_invoice.model_copy(deep=True)
                rec.updated_at = now

    def request_cancel(self, claim_id: str) -> bool:
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None:
                return False
            rec.cancel_event.set()
            return True

    def reset_cancel(self, claim_id: str) -> None:
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is not None:
                rec.cancel_event.clear()

    def save_assessment(
        self,
        claim_id: str,
        verified_invoice: ExtractedInvoice,
        assessment: AssessmentResponse,
    ) -> Optional[ClaimRecord]:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None:
                return None
            rec.verified_invoice = verified_invoice
            rec.assessment = assessment
            rec.report = None  # invalidate outdated report
            rec.email_drafts = {}  # invalidate outdated email drafts
            rec.updated_at = now
            return rec

    def toggle_checklist_item(
        self, claim_id: str, item_id: str, confirmed: bool
    ) -> Optional[AssessmentResponse]:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None or rec.assessment is None:
                return None
            for item in rec.assessment.evidence_checklist:
                if item.id == item_id:
                    # Only toggle user-confirmable items; never override invoice/research facts falsely
                    if item.status == "available" and item.source_type in {"invoice", "research"}:
                        break
                    item.status = "user_confirmed" if confirmed else "missing"
                    item.source_type = "user_input"
                    break
            completed = sum(
                1 for i in rec.assessment.evidence_checklist if i.status in {"available", "user_confirmed"}
            )
            rec.assessment.completeness_completed = completed
            rec.assessment.completeness_total = len(rec.assessment.evidence_checklist)
            rec.report = None
            rec.updated_at = now
            return rec.assessment.model_copy(deep=True)

    def save_report(self, claim_id: str, report: ClaimReportResponse) -> Optional[ClaimRecord]:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None:
                return None
            rec.report = report
            rec.updated_at = now
            return rec

    def save_email(self, claim_id: str, email_draft: ClaimEmailResponse) -> Optional[ClaimRecord]:
        now = self._utcnow()
        with self._lock:
            rec = self._claims.get(claim_id)
            if rec is None:
                return None
            rec.email_drafts[email_draft.purpose] = email_draft
            rec.updated_at = now
            return rec

    def delete(self, claim_id: str) -> bool:
        with self._lock:
            rec = self._claims.pop(claim_id, None)
            if rec is not None:
                rec.cancel_event.set()
                return True
            return False

    def count(self) -> int:
        now = self._utcnow()
        with self._lock:
            self._purge_expired_locked(now)
            return len(self._claims)

    def clear(self) -> None:
        with self._lock:
            self._claims.clear()
