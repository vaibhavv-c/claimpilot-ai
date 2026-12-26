from __future__ import annotations


class AppError(Exception):
    """Base structured application error mapped to JSON error responses."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        fallback_eligible: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable or status_code in (429, 502, 503, 504)
        self.fallback_eligible = fallback_eligible
