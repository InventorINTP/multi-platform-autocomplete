from ac_core.providers.serp_related import build_serp_request, parse_serp

from .conftest import fixture


def test_paa_and_related():
    r = parse_serp(200, fixture("serp_paa.html"))
    assert r.people_also_ask == ["How long do ceramic mugs last?", "Are ceramic mugs safe for coffee?",
                                 "What is the difference between & ceramic and porcelain mugs?"]
    assert r.related_searches == ["ceramic mug wholesale", "ceramic mug printing", "머그컵"]  # only after the heading
    assert r.warning is None


def test_blocked_variants():
    assert parse_serp(200, fixture("serp_captcha.html")).warning == "SERP_BLOCKED"
    assert parse_serp(429, "").warning == "SERP_BLOCKED"
    assert parse_serp(302, "", "https://consent.google.com/ml?continue=x").warning == "SERP_BLOCKED"
    assert parse_serp(503, "").warning == "SERP_BLOCKED"


def test_enablejs_interstitial_is_blocked():
    """Shape of the page Google served the live smoke test (2026-12-20): a meta-refresh to enablejs."""
    r = parse_serp(200, fixture("serp_enablejs.html"))
    assert r.warning == "SERP_BLOCKED" and not r.people_also_ask and not r.related_searches


def test_empty():
    r = parse_serp(200, fixture("serp_empty.html"))
    assert r.warning == "SERP_PARSE_EMPTY" and r.people_also_ask == [] and r.related_searches == []


def test_request_template():
    r = build_serp_request("ceramic mug", "GB", "en")
    assert r.url == "https://www.google.com/search"
    assert r.params == {"q": "ceramic mug", "hl": "en", "gl": "gb", "num": "10", "pws": "0"}
    assert r.headers["Cookie"] == "CONSENT=YES+"
