"""Per-client request limit for the public analysis endpoints.

Counts live in the memory of one server instance. On serverless hosting several instances do not share
them, so this slows down a single noisy client; it is not a hard global quota.
"""
import math
import time
from collections import deque

from fastapi import Request
from fastapi.responses import JSONResponse

from .security import is_hosted

MAX_REQUESTS = 30
WINDOW_SECONDS = 60
MAX_CLIENTS = 10_000
LIMITED_PATHS = ("/api/analyze", "/api/redact")


class SlidingWindow:
    def __init__(self, limit: int = MAX_REQUESTS, window: float = WINDOW_SECONDS, max_clients: int = MAX_CLIENTS):
        self.limit = limit
        self.window = window
        self.max_clients = max_clients
        self.hits: dict[str, deque[float]] = {}

    def retry_after(self, key: str, now: float) -> int:
        """Record a request. Return 0 if it is allowed, else the seconds until the next one is."""
        hits = self.hits.pop(key, None) or deque()
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        allowed = len(hits) < self.limit
        if allowed:
            hits.append(now)
        if len(self.hits) >= self.max_clients:
            del self.hits[next(iter(self.hits))]  # least recently seen
        self.hits[key] = hits
        return 0 if allowed else max(1, math.ceil(hits[0] + self.window - now))


limiter = SlidingWindow()


def client_key(request: Request) -> str:
    # Vercel sets these itself and overwrites anything the caller sends.
    forwarded = request.headers.get("x-vercel-forwarded-for") or request.headers.get("x-real-ip")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def rate_limit(request: Request, call_next):
    """Refuse before the upload is read. Only on the hosted service; local runs are not limited."""
    if is_hosted() and request.method == "POST" and request.url.path.rstrip("/") in LIMITED_PATHS:
        wait = limiter.retry_after(client_key(request), time.monotonic())
        if wait:
            return JSONResponse(
                {"detail": "Too many requests. Please wait a minute and try again."},
                status_code=429,
                headers={"Retry-After": str(wait)},
            )
    return await call_next(request)
