"""Query plan per seed x platform (spec 4.2)."""
from __future__ import annotations

import string
from dataclasses import dataclass

from .models import AutocompleteOptions

QUESTION_PREFIXES: dict[str, list[str]] = {
    "en": ["how to", "how", "what is", "what", "why", "when", "where", "who", "which", "is", "are", "can",
           "does", "do", "should", "best", "vs"],
    "es": ["cómo", "como", "qué", "que", "por qué", "cuándo", "dónde", "quién", "cuál", "es", "son", "puedo"],
    "de": ["wie", "was", "warum", "wann", "wo", "wer", "welche", "ist", "sind", "kann"],
    "fr": ["comment", "quoi", "pourquoi", "quand", "où", "qui", "quel", "est", "sont", "peut"],
    "pt": ["como", "o que", "por que", "quando", "onde", "quem", "qual", "é", "são"],
    "it": ["come", "cosa", "perché", "quando", "dove", "chi", "quale", "è"],
    "ja": ["どうやって", "なぜ", "何", "いつ", "どこ", "誰", "どれ"],
    "ko": ["어떻게", "왜", "뭐", "무엇", "언제", "어디", "누구", "어떤"],
    "nl": ["hoe", "wat", "waarom", "wanneer", "waar", "wie", "welke"],
    "id": ["bagaimana", "apa", "mengapa", "kapan", "di mana", "siapa"],
}
MAX_QUESTION_PREFIXES = 20
MODIFIERS = ["best", "cheap", "vs", "for", "with", "without", "near me", "alternative", "buy", "top", "review", "price"]
LETTERS = list(string.ascii_lowercase)
DIGITS = list(string.digits)


@dataclass(frozen=True)
class Query:
    seed: str
    platform: str
    query: str
    expansion: str


def question_prefixes(language: str) -> list[str]:
    return QUESTION_PREFIXES.get(language.split("-")[0].lower(), QUESTION_PREFIXES["en"])[:MAX_QUESTION_PREFIXES]


def plan_for(seed: str, platform: str, opts: AutocompleteOptions) -> tuple[list[Query], bool]:
    """Queries for one seed on one platform, in priority order, and whether the cap cut it.

    Priority (kept when the cap applies): seed -> questions -> alphabet -> modifiers -> custom.
    A query already planned for this platform (same text, case-insensitive) is not repeated; the
    first expansion that produced it wins. That matters in `full`: "best" and "vs" are both question
    prefixes and modifiers, so Google/YouTube `full` plans 64 queries, not 66.
    """
    exp = opts.expansion
    groups: list[list[tuple[str, str]]] = [[(seed, "seed")]]

    if exp in ("questions", "standard", "full") and opts.include_questions and platform in opts.question_platforms:
        groups.append([(f"{w} {seed}", f"question_prefix:{w}") for w in question_prefixes(opts.language)])

    if exp in ("alphabet", "standard", "full"):
        chars = LETTERS + (DIGITS if (opts.expand_alphabet_digits or exp == "full") else [])
        alpha = []
        for c in chars:
            if opts.expand_position in ("suffix", "both"):
                alpha.append((f"{seed} {c}", f"alphabet_suffix:{c}"))
            if opts.expand_position in ("prefix", "both"):
                alpha.append((f"{c} {seed}", f"alphabet_prefix:{c}"))
        groups.append(alpha)

    if exp != "seed_only" and (opts.include_modifiers or exp == "full"):
        groups.append([(f"{w} {seed}", f"modifier_prefix:{w}") for w in MODIFIERS])

    if opts.custom_prefixes:
        groups.append([(f"{w} {seed}", f"custom_prefix:{w}") for w in opts.custom_prefixes[:20]])

    out: list[Query] = []
    seen: set[str] = set()
    for group in groups:
        for q, e in group:
            k = q.lower()
            if k in seen:
                continue
            seen.add(k)
            out.append(Query(seed, platform, q, e))
    capped = len(out) > opts.max_queries_per_seed
    return out[: opts.max_queries_per_seed], capped


def build_plan(opts: AutocompleteOptions) -> tuple[list[Query], list[str]]:
    """Full plan across seeds and platforms, plus QUERY_CAP_REACHED warnings."""
    plan: list[Query] = []
    warnings: list[str] = []
    for seed in opts.seeds:
        for platform in opts.platforms:
            qs, capped = plan_for(seed, platform, opts)
            plan += qs
            if capped:
                warnings.append(f"QUERY_CAP_REACHED:{seed}:{platform}")
    return plan, warnings
