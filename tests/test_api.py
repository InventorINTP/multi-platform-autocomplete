import csv
import io

import pytest
from fastapi.testclient import TestClient

from ac_core.config import Settings
from app.main import create_app
from app.quotas import QuotaStore, RpsLimiter

from .conftest import FakeClock, make_pipeline

SECRET = "s3cret"


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


@pytest.fixture
def env(upstream, clock):
    s = Settings(rapidapi_proxy_secret=f"old,{SECRET}", cache_backend="none")
    rps_clock = Clock()
    quota = QuotaStore(":memory:")
    app = create_app(s, pipeline=make_pipeline(upstream, clock, settings=s), quota=quota, rps=RpsLimiter(rps_clock))
    return TestClient(app), quota, rps_clock, upstream


def H(plan="PRO", user="alice"):
    return {"X-RapidAPI-Proxy-Secret": SECRET, "X-RapidAPI-Subscription": plan, "X-RapidAPI-User": user}


BODY = {"seeds": ["ceramic mug"], "expansion": "seed_only"}


def test_health_open(env):
    c, *_ = env
    r = c.get("/v1/health")
    assert r.json()["status"] == "ok" and r.json()["version"] == "1.0.0" and "time" in r.json()


@pytest.mark.parametrize("headers", [{}, {"X-RapidAPI-Proxy-Secret": "nope"}])
def test_auth_403(env, headers):
    c, *_ = env
    r = c.post("/v1/autocomplete", json=BODY, headers=headers)
    assert r.status_code == 403 and r.json()["success"] is False and r.json()["error"]["code"] == "UNAUTHORIZED"
    assert r.json()["request_id"].startswith("req_")


def test_rotated_secret_and_allow_direct(upstream, clock):
    s = Settings(rapidapi_proxy_secret="a,b", allow_direct=True, cache_backend="none")
    c = TestClient(create_app(s, pipeline=make_pipeline(upstream, clock, settings=s), quota=QuotaStore(":memory:")))
    assert c.post("/v1/autocomplete", json=BODY, headers={"X-RapidAPI-Proxy-Secret": "a"}).status_code == 200
    assert c.post("/v1/autocomplete", json=BODY).status_code == 200  # no header, ALLOW_DIRECT=true


def test_success_envelope_and_headers(env):
    c, quota, *_ = env
    r = c.post("/v1/autocomplete", json=BODY, headers=H())
    assert r.status_code == 200
    b = r.json()
    assert b["success"] and b["request_id"].startswith("req_") and b["data"]["rows"]
    row = b["data"]["rows"][0]
    assert {"keyword", "normalized_keyword", "type", "platforms", "per_platform", "score", "intent"} <= set(row)
    n = len(b["data"]["rows"])
    assert b["usage"]["keywords_charged"] == n and b["usage"]["keywords_used"] == n
    assert r.headers["X-Quota-Remaining"] == str(25_000 - n) and "X-RateLimit-Remaining" in r.headers


def test_reserve_settle_refund(env):
    c, quota, rps_clock, upstream = env
    import hashlib

    acct = hashlib.sha256(b"rapidapi|alice").hexdigest()[:24]
    r = c.post("/v1/autocomplete", json=BODY, headers=H())
    n = len(r.json()["data"]["rows"])
    assert quota.used(acct) == n  # reserved 120, refunded 120 - n
    for p in ("google", "youtube", "pinterest", "amazon"):
        upstream.fail[p] = 403
    rps_clock.t += 10
    r = c.post("/v1/autocomplete", json=BODY, headers=H())
    assert r.status_code == 502 and r.json()["error"]["code"] == "UPSTREAM_BLOCKED" and r.json()["error"]["retryable"]
    assert quota.used(acct) == n  # full refund on failure


def test_quota_exceeded_basic(env):
    c, quota, rps_clock, _ = env
    import hashlib

    acct = hashlib.sha256(b"rapidapi|bob").hexdigest()[:24]
    quota.reserve(acct, 450, 500)
    r = c.post("/v1/autocomplete", json=BODY, headers=H("BASIC", "bob"))  # reserves min(100, 120) = 100
    assert r.status_code == 429 and r.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert r.json()["error"]["usage"]["keywords_remaining"] == 50 and r.json()["error"]["retryable"] is False


@pytest.mark.parametrize("plan,limit", [("BASIC", 500), ("PRO", 25_000), ("ULTRA", 150_000), ("unknown", 500)])
def test_plan_limits_in_usage(env, plan, limit):
    c, *_ = env
    u = c.get("/v1/usage", headers=H(plan, f"u-{plan}")).json()
    assert u["keywords_limit"] == limit and u["keywords_used"] == 0 and u["reset_at"].endswith("Z")


def test_rps_429(env):
    c, _, rps_clock, _ = env
    assert c.post("/v1/autocomplete", json=BODY, headers=H("BASIC", "carol")).status_code == 200
    r = c.post("/v1/autocomplete", json=BODY, headers=H("BASIC", "carol"))
    assert r.status_code == 429 and r.json()["error"]["code"] == "RATE_LIMITED" and r.headers["Retry-After"] == "1"
    rps_clock.t += 1.0
    assert c.post("/v1/autocomplete", json=BODY, headers=H("BASIC", "carol")).status_code == 200


def test_plan_gates(env):
    c, *_ = env
    r = c.post("/v1/autocomplete", json={"seeds": ["a", "b", "c", "d"]}, headers=H("BASIC", "dan"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "TOO_MANY_SEEDS"
    r = c.post("/v1/autocomplete", json={**BODY, "include_related_searches": True}, headers=H("BASIC", "dan"))
    assert r.status_code == 422
    r = c.post("/v1/autocomplete", json={**BODY, "max_results": 5000}, headers=H("BASIC", "erin"))
    assert "MAX_RESULTS_CLAMPED:100" in r.json()["data"]["summary"]["warnings"]


@pytest.mark.parametrize("body,code", [
    ({"seeds": [f"s{i}" for i in range(51)]}, "TOO_MANY_SEEDS"),
    ({"seeds": ["a"], "platforms": ["bing"]}, "UNSUPPORTED_PLATFORM"),
    ({"seeds": []}, "INVALID_SEEDS"),
    ({"seeds": "notalist"}, "INVALID_SEEDS"),
    ({"seeds": ["a"], "country": "KOR"}, "UNSUPPORTED_COUNTRY"),
    ({"seeds": ["a"], "format": "xml"}, "INVALID_REQUEST"),
])
def test_validation_422(env, body, code):
    c, *_ = env
    r = c.post("/v1/autocomplete", json=body, headers=H("ULTRA", "val"))
    assert r.status_code == 422 and r.json()["error"]["code"] == code


def test_csv(env):
    c, *_ = env
    r = c.post("/v1/autocomplete", json={**BODY, "format": "csv"}, headers=H())
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv; charset=utf-8-sig")
    assert 'filename="keywords.csv"' in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows and rows[0]["keyword"]


def test_platforms_meta(env):
    c, *_ = env
    p = c.get("/v1/platforms", headers=H()).json()["platforms"]
    assert [x["id"] for x in p] == ["google", "youtube", "pinterest", "amazon"]
    assert len(p[3]["country_support"]["amazon_marketplaces"]) == 16


def test_openapi_has_examples(env):
    c, *_ = env
    spec = c.get("/openapi.json").json()
    assert {"/v1/autocomplete", "/v1/platforms", "/v1/usage", "/v1/health"} <= set(spec["paths"])
    assert "how to make ceramic mug" in str(spec["paths"]["/v1/autocomplete"])


def test_quota_store_settle_truncates():
    q = QuotaStore(":memory:", clock=FakeClock(1.7e9))
    q.reserve("a", 100, 150)
    assert q.settle("a", 100, 200, 150) == 150 and q.used("a") == 150
    q2 = QuotaStore(":memory:")
    q2.reserve("b", 100, 1000)
    assert q2.settle("b", 100, 40, 1000) == 40 and q2.used("b") == 40
