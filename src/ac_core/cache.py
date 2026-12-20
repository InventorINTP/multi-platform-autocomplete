"""Per-query suggestion cache (spec 4.6): 7-day TTL, 10 minutes for empty results.

Backends: memory, SQLite (WAL), Redis (optional `redis` package), Apify key-value store (callables).
Only successful responses are cached; blocked/failed queries are not, so their warnings stay accurate.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Protocol

from .normalize import normalize_key


def cache_key(platform: str, country: str, language: str, expansion: str, query: str) -> str:
    raw = f"v1|ac|{platform}|{country}|{language}|{expansion.strip()}|{normalize_key(query)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


class Cache(Protocol):
    async def get(self, key: str) -> list[dict] | None: ...
    async def set(self, key: str, value: list[dict], ttl: float) -> None: ...


class NullCache:
    async def get(self, key):
        return None

    async def set(self, key, value, ttl):
        return None


class MemoryCache:
    def __init__(self, clock: Callable[[], float] = time.time):
        self.clock = clock
        self.data: dict[str, tuple[float, list[dict]]] = {}

    async def get(self, key):
        v = self.data.get(key)
        if not v:
            return None
        if v[0] < self.clock():
            self.data.pop(key, None)
            return None
        return v[1]

    async def set(self, key, value, ttl):
        self.data[key] = (self.clock() + ttl, value)


class SQLiteCache:
    def __init__(self, path: str, clock: Callable[[], float] = time.time):
        self.clock = clock
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("CREATE TABLE IF NOT EXISTS cache (k TEXT PRIMARY KEY, exp REAL, v TEXT)")
        self.lock = threading.Lock()

    async def get(self, key):
        with self.lock:
            row = self.conn.execute("SELECT exp, v FROM cache WHERE k=?", (key,)).fetchone()
        if not row or row[0] < self.clock():
            return None
        return json.loads(row[1])

    async def set(self, key, value, ttl):
        with self.lock:
            self.conn.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?)",
                              (key, self.clock() + ttl, json.dumps(value, ensure_ascii=False)))
            self.conn.commit()


class RedisCache:
    def __init__(self, url: str):
        import redis.asyncio as redis  # optional dependency

        self.r = redis.from_url(url)

    async def get(self, key):
        v = await self.r.get(f"ac:{key}")
        return json.loads(v) if v else None

    async def set(self, key, value, ttl):
        await self.r.set(f"ac:{key}", json.dumps(value, ensure_ascii=False), ex=max(1, int(ttl)))


class KVStoreCache:
    """Apify key-value store: values carry their own expiry."""

    def __init__(self, get_value: Callable[[str], Awaitable[Any]], set_value: Callable[[str, Any], Awaitable[None]],
                 clock: Callable[[], float] = time.time):
        self.get_value, self.set_value, self.clock = get_value, set_value, clock

    async def get(self, key):
        v = await self.get_value(f"cache-{key}")
        if not isinstance(v, dict) or v.get("exp", 0) < self.clock():
            return None
        return v.get("v")

    async def set(self, key, value, ttl):
        await self.set_value(f"cache-{key}", {"exp": self.clock() + ttl, "v": value})


def make_cache(backend: str, *, path: str = "./data/cache.db", redis_url: str = "") -> Cache:
    if backend == "sqlite":
        return SQLiteCache(path)
    if backend == "redis":
        return RedisCache(redis_url)
    if backend == "memory":
        return MemoryCache()
    return NullCache()
