from __future__ import annotations

import logging
from typing import Any, Callable, List, Optional, Type, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.exceptions import AppError
from app.utils.retry import RetryCallback, classify_gemini_error, run_with_retries

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiService:
    """Thin, reliable wrapper around the official google-genai SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Optional[genai.Client] = None

    @property
    def is_configured(self) -> bool:
        return self._settings.gemini_configured

    @property
    def primary_model(self) -> str:
        return self._settings.gemini_model

    @property
    def fallback_model(self) -> str:
        return self._settings.gemini_fallback_model

    def _get_client(self) -> genai.Client:
        if not self._settings.gemini_configured:
            raise AppError(
                503,
                "GEMINI_NOT_CONFIGURED",
                "Gemini API key is not configured on the backend. Add GEMINI_API_KEY in backend/.env or enable DEMO_MODE=true.",
            )
        if self._client is None:
            http_options = types.HttpOptions(
                timeout=int(self._settings.gemini_timeout_seconds * 1000)
            )
            self._client = genai.Client(
                api_key=self._settings.gemini_api_key,
                http_options=http_options,
            )
        return self._client

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_parts: List[Any],
        response_schema: Type[T],
        temperature: float = 0.1,
        max_output_tokens: int = 2048,
        model_override: Optional[str] = None,
        on_retry: Optional[RetryCallback] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> T:
        client = self._get_client()
        target_model = (model_override or self._settings.gemini_model).strip() or self._settings.gemini_model
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        attempts = max(1, self._settings.max_retries + 1)

        def _invoke(_attempt: int) -> T:
            response = client.models.generate_content(
                model=target_model,
                contents=user_parts,
                config=config,
            )
            raw_text = (getattr(response, "text", None) or "").strip()
            if not raw_text:
                raise AppError(
                    502,
                    "GEMINI_EMPTY_RESPONSE",
                    "The AI service returned an empty response. Please try again.",
                    retryable=True,
                    fallback_eligible=True,
                )
            try:
                return response_schema.model_validate_json(raw_text)
            except ValidationError as exc:
                logger.warning("Gemini returned JSON failing schema validation: %s", exc.errors()[:2])
                raise AppError(
                    502,
                    "GEMINI_INVALID_OUTPUT",
                    "The AI service returned an unexpected format. Please try again.",
                    retryable=False,
                    fallback_eligible=True,
                ) from exc

        try:
            result, _retries = run_with_retries(
                _invoke,
                classify_error=lambda exc: classify_gemini_error(exc)
                if not isinstance(exc, AppError)
                else _app_error_retry_decision(exc),
                max_attempts=attempts,
                base_delay=self._settings.retry_backoff_base_seconds,
                service_name=f"gemini:{target_model}",
                on_retry=on_retry,
                cancel_check=cancel_check,
            )
            return result
        except AppError:
            raise
        except InterruptedError as exc:
            raise AppError(499, "CANCELLED", "Request cancelled by user.", retryable=False) from exc
        except genai_errors.APIError as exc:
            decision = classify_gemini_error(exc)
            if decision.reason == "auth_error":
                raise AppError(
                    502,
                    "GEMINI_AUTH_ERROR",
                    "Gemini authentication failed. Please check the backend API key configuration.",
                    retryable=False,
                    fallback_eligible=False,
                ) from exc
            if decision.reason == "model_not_found":
                raise AppError(
                    502,
                    "GEMINI_MODEL_UNAVAILABLE",
                    "The configured AI model is currently unavailable. You can retry with the lighter fallback model.",
                    retryable=False,
                    fallback_eligible=True,
                ) from exc
            if decision.reason == "invalid_request":
                raise AppError(
                    400,
                    "GEMINI_INVALID_REQUEST",
                    "The AI service could not accept this request format. Please review your inputs and try again.",
                    retryable=False,
                    fallback_eligible=False,
                ) from exc
            if decision.reason in ("rate_limited", "quota_exhausted"):
                raise AppError(
                    429,
                    "GEMINI_RATE_LIMITED",
                    "The AI service is experiencing high demand or quota limits. Please retry or try the lighter model.",
                    retryable=decision.retryable,
                    fallback_eligible=True,
                ) from exc
            raise AppError(
                502,
                "GEMINI_SERVICE_ERROR",
                "The Gemini AI service could not complete this request right now. Please retry or try the lighter model.",
                retryable=decision.retryable,
                fallback_eligible=decision.fallback_eligible,
            ) from exc
        except Exception as exc:
            decision = classify_gemini_error(exc)
            if decision.reason == "timeout_or_network":
                raise AppError(
                    502,
                    "GEMINI_TIMEOUT",
                    "The AI service timed out while responding. Please retry or try the lighter model.",
                    retryable=True,
                    fallback_eligible=True,
                ) from exc
            logger.warning("Unexpected Gemini failure: %s", type(exc).__name__)
            raise AppError(
                502,
                "GEMINI_SERVICE_ERROR",
                "Unable to reach the Gemini AI service right now. Please try again.",
                retryable=False,
                fallback_eligible=True,
            ) from exc

    @staticmethod
    def build_bytes_part(data: bytes, mime_type: str) -> Any:
        return types.Part.from_bytes(data=data, mime_type=mime_type)


def _app_error_retry_decision(err: AppError):
    from app.utils.retry import RetryDecision

    return RetryDecision(
        retryable=err.retryable,
        reason=err.code.lower(),
        fallback_eligible=err.fallback_eligible,
    )
