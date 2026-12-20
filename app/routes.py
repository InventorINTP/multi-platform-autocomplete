"""/v1/autocomplete, /v1/platforms, /v1/usage, /v1/health (spec 3.3, 6)."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ac_core.errors import AppError, ErrorCode
from ac_core.models import PLATFORMS
from ac_core.normalize import build_options
from ac_core.providers import MARKETPLACES

from .auth import authenticate
from .quotas import next_reset

router = APIRouter()
RESERVE_PER_SEED = 120

EXAMPLE_ROW = {
    "success": True, "keyword": "how to make ceramic mug", "normalized_keyword": "how to make ceramic mug",
    "type": "autocomplete", "platforms": ["google", "youtube", "pinterest"], "found_in_count": 3,
    "per_platform": {"google": {"best_rank": 2, "relevance": 850, "hits": 2, "best_query": "how to ceramic mug"}},
    "seed": "ceramic mug", "expansion": "question_prefix:how to", "matched_queries": ["how to ceramic mug"],
    "is_question": True, "question_type": "how_to", "intent": "informational", "score": 87,
    "word_count": 5, "char_count": 23, "country": "US", "language": "en",
}


class AutocompleteRequest(BaseModel):
    model_config = {"json_schema_extra": {"examples": [{
        "seeds": ["ceramic mug"], "platforms": ["google", "youtube", "pinterest", "amazon"], "country": "US",
        "language": "en", "expansion": "standard", "include_related_searches": False, "max_results": 500,
        "only_questions": False, "format": "json"}]}}

    seeds: list[str] = Field(description="1-50 seed keywords, each 1-80 characters")
    platforms: list[str] = Field(default_factory=lambda: list(PLATFORMS))
    country: str = "US"
    language: str = "en"
    expansion: str = "standard"
    expand_position: str = "suffix"
    expand_alphabet_digits: bool = False
    question_platforms: list[str] = Field(default_factory=lambda: ["google", "youtube"])
    include_questions: bool = True
    include_modifiers: bool = False
    custom_prefixes: list[str] = Field(default_factory=list)
    include_related_searches: bool = False
    max_suggestions_per_query: int = 10
    depth: int = 1
    depth_top_n: int = 5
    max_queries_per_seed: int = 80
    max_results: int = 1000
    only_questions: bool = False
    exclude_keywords: list[str] = Field(default_factory=list)
    format: Literal["json", "csv"] = "json"


@router.get("/v1/health", tags=["meta"])
async def health(request: Request):
    return {"status": "ok", "version": request.app.state.settings.version,
            "time": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}


@router.get("/v1/platforms", tags=["meta"])
async def platforms(request: Request):
    authenticate(request, request.app.state.settings, request.app.state.plans)
    labels = {"google": "Google Search autocomplete", "youtube": "YouTube search autocomplete",
              "pinterest": "Pinterest search typeahead", "amazon": "Amazon search autocomplete"}
    items = []
    for p in PLATFORMS:
        support: dict = {"linked_to": "country" if p == "amazon" else "country+language"}
        if p == "amazon":
            support["amazon_marketplaces"] = {c: {"host": h, "marketplace_id": m, "lop": l}
                                              for c, (h, m, l) in MARKETPLACES.items()}
        items.append({"id": p, "label": labels[p], "country_support": support})
    return {"platforms": items}


@router.get("/v1/usage", tags=["meta"])
async def usage(request: Request):
    st = request.app.state
    caller = authenticate(request, st.settings, st.plans)
    used = st.quota.used(caller.acct_key)
    lim = caller.plan.monthly_keywords
    return {"plan": caller.plan.name, "keywords_used": used, "keywords_limit": lim,
            "keywords_remaining": max(0, lim - used), "reset_at": next_reset(time.time())}


@router.post("/v1/autocomplete", tags=["autocomplete"],
             responses={200: {"description": "rows + summary (or CSV when format=csv)",
                              "content": {"application/json": {"example": {
                                  "success": True, "data": {"rows": [EXAMPLE_ROW], "summary": {"counts": {}}},
                                  "request_id": "req_abc", "usage": {"plan": "PRO", "keywords_charged": 1}}},
                                  "text/csv": {}}}})
async def autocomplete(request: Request, body: AutocompleteRequest):
    st = request.app.state
    caller = authenticate(request, st.settings, st.plans)
    payload = body.model_dump(exclude={"format"})
    opts = build_options(payload)  # 422s
    plan = caller.plan
    if len(opts.seeds) > plan.max_seeds:
        raise AppError(ErrorCode.TOO_MANY_SEEDS, f"plan {plan.name} allows {plan.max_seeds} seeds per request")
    if opts.include_related_searches and not plan.related_searches:
        raise AppError(ErrorCode.INVALID_REQUEST, f"include_related_searches is not available on plan {plan.name}")
    warnings = []
    if opts.max_results > plan.max_results:
        opts = opts.model_copy(update={"max_results": plan.max_results})
        warnings.append(f"MAX_RESULTS_CLAMPED:{plan.max_results}")

    remaining_rps = st.rps.check(caller.acct_key, plan.rps)
    reserve = min(opts.max_results, len(opts.seeds) * RESERVE_PER_SEED)
    st.quota.reserve(caller.acct_key, reserve, plan.monthly_keywords)
    try:
        result = await st.pipeline.run(opts)
    except BaseException:
        st.quota.refund(caller.acct_key, reserve)
        raise
    rows = result.rows
    allowed = st.quota.settle(caller.acct_key, reserve, len(rows), plan.monthly_keywords)
    if allowed < len(rows):
        rows = rows[:allowed]
        warnings.append("TRUNCATED_QUOTA")
    summary = {**result.summary, "warnings": result.summary["warnings"] + warnings}
    used = st.quota.used(caller.acct_key)
    remaining = max(0, plan.monthly_keywords - used)
    headers = {"X-RateLimit-Remaining": str(int(remaining_rps)), "X-Quota-Remaining": str(remaining)}

    if body.format == "csv":
        from ac_core.csv_export import to_csv

        headers["Content-Disposition"] = 'attachment; filename="keywords.csv"'
        return Response(to_csv(rows), media_type="text/csv; charset=utf-8-sig", headers=headers)
    return JSONResponse({
        "success": True,
        "data": {"rows": [r.model_dump(mode="json") for r in rows], "summary": summary},
        "request_id": request.state.request_id,
        "usage": {"plan": plan.name, "keywords_charged": len(rows), "keywords_used": used,
                  "keywords_limit": plan.monthly_keywords, "keywords_remaining": remaining},
    }, headers=headers)
