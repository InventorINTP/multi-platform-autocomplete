"""Google SERP People Also Ask + Related searches, best-effort (spec 4.3 (5)).

Google's markup changes often; the parser only trusts `data-q` attributes (PAA) and /search?q= links
after a "Related searches" heading. Blocked/consent/captcha pages give a warning, never an error.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from urllib.parse import unquote_plus

from .base import RequestSpec, accept_language

URL = "https://www.google.com/search"
MAX_ITEMS = 20
_DATA_Q = re.compile(r'data-q="([^"]+)"')
_REL_LINK = re.compile(r'<a[^>]+href="/search\?[^"]*?q=([^"&]+)')
_RELATED_MARKERS = ("Related searches", "연관 검색어", "People also search for")
# "/httpservice/retry/enablejs": Google's "turn on JavaScript" interstitial, served to plain HTTP clients
# instead of results (observed live 2026-12-20). The pipeline never runs a browser, so this is a block.
_BLOCK_MARKERS = ("consent.google.com", "/sorry/index", 'id="captcha-form"', "unusual traffic",
                  "/httpservice/retry/enablejs")

CHROME_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/131.0.0.0 Safari/537.36")


@dataclass
class SerpResult:
    people_also_ask: list[str] = field(default_factory=list)
    related_searches: list[str] = field(default_factory=list)
    warning: str | None = None  # SERP_BLOCKED | SERP_PARSE_EMPTY


def build_serp_request(seed: str, country: str, language: str) -> RequestSpec:
    return RequestSpec(URL, {"q": seed, "hl": language, "gl": country.lower(), "num": "10", "pws": "0"},
                       {"User-Agent": CHROME_UA, "Accept": "text/html", "Cookie": "CONSENT=YES+",
                        "Accept-Language": accept_language(language, country)})


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for it in items:
        t = re.sub(r"\s+", " ", it).strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:MAX_ITEMS]


def parse_serp(status: int, body: str, location: str = "") -> SerpResult:
    if status == 429 or (300 <= status < 400 and ("consent" in location or "sorry" in location)):
        return SerpResult(warning="SERP_BLOCKED")
    if status != 200 or any(m in body for m in _BLOCK_MARKERS) and "data-q=" not in body:
        return SerpResult(warning="SERP_BLOCKED")
    paa = _dedupe([html.unescape(m) for m in _DATA_Q.findall(body)])
    related: list[str] = []
    idx = min((i for i in (body.find(m) for m in _RELATED_MARKERS) if i >= 0), default=-1)
    if idx >= 0:
        related = _dedupe([unquote_plus(html.unescape(m)) for m in _REL_LINK.findall(body[idx:])])
    res = SerpResult(people_also_ask=paa, related_searches=related)
    if not paa and not related:
        res.warning = "SERP_PARSE_EMPTY"
    return res
