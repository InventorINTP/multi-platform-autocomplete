import random

import pytest

from ac_core.providers import AmazonProvider, GoogleProvider, PinterestProvider, ProviderBlocked, ProviderParseError, YouTubeProvider
from ac_core.providers.amazon import MARKETPLACES, parse_amazon
from ac_core.providers.google import parse_google
from ac_core.providers.pinterest import parse_pinterest

from .conftest import fixture


def test_google_chrome_json():
    s = parse_google(fixture("google_chrome.json"), "ceramic mug", "seed", limit=20)
    assert len(s) == 15 and s[0].text == "ceramic mugs" and s[0].rank == 1 and s[0].relevance == 1250
    assert s[1].relevance == 850 and s[-1].suggest_type == "ENTITY" and s[-1].rank == 15
    assert len(parse_google(fixture("google_chrome.json"), "q", "seed", limit=10)) == 10


def test_google_jsonp_fallback():
    s = parse_google(fixture("google_jsonp.txt"), "ceramic mug", "seed")
    assert [x.text for x in s] == ["ceramic mug", "ceramic mug making", "ceramic mug tutorial"]
    assert all(x.relevance is None for x in s)


def test_youtube_firefox():
    s = YouTubeProvider().parse(200, fixture("youtube_firefox.json"), "ceramic mug", "seed", 10)
    assert len(s) == 10 and s[1].text == "ceramic mug making" and s[0].platform == "youtube"
    assert all(x.relevance is None for x in s)


def test_pinterest_only_query_items_label_fallback():
    s = parse_pinterest(fixture("pinterest.json"), "home decor", "seed")
    assert [x.text for x in s] == ["home decor ideas", "home decor living room", "home decor bedroom", "home decor aesthetic"]
    assert [x.rank for x in s] == [1, 2, 3, 4]


def test_pinterest_errors():
    with pytest.raises(ProviderParseError):
        parse_pinterest(fixture("pinterest_error_400.json"), "q", "seed")
    with pytest.raises(ProviderBlocked):
        parse_pinterest(fixture("pinterest_error_429.json"), "q", "seed")


def test_amazon_values_only():
    s = parse_amazon(fixture("amazon.json"), "ceramic mug", "seed")
    assert [x.text for x in s] == ["ceramic mug", "ceramic mugs set of 4", "ceramic mug with lid"]
    assert parse_amazon(fixture("amazon_empty.json"), "x", "seed") == []


@pytest.mark.parametrize("body", ["", "{}", "[1]", "<html>", '{"suggestions": "x"}'])
def test_bad_bodies(body):
    with pytest.raises(ProviderParseError):
        parse_google(body, "q", "seed") if body != '{"suggestions": "x"}' else parse_amazon(body, "q", "seed")


def test_google_request_template():
    r = GoogleProvider().build_request("ceramic mug", "KR", "ko")
    assert r.url == "https://suggestqueries.google.com/complete/search"
    assert r.params == {"client": "chrome", "hl": "ko", "gl": "kr", "q": "ceramic mug"}
    assert r.headers["Accept-Language"] == "ko-KR, ko;q=0.9"


def test_youtube_request_template():
    r = YouTubeProvider().build_request("x", "US", "en")
    assert r.params["ds"] == "yt" and r.params["client"] == "firefox"


def test_pinterest_request_template():
    r = PinterestProvider(clock=lambda: 1700000000.123).build_request("home decor & more", "US", "en")
    assert r.url.endswith("/resource/AdvancedTypeaheadResource/get/")
    assert r.params["data"] == '{"options":{"term":"home decor & more"},"context":{}}'
    assert r.params["source_url"] == "/search/pins/?q=home+decor+%26+more" and r.params["_"] == "1700000000123"
    assert "autocomplete_request_surface" not in r.params["data"]
    assert r.headers["X-Requested-With"] == "XMLHttpRequest"


def test_amazon_marketplaces_and_random_ids():
    assert len(MARKETPLACES) == 16
    p = AmazonProvider(rng=random.Random(1))
    r = p.build_request("ceramic mug", "GB", "en")
    assert r.url == "https://completion.amazon.co.uk/api/2017/suggestions"
    assert r.params["mid"] == "A1F83G8C2ARO7P" and r.params["lop"] == "en_GB" and r.params["limit"] == "11"
    sid = r.params["session-id"]
    assert len(sid) == 19 and sid[3] == "-" and sid[11] == "-" and len(r.params["request-id"]) == 12
    assert p.build_request("ceramic mug", "GB", "en").params["session-id"] != sid
    assert p.build_request("x", "KR", "ko") is None
