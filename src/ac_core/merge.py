"""Cross-platform merge, de-duplication, classification, score, filters and sort (spec 4.4)."""
from __future__ import annotations

from dataclasses import dataclass, field

from .intent import intent, question_type
from .models import PLATFORMS, AutocompleteOptions, KeywordRow, PlatformStat
from .normalize import clean_text, normalize_key
from .scoring import SERP_ROW_SCORE, hit_score, normalise

MAX_MATCHED_QUERIES = 10
MIN_LEN, MAX_LEN = 2, 80


@dataclass
class Hit:
    platform: str
    query: str
    expansion: str
    rank: int
    text: str
    relevance: int | None
    seed: str
    row_type: str = "autocomplete"


@dataclass
class _Acc:
    keyword: str
    seed: str
    expansion: str
    row_type: str
    queries: list[str] = field(default_factory=list)
    per: dict[str, dict] = field(default_factory=dict)
    raw: float = 0.0


def merge(hits: list[Hit], opts: AutocompleteOptions) -> tuple[list[KeywordRow], bool]:
    """Hits must be in first-appearance order (plan order, then rank). Returns (rows, truncated)."""
    acc: dict[str, _Acc] = {}
    for h in hits:
        key = normalize_key(h.text)
        if not (MIN_LEN <= len(key) <= MAX_LEN):
            continue
        a = acc.get(key)
        if a is None:
            a = acc[key] = _Acc(keyword=clean_text(h.text), seed=h.seed, expansion=h.expansion, row_type=h.row_type)
        elif a.row_type != h.row_type:
            if a.row_type == "autocomplete":
                continue  # SERP row duplicating an autocomplete keyword: autocomplete wins
            if h.row_type == "autocomplete":  # autocomplete arriving after a SERP row replaces it
                a = acc[key] = _Acc(keyword=clean_text(h.text), seed=h.seed, expansion=h.expansion,
                                    row_type="autocomplete")
            else:
                continue
        if h.query not in a.queries:
            a.queries.append(h.query)
        p = a.per.get(h.platform)
        if p is None:
            a.per[h.platform] = {"best_rank": h.rank, "relevance": h.relevance, "queries": [h.query], "best_query": h.query}
        else:
            if h.rank < p["best_rank"]:
                p["best_rank"], p["best_query"] = h.rank, h.query
            if h.relevance is not None and (p["relevance"] is None or h.relevance > p["relevance"]):
                p["relevance"] = h.relevance
            if h.query not in p["queries"]:
                p["queries"].append(h.query)
        if a.row_type == "autocomplete":
            a.raw += hit_score(h.platform, h.rank, h.relevance)

    scores = normalise({k: a.raw for k, a in acc.items() if a.row_type == "autocomplete"})
    rows: list[KeywordRow] = []
    for key, a in acc.items():
        qt = question_type(a.keyword, opts.language)
        if opts.only_questions and qt is None:
            continue
        if any(x in key for x in opts.exclude_keywords):
            continue
        platforms = [p for p in PLATFORMS if p in a.per]
        rows.append(KeywordRow(
            keyword=a.keyword, normalized_keyword=key, type=a.row_type, platforms=platforms,
            found_in_count=len(platforms),
            per_platform={p: PlatformStat(best_rank=a.per[p]["best_rank"], relevance=a.per[p]["relevance"],
                                          hits=len(a.per[p]["queries"]), best_query=a.per[p]["best_query"])
                          for p in platforms},
            seed=a.seed, expansion=a.expansion, matched_queries=a.queries[:MAX_MATCHED_QUERIES],
            is_question=qt is not None, question_type=qt, intent=intent(a.keyword, qt is not None),
            score=scores.get(key, SERP_ROW_SCORE) if a.row_type == "autocomplete" else SERP_ROW_SCORE,
            word_count=len(a.keyword.split()), char_count=len(a.keyword),
            country=opts.country, language=opts.language,
        ))
    rows.sort(key=lambda r: (-r.score, -r.found_in_count, r.keyword))
    truncated = len(rows) > opts.max_results
    return rows[: opts.max_results], truncated
