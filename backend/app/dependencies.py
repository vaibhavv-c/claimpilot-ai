from __future__ import annotations

from functools import lru_cache

from app.config import Settings, get_settings
from app.services.agent_orchestrator import ClaimPilotAgentOrchestrator
from app.services.eligibility_service import EligibilityService
from app.services.email_service import EmailService
from app.services.gemini_service import GeminiService
from app.services.invoice_service import InvoiceService
from app.services.rejection_service import RejectionAssistService
from app.services.tavily_service import TavilyService
from app.services.warranty_service import WarrantyService
from app.storage.claim_store import ClaimStore
from app.storage.policy_cache import PolicyResearchCache
from app.utils.rate_limit import InMemoryRateLimiter


@lru_cache(maxsize=1)
def get_claim_store() -> ClaimStore:
    settings = get_settings()
    return ClaimStore(
        ttl_minutes=settings.claim_ttl_minutes,
        max_entries=settings.max_claims_in_memory,
    )


@lru_cache(maxsize=1)
def get_rate_limiter() -> InMemoryRateLimiter:
    return InMemoryRateLimiter()


@lru_cache(maxsize=1)
def get_gemini_service() -> GeminiService:
    return GeminiService(get_settings())


@lru_cache(maxsize=1)
def get_policy_cache() -> PolicyResearchCache:
    settings = get_settings()
    return PolicyResearchCache(ttl_minutes=settings.policy_cache_ttl_minutes)


@lru_cache(maxsize=1)
def get_tavily_service() -> TavilyService:
    return TavilyService(get_settings(), cache=get_policy_cache())


@lru_cache(maxsize=1)
def get_agent_orchestrator() -> ClaimPilotAgentOrchestrator:
    return ClaimPilotAgentOrchestrator(
        get_settings(),
        get_tavily_service(),
        get_gemini_service(),
        get_claim_store(),
    )


@lru_cache(maxsize=1)
def get_rejection_service() -> RejectionAssistService:
    return RejectionAssistService(get_settings(), get_gemini_service())


@lru_cache(maxsize=1)
def get_warranty_service() -> WarrantyService:
    return WarrantyService(get_settings(), get_tavily_service())


@lru_cache(maxsize=1)
def get_invoice_service() -> InvoiceService:
    return InvoiceService(get_settings(), get_gemini_service(), get_claim_store())


@lru_cache(maxsize=1)
def get_eligibility_service() -> EligibilityService:
    return EligibilityService(
        get_settings(),
        get_warranty_service(),
        get_gemini_service(),
        get_claim_store(),
    )


@lru_cache(maxsize=1)
def get_email_service() -> EmailService:
    return EmailService(get_settings(), get_gemini_service(), get_claim_store())


def get_app_settings() -> Settings:
    return get_settings()
