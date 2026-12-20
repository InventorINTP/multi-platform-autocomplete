"""Per-host token buckets with AIMD back-off, concurrency caps and circuit breakers (spec 5.1, 5.2).

Clock and sleep are injectable so tests run on a fake clock.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from .errors import AppError, ErrorCode

Clock = Callable[[], float]
Sleep = Callable[[float], Awaitable[None]]

DEFAULT_CONCURRENCY = {"google": 12, "youtube": 12, "pinterest": 10, "amazon": 10, "serp": 2}
SEMAPHORE_WAIT_MAX = 30.0
AIMD_RECOVERY_PERIOD = 30.0
AIMD_RECOVERY_FACTOR = 1.10
MIN_RPS = 1.0
_EPS = 1e-9
_MIN_SLEEP = 1e-4  # never sleep an amount too small to move the clock


class TokenBucket:
    """Capacity = refill rate (one second of burst). `on_429` halves the rate; it recovers 10% per 30 s."""

    def __init__(self, rps: float, *, clock: Clock = time.monotonic, sleep: Sleep = asyncio.sleep, aimd: bool = True):
        self.base_rps = float(rps)
        self.rps = float(rps)
        self.clock = clock
        self.sleep = sleep
        self.aimd = aimd
        self.tokens = float(rps)
        self.updated = clock()
        self.last_rate_change = self.updated
        self._lock = asyncio.Lock()

    def _recover(self, now: float) -> None:
        if not self.aimd or self.rps >= self.base_rps:
            return
        periods = int((now - self.last_rate_change) // AIMD_RECOVERY_PERIOD)
        if periods > 0:
            self.rps = min(self.base_rps, self.rps * (AIMD_RECOVERY_FACTOR ** periods))
            self.last_rate_change += periods * AIMD_RECOVERY_PERIOD

    def _refill(self, now: float) -> None:
        self.tokens = min(self.rps, self.tokens + (now - self.updated) * self.rps)
        self.updated = now

    async def acquire(self) -> None:
        async with self._lock:
            while True:
                now = self.clock()
                self._recover(now)
                self._refill(now)
                if self.tokens >= 1 - _EPS:  # tolerance: float refill can land at 0.9999999...
                    self.tokens = max(0.0, self.tokens - 1)
                    return
                await self.sleep(max(_MIN_SLEEP, (1 - self.tokens) / self.rps))

    def on_429(self) -> None:
        if not self.aimd:
            return
        now = self.clock()
        self.rps = max(MIN_RPS, self.rps / 2)
        self.tokens = min(self.tokens, self.rps)
        self.last_rate_change = now


@dataclass
class CircuitBreaker:
    """Five consecutive blocks within 60 s open the circuit for 60 s."""

    clock: Clock = time.monotonic
    threshold: int = 5
    window: float = 60.0
    cooldown: float = 60.0
    _blocks: list[float] = field(default_factory=list)
    open_until: float = 0.0

    def is_open(self) -> bool:
        return self.clock() < self.open_until

    def record_block(self) -> None:
        now = self.clock()
        self._blocks = [t for t in self._blocks if now - t <= self.window] + [now]
        if len(self._blocks) >= self.threshold:
            self.open_until = now + self.cooldown
            self._blocks = []

    def record_success(self) -> None:
        self._blocks = []


class HostLimiter:
    def __init__(self, name: str, rps: float, concurrency: int, *, clock: Clock, sleep: Sleep, aimd: bool):
        self.name = name
        self.bucket = TokenBucket(rps, clock=clock, sleep=sleep, aimd=aimd)
        self.semaphore = asyncio.Semaphore(concurrency)
        self.breaker = CircuitBreaker(clock=clock)

    async def __aenter__(self):
        try:
            await asyncio.wait_for(self.semaphore.acquire(), SEMAPHORE_WAIT_MAX)
        except asyncio.TimeoutError as e:
            raise AppError(ErrorCode.UPSTREAM_TIMEOUT, f"waited over {SEMAPHORE_WAIT_MAX}s for a {self.name} slot") from e
        try:
            await self.bucket.acquire()
        except BaseException:
            self.semaphore.release()
            raise
        return self

    async def __aexit__(self, *exc):
        self.semaphore.release()
        return False


class LimiterRegistry:
    """Process-wide limiters, one per bucket (google, youtube, pinterest, amazon, serp)."""

    def __init__(self, rps: dict[str, float], concurrency: dict[str, int] | None = None, *,
                 clock: Clock = time.monotonic, sleep: Sleep = asyncio.sleep, aimd: bool = True):
        conc = {**DEFAULT_CONCURRENCY, **(concurrency or {})}
        self.limiters = {k: HostLimiter(k, v, conc.get(k, 4), clock=clock, sleep=sleep, aimd=aimd) for k, v in rps.items()}

    def __getitem__(self, bucket: str) -> HostLimiter:
        return self.limiters[bucket]
