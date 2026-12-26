from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request

from app.exceptions import AppError


class InMemoryRateLimiter:
    """Simple sliding-window per-client-IP rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                raise AppError(
                    429,
                    "RATE_LIMIT_EXCEEDED",
                    "Too many requests in a short period. Please wait a moment and try again.",
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


def get_client_key(request: Request, scope: str) -> str:
    host = request.client.host if request.client and request.client.host else "unknown"
    return f"{scope}:{host}"
