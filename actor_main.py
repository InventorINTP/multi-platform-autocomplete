"""Apify Actor entry point (spec 7.3).

Pay per event: `keyword-row` ($0.00035) per autocomplete row, `related-search-row` ($0.0005) per PAA /
related row. Only charged rows are pushed. When the run's charge limit is hit, the rest is reported as
one `skipped_charge_limit` item and the run ends normally.
"""
from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, Awaitable, Callable

from pydantic import ValidationError

from ac_core.errors import AppError, ErrorCode
from ac_core.models import ActorInput, RunResult
from ac_core.normalize import build_options

log = logging.getLogger("actor")
KEYWORD_EVENT = "keyword-row"
RELATED_EVENT = "related-search-row"


async def run_actor(raw: dict | None, *, run_pipeline: Callable[[Any], Awaitable[RunResult]],
                    charge: Callable[..., Awaitable[Any]], push: Callable[[Any], Awaitable[Any]],
                    set_value: Callable[..., Awaitable[Any]]) -> dict:
    try:
        inp = ActorInput.from_raw(raw)
        opts = build_options(inp.to_options_dict())
    except ValidationError as e:
        first = e.errors()[0]
        raise AppError(ErrorCode.INVALID_REQUEST, f"{'.'.join(map(str, first['loc']))}: {first['msg']}") from e

    result = await run_pipeline(opts)
    rows = [r.model_dump(mode="json") for r in result.rows]
    auto_rows = [r for r in rows if r["type"] == "autocomplete"]
    rel_rows = [r for r in rows if r["type"] != "autocomplete"]
    fp = opts.fingerprint()

    charged_auto = 0
    if auto_rows:
        c = await charge(KEYWORD_EVENT, count=len(auto_rows), idempotency_key=f"kw:{fp}")
        charged_auto = min(c.charged_count, len(auto_rows))
    charged_rel = 0
    if rel_rows and charged_auto == len(auto_rows):
        c2 = await charge(RELATED_EVENT, count=len(rel_rows), idempotency_key=f"rel:{fp}")
        charged_rel = min(c2.charged_count, len(rel_rows))

    to_push = auto_rows[:charged_auto] + rel_rows[:charged_rel]
    if to_push:
        await push(to_push)
    skipped = len(rows) - len(to_push)
    if skipped:
        await push({"success": False, "status": "skipped_charge_limit",
                    "error": {"code": "CHARGE_LIMIT_REACHED",
                              "message": f"Charge limit reached. {skipped} rows were not charged or returned."}})
    summary = {**result.summary, "rows": len(to_push), "charged": charged_auto + charged_rel,
               "skipped_charge_limit": skipped}
    await set_value("SUMMARY", summary)
    if opts.csv and result.csv is not None:
        await set_value("RESULTS.csv", result.csv, content_type="text/csv; charset=utf-8")
    return summary


async def main() -> None:  # pragma: no cover - exercised by tests/test_actor.py through the real SDK
    from apify import Actor

    from ac_core.cache import KVStoreCache, make_cache
    from ac_core.config import Settings
    from ac_core.pipeline import Pipeline

    async with Actor:
        raw = await Actor.get_input() or {}
        proxy_url = None
        if (raw.get("proxyConfiguration") or {}).get("useApifyProxy") or (raw.get("proxyConfiguration") or {}).get("proxyUrls"):
            cfg = await Actor.create_proxy_configuration(actor_proxy_input=raw["proxyConfiguration"])
            proxy_url = await cfg.new_url() if cfg else None
        settings = Settings(total_timeout_sec=float(os.environ.get("ACTOR_TOTAL_TIMEOUT_SEC", 300)))
        cache = (KVStoreCache(Actor.get_value, Actor.set_value) if os.environ.get("CACHE_BACKEND", "kvstore") == "kvstore"
                 else make_cache(os.environ.get("CACHE_BACKEND", "none")))
        pipeline = Pipeline(settings, cache=cache, proxy=proxy_url,
                            transport=_TEST_TRANSPORT)  # _TEST_TRANSPORT is None outside tests

        async def push(data):
            await Actor.push_data(data)

        async def set_value(key, value, content_type=None):
            await Actor.set_value(key, value, content_type=content_type)

        try:
            summary = await run_actor(raw, run_pipeline=pipeline.run, charge=Actor.charge, push=push, set_value=set_value)
        except AppError as e:
            await Actor.push_data({"success": False, "status": "error",
                                   "error": {"code": e.code.value, "message": e.message}})
            await Actor.fail(status_message=f"{e.code.value}: {e.message}")
            return
        await Actor.set_status_message(
            f"{summary['rows']} keyword rows ({summary['charged']} charged, {summary['skipped_charge_limit']} skipped)")


_TEST_TRANSPORT = None  # tests inject an httpx.MockTransport here

if __name__ == "__main__":
    asyncio.run(main())
