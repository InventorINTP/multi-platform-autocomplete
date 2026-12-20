"""Google Suggest, client=chrome: returns relevance and suggestion types (spec 4.3 (1))."""
from __future__ import annotations

from .base import ProviderParseError, RequestSpec, Suggestion, accept_language, load_json

URL = "https://suggestqueries.google.com/complete/search"


class GoogleProvider:
    platform = "google"
    bucket = "google"

    def build_request(self, query: str, country: str, language: str) -> RequestSpec:
        return RequestSpec(URL, {"client": "chrome", "hl": language, "gl": country.lower(), "q": query},
                           {"Accept": "*/*", "Accept-Language": accept_language(language, country)})

    def parse(self, status: int, body: str, query: str, expansion: str, limit: int) -> list[Suggestion]:
        return parse_google(body, query, expansion, limit)


def parse_google(body: str, query: str, expansion: str, limit: int = 10, platform: str = "google") -> list[Suggestion]:
    j = load_json(body)
    if not isinstance(j, list) or len(j) < 2 or not isinstance(j[1], list):
        raise ProviderParseError("google: expected [query, [suggestions], ...]")
    meta = j[4] if len(j) > 4 and isinstance(j[4], dict) else {}
    rel = meta.get("google:suggestrelevance") or []
    types = meta.get("google:suggesttype") or []
    out = []
    for i, item in enumerate(j[1][:limit]):
        text = item[0] if isinstance(item, list) and item else item  # JSONP (client=youtube) nests [text, ...]
        if not isinstance(text, str) or not text.strip():
            continue
        r = rel[i] if i < len(rel) and isinstance(rel[i], int) else None
        t = types[i] if i < len(types) and isinstance(types[i], str) else None
        out.append(Suggestion(text=text, rank=len(out) + 1, platform=platform, query=query, expansion=expansion,
                              relevance=r, suggest_type=t))
    return out
