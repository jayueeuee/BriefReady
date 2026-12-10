"""In-memory sliding-window rate limiter for AI analysis endpoints."""

from collections import defaultdict, deque
import threading
import time

from fastapi import Depends, HTTPException, status

from backend.core.config import Settings, get_settings
from backend.core.dependencies import get_current_user
from backend.models.user import User


class SlidingWindowRateLimiter:
    """Thread-safe per-user sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[int, deque[float]] = defaultdict(deque)

    def check(self, key: int, max_requests: int, window_seconds: int) -> None:
        """Raise HTTP 429 if the caller exceeds max_requests within window_seconds."""
        if max_requests <= 0:
            return
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=(
                        f"Rate limit exceeded for AI analysis requests. "
                        f"Please retry in {retry_after} seconds."
                    ),
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        """Clear all recorded timestamps (used in tests)."""
        with self._lock:
            self._buckets.clear()


ai_rate_limiter = SlidingWindowRateLimiter()


def enforce_ai_rate_limit(
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> None:
    """FastAPI dependency enforcing rate limits on AI analysis calls."""
    ai_rate_limiter.check(
        key=current_user.id,
        max_requests=settings.ai_rate_limit_requests,
        window_seconds=settings.ai_rate_limit_window_seconds,
    )
