import asyncio

from ac_core import build_options
from ac_core.cache import KVStoreCache, MemoryCache, SQLiteCache, cache_key

from .conftest import FakeClock, make_pipeline


def test_key_deterministic_and_normalised():
    a = cache_key("google", "US", "en", "seed", "Ceramic  Mug")
    assert a == cache_key("google", "US", "en", "seed ", "ceramic mug") and len(a) == 32
    assert a != cache_key("youtube", "US", "en", "seed", "ceramic mug")
    assert a != cache_key("google", "GB", "en", "seed", "ceramic mug")


def test_backends_ttl(tmp_path):
    c = FakeClock(0)
    store = {}

    async def gv(k):
        return store.get(k)

    async def sv(k, v):
        store[k] = v

    for cache in (MemoryCache(clock=c), SQLiteCache(str(tmp_path / "c.db"), clock=c), KVStoreCache(gv, sv, clock=c)):
        c.t = 0
        asyncio.run(cache.set("k", [{"a": 1}], 7 * 86400))
        asyncio.run(cache.set("e", [], 600))
        assert asyncio.run(cache.get("k")) == [{"a": 1}] and asyncio.run(cache.get("e")) == []
        c.t = 601
        assert asyncio.run(cache.get("e")) is None and asyncio.run(cache.get("k")) == [{"a": 1}]
        c.t = 7 * 86400 + 1
        assert asyncio.run(cache.get("k")) is None


def test_second_run_hits_cache(upstream, clock):
    p = make_pipeline(upstream, clock, cache=MemoryCache(clock=clock))
    o = build_options({"seeds": ["mug"], "expansion": "seed_only"})
    r1 = asyncio.run(p.run(o))
    n = len(upstream.calls)
    r2 = asyncio.run(p.run(o))
    assert n == 4 and len(upstream.calls) == 4  # no new upstream calls
    assert r2.summary["counts"]["cache_hits"] == 4
    assert [r.keyword for r in r1.rows] == [r.keyword for r in r2.rows]


def test_failures_not_cached(upstream, clock):
    p = make_pipeline(upstream, clock, cache=MemoryCache(clock=clock))
    o = build_options({"seeds": ["mug"], "expansion": "seed_only", "platforms": ["google", "amazon"]})
    upstream.fail["amazon"] = 403
    asyncio.run(p.run(o))
    upstream.fail.clear()
    r = asyncio.run(p.run(o))
    assert r.summary["counts"]["cache_hits"] == 1 and "amazon" in r.rows[0].platforms or any(
        "amazon" in x.platforms for x in r.rows)
