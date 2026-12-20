"""Real network calls. Skipped unless RUN_LIVE_TESTS=1."""
import asyncio
import os
import time
import warnings

import pytest

from ac_core import Pipeline, Settings, build_options

pytestmark = [pytest.mark.live,
              pytest.mark.skipif(os.environ.get("RUN_LIVE_TESTS") != "1", reason="set RUN_LIVE_TESTS=1")]


def run(**kw):
    return asyncio.run(Pipeline(Settings(cache_backend="none")).run(build_options({"seeds": ["ceramic mug"], **kw})))


@pytest.mark.parametrize("platform", ["google", "youtube", "pinterest", "amazon"])
def test_each_platform_returns_keywords(platform):
    r = run(platforms=[platform], expansion="seed_only")
    assert r.rows, r.summary["warnings"]


def test_standard_four_platforms_latency():
    t0 = time.perf_counter()
    r = run()
    dt = time.perf_counter() - t0
    print(f"standard x 4 platforms: {dt:.2f}s, {len(r.rows)} rows, warnings={r.summary['warnings']}")
    assert dt < 15
    if dt > 5:
        warnings.warn(f"slower than the 1-3 s target: {dt:.2f}s")
    assert all(v > 0 for v in r.summary["counts"]["by_platform"].values()), r.summary


def test_only_questions_sample():
    r = run(platforms=["google"], expansion="questions", only_questions=True)
    assert r.rows and all(x.is_question for x in r.rows)


def test_serp_success_or_blocked_both_ok():
    r = run(platforms=["google"], expansion="seed_only", include_related_searches=True)
    assert r.rows
    assert any(x.type != "autocomplete" for x in r.rows) or {"SERP_BLOCKED", "SERP_PARSE_EMPTY"} & set(r.summary["warnings"])
