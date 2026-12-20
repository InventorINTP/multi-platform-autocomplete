"""Shared httpx AsyncClient, UA rotation, and retries (tenacity) for 429 / 5xx / socket timeouts only."""
from __future__ import annotations

import asyncio
import itertools
import random
from dataclasses import dataclass

import httpx
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt

from .providers.base import ProviderBlocked, RequestSpec

try:  # httpcore can leak h2's own error when a shared HTTP/2 connection closes under concurrent streams
    from h2.exceptions import ProtocolError as _H2ProtocolError
except ImportError:  # pragma: no cover - h2 is installed with httpx[http2]
    class _H2ProtocolError(Exception):
        pass

_SOCKET_ERRORS = (httpx.TransportError, _H2ProtocolError)
from .ratelimit import HostLimiter, Sleep

MAX_BODY = 2 * 1024 * 1024
MAX_ATTEMPTS = 3
DEFAULT_UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
]


class RetryableHTTP(Exception):
    def __init__(self, status: int | None, retry_after: float | None = None, msg: str = ""):
        super().__init__(msg or f"HTTP {status}")
        self.status = status
        self.retry_after = retry_after


class UpstreamTimeout(Exception):
    pass


@dataclass
class Fetched:
    status: int
    text: str
    location: str = ""


def make_client(*, timeout: float = 10.0, proxy: str | None = None,
                transport: httpx.AsyncBaseTransport | None = None) -> httpx.AsyncClient:
    kw: dict = {"timeout": timeout, "follow_redirects": False, "http2": transport is None}
    if transport is not None:
        kw["transport"] = transport
    elif proxy:
        kw["proxy"] = proxy
    return httpx.AsyncClient(**kw)


class Fetcher:
    def __init__(self, client: httpx.AsyncClient, *, user_agents: list[str] | None = None,
                 sleep: Sleep = asyncio.sleep, rng: random.Random | None = None):
        self.client = client
        self._uas = itertools.cycle(user_agents or DEFAULT_UAS)
        self.sleep = sleep
        self.rng = rng or random.Random()

    def _wait(self, retry_state) -> float:
        exc = retry_state.outcome.exception()
        ra = getattr(exc, "retry_after", None)
        if ra is not None:
            return min(10.0, max(0.0, ra))
        n = retry_state.attempt_number  # 1, 2 -> 0.8, 1.6 (+ jitter)
        return 0.8 * (2 ** (n - 1)) + self.rng.uniform(0, 0.4)

    async def get(self, spec: RequestSpec, limiter: HostLimiter, *, timeout: float | None = None,
                  allow_redirect_status: bool = False) -> Fetched:
        """GET with the host limiter. Raises ProviderBlocked (403/captcha), RetryableHTTP / UpstreamTimeout
        after the last attempt, or returns the response (200, or 3xx when allow_redirect_status)."""
        async for attempt in AsyncRetrying(stop=stop_after_attempt(MAX_ATTEMPTS), wait=self._wait,
                                           retry=retry_if_exception_type((RetryableHTTP, UpstreamTimeout)),
                                           sleep=self.sleep, reraise=True):
            with attempt:
                return await self._once(spec, limiter, timeout, allow_redirect_status)
        raise AssertionError("unreachable")

    async def _once(self, spec: RequestSpec, limiter: HostLimiter, timeout: float | None, allow_redirect: bool) -> Fetched:
        headers = {"User-Agent": next(self._uas), **spec.headers}
        async with limiter:
            try:
                r = await self.client.get(spec.url, params=spec.params, headers=headers,
                                          **({"timeout": timeout} if timeout else {}))
            except _SOCKET_ERRORS as e:
                raise UpstreamTimeout(f"{type(e).__name__}: {e}") from e
        if r.status_code == 429:
            limiter.bucket.on_429()
            ra = r.headers.get("retry-after")
            raise RetryableHTTP(429, float(ra) if ra and ra.replace(".", "", 1).isdigit() else None)
        if r.status_code >= 500:
            raise RetryableHTTP(r.status_code)
        if r.status_code == 403:
            raise ProviderBlocked("HTTP 403")
        if 300 <= r.status_code < 400 and allow_redirect:
            return Fetched(r.status_code, "", r.headers.get("location", ""))
        if len(r.content) > MAX_BODY:
            raise ProviderBlocked("response body over 2 MB")
        return Fetched(r.status_code, r.text, r.headers.get("location", ""))
