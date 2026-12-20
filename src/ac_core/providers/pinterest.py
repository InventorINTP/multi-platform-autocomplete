"""Pinterest AdvancedTypeaheadResource (spec 4.3 (3)). Only items with type == "query" are kept."""
from __future__ import annotations

import json
import time
from urllib.parse import quote_plus

from .base import ProviderBlocked, ProviderParseError, RequestSpec, Suggestion, accept_language, load_json

URL = "https://www.pinterest.com/resource/AdvancedTypeaheadResource/get/"


class PinterestProvider:
    platform = "pinterest"
    bucket = "pinterest"

    def __init__(self, clock=time.time):
        self.clock = clock

    def build_request(self, query: str, country: str, language: str) -> RequestSpec:
        data = json.dumps({"options": {"term": query}, "context": {}}, separators=(",", ":"), ensure_ascii=False)
        return RequestSpec(
            URL,
            {"source_url": f"/search/pins/?q={quote_plus(query)}", "data": data, "_": str(int(self.clock() * 1000))},
            {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest", "X-Pinterest-AppState": "active",
             "x-pinterest-pws-handler": "www/index.js", "Accept-Language": accept_language(language, country)},
        )

    def parse(self, status: int, body: str, query: str, expansion: str, limit: int) -> list[Suggestion]:
        return parse_pinterest(body, query, expansion, limit)


def parse_pinterest(body: str, query: str, expansion: str, limit: int = 10) -> list[Suggestion]:
    j = load_json(body)
    rr = j.get("resource_response") if isinstance(j, dict) else None
    if not isinstance(rr, dict):
        raise ProviderParseError("pinterest: no resource_response")
    err = rr.get("error")
    if err:
        st = (err.get("http_status") if isinstance(err, dict) else None) or rr.get("http_status")
        if st in (403, 429):
            raise ProviderBlocked(f"pinterest error http_status={st}")
        raise ProviderParseError(f"pinterest error: {str(err)[:200]}")
    data = rr.get("data")
    items = data.get("items") if isinstance(data, dict) else None
    if items is None:
        raise ProviderParseError("pinterest: no data.items")
    out = []
    for it in items:
        if not isinstance(it, dict) or it.get("type") != "query":
            continue
        text = it.get("query") or it.get("label")
        if isinstance(text, str) and text.strip():
            out.append(Suggestion(text=text, rank=len(out) + 1, platform="pinterest", query=query, expansion=expansion))
        if len(out) >= limit:
            break
    return out
