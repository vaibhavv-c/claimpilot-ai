from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass
from typing import Callable, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

RetryCallback = Callable[[int, int, float, "RetryDecision"], None]


@dataclass(frozen=True)
class RetryDecision:
    retryable: bool
    reason: str
    fallback_eligible: bool = False
    retry_after_seconds: Optional[float] = None


def extract_retry_after_seconds(exc: Exception) -> Optional[float]:
    """Best-effort parser for numeric Retry-After headers on SDK/HTTP errors."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) if response is not None else None
    if not headers:
        return None
    raw = None
    try:
        raw = headers.get("Retry-After") or headers.get("retry-after")
    except Exception:
        return None
    if raw is None:
        return None
    try:
        value = float(str(raw).strip())
        if value >= 0:
            return value
    except (TypeError, ValueError):
        return None
    return None


def _extract_status_code(exc: Exception) -> Optional[int]:
    code = getattr(exc, "code", None)
    if isinstance(code, int):
        return code
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        return status_code
    response = getattr(exc, "response", None)
    if response is not None:
        resp_code = getattr(response, "status_code", None)
        if isinstance(resp_code, int):
            return resp_code
    return None


def classify_gemini_error(exc: Exception) -> RetryDecision:
    """Classify Gemini API/network failures into retryable vs non-retryable categories."""
    status = _extract_status_code(exc)
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    retry_after = extract_retry_after_seconds(exc)

    # Non-retryable authentication / authorization failures
    if status in (401, 403) or "api_key_invalid" in msg or "unauthenticated" in msg or "permission_denied" in msg:
        return RetryDecision(retryable=False, reason="auth_error", fallback_eligible=False)

    # Unsupported / missing model — don't waste retries on the exact same model, but allow lighter model fallback
    if status == 404 or "model" in msg and "not found" in msg:
        return RetryDecision(retryable=False, reason="model_not_found", fallback_eligible=True)

    # Bad request / malformed payload
    if status == 400 or "invalid_argument" in msg:
        return RetryDecision(retryable=False, reason="invalid_request", fallback_eligible=False)

    # Permanent quota / billing exhaustion (e.g. limit: 0 or billing disabled)
    if status == 429 and ("billing" in msg or "limit: 0" in msg or "daily quota" in msg):
        return RetryDecision(retryable=False, reason="quota_exhausted", fallback_eligible=True)

    # Transient rate limit
    if status == 429 or "rate limit" in msg or "resource_exhausted" in msg:
        return RetryDecision(
            retryable=True,
            reason="rate_limited",
            fallback_eligible=True,
            retry_after_seconds=retry_after,
        )

    # Temporary upstream / server overload
    if status in (500, 502, 503, 504) or "overloaded" in msg or "unavailable" in msg or "service unavailable" in msg:
        return RetryDecision(
            retryable=True,
            reason="server_unavailable",
            fallback_eligible=True,
            retry_after_seconds=retry_after,
        )

    # Network timeouts and transient resets
    if (
        isinstance(exc, (TimeoutError, ConnectionError))
        or "timeout" in name
        or "timed out" in msg
        or "connection" in name
        or "connection reset" in msg
        or "temporarily unavailable" in msg
    ):
        return RetryDecision(retryable=True, reason="timeout_or_network", fallback_eligible=True)

    return RetryDecision(retryable=False, reason="unexpected_error", fallback_eligible=True)


def classify_tavily_error(exc: Exception) -> RetryDecision:
    """Classify Tavily failures. Tavily errors NEVER trigger Gemini model fallback."""
    status = _extract_status_code(exc)
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    retry_after = extract_retry_after_seconds(exc)

    if status in (401, 403) or "invalid api key" in msg or "unauthorized" in msg:
        return RetryDecision(retryable=False, reason="auth_error", fallback_eligible=False)

    if status in (400, 404):
        return RetryDecision(retryable=False, reason="invalid_request", fallback_eligible=False)

    if status == 429 or "429" in msg or "rate limit" in msg:
        return RetryDecision(
            retryable=True,
            reason="rate_limited",
            fallback_eligible=False,
            retry_after_seconds=retry_after,
        )

    if (
        status in (500, 502, 503, 504)
        or any(code in msg for code in ("500", "502", "503", "504"))
        or isinstance(exc, (TimeoutError, ConnectionError))
        or "timeout" in name
        or "timed out" in msg
        or "connection" in name
    ):
        return RetryDecision(
            retryable=True,
            reason="transient_search_error",
            fallback_eligible=False,
            retry_after_seconds=retry_after,
        )

    return RetryDecision(retryable=False, reason="search_error", fallback_eligible=False)


def run_with_retries(
    operation: Callable[[int], T],
    *,
    classify_error: Callable[[Exception], RetryDecision],
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 8.0,
    service_name: str = "external_service",
    on_retry: Optional[RetryCallback] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> tuple[T, int]:
    """
    Execute `operation(attempt_number)` with capped exponential backoff + jitter.
    Returns `(result, retries_used)`. Re-raises the last exception on exhaustion
    or immediately on non-retryable errors.
    """
    total_attempts = max(1, int(max_attempts))
    retries_used = 0
    last_exc: Optional[Exception] = None

    for attempt in range(1, total_attempts + 1):
        if cancel_check and cancel_check():
            raise InterruptedError("Operation cancelled by user.")
        try:
            return operation(attempt), retries_used
        except Exception as exc:
            last_exc = exc
            decision = classify_error(exc)
            if not decision.retryable or attempt >= total_attempts:
                logger.warning(
                    "%s stopped after attempt %d/%d (retryable=%s, reason=%s)",
                    service_name,
                    attempt,
                    total_attempts,
                    decision.retryable,
                    decision.reason,
                )
                raise

            retries_used += 1
            if decision.retry_after_seconds is not None:
                delay = min(max_delay, max(0.1, decision.retry_after_seconds))
            else:
                jitter = random.uniform(0.8, 1.25)
                delay = min(max_delay, max(0.0, base_delay * (2 ** (attempt - 1)) * jitter))

            logger.info(
                "%s retrying (attempt %d/%d) in %.2fs (reason=%s)",
                service_name,
                attempt + 1,
                total_attempts,
                delay,
                decision.reason,
            )
            if on_retry is not None:
                on_retry(attempt + 1, total_attempts, delay, decision)
            if delay > 0:
                sleep_fn(delay)

    assert last_exc is not None
    raise last_exc
