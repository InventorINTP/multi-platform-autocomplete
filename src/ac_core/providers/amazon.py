"""Amazon completion API (spec 4.3 (4)). Marketplace by country; random session-id/request-id per query."""
from __future__ import annotations

import random
import string

from .base import ProviderParseError, RequestSpec, Suggestion, accept_language, load_json

# country -> (host, marketplace id, lop)
MARKETPLACES: dict[str, tuple[str, str, str]] = {
    "US": ("completion.amazon.com", "ATVPDKIKX0DER", "en_US"),
    "CA": ("completion.amazon.ca", "A2EUQ1WTGCTBG2", "en_CA"),
    "MX": ("completion.amazon.com.mx", "A1AM78C64UM0Y8", "es_MX"),
    "BR": ("completion.amazon.com.br", "A2Q3Y263D00KWC", "pt_BR"),
    "GB": ("completion.amazon.co.uk", "A1F83G8C2ARO7P", "en_GB"),
    "DE": ("completion.amazon.de", "A1PA6795UKMFR9", "de_DE"),
    "FR": ("completion.amazon.fr", "A13V1IB3VIYZZH", "fr_FR"),
    "IT": ("completion.amazon.it", "APJ6JRA9NG5V4", "it_IT"),
    "ES": ("completion.amazon.es", "A1RKKUPIHCS9HS", "es_ES"),
    "NL": ("completion.amazon.nl", "A1805IZSGTT6HS", "nl_NL"),
    "SE": ("completion.amazon.se", "A2NODRKZP88ZB9", "sv_SE"),
    "PL": ("completion.amazon.pl", "A1C3SOZRARQ6R3", "pl_PL"),
    "JP": ("completion.amazon.co.jp", "A1VC38T7YXB528", "ja_JP"),
    "IN": ("completion.amazon.in", "A21TJRUUN4KGV", "en_IN"),
    "AU": ("completion.amazon.com.au", "A39IBJ37TRP1C6", "en_AU"),
    "SG": ("completion.amazon.sg", "A19VAU5U5O7RUS", "en_SG"),
}


def _session_id(rng: random.Random) -> str:
    d = lambda n: "".join(rng.choice(string.digits) for _ in range(n))  # noqa: E731
    return f"{d(3)}-{d(7)}-{d(7)}"


class AmazonProvider:
    platform = "amazon"
    bucket = "amazon"

    def __init__(self, rng: random.Random | None = None):
        self.rng = rng or random.Random()

    def build_request(self, query: str, country: str, language: str) -> RequestSpec | None:
        mp = MARKETPLACES.get(country)
        if not mp:
            return None  # caller turns this into AMAZON_MARKETPLACE_UNAVAILABLE:{country}
        host, mid, lop = mp
        rid = "".join(self.rng.choice(string.ascii_uppercase + string.digits) for _ in range(12))
        params = {
            "limit": "11", "prefix": query, "suggestion-type": "KEYWORD", "page-type": "Gateway", "alias": "aps",
            "site-variant": "desktop", "version": "3", "event": "onKeyPress", "wc": "", "lop": lop,
            "avg-ks-time": "71", "fb": "1", "plain-mid": "1", "client-info": "amazon-search-ui", "mid": mid,
            "b2b": "0", "fresh": "0", "ks": "71", "session-id": _session_id(self.rng), "request-id": rid,
            "customer-id": "",
        }
        return RequestSpec(f"https://{host}/api/2017/suggestions", params,
                           {"Accept": "application/json", "Accept-Language": accept_language(language, country)})

    def parse(self, status: int, body: str, query: str, expansion: str, limit: int) -> list[Suggestion]:
        return parse_amazon(body, query, expansion, limit)


def parse_amazon(body: str, query: str, expansion: str, limit: int = 10) -> list[Suggestion]:
    j = load_json(body)
    if not isinstance(j, dict) or not isinstance(j.get("suggestions"), list):
        raise ProviderParseError("amazon: no suggestions[]")
    out = []
    for s in j["suggestions"]:
        v = s.get("value") if isinstance(s, dict) else None
        if isinstance(v, str) and v.strip():
            out.append(Suggestion(text=v, rank=len(out) + 1, platform="amazon", query=query, expansion=expansion))
        if len(out) >= limit:
            break
    return out
