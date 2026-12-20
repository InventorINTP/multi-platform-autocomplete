from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from ac_core import Pipeline, Settings
from ac_core.cache import MemoryCache
from ac_core.ratelimit import LimiterRegistry

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class FakeClock:
    def __init__(self, t: float = 1000.0):
        self.t = t
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.t

    async def sleep(self, d: float) -> None:
        self.sleeps.append(d)
        self.t += max(0.0, d)


class FakeUpstream:
    """Answers each platform's endpoint with suggestions derived from the query text.

    `fail[platform] = status` makes that platform answer with the status (403, 429, 500, "parse", "timeout").
    """

    def __init__(self):
        self.fail: dict[str, object] = {}
        self.calls: list[tuple[str, str]] = []
        self.serp_body = fixture("serp_paa.html")
        self.serp_status = 200

    def _platform(self, req: httpx.Request) -> str:
        host = req.url.host
        q = parse_qs(urlparse(str(req.url)).query)
        if host == "suggestqueries.google.com":
            return "youtube" if q.get("ds") == ["yt"] else "google"
        if host == "www.pinterest.com":
            return "pinterest"
        if host.startswith("completion.amazon."):
            return "amazon"
        if host == "www.google.com":
            return "serp"
        raise AssertionError(f"unexpected host {host}")

    def handler(self, req: httpx.Request) -> httpx.Response:
        p = self._platform(req)
        qs = parse_qs(urlparse(str(req.url)).query)
        if p == "serp":
            self.calls.append((p, qs["q"][0]))
            return httpx.Response(self.serp_status, text=self.serp_body)
        if p == "pinterest":
            query = json.loads(qs["data"][0])["options"]["term"]
        elif p == "amazon":
            query = qs["prefix"][0]
        else:
            query = qs["q"][0]
        self.calls.append((p, query))
        f = self.fail.get(p)
        if f == "timeout":
            raise httpx.ReadTimeout("slow", request=req)
        if f == "parse":
            return httpx.Response(200, text="<html>not json</html>")
        if isinstance(f, int):
            return httpx.Response(f, text="no")
        base = query.lower()
        texts = [base, f"{base} ideas", f"how to {base}", f"{base} near me", f"best {base}"]
        if p == "google":
            return httpx.Response(200, json=[query, texts, [""] * 5, [],
                                             {"google:suggestrelevance": [1300, 900, 700, 600, 500],
                                              "google:suggesttype": ["QUERY"] * 5}])
        if p == "youtube":
            return httpx.Response(200, json=[query, [f"{base} tutorial", base, f"{base} ideas"], [], {}])
        if p == "pinterest":
            items = [{"query": t, "type": "query"} for t in (f"{base} aesthetic", f"{base} ideas")]
            items.insert(1, {"type": "user", "label": "someone"})
            return httpx.Response(200, json={"resource_response": {"data": {"items": items}}})
        return httpx.Response(200, json={"suggestions": [{"value": f"{base} set"}, {"value": f"{base} ideas"}]})


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def upstream() -> FakeUpstream:
    return FakeUpstream()


def make_pipeline(upstream: FakeUpstream, clock: FakeClock, *, cache=None, settings: Settings | None = None) -> Pipeline:
    s = settings or Settings(cache_backend="none")
    return Pipeline(s, cache=cache, transport=httpx.MockTransport(upstream.handler),
                    limiters=LimiterRegistry(s.rps(), clock=clock, sleep=clock.sleep),
                    sleep=clock.sleep, clock=clock)


@pytest.fixture
def pipeline(upstream, clock) -> Pipeline:
    return make_pipeline(upstream, clock, cache=MemoryCache(clock=clock))
