import asyncio
import csv
import io

import pytest

from ac_core import AppError, ErrorCode, build_options
from ac_core.csv_export import CSV_COLUMNS

from .conftest import make_pipeline


def run(p, **kw):
    return asyncio.run(p.run(build_options({"seeds": ["ceramic mug"], **kw})))


def test_standard_run_all_platforms(pipeline, upstream, clock):
    r = run(pipeline)
    c = r.summary["counts"]
    assert c["queries_planned"] == 142 and c["queries_executed"] == 142 and c["queries_failed"] == 0
    assert set(r.summary["platforms"]) == {"google", "youtube", "pinterest", "amazon"}
    assert all(v > 0 for v in c["by_platform"].values())
    top = r.rows[0]
    assert top.score == 100 and top.type == "autocomplete"
    assert r.summary["warnings"] == [] and r.summary["top_questions"]


def test_standard_latency_real_clock(upstream):
    """Real clock + real sleep, mocked HTTP: the rate limits alone must allow the 1-3 s target.
    Google/YouTube 44 queries at 15 rps (15 burst) -> ~1.9 s; Pinterest 27 @ 10 -> 1.7 s; Amazon 27 @ 12 -> 1.25 s."""
    import time

    import httpx

    from ac_core import Pipeline, Settings

    p = Pipeline(Settings(cache_backend="none"), transport=httpx.MockTransport(upstream.handler))
    t0 = time.perf_counter()
    r = asyncio.run(p.run(build_options({"seeds": ["ceramic mug"]})))
    dt = time.perf_counter() - t0
    assert r.summary["counts"]["queries_executed"] == 142
    assert 1.5 < dt < 3.0, dt


def test_partial_failure_is_warning(pipeline, upstream):
    upstream.fail["amazon"] = 403
    upstream.fail["pinterest"] = "parse"
    r = run(pipeline)
    w = r.summary["warnings"]
    assert "UPSTREAM_BLOCKED:amazon" in w and "PROVIDER_PARSE_ERROR:pinterest" in w
    assert r.rows and all("amazon" not in x.platforms for x in r.rows)


@pytest.mark.parametrize("fail,code", [(403, ErrorCode.UPSTREAM_BLOCKED), ("timeout", ErrorCode.UPSTREAM_TIMEOUT),
                                       ("parse", ErrorCode.PROVIDER_PARSE_ERROR)])
def test_all_platforms_fail(upstream, clock, fail, code):
    for p in ("google", "youtube", "pinterest", "amazon"):
        upstream.fail[p] = fail
    with pytest.raises(AppError) as e:
        run(make_pipeline(upstream, clock), expansion="seed_only")
    assert e.value.code == code


def test_circuit_breaker_stops_calls(upstream, clock):
    upstream.fail["google"] = 403
    run(make_pipeline(upstream, clock), platforms=["google", "youtube"], expansion="alphabet")
    google_calls = [c for c in upstream.calls if c[0] == "google"]
    assert len(google_calls) == 5  # opened after 5 consecutive blocks; the other 22 fail fast


def test_amazon_unavailable_country(pipeline, upstream):
    r = run(pipeline, country="KR", language="ko", expansion="seed_only")
    assert "AMAZON_MARKETPLACE_UNAVAILABLE:KR" in r.summary["warnings"]
    assert not any(c[0] == "amazon" for c in upstream.calls)


def test_amazon_empty_marketplace(upstream, clock):
    import httpx

    orig = upstream.handler

    def h(req):
        if req.url.host.startswith("completion.amazon"):
            return httpx.Response(200, json={"suggestions": []})
        return orig(req)

    upstream.handler = h
    r = run(make_pipeline(upstream, clock), expansion="seed_only", country="GB")
    assert "AMAZON_MARKETPLACE_EMPTY:GB" in r.summary["warnings"]


def test_max_results_and_only_questions(pipeline):
    r = run(pipeline, max_results=5)
    assert len(r.rows) == 5 and "TRUNCATED_MAX_RESULTS" in r.summary["warnings"]
    r = run(pipeline, only_questions=True)
    assert r.rows and all(x.is_question for x in r.rows)


def test_no_results_warning(upstream, clock):
    import httpx

    upstream.handler = lambda req: httpx.Response(200, json=["q", [], [], {}]) if "suggestqueries" in str(req.url) else None
    r = run(make_pipeline(upstream, clock), platforms=["google"], expansion="seed_only")
    assert r.rows == [] and r.summary["warnings"] == ["NO_RESULTS"]


def test_csv_columns(pipeline):
    r = run(pipeline, csv=True, expansion="seed_only")
    assert r.csv.startswith("\ufeff")
    rows = list(csv.DictReader(io.StringIO(r.csv.lstrip("\ufeff"))))
    assert list(rows[0].keys()) == CSV_COLUMNS
    assert rows[0]["best_platform"] in ("google", "youtube", "pinterest", "amazon") and rows[0]["is_question"] in ("true", "false")
    assert run(pipeline, expansion="seed_only").csv is None


def test_multi_seed_shared_queries_run_once(pipeline, upstream):
    asyncio.run(pipeline.run(build_options({"seeds": ["mug", "MUG ", "cup"], "expansion": "seed_only",
                                            "platforms": ["google"]})))
    assert sorted(q for _, q in upstream.calls) == ["cup", "mug"]


def test_depth2(pipeline, upstream):
    r = asyncio.run(pipeline.run(build_options({"seeds": ["mug"], "expansion": "seed_only", "platforms": ["google"],
                                                "depth": 2, "depth_top_n": 2})))
    queried = [q for _, q in upstream.calls]
    assert queried == ["mug", "mug ideas"]  # top-2 of "mug" are "mug" (already queried) and "mug ideas"
    assert r.summary["counts"]["queries_planned"] == 2
    assert any(x.expansion == "depth2" for x in r.rows)


def test_related_searches(pipeline, upstream):
    r = run(pipeline, expansion="seed_only", include_related_searches=True)
    types = {x.type for x in r.rows}
    assert {"autocomplete", "people_also_ask", "related_search"} <= types
    paa = [x for x in r.rows if x.type == "people_also_ask"]
    assert all(x.score == 40 and x.platforms == ["google"] for x in paa)
    assert r.summary["counts"]["by_type"]["people_also_ask"] == 3


def test_related_searches_blocked_is_non_fatal(pipeline, upstream):
    upstream.serp_status = 429
    r = run(pipeline, expansion="seed_only", include_related_searches=True)
    assert "SERP_BLOCKED" in r.summary["warnings"] and r.rows


def test_total_timeout(upstream, clock):
    p = make_pipeline(upstream, clock)

    async def slow(*a, **k):
        await asyncio.sleep(1)

    p._run = slow
    with pytest.raises(AppError) as e:
        asyncio.run(p.run(build_options({"seeds": ["x"]}), timeout=0.01))
    assert e.value.code == ErrorCode.REQUEST_TIMEOUT


@pytest.mark.parametrize("bad,code", [
    ({"seeds": []}, ErrorCode.INVALID_SEEDS), ({"seeds": ["  ", "\x00x"]}, ErrorCode.INVALID_SEEDS),
    ({"seeds": [f"s{i}" for i in range(51)]}, ErrorCode.TOO_MANY_SEEDS),
    ({"seeds": ["x" * 81]}, ErrorCode.INVALID_SEEDS),
    ({"seeds": ["a"], "platforms": ["bing"]}, ErrorCode.UNSUPPORTED_PLATFORM),
    ({"seeds": ["a"], "country": "USA"}, ErrorCode.UNSUPPORTED_COUNTRY),
    ({"seeds": ["a"], "language": "english"}, ErrorCode.UNSUPPORTED_LANGUAGE),
    ({"seeds": ["a"], "expansion": "huge"}, ErrorCode.INVALID_REQUEST),
    ({"seeds": ["a"], "max_results": 0}, ErrorCode.INVALID_REQUEST),
])
def test_validation(bad, code):
    with pytest.raises(AppError) as e:
        build_options(bad)
    assert e.value.code == code


def test_normalisation():
    o = build_options({"seeds": ['  "Ceramic   Mug" ', "ceramic mug", "cup"], "country": "gb", "language": "zh_cn",
                       "platforms": ["Amazon", "google", "amazon"]})
    assert o.seeds == ["Ceramic Mug", "cup"] and o.country == "GB" and o.language == "zh-CN"
    assert o.platforms == ["google", "amazon"]


def test_h2_protocol_error_is_retried(upstream, clock):
    """Live smoke run (2026-12-20): httpcore leaked h2's ProtocolError from a closed shared HTTP/2 connection.
    It is a socket error: retried, and the retry succeeds."""
    from h2.exceptions import ProtocolError

    seen: set[str] = set()
    inner = upstream.handler

    def flaky(req):
        key = str(req.url)
        if key not in seen:
            seen.add(key)
            raise ProtocolError("Invalid input ConnectionInputs.SEND_SETTINGS in state ConnectionState.CLOSED")
        return inner(req)

    upstream.handler = flaky
    r = run(make_pipeline(upstream, clock), platforms=["google"])
    c = r.summary["counts"]
    assert c["queries_failed"] == 0 and c["by_platform"]["google"] > 0


def test_unexpected_exception_fails_one_query_not_the_run(upstream, clock):
    inner = upstream.handler

    def broken(req):
        if req.url.host == "www.pinterest.com":
            raise RuntimeError("boom")
        return inner(req)

    upstream.handler = broken
    r = run(make_pipeline(upstream, clock))
    c = r.summary["counts"]
    assert c["by_platform"]["google"] > 0 and c["by_platform"].get("pinterest", 0) == 0
    assert "UPSTREAM_TIMEOUT:pinterest" in r.summary["warnings"]
