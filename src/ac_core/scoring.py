"""Relative score 0-100 (spec 4.5 c). The highest raw score among autocomplete rows in a run becomes 100."""
from __future__ import annotations

PLATFORM_WEIGHT = {"google": 1.2, "youtube": 1.0, "pinterest": 0.9, "amazon": 0.9}
SERP_ROW_SCORE = 40


def position_factor(rank: int) -> float:
    return 1.0 / (1 + 0.15 * (rank - 1))


def hit_score(platform: str, rank: int, relevance: int | None) -> float:
    s = PLATFORM_WEIGHT.get(platform, 1.0) * (0.5 + 0.5 * position_factor(rank))
    if platform == "google" and relevance is not None:
        s *= 0.5 + 0.5 * min(1.0, relevance / 1000)
    return s


def normalise(raw: dict[str, float]) -> dict[str, int]:
    max_raw = max(raw.values(), default=0.0) or 1.0
    return {k: max(0, min(100, round(100 * v / max_raw))) for k, v in raw.items()}
