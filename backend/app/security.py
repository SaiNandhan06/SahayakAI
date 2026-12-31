"""Sessions, rate limits, request size limits and security headers."""

import threading
import time
from collections import deque

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.responses import JSONResponse

from app import db
from app.config import settings

_bearer = HTTPBearer(auto_error=False)


class RateLimiter:
    """Sliding window held in memory. Enough for one process; use Redis if you run several."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_s: int) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:
                self._hits = {k: v for k, v in self._hits.items() if v and now - v[-1] < 3600}
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= window_s:
                hits.popleft()
            if len(hits) >= limit:
                wait = int(window_s - (now - hits[0])) + 1
                raise HTTPException(429, f"Too many requests. Try again in {wait} seconds.", headers={"Retry-After": str(wait)})
            hits.append(now)

    def reset(self) -> None:
        self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    if settings.trust_proxy:
        # The last entry is added by our own proxy; earlier ones can be faked by the caller.
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


def current_session(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    # Limit by address first, so guessing tokens is throttled too.
    limiter.check(f"api:{client_ip(request)}", settings.api_per_minute, 60)
    session_id = db.resolve_session(credentials.credentials) if credentials else None
    if session_id is None:
        raise HTTPException(401, "Your session has expired.")
    return session_id


def security_headers() -> dict[str, str]:
    return {
        "Content-Security-Policy": (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
            f"connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors {settings.frame_ancestors}"
        ),
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    }


class GuardMiddleware:
    """Rejects oversized bodies and adds security headers. Plain ASGI, so streaming is not buffered."""

    def __init__(self, app) -> None:
        self.app = app
        self.headers = [(k.lower().encode(), v.encode()) for k, v in security_headers().items()]

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        docs_page = settings.enable_docs and scope["path"] in {"/docs", "/openapi.json"}

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                extra = [h for h in self.headers if not (docs_page and h[0] == b"content-security-policy")]
                if scope["path"].startswith("/api/"):
                    extra.append((b"cache-control", b"no-store"))
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        headers = dict(scope["headers"])
        length = headers.get(b"content-length")
        if b"transfer-encoding" in headers and length is None:
            return await JSONResponse({"detail": "Content-Length is required."}, 411)(scope, receive, send_with_headers)
        if length is not None and (not length.isdigit() or int(length) > settings.max_body_bytes):
            return await JSONResponse({"detail": "The request is too large."}, 413)(scope, receive, send_with_headers)
        await self.app(scope, receive, send_with_headers)
