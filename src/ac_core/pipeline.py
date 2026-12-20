"""validate -> plan -> (cache) -> query platforms -> (SERP) -> merge/classify/score -> filter/sort/cut -> summary/CSV."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import Counter
from dataclasses import dataclass
from typing import Any

import httpx

from .cache import Cache, NullCache, cache_key
from .config import Settings
from .csv_export import to_csv
from .errors import AppError, ErrorCode
from .expansions import Query, build_plan
from .http import Fetcher, RetryableHTTP, UpstreamTimeout, make_client
from .merge import Hit, merge
from .models import AutocompleteOptions, RunResult
from .providers import Provider, ProviderBlocked, ProviderParseError, Suggestion, default_providers
from .providers.serp_related import build_serp_request, parse_serp
from .ratelimit import LimiterRegistry

log = logging.getLogger("ac_core")
TOP_N = 10
SERP_PARALLEL = 2


@dataclass
class QueryOutcome:
    suggestions: list[Suggestion]
    status: str  # ok | cached | blocked | timeout | parse_error | skipped


class Pipeline:
    def __init__(self, settings: Settings | None = None, *, providers: dict[str, Provider] | None = None,
                 cache: Cache | None = None, limiters: LimiterRegistry | None = None,
                 transport: httpx.AsyncBaseTransport | None = None, proxy: str | None = None,
                 sleep=asyncio.sleep, clock=time.monotonic):
        self.s = settings or Settings()
        self.providers = providers or default_providers()
        self.cache = cache or NullCache()
        self.limiters = limiters or LimiterRegistry(self.s.rps(), clock=clock, sleep=sleep, aimd=self.s.ac_aimd_enabled)
        self.transport = transport
        self.proxy = proxy
        self.sleep = sleep
        self.uas = [u.strip() for u in self.s.user_agents.split("|") if u.strip()] or None

    async def run(self, opts: AutocompleteOptions, *, timeout: float | None = None) -> RunResult:
        try:
            return await asyncio.wait_for(self._run(opts), timeout or self.s.total_timeout_sec)
        except asyncio.TimeoutError as e:
            raise AppError(ErrorCode.REQUEST_TIMEOUT, "the run exceeded its total time budget") from e

    async def _run(self, opts: AutocompleteOptions) -> RunResult:
        t0 = time.monotonic()
        plan, warnings = build_plan(opts)
        if "amazon" in opts.platforms and self.providers["amazon"].build_request("x", opts.country, opts.language) is None:
            warnings.append(f"AMAZON_MARKETPLACE_UNAVAILABLE:{opts.country}")
            plan = [q for q in plan if q.platform != "amazon"]

        counters: Counter = Counter()
        outcomes: dict[tuple[str, str], QueryOutcome] = {}
        async with make_client(timeout=self.s.http_timeout_sec, proxy=self.proxy, transport=self.transport) as client:
            fetcher = Fetcher(client, user_agents=self.uas, sleep=self.sleep)
            await self._execute(plan, opts, fetcher, outcomes, counters)

            if opts.depth == 2:
                extra = self._depth2(plan, outcomes, opts)
                plan += extra
                await self._execute(extra, opts, fetcher, outcomes, counters)

            serp_hits: list[Hit] = []
            if opts.include_related_searches:
                serp_hits = await self._serp(opts, fetcher, warnings)

        # hits in first-appearance order: plan order, then rank; a query shared by several seeds counts once
        hits: list[Hit] = []
        seen_q: set[tuple[str, str]] = set()
        for q in plan:
            k = (q.platform, q.query.lower())
            if k in seen_q:
                continue
            seen_q.add(k)
            for s in outcomes.get(k, QueryOutcome([], "skipped")).suggestions:
                hits.append(Hit(q.platform, q.query, q.expansion, s.rank, s.text, s.relevance, q.seed))
        raw_suggestions = len(hits)
        hits += serp_hits

        # per-platform failure warnings, and the all-failed error
        failed_platforms: dict[str, str] = {}
        for platform in opts.platforms:
            st = [o.status for (p, _), o in outcomes.items() if p == platform]
            if not st:
                continue
            for bad, code in (("blocked", "UPSTREAM_BLOCKED"), ("timeout", "UPSTREAM_TIMEOUT"),
                              ("parse_error", "PROVIDER_PARSE_ERROR")):
                if bad in st:
                    warnings.append(f"{code}:{platform}")
            if all(s in ("blocked", "timeout", "parse_error") for s in st):
                failed_platforms[platform] = Counter(st).most_common(1)[0][0]
        tried = {p for (p, _) in outcomes}
        if tried and set(failed_platforms) == tried:
            kind = Counter(failed_platforms.values()).most_common(1)[0][0]
            code = {"blocked": ErrorCode.UPSTREAM_BLOCKED, "timeout": ErrorCode.UPSTREAM_TIMEOUT,
                    "parse_error": ErrorCode.PROVIDER_PARSE_ERROR}[kind]
            raise AppError(code, f"every selected platform failed ({', '.join(sorted(tried))})",
                           extra={"warnings": warnings})
        if "amazon" in opts.platforms and "amazon" in tried and "amazon" not in failed_platforms \
                and not any(o.suggestions for (p, _), o in outcomes.items() if p == "amazon"):
            warnings.append(f"AMAZON_MARKETPLACE_EMPTY:{opts.country}")

        rows, truncated = merge(hits, opts)
        if truncated:
            warnings.append("TRUNCATED_MAX_RESULTS")
        if not rows:
            warnings.append("NO_RESULTS")

        by_platform = {p: sum(1 for r in rows if p in r.platforms) for p in opts.platforms}
        summary: dict[str, Any] = {
            "success": True, "seeds": opts.seeds, "platforms": opts.platforms, "country": opts.country,
            "language": opts.language, "expansion": opts.expansion,
            "counts": {
                "queries_planned": len(plan),
                "queries_executed": counters["executed"] + counters["cached"],
                "queries_with_results": counters["with_results"],
                "cache_hits": counters["cached"],
                "queries_failed": counters["failed"],
                "raw_suggestions": raw_suggestions,
                "unique_keywords": len(rows),
                "question_keywords": sum(r.is_question for r in rows),
                "by_platform": by_platform,
                "by_type": dict(Counter(r.type for r in rows)),
            },
            "top_keywords": [r.keyword for r in rows if r.type == "autocomplete"][:TOP_N],
            "top_questions": [r.keyword for r in rows if r.is_question][:TOP_N],
            "warnings": list(dict.fromkeys(warnings)),
            "duration_ms": int((time.monotonic() - t0) * 1000),
        }
        log.info(json.dumps({"event": "run", "seeds": len(opts.seeds), "planned": len(plan), **dict(counters),
                             "rows": len(rows), "ms": summary["duration_ms"], "warnings": summary["warnings"]}))
        return RunResult(rows=rows, summary=summary, csv=to_csv(rows) if opts.csv else None)

    async def _execute(self, plan: list[Query], opts: AutocompleteOptions, fetcher: Fetcher,
                       outcomes: dict, counters: Counter) -> None:
        todo: dict[tuple[str, str], Query] = {}
        for q in plan:
            k = (q.platform, q.query.lower())
            if k not in outcomes and k not in todo:
                todo[k] = q

        async def one(k, q: Query):
            outcomes[k] = await self._query(q, opts, fetcher, counters)

        await asyncio.gather(*(one(k, q) for k, q in todo.items()))

    async def _query(self, q: Query, opts: AutocompleteOptions, fetcher: Fetcher, counters: Counter) -> QueryOutcome:
        prov = self.providers[q.platform]
        limiter = self.limiters[prov.bucket]
        key = cache_key(q.platform, opts.country, opts.language, q.expansion, q.query)
        cached = await self.cache.get(key)
        if cached is not None:
            counters["cached"] += 1
            sugg = [Suggestion(**d) for d in cached][: opts.max_suggestions_per_query]
            if sugg:
                counters["with_results"] += 1
            return QueryOutcome(sugg, "cached")
        if limiter.breaker.is_open():
            counters["failed"] += 1
            return QueryOutcome([], "blocked")
        spec = prov.build_request(q.query, opts.country, opts.language)
        if spec is None:
            return QueryOutcome([], "skipped")
        counters["executed"] += 1
        try:
            res = await fetcher.get(spec, limiter, timeout=self.s.http_timeout_sec)
            if res.status != 200:
                raise ProviderBlocked(f"HTTP {res.status}") if res.status in (401, 403, 429) else \
                    ProviderParseError(f"HTTP {res.status}")
            sugg = prov.parse(res.status, res.text, q.query, q.expansion, opts.max_suggestions_per_query)
        except ProviderBlocked:
            limiter.breaker.record_block()
            counters["failed"] += 1
            return QueryOutcome([], "blocked")
        except RetryableHTTP as e:
            if e.status == 429:
                limiter.breaker.record_block()
                counters["failed"] += 1
                return QueryOutcome([], "blocked")
            counters["failed"] += 1
            return QueryOutcome([], "timeout")
        except (UpstreamTimeout, AppError):
            counters["failed"] += 1
            return QueryOutcome([], "timeout")
        except ProviderParseError as e:
            log.info("parse error %s %r: %s", q.platform, q.query, e)
            counters["failed"] += 1
            return QueryOutcome([], "parse_error")
        except Exception as e:  # one broken query must not sink the run
            log.warning("unexpected error %s %r: %s: %s", q.platform, q.query, type(e).__name__, e)
            counters["failed"] += 1
            return QueryOutcome([], "timeout")
        limiter.breaker.record_success()
        if sugg:
            counters["with_results"] += 1
        ttl = self.s.ac_cache_ttl_days * 86400 if sugg else self.s.ac_negative_ttl_minutes * 60
        await self.cache.set(key, [s.__dict__ for s in sugg], ttl)
        return QueryOutcome(sugg, "ok")

    def _depth2(self, plan: list[Query], outcomes: dict, opts: AutocompleteOptions) -> list[Query]:
        """Top-N suggestions of each seed query, re-queried, within the per-seed/platform cap."""
        per: Counter = Counter((q.seed, q.platform) for q in plan)
        known = {(q.platform, q.query.lower()) for q in plan}
        extra: list[Query] = []
        for q in plan:
            if q.expansion != "seed":
                continue
            o = outcomes.get((q.platform, q.query.lower()))
            for s in (o.suggestions if o else [])[: opts.depth_top_n]:
                k = (q.platform, s.text.lower())
                if k in known or per[(q.seed, q.platform)] >= opts.max_queries_per_seed:
                    continue
                known.add(k)
                per[(q.seed, q.platform)] += 1
                extra.append(Query(q.seed, q.platform, s.text, "depth2"))
        return extra

    async def _serp(self, opts: AutocompleteOptions, fetcher: Fetcher, warnings: list[str]) -> list[Hit]:
        sem = asyncio.Semaphore(SERP_PARALLEL)
        results: dict[str, Any] = {}

        async def one(seed: str):
            async with sem:
                spec = build_serp_request(seed, opts.country, opts.language)
                try:
                    r = await fetcher.get(spec, self.limiters["serp"], timeout=self.s.serp_timeout_sec,
                                          allow_redirect_status=True)
                    results[seed] = parse_serp(r.status, r.text, r.location)
                except (ProviderBlocked, RetryableHTTP, UpstreamTimeout, AppError):
                    results[seed] = parse_serp(429, "")

        await asyncio.gather(*(one(s) for s in opts.seeds))
        hits: list[Hit] = []
        for seed in opts.seeds:
            res = results[seed]
            if res.warning:
                warnings.append(res.warning)
            for i, text in enumerate(res.people_also_ask, 1):
                hits.append(Hit("google", seed, "serp:people_also_ask", i, text, None, seed, "people_also_ask"))
            for i, text in enumerate(res.related_searches, 1):
                hits.append(Hit("google", seed, "serp:related_search", i, text, None, seed, "related_search"))
        return hits
