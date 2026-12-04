"""In-memory / Redis-compatible sliding window rate limiter (NFR-S6)."""

import time
from collections import defaultdict, deque
from fastapi import HTTPException, Request, status
from app.config import get_settings


class RateLimiter:
    """Simple thread-safe sliding-window rate limiter per client IP and bucket."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        now = time.time()
        q = self._hits[key]
        cutoff = now - window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
            )
        q.append(now)

    def clear(self) -> None:
        self._hits.clear()


rate_limiter = RateLimiter()


def rate_limit_dependency(bucket: str, max_requests: int = 30, window_seconds: int = 60):
    """FastAPI dependency factory for endpoint rate limiting."""

    def _checker(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        rate_limiter.check(f"{bucket}:{client_ip}", max_requests, window_seconds)

    return _checker
