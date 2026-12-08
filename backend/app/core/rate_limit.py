from collections import defaultdict, deque
from threading import Lock
import time

from fastapi import HTTPException, status


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter (no Redis required)."""

    def __init__(self, max_requests: int = 10, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please wait before trying again.",
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


report_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)
verification_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)

