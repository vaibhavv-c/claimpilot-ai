from __future__ import annotations

import hashlib
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional, Tuple


class PolicyResearchCache:
    """
    Bounded, thread-safe in-memory cache strictly for non-PII manufacturer policy search queries.
    NEVER stores private invoice data or customer details.
    Supports singleflight deduplication so concurrent identical searches share one API call.
    """

    def __init__(self, ttl_minutes: int = 60, max_entries: int = 120) -> None:
        self._ttl = timedelta(minutes=ttl_minutes)
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._entries: Dict[str, Tuple[datetime, str, List[dict]]] = {}
        self._inflight: Dict[str, threading.Lock] = {}
        self._hits = 0
        self._misses = 0

    @staticmethod
    def _make_key(query: str, include_domains: Optional[List[str]], search_depth: str) -> str:
        doms = ",".join(sorted(d.lower() for d in (include_domains or [])))
        raw = f"{search_depth}|{doms}|{query.strip().lower()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

    def get(
        self, query: str, include_domains: Optional[List[str]], search_depth: str
    ) -> Optional[Tuple[str, List[dict]]]:
        key = self._make_key(query, include_domains, search_depth)
        now = datetime.now(timezone.utc)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return None
            stored_at, retrieval_date, items = entry
            if (now - stored_at) > self._ttl:
                self._entries.pop(key, None)
                self._misses += 1
                return None
            self._hits += 1
            return retrieval_date, [dict(i) for i in items]

    def set(
        self,
        query: str,
        include_domains: Optional[List[str]],
        search_depth: str,
        retrieval_date: str,
        items: List[dict],
    ) -> None:
        key = self._make_key(query, include_domains, search_depth)
        now = datetime.now(timezone.utc)
        with self._lock:
            if len(self._entries) >= self._max_entries:
                oldest = sorted(self._entries.items(), key=lambda kv: kv[1][0])[0][0]
                self._entries.pop(oldest, None)
            self._entries[key] = (now, retrieval_date, [dict(i) for i in items])

    def get_or_fetch(
        self,
        query: str,
        include_domains: Optional[List[str]],
        search_depth: str,
        fetcher: Callable[[], Tuple[str, List[dict]]],
        *,
        force_refresh: bool = False,
    ) -> Tuple[bool, str, List[dict]]:
        """
        Singleflight cache lookup: returns (from_cache, retrieval_date, items).
        Prevents simultaneous identical requests from triggering duplicate Tavily calls.
        Never caches failed fetcher calls.
        """
        key = self._make_key(query, include_domains, search_depth)
        if not force_refresh:
            cached = self.get(query, include_domains, search_depth)
            if cached is not None:
                return True, cached[0], cached[1]

        with self._lock:
            key_lock = self._inflight.setdefault(key, threading.Lock())

        with key_lock:
            if not force_refresh:
                cached = self.get(query, include_domains, search_depth)
                if cached is not None:
                    return True, cached[0], cached[1]
            retrieval_date, items = fetcher()
            if items:
                self.set(query, include_domains, search_depth, retrieval_date, items)
            return False, retrieval_date, [dict(i) for i in items]

    def invalidate(
        self, query: str, include_domains: Optional[List[str]], search_depth: str
    ) -> bool:
        key = self._make_key(query, include_domains, search_depth)
        with self._lock:
            return self._entries.pop(key, None) is not None

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {
                "entries": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
            }

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._hits = 0
            self._misses = 0
