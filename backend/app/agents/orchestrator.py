from __future__ import annotations

import json
import logging
import threading
from typing import Dict, List, Optional, Tuple

from app.agents.decisions import (
    build_demo_payload,
    classify_evidence,
    extract_quick_duration_months,
    extract_support_channels,
)
from app.agents.state import (
    build_evidence_checklist,
    build_invoice_fact_references,
    collect_missing_inputs,
    initial_steps,
    now_iso,
)
from app.agents.validation import (
    _GeminiEligibilityPayload,
    filter_valid_ids,
    strip_fake_probabilities,
)
from app.config import Settings
from app.exceptions import AppError
from app.prompts.eligibility_prompt import ELIGIBILITY_SYSTEM_PROMPT, ELIGIBILITY_USER_TEMPLATE
from app.schemas.claim import (
    AgentStatusResponse,
    AgentStepTrace,
    AssessmentResponse,
    ClaimAssessRequest,
    ClarificationQuestion,
    CoverageItem,
    EligibilityResult,
    EligibilityStatus,
    EvidenceRecord,
    IssueRecord,
    ResearchSource,
)
from app.services.demo_fixtures import build_demo_research_evidence
from app.services.gemini_service import GeminiService
from app.services.tavily_service import RawSearchResult, TavilyService
from app.services.warranty_service import (
    _build_queries,
    _detect_duration_conflict,
    _extract_issue_topic,
)
from app.storage.claim_store import ClaimStore, ResearchCheckpoint
from app.utils.date_calculator import (
    calculate_warranty_validity,
    get_today_india,
    parse_duration_months,
)
from app.utils.source_validator import (
    get_official_domains_for_brand,
    sanitize_untrusted_text,
)

logger = logging.getLogger(__name__)


class ClaimPilotAgentOrchestrator:
    """
    Adaptive, bounded ClaimPilot AI Agent Orchestrator.
    Coordinates 8 specialized callable tools around structured claim state,
    emitting REAL execution traces and branching across Scenarios A–H.
    """

    def __init__(
        self,
        settings: Settings,
        tavily_service: TavilyService,
        gemini_service: GeminiService,
        store: ClaimStore,
    ) -> None:
        self._settings = settings
        self._tavily = tavily_service
        self._gemini = gemini_service
        self._store = store

    def start_background_investigation(
        self,
        claim_id: str,
        claim_reference: str,
        request: ClaimAssessRequest,
        *,
        is_demo_claim: bool = False,
        is_synthetic_sample: bool = False,
    ) -> AgentStatusResponse:
        """Launch the adaptive agent investigation on a background thread for live polling."""
        self._store.reset_cancel(claim_id)
        self._store.save_pending_request(claim_id, request)

        initial_status = AgentStatusResponse(
            claim_id=claim_id,
            run_state="running",
            max_iterations=self._settings.agent_max_iterations,
            steps=initial_steps(),
            assessment_ready=False,
        )
        self._store.set_agent_status(claim_id, initial_status)

        def _worker() -> None:
            try:
                self.run_investigation(
                    claim_id,
                    claim_reference,
                    request,
                    is_demo_claim=is_demo_claim,
                    is_synthetic_sample=is_synthetic_sample,
                    emit_progress=True,
                )
            except AppError as exc:
                can_fallback = bool(
                    exc.fallback_eligible
                    and not request.use_fallback_model
                    and not exc.code.startswith("TAVILY_")
                )
                self._store.update_agent_status(
                    claim_id,
                    run_state="failed",
                    error_message=exc.message,
                    can_retry=True,
                    can_retry_fallback=can_fallback,
                )
            except Exception as exc:
                logger.error("Agent worker unexpected error: %s", type(exc).__name__)
                self._store.update_agent_status(
                    claim_id,
                    run_state="failed",
                    error_message="The agent encountered an unexpected error. Your completed inputs are preserved; please retry.",
                    can_retry=True,
                    can_retry_fallback=False,
                )

        t = threading.Thread(target=_worker, name=f"claimpilot-agent-{claim_id[:8]}", daemon=True)
        t.start()
        return initial_status

    def _emit_step(
        self,
        claim_id: str,
        step_map: Dict[str, AgentStepTrace],
        step_id: str,
        *,
        status: str,
        result_summary: Optional[str] = None,
        sources_found: Optional[int] = None,
        decision_note: Optional[str] = None,
        error_message: Optional[str] = None,
        action_summary: Optional[str] = None,
        iterations_used: Optional[int] = None,
        decision: Optional[str] = None,
        active_scenario: Optional[str] = None,
        emit: bool = True,
    ) -> None:
        trace = step_map[step_id]
        now = now_iso()
        if status == "running" and not trace.started_at:
            trace.started_at = now
        if status in {"completed", "failed", "skipped", "requires_user_input"}:
            if not trace.started_at:
                trace.started_at = now
            trace.completed_at = now
        trace.status = status  # type: ignore[assignment]
        if action_summary is not None:
            trace.action_summary = action_summary
        if result_summary is not None:
            trace.result_summary = result_summary
        if sources_found is not None:
            trace.sources_found = sources_found
        if decision_note is not None:
            trace.decision_note = decision_note
        if error_message is not None:
            trace.error_message = error_message

        if emit:
            self._store.update_agent_status(
                claim_id,
                step_update=trace,
                iterations_used=iterations_used,
                decision=decision,
                active_scenario=active_scenario,
            )

    def _check_cancelled(self, claim_id: str) -> bool:
        rec = self._store.get(claim_id)
        if rec is None or rec.cancel_event.is_set():
            self._store.update_agent_status(
                claim_id,
                run_state="cancelled",
                error_message="Investigation cancelled by user. Your invoice and issue details are preserved.",
                can_retry=True,
            )
            return True
        return False

    def _run_research_pass(
        self,
        queries: List[str],
        official_domains: List[str],
        seen_urls: set[str],
        *,
        search_depth: str = "advanced",
        max_results: int = 4,
        on_retry=None,
    ) -> Tuple[List[RawSearchResult], int]:
        hits_added: List[RawSearchResult] = []
        cache_hits = 0
        for q in queries:
            hits = self._tavily.search(
                q,
                max_results=max_results,
                include_domains=official_domains if official_domains else None,
                search_depth=search_depth,
                on_retry=on_retry,
            )
            for hit in hits:
                if hit.from_cache:
                    cache_hits += 1
                norm = hit.url.rstrip("/").lower()
                if norm not in seen_urls:
                    seen_urls.add(norm)
                    hits_added.append(hit)
        return hits_added, cache_hits

    @staticmethod
    def _build_research_fingerprint(request: ClaimAssessRequest) -> str:
        inv = request.corrected_invoice
        det = request.issue_details
        parts = [
            inv.brand or "",
            inv.manufacturer or "",
            inv.product_name or "",
            inv.model_number or "",
            inv.country_region or "India",
            inv.extended_warranty_info or "",
            det.physical_damage or "unknown",
            det.liquid_damage or "unknown",
            det.extended_warranty_provider or "",
            (request.issue_description or "").strip().lower()[:160],
        ]
        return "|".join(p.strip().lower() for p in parts)

    @staticmethod
    def _build_demo_payload(request: ClaimAssessRequest, evidence: List[EvidenceRecord]) -> _GeminiEligibilityPayload:
        return build_demo_payload(request, evidence)

    def _classify_evidence(self, raw_results: List[RawSearchResult], invoice) -> List[EvidenceRecord]:
        return classify_evidence(raw_results, invoice)

    def run_investigation(
        self,
        claim_id: str,
        claim_reference: str,
        request: ClaimAssessRequest,
        *,
        is_demo_claim: bool = False,
        is_synthetic_sample: bool = False,
        emit_progress: bool = False,
    ) -> Optional[AssessmentResponse]:
        """
        Execute the bounded adaptive agent loop synchronously.
        Returns AssessmentResponse when completed, or None if paused for user clarification or cancelled.
        """
        today = get_today_india()
        inv = request.corrected_invoice
        det = request.issue_details
        steps = initial_steps()
        step_map = {s.step_id: s for s in steps}
        adaptive_decisions: List[str] = []
        iterations = 0

        if emit_progress:
            self._store.set_agent_status(
                claim_id,
                AgentStatusResponse(
                    claim_id=claim_id,
                    run_state="running",
                    max_iterations=self._settings.agent_max_iterations,
                    steps=steps,
                ),
            )

        # TOOL 2: Product Identity Resolution (Scenario C detection)
        iterations += 1
        self._emit_step(claim_id, step_map, "product_identity", status="running", iterations_used=iterations, emit=emit_progress)

        has_brand = bool((inv.brand or inv.manufacturer or "").strip())
        has_product = bool((inv.product_name or "").strip())
        clarification_questions: List[ClarificationQuestion] = []

        if not has_brand and not has_product:
            clarification_questions.append(
                ClarificationQuestion(
                    id="product_name",
                    field="product_name",
                    question="What is the exact brand and product name?",
                    reason="No product name or brand was confirmed, so warranty policies cannot be researched accurately.",
                    required=True,
                )
            )
        elif not has_brand:
            clarification_questions.append(
                ClarificationQuestion(
                    id="brand",
                    field="brand",
                    question="Which manufacturer/brand made this product?",
                    reason="Official warranty policies are published per manufacturer.",
                    required=True,
                )
            )

        if clarification_questions and emit_progress:
            decision = "Product identification is incomplete — paused to request missing details before searching."
            adaptive_decisions.append(decision)
            self._emit_step(
                claim_id,
                step_map,
                "product_identity",
                status="requires_user_input",
                result_summary="Missing product name or manufacturer. Provide the missing detail to continue.",
                decision_note=decision,
                decision=decision,
                active_scenario="Product identification required",
                iterations_used=iterations,
                emit=True,
            )
            self._store.update_agent_status(
                claim_id,
                run_state="requires_user_input",
                clarification_questions=clarification_questions,
                can_retry=True,
            )
            return None

        brand_label = inv.manufacturer or inv.brand or "Unknown brand"
        product_label = inv.product_name or "Unnamed product"
        missing_model_note = (
            "Model number missing — will research at brand/product-line level."
            if not inv.model_number
            else f"Model {inv.model_number} confirmed."
        )
        self._emit_step(
            claim_id,
            step_map,
            "product_identity",
            status="completed",
            result_summary=f"Identified {brand_label} — {product_label} ({inv.country_region or 'India'}). {missing_model_note}",
            iterations_used=iterations,
            emit=emit_progress,
        )

        if emit_progress and self._check_cancelled(claim_id):
            return None

        # TOOL 4: Live Warranty Research (or explicit Demo Fixture)
        iterations += 1
        use_demo = is_demo_claim or (self._settings.demo_mode and not self._tavily.is_configured)
        warnings: List[str] = []
        extended_warranty_notes: List[str] = []
        all_queries: List[str] = []
        evidence: List[EvidenceRecord] = []
        has_potential_conflict = False
        has_official_evidence = False

        potential_damage_reported = det.physical_damage == "yes" or det.liquid_damage == "yes"
        duration_missing_initially = parse_duration_months(inv.warranty_information) is None
        has_extended_context = bool(inv.extended_warranty_info or det.extended_warranty_provider)

        fingerprint = self._build_research_fingerprint(request)
        existing_checkpoint = self._store.get_research_checkpoint(claim_id)
        can_reuse_checkpoint = bool(
            not use_demo
            and existing_checkpoint is not None
            and existing_checkpoint.fingerprint == fingerprint
            and (request.use_fallback_model or bool(existing_checkpoint.evidence))
        )

        if can_reuse_checkpoint and existing_checkpoint is not None:
            evidence = [ev.model_copy(deep=True) for ev in existing_checkpoint.evidence]
            all_queries = list(existing_checkpoint.queries)
            warnings = list(existing_checkpoint.warnings)
            adaptive_decisions.extend(existing_checkpoint.adaptive_decisions)
            extended_warranty_notes = list(existing_checkpoint.extended_warranty_notes)
            has_potential_conflict = existing_checkpoint.has_potential_conflict
            has_official_evidence = existing_checkpoint.has_official_evidence
            reuse_msg = f"Reused {len(evidence)} previously retrieved policy source(s) (skipped redundant web search)."
            self._emit_step(claim_id, step_map, "live_research", status="completed", result_summary=reuse_msg, sources_found=len(evidence), iterations_used=iterations, emit=emit_progress)
            self._emit_step(claim_id, step_map, "source_verification", status="completed", result_summary="Reused verified source classifications from previous attempt.", sources_found=len(evidence), iterations_used=iterations, emit=emit_progress)
            self._emit_step(claim_id, step_map, "adaptive_followup", status="skipped", result_summary="Resumed from checkpointed research state.", iterations_used=iterations, emit=emit_progress)
        elif use_demo:
            self._emit_step(
                claim_id,
                step_map,
                "live_research",
                status="running",
                action_summary="Loading explicitly labelled synthetic policy fixtures (DEMO MODE).",
                iterations_used=iterations,
                emit=emit_progress,
            )
            evidence, _, all_queries = build_demo_research_evidence(brand_label, product_label)
            for idx, ev in enumerate(evidence, start=1):
                ev.citation_index = idx
                ev.source_limitation = "DEMO FIXTURE: simulated policy excerpt, not live official research."
            warnings.append("DEMO MODE: Warranty research uses clearly labelled synthetic fixtures, not live official web retrieval.")
            self._emit_step(claim_id, step_map, "live_research", status="completed", result_summary=f"Loaded {len(evidence)} labelled DEMO fixtures (no external search call).", sources_found=len(evidence), iterations_used=iterations, emit=emit_progress)
            self._emit_step(claim_id, step_map, "source_verification", status="completed", result_summary="Marked all demo fixtures as simulated (is_official=False).", sources_found=len(evidence), iterations_used=iterations, emit=emit_progress)
            self._emit_step(claim_id, step_map, "adaptive_followup", status="skipped", result_summary="Skipped live follow-up search in offline DEMO MODE.", iterations_used=iterations, emit=emit_progress)
        else:
            self._emit_step(
                claim_id,
                step_map,
                "live_research",
                status="running",
                action_summary="Executing PII-free India-specific warranty policy searches via Tavily.",
                iterations_used=iterations,
                emit=emit_progress,
            )
            base_queries = _build_queries(inv, request.issue_description)
            all_queries.extend(base_queries)
            official_domains = get_official_domains_for_brand(brand_label)
            seen_urls: set[str] = set()
            raw_results: List[RawSearchResult] = []
            cache_hits = 0

            def _on_tavily_retry(next_attempt: int, max_attempts: int, _delay: float, _decision) -> None:
                step_map["live_research"].retry_count += 1
                self._emit_step(
                    claim_id,
                    step_map,
                    "live_research",
                    status="retrying",
                    action_summary=f"Reconnecting to warranty search service — attempt {next_attempt} of {max_attempts}.",
                    iterations_used=iterations,
                    emit=emit_progress,
                )

            try:
                if official_domains:
                    hits, c_hits = self._run_research_pass(
                        base_queries[:2], official_domains, seen_urls, search_depth="advanced", max_results=4, on_retry=_on_tavily_retry
                    )
                    raw_results.extend(hits)
                    cache_hits += c_hits
                if len(raw_results) < 3:
                    extra_q = base_queries[1:] if official_domains else base_queries[:3]
                    hits, c_hits = self._run_research_pass(
                        extra_q, [], seen_urls, search_depth="basic", max_results=4, on_retry=_on_tavily_retry
                    )
                    raw_results.extend(hits)
                    cache_hits += c_hits
            except AppError as exc:
                self._emit_step(
                    claim_id,
                    step_map,
                    "live_research",
                    status="failed",
                    error_message=exc.message,
                    result_summary="Live warranty search failed; no fabricated results were substituted.",
                    iterations_used=iterations,
                    emit=emit_progress,
                )
                raise

            cache_note = f" ({cache_hits} cached policy hit(s))" if cache_hits else ""
            self._emit_step(
                claim_id,
                step_map,
                "live_research",
                status="completed",
                result_summary=f"Retrieved {len(raw_results)} unique policy page(s) across {len(all_queries)} query plan(s){cache_note}.",
                sources_found=len(raw_results),
                iterations_used=iterations,
                emit=emit_progress,
            )

            if emit_progress and self._check_cancelled(claim_id):
                return None

            # TOOL 5: Source Verification
            iterations += 1
            self._emit_step(claim_id, step_map, "source_verification", status="running", iterations_used=iterations, emit=emit_progress)
            evidence = self._classify_evidence(raw_results, inv)
            has_official_evidence = any(
                ev.verification_status == "Official source — relevant evidence retrieved" for ev in evidence
            )
            has_any_official = any(ev.is_official for ev in evidence)
            has_potential_conflict = _detect_duration_conflict(evidence)

            self._emit_step(
                claim_id,
                step_map,
                "source_verification",
                status="completed",
                result_summary=(
                    f"Verified {sum(1 for e in evidence if e.is_official)} official domain source(s) out of {len(evidence)} total."
                    + (" Potential duration conflict flagged." if has_potential_conflict else "")
                ),
                sources_found=len(evidence),
                iterations_used=iterations,
                emit=emit_progress,
            )

            # ADAPTIVE FOLLOW-UP PASS (Scenarios B, D, E, Extended)
            followup_queries: List[str] = []
            followup_reasons: List[str] = []

            if duration_missing_initially and not extract_quick_duration_months(evidence)[0]:
                followup_queries.append(f"{brand_label} {product_label} India warranty period months years official")
                followup_reasons.append("Warranty duration not found on invoice; ran targeted duration search.")
            if potential_damage_reported:
                followup_queries.append(f"{brand_label} India warranty exclusions physical accidental liquid damage")
                followup_reasons.append("Potential accidental or liquid damage noted; ran targeted exclusion search.")
            if has_potential_conflict:
                followup_queries.append(f"{brand_label} India standard limited warranty terms duration {inv.model_number or ''}".strip())
                followup_reasons.append("Conflicting warranty durations found; ran official verification search.")
            if has_extended_context:
                provider = sanitize_untrusted_text(det.extended_warranty_provider or brand_label, max_length=60)
                followup_queries.append(f"{provider} India extended warranty coverage terms claim procedure")
                followup_reasons.append("Extended warranty provided; researching third-party/extended coverage separately.")

            if followup_queries and iterations < self._settings.agent_max_iterations:
                iterations += 1
                reason_summary = " | ".join(followup_reasons)
                adaptive_decisions.extend(followup_reasons)
                self._emit_step(claim_id, step_map, "adaptive_followup", status="running", action_summary=reason_summary, decision_note=reason_summary, iterations_used=iterations, emit=emit_progress)
                try:
                    f_hits, _ = self._run_research_pass(
                        followup_queries[:3],
                        official_domains if (has_potential_conflict and official_domains) else [],
                        seen_urls,
                        search_depth="basic",
                        max_results=3,
                    )
                    all_queries.extend(followup_queries[:3])
                    if f_hits:
                        raw_results.extend(f_hits)
                        evidence = self._classify_evidence(raw_results, inv)
                        has_official_evidence = any(
                            ev.verification_status == "Official source — relevant evidence retrieved" for ev in evidence
                        )
                        has_any_official = any(ev.is_official for ev in evidence)
                        has_potential_conflict = _detect_duration_conflict(evidence)
                    self._emit_step(claim_id, step_map, "adaptive_followup", status="completed", result_summary=f"Follow-up pass added {len(f_hits)} new source(s); total curated evidence: {len(evidence)}.", sources_found=len(f_hits), decision_note=reason_summary, decision=reason_summary, iterations_used=iterations, emit=emit_progress)
                except AppError:
                    warnings.append("Adaptive follow-up search encountered a temporary error; assessment uses primary retrieved sources.")
                    self._emit_step(claim_id, step_map, "adaptive_followup", status="failed", error_message="Follow-up search failed; continuing with primary retrieved sources.", iterations_used=iterations, emit=emit_progress)
            else:
                self._emit_step(claim_id, step_map, "adaptive_followup", status="skipped", result_summary="Primary research covered duration, product, and exclusions without requiring follow-up queries.", iterations_used=iterations, emit=emit_progress)

            if not evidence:
                warnings.append("No usable warranty policy evidence could be retrieved from web research.")
            elif not has_any_official:
                warnings.append("No official manufacturer website policy was retrieved. Secondary sources are unverified.")
            elif not has_official_evidence:
                warnings.append("Official manufacturer pages were retrieved, but India region or product-category applicability is uncertain.")
            if has_potential_conflict:
                warnings.append("Retrieved policy snippets mention multiple warranty durations. Confirm the exact duration for your model and purchase date.")
            warnings.append("Current web policy pages may differ from terms in force on your original purchase date.")

            self._store.save_research_checkpoint(
                claim_id,
                ResearchCheckpoint(
                    fingerprint=fingerprint,
                    evidence=[ev.model_copy(deep=True) for ev in evidence],
                    queries=list(all_queries),
                    warnings=list(warnings),
                    adaptive_decisions=list(adaptive_decisions),
                    extended_warranty_notes=list(extended_warranty_notes),
                    has_potential_conflict=has_potential_conflict,
                    has_official_evidence=has_official_evidence,
                ),
            )

        if inv.warranty_information:
            warnings.append("Warranty text printed on an invoice is treated as supporting context, not automatically a complete official manufacturer policy.")

        if has_extended_context:
            extended_warranty_notes.append(
                f"Separate extended warranty information was noted ({inv.extended_warranty_info or ''} {det.extended_warranty_provider or ''}). "
                "Extended warranties and protection plans are governed by separate terms from the standard manufacturer warranty."
            )

        if emit_progress and self._check_cancelled(claim_id):
            return None

        # TOOL 3: Deterministic Warranty Date Calculator
        iterations += 1
        self._emit_step(claim_id, step_map, "warranty_calculator", status="running", iterations_used=iterations, emit=emit_progress)
        quick_dur, quick_dur_ids, quick_official = extract_quick_duration_months(evidence)
        inv_dur = parse_duration_months(inv.warranty_information)
        prelim_dur = quick_dur or inv_dur
        prelim_calc = calculate_warranty_validity(
            purchase_date_str=inv.purchase_date,
            duration_months=prelim_dur,
            duration_source_ids=quick_dur_ids,
            duration_verified_official=bool(quick_dur and quick_official),
            reference_date=today,
            timezone_name=self._settings.timezone,
        )
        self._emit_step(
            claim_id,
            step_map,
            "warranty_calculator",
            status="completed",
            result_summary=f"Preliminary window: {prelim_calc.status}" + (f" (ends {prelim_calc.end_date})" if prelim_calc.end_date else " (duration or purchase date incomplete)"),
            iterations_used=iterations,
            emit=emit_progress,
        )

        # TOOL 6: Coverage & Exclusion Assessment (Gemini / Demo reasoning)
        iterations += 1
        valid_evidence_ids = {ev.source_id for ev in evidence}
        use_demo_reasoning = use_demo or (self._settings.demo_mode and not self._gemini.is_configured)
        using_fallback = bool(request.use_fallback_model and not use_demo_reasoning)
        selected_model = (
            getattr(self._gemini, "fallback_model", self._settings.gemini_fallback_model)
            if using_fallback
            else getattr(self._gemini, "primary_model", self._settings.gemini_model)
        )
        self._emit_step(
            claim_id,
            step_map,
            "coverage_assessment",
            status="running",
            action_summary=(
                "Evaluating retrieved warranty evidence using lighter fallback model."
                if using_fallback
                else "Matching reported symptoms against retrieved evidence and guardrails."
            ),
            iterations_used=iterations,
            emit=emit_progress,
        )
        if emit_progress and not use_demo_reasoning:
            self._store.update_agent_status(
                claim_id,
                model_used=selected_model,
                fallback_used=using_fallback,
            )

        if use_demo_reasoning:
            ai_payload = build_demo_payload(request, evidence)
        else:
            evidence_payload = [
                {
                    "source_id": ev.source_id,
                    "citation_index": ev.citation_index,
                    "title": ev.title,
                    "domain": ev.domain,
                    "region": ev.region,
                    "verification_status": ev.verification_status,
                    "policy_type": ev.policy_type,
                    "policy_effective_date": ev.policy_effective_date,
                    "excerpt": ev.excerpt,
                }
                for ev in evidence
            ]
            user_prompt = ELIGIBILITY_USER_TEMPLATE.format(
                invoice_json=json.dumps(inv.model_dump(), indent=2),
                issue_json=json.dumps({"description": request.issue_description, **det.model_dump()}, indent=2),
                evidence_json=json.dumps(evidence_payload, indent=2),
                reference_date=today.isoformat(),
            )

            def _on_gemini_retry(next_attempt: int, max_attempts: int, _delay: float, _decision) -> None:
                step_map["coverage_assessment"].retry_count += 1
                self._emit_step(
                    claim_id,
                    step_map,
                    "coverage_assessment",
                    status="retrying",
                    action_summary=f"Reconnecting to the AI service — retrying request (attempt {next_attempt} of {max_attempts}).",
                    iterations_used=iterations,
                    emit=emit_progress,
                )

            def _is_cancelled() -> bool:
                rec = self._store.get(claim_id)
                return bool(rec is not None and rec.cancel_event.is_set())

            try:
                ai_payload = self._gemini.generate_structured(
                    system_prompt=ELIGIBILITY_SYSTEM_PROMPT,
                    user_parts=[user_prompt],
                    response_schema=_GeminiEligibilityPayload,
                    temperature=0.1,
                    max_output_tokens=2500,
                    model_override=selected_model if using_fallback else None,
                    on_retry=_on_gemini_retry,
                    cancel_check=_is_cancelled,
                )
            except AppError as exc:
                self._emit_step(
                    claim_id,
                    step_map,
                    "coverage_assessment",
                    status="failed",
                    error_message=exc.message,
                    result_summary="AI eligibility reasoning failed; retrieved sources are preserved for retry.",
                    iterations_used=iterations,
                    emit=emit_progress,
                )
                raise

        all_cited_valid = filter_valid_ids(ai_payload.supporting_evidence_ids, valid_evidence_ids)
        duration_source_ids = filter_valid_ids(ai_payload.duration_source_ids, valid_evidence_ids)
        dropped_refs = [rid for rid in ai_payload.supporting_evidence_ids if rid not in valid_evidence_ids]
        if dropped_refs:
            warnings.append(f"Removed {len(dropped_refs)} unverified evidence reference(s) outside retrieved sources.")

        duration_months: Optional[int] = None
        duration_verified_official = False
        if ai_payload.detected_warranty_duration_months and (duration_source_ids or use_demo):
            duration_months = ai_payload.detected_warranty_duration_months
            duration_verified_official = any(
                ev.source_id in duration_source_ids
                and ev.verification_status == "Official source — relevant evidence retrieved"
                for ev in evidence
            )
        elif inv_dur:
            duration_months = inv_dur
            duration_verified_official = False

        warranty_calc = calculate_warranty_validity(
            purchase_date_str=inv.purchase_date,
            duration_months=duration_months,
            duration_source_ids=duration_source_ids,
            component_note=ai_payload.component_warranty_note,
            duration_verified_official=duration_verified_official,
            reference_date=today,
            timezone_name=self._settings.timezone,
        )
        warnings.extend([w for w in warranty_calc.warnings if w not in warnings])

        final_status: EligibilityStatus = ai_payload.preliminary_status
        summary = strip_fake_probabilities(ai_payload.summary)
        reasoning = strip_fake_probabilities(ai_payload.reasoning)
        uncertainties = [strip_fake_probabilities(u) for u in ai_payload.uncertainties if u.strip()]

        active_scenario = "Standard investigation completed"
        if warranty_calc.status == "Expired" and not has_potential_conflict:
            active_scenario = "Standard warranty appears expired"
            decision = "Standard warranty appears expired; recommending extended warranty or paid support verification."
            if decision not in adaptive_decisions:
                adaptive_decisions.append(decision)
            if final_status == "POTENTIALLY_ELIGIBLE":
                final_status = "POTENTIALLY_NOT_COVERED"
                summary = (
                    f"Standard warranty appears to have expired on {warranty_calc.end_date} "
                    f"({warranty_calc.days_expired} day(s) ago)."
                )
        elif potential_damage_reported:
            active_scenario = "Potential accidental/liquid damage reported"
            if final_status == "POTENTIALLY_ELIGIBLE":
                final_status = "POTENTIALLY_EXCLUDED"
                summary = "Reported physical or liquid damage may fall under standard warranty exclusions; verify accidental damage protection."
        elif has_potential_conflict:
            active_scenario = "Conflicting warranty information flagged"
            if final_status == "POTENTIALLY_ELIGIBLE":
                final_status = "INSUFFICIENT_INFORMATION"
                summary = "Retrieved policy snippets show potentially conflicting warranty durations; manual verification is recommended."
        elif not evidence:
            active_scenario = "Insufficient retrieved policy evidence"
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Insufficient retrieved manufacturer warranty evidence to reach a preliminary assessment."
        elif not use_demo and not has_official_evidence and final_status == "POTENTIALLY_ELIGIBLE":
            active_scenario = "Official India policy not confirmed"
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Official India-specific manufacturer warranty policy could not be confirmed."
        elif not inv.purchase_date and final_status == "POTENTIALLY_ELIGIBLE":
            active_scenario = "Purchase date missing"
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Purchase date is missing, so active warranty coverage cannot be confirmed."
        elif (det.physical_damage == "unknown" or det.liquid_damage == "unknown") and final_status == "POTENTIALLY_ELIGIBLE":
            active_scenario = "Damage history unconfirmed"
            final_status = "INSUFFICIENT_INFORMATION"
            summary = "Warranty coverage depends on damage status, which is currently marked 'Not sure'."
        elif duration_missing_initially:
            active_scenario = "Warranty duration researched from policy"

        self._emit_step(
            claim_id,
            step_map,
            "coverage_assessment",
            status="completed",
            result_summary=f"Outcome: {final_status} | Warranty Window: {warranty_calc.status}",
            decision_note=active_scenario,
            active_scenario=active_scenario,
            iterations_used=iterations,
            emit=emit_progress,
        )

        # TOOL 7: Evidence Auditor
        iterations += 1
        self._emit_step(claim_id, step_map, "evidence_auditor", status="running", iterations_used=iterations, emit=emit_progress)
        checklist = build_evidence_checklist(inv, request, evidence, warranty_calc.status)
        completed_ck = sum(1 for i in checklist if i.status in {"available", "user_confirmed"})
        support_channels = extract_support_channels(evidence)
        missing_info = collect_missing_inputs(request)
        for item in ai_payload.missing_information:
            cleaned = item.strip()
            if cleaned and cleaned.lower() not in {m.lower() for m in missing_info}:
                missing_info.append(cleaned)

        self._emit_step(
            claim_id,
            step_map,
            "evidence_auditor",
            status="completed",
            result_summary=f"Checklist readiness: {completed_ck}/{len(checklist)} verified | {len(support_channels)} official link(s) identified.",
            iterations_used=iterations,
            emit=emit_progress,
        )

        # TOOL 8: Claim Package Generator
        iterations += 1
        self._emit_step(claim_id, step_map, "package_generator", status="running", iterations_used=iterations, emit=emit_progress)

        sources = [
            ResearchSource(
                source_id=ev.source_id,
                citation_index=ev.citation_index,
                title=ev.title,
                url=ev.url,
                domain=ev.domain,
                verification_status=ev.verification_status,
                retrieval_date=ev.retrieval_date,
                summary=ev.excerpt[:380] + ("..." if len(ev.excerpt) > 380 else ""),
                region=ev.region,
                policy_type=ev.policy_type,
                source_limitation=ev.source_limitation,
                is_official=ev.is_official,
                is_demo=ev.is_demo,
            )
            for ev in evidence
        ]

        coverage_items = [
            CoverageItem(
                statement=strip_fake_probabilities(item.statement),
                evidence_ids=filter_valid_ids(item.evidence_ids, valid_evidence_ids),
                source_note=item.source_note,
            )
            for item in ai_payload.coverage_conditions
            if item.statement.strip()
        ]
        exclusion_items = [
            CoverageItem(
                statement=strip_fake_probabilities(item.statement),
                evidence_ids=filter_valid_ids(item.evidence_ids, valid_evidence_ids),
                source_note=item.source_note,
            )
            for item in ai_payload.exclusions
            if item.statement.strip()
        ]

        next_steps = [s.strip() for s in ai_payload.next_steps if s.strip()]
        if warranty_calc.status == "Expired":
            next_steps = [
                "Confirm whether you purchased an extended warranty or accidental damage protection plan.",
                "Contact an authorised service centre for an out-of-warranty inspection quote if desired.",
                "Save your invoice and job sheet for future reference.",
            ] + [s for s in next_steps if "extended" not in s.lower()][:2]
        elif not next_steps:
            next_steps = [
                "Keep your original purchase invoice and device serial/IMEI ready.",
                "Capture clear photos, video, or diagnostic logs showing the reported issue.",
                "Contact the official India support channel or authorised service centre for inspection.",
            ]

        self._emit_step(
            claim_id,
            step_map,
            "package_generator",
            status="completed",
            result_summary="Assessment package ready for PDF report download, checklist review, and email draft.",
            iterations_used=iterations,
            emit=emit_progress,
        )

        assessment = AssessmentResponse(
            claim_id=claim_id,
            claim_reference=claim_reference,
            assessment_date=today.isoformat(),
            invoice=inv,
            user_modified_fields=request.user_modified_fields,
            issue=IssueRecord(
                description=request.issue_description.strip(),
                affected_component=ai_payload.affected_component or _extract_issue_topic(request.issue_description) or None,
                symptom_summary=ai_payload.symptom_summary,
                **det.model_dump(),
            ),
            warranty=warranty_calc,
            eligibility=EligibilityResult(
                status=final_status,
                summary=summary,
                reasoning=reasoning,
                supporting_evidence_ids=all_cited_valid,
                invoice_fact_references=build_invoice_fact_references(request),
                policy_conditions=[c.strip() for c in ai_payload.policy_conditions if c.strip()],
                uncertainties=uncertainties,
                physical_inspection_required=ai_payload.physical_inspection_required,
            ),
            coverage_conditions=coverage_items,
            exclusions=exclusion_items,
            evidence=evidence,
            sources=sources,
            support_channels=support_channels,
            evidence_checklist=checklist,
            completeness_completed=completed_ck,
            completeness_total=len(checklist),
            agent_trace=[s.model_copy(deep=True) for s in steps],
            adaptive_decisions=adaptive_decisions,
            active_scenario=active_scenario,
            extended_warranty_notes=extended_warranty_notes,
            search_queries=all_queries,
            missing_information=missing_info,
            warnings=warnings,
            next_steps=next_steps,
            is_demo=use_demo,
            is_synthetic_sample=is_synthetic_sample,
        )

        self._store.save_assessment(claim_id, inv, assessment)
        if emit_progress:
            self._store.update_agent_status(
                claim_id,
                run_state="completed",
                assessment_ready=True,
                can_retry=True,
                iterations_used=iterations,
                active_scenario=active_scenario,
            )
        return assessment
