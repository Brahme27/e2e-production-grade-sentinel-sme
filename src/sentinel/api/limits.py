"""Per-caller request limits (sliding one-minute window, in process).

Scoring is cheap once a company's accounts are cached, but a first look-up fetches a
document from Companies House and a memo calls an LLM, so both need a ceiling. The caller is
identified by its API key (hashed, never stored in clear), or by IP address when no key is
configured. One API process per task keeps the counts honest; with several replicas, put
the same limit on the load balancer instead.
"""

from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

WINDOW_SECONDS = 60.0
MAX_CALLERS = 10_000  # beyond this, callers idle for a full window are forgotten


class SlidingWindowLimiter:
    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self._hits: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> tuple[bool, int]:
        """Record a request; return (allowed, seconds until the next one would be allowed)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            if len(self._hits) > MAX_CALLERS:
                stale = [k for k, v in self._hits.items() if not v or now - v[-1] >= WINDOW_SECONDS]
                for k in stale:
                    del self._hits[k]
            hits = self._hits[key]
            while hits and now - hits[0] >= WINDOW_SECONDS:
                hits.popleft()
            if len(hits) >= self.per_minute:
                return False, max(1, int(WINDOW_SECONDS - (now - hits[0])) + 1)
            hits.append(now)
            return True, 0


def caller(request: Request) -> str:
    """The validated API key when keys are required; otherwise the client address (a header
    the server never checked is not an identity: a fresh value per request would bypass
    the limit)."""
    key = request.headers.get("x-api-key")
    if key and request.app.state.settings.api_key is not None:
        return "key:" + hashlib.sha256(key.encode()).hexdigest()[:16]
    return "ip:" + (request.client.host if request.client else "unknown")


def _enforce(limiter: SlidingWindowLimiter, request: Request) -> None:
    allowed, retry_after = limiter.allow(caller(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )


def limit_requests(request: Request) -> None:
    """Every /v1 call."""
    _enforce(request.app.state.limiter, request)


def limit_memos(request: Request) -> None:
    """Memo generation (each one is up to three LLM calls)."""
    _enforce(request.app.state.memo_limiter, request)
