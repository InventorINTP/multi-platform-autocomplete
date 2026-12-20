"""RESULTS.csv (UTF-8 BOM, spec 3.2)."""
from __future__ import annotations

import csv
import io

from .models import PLATFORMS, KeywordRow

CSV_COLUMNS = ["keyword", "type", "platforms", "found_in_count", "best_platform", "best_rank", "relevance", "seed",
               "expansion", "is_question", "question_type", "intent", "score", "word_count", "char_count", "country",
               "language"]
_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _safe(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    s = str(v)
    return "'" + s if s.startswith(_FORMULA) else s  # spreadsheet formula injection guard


def best_platform(row: KeywordRow) -> str | None:
    if not row.per_platform:
        return None
    return min(row.per_platform, key=lambda p: (row.per_platform[p].best_rank, PLATFORMS.index(p)))


def to_csv(rows: list[KeywordRow]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for r in rows:
        bp = best_platform(r)
        st = r.per_platform.get(bp) if bp else None
        w.writerow([_safe(x) for x in (
            r.keyword, r.type, "|".join(r.platforms), r.found_in_count, bp, st.best_rank if st else None,
            st.relevance if st else None, r.seed, r.expansion, r.is_question, r.question_type, r.intent, r.score,
            r.word_count, r.char_count, r.country, r.language)])
    return "\ufeff" + buf.getvalue()
