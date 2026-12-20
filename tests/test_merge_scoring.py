import pytest

from ac_core import build_options
from ac_core.merge import Hit, merge
from ac_core.scoring import hit_score, position_factor


def opts(**kw):
    return build_options({"seeds": ["mug"], **kw})


def H(platform, query, rank, text, rel=None, exp="seed", seed="mug", t="autocomplete"):
    return Hit(platform, query, exp, rank, text, rel, seed, t)


def test_position_factor_and_hit_score():
    assert position_factor(1) == 1.0 and position_factor(2) == pytest.approx(1 / 1.15)
    assert position_factor(5) == pytest.approx(0.625)
    assert hit_score("google", 1, None) == pytest.approx(1.2)
    assert hit_score("google", 1, 500) == pytest.approx(1.2 * 0.75)
    assert hit_score("google", 1, 5000) == pytest.approx(1.2)
    assert hit_score("youtube", 1, 900) == pytest.approx(1.0)  # relevance only for google
    assert hit_score("amazon", 5, None) == pytest.approx(0.9 * (0.5 + 0.5 * 0.625))


def test_cross_platform_merge():
    hits = [
        H("youtube", "mug", 1, "Mug  Ideas"),
        H("google", "mug", 3, "mug ideas", rel=600),
        H("google", "mug a", 2, "mug ideas", rel=850, exp="alphabet_suffix:a"),
        H("amazon", "mug", 1, "mug set"),
    ]
    rows, trunc = merge(hits, opts())
    r = next(x for x in rows if x.normalized_keyword == "mug ideas")
    assert r.keyword == "Mug Ideas" and r.platforms == ["google", "youtube"] and r.found_in_count == 2
    g = r.per_platform["google"]
    assert (g.best_rank, g.relevance, g.hits, g.best_query) == (2, 850, 2, "mug a")
    assert r.per_platform["youtube"].relevance is None
    assert r.expansion == "seed" and r.seed == "mug" and r.matched_queries == ["mug", "mug a"]
    assert not trunc


def test_nfc_dedupe():
    rows, _ = merge([H("google", "q", 1, "cafe\u0301 mug"), H("youtube", "q", 1, "CAFÉ MUG")], opts())
    assert len(rows) == 1 and rows[0].found_in_count == 2


def test_score_top_is_100_and_ordering():
    hits = [H("google", "mug", 1, "mug ideas", rel=1000), H("youtube", "mug", 1, "mug ideas"),
            H("amazon", "mug", 5, "mug rack")]
    rows, _ = merge(hits, opts())
    assert [r.keyword for r in rows] == ["mug ideas", "mug rack"]
    assert rows[0].score == 100
    assert rows[1].score == round(100 * hit_score("amazon", 5, None) / (1.2 + 1.0))


def test_matched_queries_cap_and_length_filter():
    hits = [H("google", f"mug {c}", 1, "mug x") for c in "abcdefghijkl"] + [H("google", "mug", 2, "m"),
                                                                             H("google", "mug", 3, "x" * 81)]
    rows, _ = merge(hits, opts())
    assert len(rows) == 1 and len(rows[0].matched_queries) == 10 and rows[0].per_platform["google"].hits == 12


def test_filters():
    hits = [H("google", "q", 1, "how to clean mug"), H("google", "q", 2, "mug cheap"), H("google", "q", 3, "mug set")]
    assert [r.keyword for r in merge(hits, opts(only_questions=True))[0]] == ["how to clean mug"]
    assert {r.keyword for r in merge(hits, opts(exclude_keywords=["CHEAP"]))[0]} == {"how to clean mug", "mug set"}


def test_serp_rows_fixed_score_and_autocomplete_wins():
    hits = [H("google", "mug", 1, "mug ideas"),
            H("google", "mug", 1, "Mug Ideas", exp="serp:related_search", t="related_search"),
            H("google", "mug", 1, "how long do mugs last", exp="serp:people_also_ask", t="people_also_ask")]
    rows, _ = merge(hits, opts())
    by = {r.normalized_keyword: r for r in rows}
    assert by["mug ideas"].type == "autocomplete" and by["mug ideas"].score == 100
    paa = by["how long do mugs last"]
    assert paa.type == "people_also_ask" and paa.score == 40 and paa.expansion == "serp:people_also_ask"
    assert paa.question_type == "how_to"


def test_max_results_cut_with_tiebreak():
    hits = [H("google", "q", 1, "b mug"), H("google", "q2", 1, "a mug"), H("amazon", "q", 3, "c mug")]
    rows, trunc = merge(hits, opts(max_results=2))
    assert trunc and [r.keyword for r in rows] == ["a mug", "b mug"]
