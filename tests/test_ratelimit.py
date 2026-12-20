import asyncio
import random

import httpx
import pytest

from ac_core.config import Settings
from ac_core.http import Fetcher, RetryableHTTP, UpstreamTimeout
from ac_core.providers.base import ProviderBlocked, RequestSpec
from ac_core.ratelimit import CircuitBreaker, LimiterRegistry, TokenBucket

from .conftest import FakeClock


async def take(bucket, n):
    for _ in range(n):
        await bucket.acquire()


@pytest.mark.parametrize("rps", [15, 10, 12, 1])
def test_bucket_spacing_on_fake_clock(rps):
    c = FakeClock(0)
    b = TokenBucket(rps, clock=c, sleep=c.sleep)
    asyncio.run(take(b, rps + 3 * rps))  # one second of burst, then 3 seconds at the steady rate
    assert c.t == pytest.approx(3.0, rel=1e-6)


def test_default_host_rates():
    assert Settings().rps() == {"google": 15, "youtube": 15, "pinterest": 10, "amazon": 12, "serp": 1}


def test_aimd_halves_and_recovers():
    c = FakeClock(0)
    b = TokenBucket(16, clock=c, sleep=c.sleep)
    b.on_429()
    assert b.rps == 8
    b.on_429(); b.on_429(); b.on_429(); b.on_429()
    assert b.rps == 1  # floor
    c.t += 30
    asyncio.run(take(b, 1))
    assert b.rps == pytest.approx(1.1)
    c.t += 60
    asyncio.run(take(b, 1))
    assert b.rps == pytest.approx(1.1 * 1.1 ** 2)
    c.t += 3600
    asyncio.run(take(b, 1))
    assert b.rps == 16  # capped at base


def test_circuit_breaker():
    c = FakeClock(0)
    br = CircuitBreaker(clock=c)
    for _ in range(4):
        br.record_block()
    assert not br.is_open()
    br.record_success()
    for _ in range(5):
        br.record_block()
    assert br.is_open()
    c.t += 61
    assert not br.is_open()
    # blocks spread over more than 60 s do not open it
    for _ in range(5):
        br.record_block()
        c.t += 20
    assert not br.is_open()


def run_fetch(handler, *, attempts_log):
    c = FakeClock(0)
    reg = LimiterRegistry({"google": 15}, clock=c, sleep=c.sleep)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            f = Fetcher(client, sleep=c.sleep, rng=random.Random(0))
            return await f.get(RequestSpec("https://suggestqueries.google.com/complete/search", {"q": "x"}), reg["google"])

    try:
        return asyncio.run(go()), c, reg
    finally:
        attempts_log.append(c.sleeps)


def test_retry_429_three_attempts_then_raise_and_aimd():
    calls = []

    def h(req):
        calls.append(1)
        return httpx.Response(429)

    log = []
    with pytest.raises(RetryableHTTP):
        run_fetch(h, attempts_log=log)
    assert len(calls) == 3
    waits = [s for s in log[0] if s >= 0.8]
    assert len(waits) == 2 and 0.8 <= waits[0] <= 1.2 and 1.6 <= waits[1] <= 2.0


def test_retry_after_respected_and_capped():
    seq = [httpx.Response(429, headers={"retry-after": "30"}), httpx.Response(200, text="ok")]
    log = []
    res, c, reg = run_fetch(lambda r: seq.pop(0), attempts_log=log)
    assert res.status == 200 and 10.0 in log[0]
    assert reg["google"].bucket.rps == 7.5  # halved by the 429


def test_5xx_retried_then_ok():
    seq = [httpx.Response(503), httpx.Response(500), httpx.Response(200, text="ok")]
    res, _, _ = run_fetch(lambda r: seq.pop(0), attempts_log=[])
    assert res.text == "ok" and seq == []


def test_timeout_retried():
    n = []

    def h(req):
        n.append(1)
        raise httpx.ConnectTimeout("t", request=req)

    with pytest.raises(UpstreamTimeout):
        run_fetch(h, attempts_log=[])
    assert len(n) == 3


@pytest.mark.parametrize("status", [400, 403])
def test_no_retry_for_400_403(status):
    n = []

    def h(req):
        n.append(1)
        return httpx.Response(status)

    if status == 403:
        with pytest.raises(ProviderBlocked):
            run_fetch(h, attempts_log=[])
    else:
        res, _, _ = run_fetch(h, attempts_log=[])
        assert res.status == 400
    assert len(n) == 1
