from collections import Counter

import pytest

from ac_core import build_options
from ac_core.expansions import QUESTION_PREFIXES, build_plan, plan_for, question_prefixes


def opts(**kw):
    return build_options({"seeds": ["ceramic mug"], **kw})


def counts(o):
    plan, warnings = build_plan(o)
    return Counter(q.platform for q in plan), warnings


def test_seed_only():
    c, _ = counts(opts(expansion="seed_only"))
    assert c == {"google": 1, "youtube": 1, "pinterest": 1, "amazon": 1}


def test_standard_counts_44_27_total_142():
    c, w = counts(opts())
    assert c == {"google": 44, "youtube": 44, "pinterest": 27, "amazon": 27}
    assert sum(c.values()) == 142 and w == []


def test_full_counts():
    # spec 4.2 says 66/49; "best" and "vs" are both question prefixes and modifiers, and duplicate
    # queries are removed (rule 7), so Google/YouTube plan 64. Pinterest/Amazon get no questions: 49.
    c, _ = counts(opts(expansion="full"))
    assert c == {"google": 64, "youtube": 64, "pinterest": 49, "amazon": 49}


def test_question_prefixes_en_17_with_best_and_vs():
    en = question_prefixes("en")
    assert len(en) == 17 and {"how", "what", "why", "best", "vs", "how to"} <= set(en)
    assert question_prefixes("ko") == QUESTION_PREFIXES["ko"] and question_prefixes("zh-CN") == en
    assert question_prefixes("es")[0] == "cómo"


def test_question_platforms_default_and_custom():
    plan, _ = build_plan(opts())
    qp = {q.platform for q in plan if q.expansion.startswith("question_prefix:")}
    assert qp == {"google", "youtube"}
    plan, _ = build_plan(opts(question_platforms=["amazon"]))
    assert {q.platform for q in plan if q.expansion.startswith("question_prefix:")} == {"amazon"}


def test_positions_and_digits():
    o = opts(expansion="alphabet", expand_position="prefix", expand_alphabet_digits=True, platforms=["google"])
    qs, _ = plan_for("mug", "google", o)
    assert [q.query for q in qs][:3] == ["mug", "a mug", "b mug"] and len(qs) == 1 + 36
    assert qs[-1].expansion == "alphabet_prefix:9"
    o = opts(expansion="alphabet", expand_position="both", platforms=["google"])
    qs, _ = plan_for("mug", "google", o)
    assert [q.query for q in qs][1:3] == ["mug a", "a mug"] and len(qs) == 53


def test_custom_prefixes_and_order():
    o = opts(expansion="seed_only", custom_prefixes=["gift", "personalized"])
    qs, _ = plan_for("mug", "google", o)
    assert [(q.query, q.expansion) for q in qs] == [("mug", "seed"), ("gift mug", "custom_prefix:gift"),
                                                    ("personalized mug", "custom_prefix:personalized")]


def test_cap_keeps_priority_and_warns():
    o = opts(max_queries_per_seed=20)
    qs, capped = plan_for("ceramic mug", "google", o)
    assert capped and len(qs) == 20
    assert qs[0].expansion == "seed" and all(q.expansion.startswith("question_prefix") for q in qs[1:18])
    assert qs[18].expansion == "alphabet_suffix:a"
    _, w = build_plan(o)
    assert "QUERY_CAP_REACHED:ceramic mug:google" in w and "QUERY_CAP_REACHED:ceramic mug:pinterest" in w


def test_dedupe_queries_case_insensitive():
    o = opts(expansion="seed_only", custom_prefixes=["Ceramic"], seeds=["Mug"])
    qs, _ = plan_for("Mug", "google", o)
    assert len(qs) == 2
    o = opts(expansion="questions", custom_prefixes=["How to"])
    qs, _ = plan_for("ceramic mug", "google", o)
    assert [q.query for q in qs].count("how to ceramic mug") == 1 and len(qs) == 18


def test_include_questions_off():
    c, _ = counts(opts(include_questions=False))
    assert c["google"] == 27


@pytest.mark.parametrize("lang,first", [("de", "wie"), ("ja", "どうやって"), ("id", "bagaimana")])
def test_language_tables(lang, first):
    plan, _ = build_plan(opts(language=lang, expansion="questions", platforms=["google"]))
    assert plan[1].query == f"{first} ceramic mug"
