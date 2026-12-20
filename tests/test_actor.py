"""Actor: charging logic with fakes, and one end-to-end run on the real Apify SDK in local PPE test mode."""
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import actor_main
from ac_core.merge import Hit, merge
from ac_core.models import RunResult
from ac_core.normalize import build_options

ROOT = Path(__file__).resolve().parents[1]


def fake_result(n_auto=10, n_rel=2) -> RunResult:
    o = build_options({"seeds": ["mug"]})
    hits = [Hit("google", "mug", "seed", i + 1, f"mug idea {i}", None, "mug") for i in range(n_auto)]
    hits += [Hit("google", "mug", "serp:people_also_ask", i + 1, f"how to use mug {i}", None, "mug", "people_also_ask")
             for i in range(n_rel)]
    rows, _ = merge(hits, o)
    return RunResult(rows=rows, summary={"success": True, "warnings": []}, csv="\ufeffkeyword\n")


def harness(result, budget=None):
    calls = {"charge": [], "push": [], "kv": {}}
    remaining = {"left": budget}

    async def charge(event, count, idempotency_key=None):
        calls["charge"].append((event, count, idempotency_key))
        if remaining["left"] is None:
            return SimpleNamespace(charged_count=count)
        n = min(count, remaining["left"])
        remaining["left"] -= n
        return SimpleNamespace(charged_count=n)

    async def push(d):
        calls["push"].append(d)

    async def set_value(k, v, content_type=None):
        calls["kv"][k] = v

    async def run_pipeline(opts):
        return result

    return calls, dict(run_pipeline=run_pipeline, charge=charge, push=push, set_value=set_value)


def test_charges_per_row_type():
    calls, kw = harness(fake_result())
    s = asyncio.run(actor_main.run_actor({"seeds": ["mug"], "csv": True}, **kw))
    assert [(e, n) for e, n, _ in calls["charge"]] == [("keyword-row", 10), ("related-search-row", 2)]
    assert calls["charge"][0][2].startswith("kw:") and calls["charge"][1][2].startswith("rel:")
    assert len(calls["push"]) == 1 and len(calls["push"][0]) == 12
    assert s["charged"] == 12 and s["skipped_charge_limit"] == 0 and "RESULTS.csv" in calls["kv"]


def test_charge_limit_pushes_only_charged_and_skip_record():
    calls, kw = harness(fake_result(), budget=7)
    s = asyncio.run(actor_main.run_actor({"seeds": ["mug"]}, **kw))
    assert [e for e, _, _ in calls["charge"]] == ["keyword-row"]  # related not attempted after the limit
    assert len(calls["push"][0]) == 7
    assert calls["push"][1]["status"] == "skipped_charge_limit" and "5 rows" in calls["push"][1]["error"]["message"]
    assert s["skipped_charge_limit"] == 5 and calls["kv"]["SUMMARY"]["charged"] == 7


def test_zero_rows_no_events():
    calls, kw = harness(fake_result(0, 0))
    asyncio.run(actor_main.run_actor({"seeds": ["mug"]}, **kw))
    assert calls["charge"] == [] and calls["push"] == []


def test_bad_input():
    calls, kw = harness(fake_result())
    with pytest.raises(actor_main.AppError):
        asyncio.run(actor_main.run_actor({"seeds": ["a"], "expansion": "nope"}, **kw))
    with pytest.raises(actor_main.AppError):
        asyncio.run(actor_main.run_actor({}, **kw))


SCRIPT = r'''
import asyncio, sys, httpx
sys.path[:0] = [{src!r}, {root!r}, {tests!r}]
import actor_main
from conftest import FakeUpstream
actor_main._TEST_TRANSPORT = httpx.MockTransport(FakeUpstream().handler)
asyncio.run(actor_main.main())
'''


def test_real_sdk_local_ppe(tmp_path):
    """ACTOR_TEST_PAY_PER_EVENT=true on the real Apify SDK: charging-log rows must equal pushed rows."""
    storage = tmp_path / "storage"
    kvs = storage / "key_value_stores" / "default"
    kvs.mkdir(parents=True)
    (kvs / "INPUT.json").write_text(json.dumps({"seeds": ["ceramic mug"], "expansion": "seed_only",
                                                "includeRelatedSearches": True, "csv": True}))
    pricing = {"pricingModel": "PAY_PER_EVENT", "apifyMarginPercentage": 0.2, "createdAt": "2026-12-20T00:00:00Z",
               "startedAt": "2026-12-20T00:00:00Z", "pricingPerEvent": {"actorChargeEvents": {
        "keyword-row": {"eventTitle": "Autocomplete keyword row", "eventPriceUsd": 0.00035},
        "related-search-row": {"eventTitle": "PAA / related row", "eventPriceUsd": 0.0005},
        # spec 7.2: the synthetic dataset-item event is removed / $0 in the Console pricing
        "apify-default-dataset-item": {"eventTitle": "Dataset item", "eventPriceUsd": 0}}}}
    env = {**os.environ, "ACTOR_TEST_PAY_PER_EVENT": "true", "APIFY_ACTOR_PRICING_INFO": json.dumps(pricing),
           "APIFY_CHARGED_ACTOR_EVENT_COUNTS": json.dumps({"keyword-row": 0}), "CRAWLEE_STORAGE_DIR": str(storage),
           "APIFY_LOCAL_STORAGE_DIR": str(storage), "CACHE_BACKEND": "none"}
    env.pop("APIFY_IS_AT_HOME", None)
    script = SCRIPT.format(src=str(ROOT / "src"), root=str(ROOT), tests=str(ROOT / "tests"))
    p = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr[-2000:]

    def items(name):
        d = storage / "datasets" / name
        return [json.loads(f.read_text()) for f in sorted(d.glob("0*.json"))]

    data = items("default")
    log = items("charging-log")
    by_event, price = {}, {}
    for e in log:
        by_event[e["event_name"]] = by_event.get(e["event_name"], 0) + int(e["charged_count"])
        price[e["event_name"]] = e["event_price_usd"]
    auto = sum(1 for d in data if d.get("type") == "autocomplete")
    rel = sum(1 for d in data if d.get("type") in ("people_also_ask", "related_search"))
    assert auto > 0 and rel > 0
    assert by_event["keyword-row"] == auto and by_event["related-search-row"] == rel, (by_event, log)
    assert price["keyword-row"] == 0.00035 and price["related-search-row"] == 0.0005
    # the SDK always logs the synthetic per-item event on push_data; it must cost nothing
    assert price.get("apify-default-dataset-item", 0) == 0
    assert "apify-actor-start" not in by_event
    summary = json.loads((kvs / "SUMMARY").read_text())
    assert summary["charged"] == auto + rel and summary["skipped_charge_limit"] == 0
    assert (kvs / "RESULTS.csv").exists()
