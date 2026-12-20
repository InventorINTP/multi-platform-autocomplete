"""Request options, keyword rows and the run summary (spec 3)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PLATFORMS: tuple[str, ...] = ("google", "youtube", "pinterest", "amazon")
Expansion = Literal["seed_only", "questions", "alphabet", "standard", "full"]
Position = Literal["suffix", "prefix", "both"]
RowType = Literal["autocomplete", "people_also_ask", "related_search"]


class AutocompleteOptions(BaseModel):
    """Canonical, already-normalised options the pipeline runs on (snake_case)."""

    seeds: list[str]
    platforms: list[str] = Field(default_factory=lambda: list(PLATFORMS))
    country: str = "US"
    language: str = "en"
    expansion: Expansion = "standard"
    expand_alphabet_digits: bool = False
    expand_position: Position = "suffix"
    include_questions: bool = True
    question_platforms: list[str] = Field(default_factory=lambda: ["google", "youtube"])
    include_modifiers: bool = False
    custom_prefixes: list[str] = Field(default_factory=list, max_length=20)
    include_related_searches: bool = False
    max_suggestions_per_query: int = Field(10, ge=1, le=20)
    depth: int = Field(1, ge=1, le=2)
    depth_top_n: int = Field(5, ge=1, le=10)
    max_queries_per_seed: int = Field(80, ge=10, le=200)
    max_results: int = Field(1000, ge=1, le=10000)
    only_questions: bool = False
    exclude_keywords: list[str] = Field(default_factory=list)
    csv: bool = False

    def fingerprint(self) -> str:
        blob = json.dumps(self.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode()).hexdigest()[:24]


class ActorInput(BaseModel):
    """Apify input (camelCase, `.actor/input_schema.json`). Also the MCP tool input schema."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    seeds: list[str] = Field(description="Seed keywords (1-50, each 1-80 characters)")
    platforms: list[Literal["google", "youtube", "pinterest", "amazon"]] = Field(
        default_factory=lambda: list(PLATFORMS), description="Autocomplete sources")
    country: str = Field("US", description="ISO 3166-1 alpha-2 country (Google/YouTube gl, Amazon marketplace)")
    language: str = Field("en", description="ISO 639-1 language (hl, question prefixes, Amazon lop)")
    expansion: Expansion = Field("standard", description="seed_only | questions | alphabet | standard | full")
    expandAlphabetDigits: bool = Field(False, description="Add 0-9 to the alphabet expansion")
    expandPosition: Position = Field("suffix", description="suffix (seed a) | prefix (a seed) | both")
    includeQuestions: bool = Field(True, description="Question/comparison prefixes (how, what, why, best, vs...)")
    questionPlatforms: list[Literal["google", "youtube", "pinterest", "amazon"]] = Field(
        default_factory=lambda: ["google", "youtube"], description="Platforms that get question prefixes")
    includeModifiers: bool = Field(False, description="Buyer modifiers (best, cheap, vs, for, near me, ...)")
    customPrefixes: list[str] = Field(default_factory=list, max_length=20, description="Up to 20 custom prefixes")
    includeRelatedSearches: bool = Field(False, description="Google SERP People Also Ask + Related searches (best-effort)")
    maxSuggestionsPerQuery: int = Field(10, ge=1, le=20)
    depth: int = Field(1, ge=1, le=2)
    depthTopN: int = Field(5, ge=1, le=10)
    maxQueriesPerSeed: int = Field(80, ge=10, le=200)
    maxResults: int = Field(1000, ge=1, le=10000)
    onlyQuestions: bool = False
    excludeKeywords: list[str] = Field(default_factory=list)
    csv: bool = False
    proxyConfiguration: dict[str, Any] | None = None

    @classmethod
    def from_raw(cls, raw: dict | None) -> "ActorInput":
        return cls.model_validate(raw or {})

    def to_options_dict(self) -> dict[str, Any]:
        return {
            "seeds": self.seeds, "platforms": list(self.platforms), "country": self.country,
            "language": self.language, "expansion": self.expansion,
            "expand_alphabet_digits": self.expandAlphabetDigits, "expand_position": self.expandPosition,
            "include_questions": self.includeQuestions, "question_platforms": list(self.questionPlatforms),
            "include_modifiers": self.includeModifiers, "custom_prefixes": self.customPrefixes,
            "include_related_searches": self.includeRelatedSearches,
            "max_suggestions_per_query": self.maxSuggestionsPerQuery, "depth": self.depth,
            "depth_top_n": self.depthTopN, "max_queries_per_seed": self.maxQueriesPerSeed,
            "max_results": self.maxResults, "only_questions": self.onlyQuestions,
            "exclude_keywords": self.excludeKeywords, "csv": self.csv,
        }


class PlatformStat(BaseModel):
    best_rank: int
    relevance: int | None = None
    hits: int
    best_query: str


class KeywordRow(BaseModel):
    """One dataset row = one de-duplicated keyword (spec 3.2)."""

    success: bool = True
    keyword: str
    normalized_keyword: str
    type: RowType
    platforms: list[str]
    found_in_count: int
    per_platform: dict[str, PlatformStat]
    seed: str
    expansion: str
    matched_queries: list[str]
    is_question: bool
    question_type: str | None
    intent: str
    score: int = Field(ge=0, le=100)
    word_count: int
    char_count: int
    country: str
    language: str


class RunResult(BaseModel):
    rows: list[KeywordRow]
    summary: dict[str, Any]
    csv: str | None = None
