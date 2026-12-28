"""Limits for the open internet: how often someone may guess a password, how big a
request may be, and a few headers that tell browsers to be careful."""

import math
import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request
from fastapi.responses import JSONResponse

from backend.config import settings


class AttemptLimiter:
    """Counts failed attempts per key (like an IP address) over a sliding window.

    The counts live in this server's memory. That's exact while Shelf runs as one
    server process (Cloud Run with --max-instances 1), and they start again from
    nothing whenever the server restarts.
    """

    def __init__(
        self, limit: int, window: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window = window
        self.clock = clock
        self.attempts: dict[str, deque[float]] = {}
        # Endpoints run in several threads at once, so only one may change the counts.
        self.lock = threading.Lock()

    def _recent(self, key: str, now: float) -> deque[float]:
        """The key's attempts still inside the window. Older ones are forgotten."""
        attempts = self.attempts.setdefault(key, deque())
        while attempts and attempts[0] <= now - self.window:
            attempts.popleft()
        if not attempts:
            del self.attempts[key]
        return attempts

    def seconds_to_wait(self, key: str) -> int:
        """0 if the key may try again now; otherwise how many seconds until it may."""
        with self.lock:
            now = self.clock()
            attempts = self._recent(key, now)
            if len(attempts) < self.limit:
                return 0
            # When the oldest attempt leaves the window, there's room for one more.
            return math.ceil(attempts[0] + self.window - now)

    def failed(self, key: str) -> None:
        """Count one failed attempt."""
        with self.lock:
            now = self.clock()
            self._recent(key, now)
            self.attempts.setdefault(key, deque()).append(now)

    def forget(self, key: str) -> None:
        """Start the key's count again, after it got something right."""
        with self.lock:
            self.attempts.pop(key, None)

    def reset(self) -> None:
        """Forget every count (the tests start each test from nothing)."""
        with self.lock:
            self.attempts.clear()


FIFTEEN_MINUTES = 15 * 60

# Wrong passwords for one account from one address: 5 in 15 minutes.
ACCOUNT_TRIES = AttemptLimiter(limit=5, window=FIFTEEN_MINUTES)
# Wrong passwords from one address, whatever the account: 50 in 15 minutes.
ADDRESS_TRIES = AttemptLimiter(limit=50, window=FIFTEEN_MINUTES)


def client_ip(request: Request) -> str:
    """The visitor's IP address.

    Behind a proxy (Cloud Run has one), the API only sees the proxy's address. Each proxy
    adds the address it saw to the end of the X-Forwarded-For header, so the visitor's is
    that many places from the end. Anything further left was sent by the visitor, who can
    put anything there, so it's never trusted.
    """
    hops = settings.trusted_proxies
    if hops:
        forwarded = request.headers.get("x-forwarded-for", "").split(",")
        addresses = [address.strip() for address in forwarded if address.strip()]
        if len(addresses) >= hops:
            return addresses[-hops]
    return request.client.host if request.client else "unknown"


# The biggest request the API will read: an EPUB (25 MB) and the form around it.
MAX_REQUEST_BYTES = 26 * 1024 * 1024
TOO_BIG = "That's too big to send: the most is 25 MB."


class RequestSizeLimit:
    """Refuses a request whose Content-Length is over the limit, before reading it.

    Uploads are read whole before an endpoint can check their size, so without this,
    anyone could make the server read a gigabyte. (A request without a Content-Length
    still meets Cloud Run's own limit of 32 MiB.)
    """

    def __init__(self, app, max_bytes: int = MAX_REQUEST_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            length = dict(scope["headers"]).get(b"content-length", b"0")
            if not length.isdigit() or int(length) > self.max_bytes:
                response = JSONResponse({"detail": TOO_BIG}, status_code=413)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


# Sent with every answer:
#   nosniff         take Content-Type as it is; never guess that a file is a script
#   DENY            no other site may show Shelf inside a frame (and trick clicks)
#   strict-origin…  other sites see only https://your-site, not the page you came from
SAFETY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
]


class SafetyHeaders:
    """Adds SAFETY_HEADERS to every answer."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *SAFETY_HEADERS]
            await send(message)

        await self.app(scope, receive, send_with_headers)
