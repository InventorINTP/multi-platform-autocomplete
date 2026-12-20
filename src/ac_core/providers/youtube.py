"""YouTube Suggest: Google Suggest with ds=yt, client=firefox (spec 4.3 (2))."""
from __future__ import annotations

from .base import RequestSpec, Suggestion, accept_language
from .google import URL, parse_google


class YouTubeProvider:
    platform = "youtube"
    bucket = "youtube"  # separate bucket from Google Suggest, same host

    def build_request(self, query: str, country: str, language: str) -> RequestSpec:
        return RequestSpec(URL, {"client": "firefox", "ds": "yt", "hl": language, "gl": country.lower(), "q": query},
                           {"Accept": "*/*", "Accept-Language": accept_language(language, country)})

    def parse(self, status: int, body: str, query: str, expansion: str, limit: int) -> list[Suggestion]:
        out = parse_google(body, query, expansion, limit, platform="youtube")
        for s in out:  # YouTube suggest carries no relevance
            s.relevance = None
        return out
