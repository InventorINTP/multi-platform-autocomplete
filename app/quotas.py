"""Monthly keyword-row quota (reserve -> settle -> refund) and per-account rps (spec 5.3)."""
from __future__ import annotations

import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from ac_core.errors import AppError, ErrorCode


def month_key(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m")


def next_reset(now: float) -> str:
    d = datetime.fromtimestamp(now, timezone.utc)
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return datetime(y, m, 1, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


class QuotaStore:
    """SQLite counter `acq:{acct}:{YYYY-MM}`. `:memory:` for tests."""

    def __init__(self, path: str = ":memory:", clock: Callable[[], float] = time.time):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("CREATE TABLE IF NOT EXISTS usage (k TEXT PRIMARY KEY, used INTEGER NOT NULL)")
        self.lock = threading.Lock()
        self.clock = clock

    def _key(self, acct: str) -> str:
        return f"acq:{acct}:{month_key(self.clock())}"

    def used(self, acct: str) -> int:
        with self.lock:
            row = self.conn.execute("SELECT used FROM usage WHERE k=?", (self._key(acct),)).fetchone()
        return row[0] if row else 0

    def _add(self, acct: str, n: int) -> None:
        self.conn.execute("INSERT INTO usage VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET used = MAX(0, used + ?)",
                          (self._key(acct), max(0, n), n))
        self.conn.commit()

    def reserve(self, acct: str, n: int, limit: int) -> None:
        with self.lock:
            row = self.conn.execute("SELECT used FROM usage WHERE k=?", (self._key(acct),)).fetchone()
            used = row[0] if row else 0
            if used + n > limit:
                raise AppError(ErrorCode.QUOTA_EXCEEDED,
                               f"monthly keyword quota exhausted ({used}/{limit} used; this request reserves {n})",
                               extra={"usage": {"keywords_used": used, "keywords_limit": limit,
                                                "keywords_remaining": max(0, limit - used)}})
            self._add(acct, n)

    def settle(self, acct: str, reserved: int, actual: int, limit: int) -> int:
        """Charge `actual` instead of `reserved`. If actual > reserved, only what fits the quota is
        charged; the caller truncates rows to the returned number."""
        with self.lock:
            row = self.conn.execute("SELECT used FROM usage WHERE k=?", (self._key(acct),)).fetchone()
            used = row[0] if row else 0
            room = max(0, limit - used)
            allowed = actual if actual <= reserved else reserved + min(actual - reserved, room)
            self._add(acct, allowed - reserved)
            return allowed

    def refund(self, acct: str, n: int) -> None:
        with self.lock:
            self._add(acct, -n)


class RpsLimiter:
    """Per-account token bucket; refuses instead of waiting."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.state: dict[str, tuple[float, float]] = {}

    def check(self, acct: str, rps: float) -> float:
        now = self.clock()
        tokens, ts = self.state.get(acct, (rps, now))
        tokens = min(rps, tokens + (now - ts) * rps)
        if tokens < 1:
            self.state[acct] = (tokens, now)
            raise AppError(ErrorCode.RATE_LIMITED, f"rate limit of {rps:g} requests/second exceeded", retry_after=1)
        self.state[acct] = (tokens - 1, now)
        return tokens - 1
