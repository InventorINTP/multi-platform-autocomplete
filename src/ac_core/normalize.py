"""Input validation and normalisation (spec 4.1). Upstream URLs are fixed templates; nothing here builds a URL."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from pydantic import ValidationError

from .errors import AppError, ErrorCode
from .models import PLATFORMS, AutocompleteOptions

MAX_SEEDS = 50
MAX_SEED_LEN = 80
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_WS = re.compile(r"\s+")
_QUOTES = "\"'“”‘’`"


def clean_text(s: str) -> str:
    """NFC + trim + single spaces (keeps case)."""
    return _WS.sub(" ", unicodedata.normalize("NFC", s)).strip()


def normalize_key(s: str) -> str:
    """De-duplication key: NFC, lower case, single spaces."""
    return clean_text(s).lower()


def normalize_seeds(raw: Any) -> list[str]:
    if not isinstance(raw, list) or not raw:
        raise AppError(ErrorCode.INVALID_SEEDS, "seeds must be a non-empty list of strings")
    out: list[str] = []
    seen: set[str] = set()
    for s in raw:
        if not isinstance(s, str) or _CTRL.search(s):
            continue
        s = clean_text(s).strip(_QUOTES).strip()
        if not (1 <= len(s) <= MAX_SEED_LEN):
            continue
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append(s)
    if not out:
        raise AppError(ErrorCode.INVALID_SEEDS, f"no valid seed (each must be 1-{MAX_SEED_LEN} characters)")
    if len(out) > MAX_SEEDS:
        raise AppError(ErrorCode.TOO_MANY_SEEDS, f"at most {MAX_SEEDS} seeds per request; got {len(out)}")
    return out


def normalize_platforms(raw: Any, field: str = "platforms") -> list[str]:
    if raw is None or raw == []:
        return list(PLATFORMS)
    if not isinstance(raw, list):
        raise AppError(ErrorCode.UNSUPPORTED_PLATFORM, f"{field} must be a list")
    got = []
    for p in raw:
        p = str(p).strip().lower()
        if p not in PLATFORMS:
            raise AppError(ErrorCode.UNSUPPORTED_PLATFORM, f"unsupported platform in {field}: {p!r}")
        if p not in got:
            got.append(p)
    return [p for p in PLATFORMS if p in got]


def normalize_country(raw: Any) -> str:
    c = str(raw or "US").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", c):
        raise AppError(ErrorCode.UNSUPPORTED_COUNTRY, f"country must be a 2-letter ISO code; got {raw!r}")
    return c


def normalize_language(raw: Any) -> str:
    s = str(raw or "en").strip().replace("_", "-")
    m = re.fullmatch(r"([A-Za-z]{2,3})(?:-([A-Za-z]{2}))?", s)
    if not m or len(s) > 5:
        raise AppError(ErrorCode.UNSUPPORTED_LANGUAGE, f"language must be an ISO 639-1 code like en or zh-CN; got {raw!r}")
    lang, region = m.group(1).lower(), m.group(2)
    return f"{lang}-{region.upper()}" if region else lang


def build_options(d: dict[str, Any]) -> AutocompleteOptions:
    """Validate a snake_case options dict (from the API or ActorInput) into AutocompleteOptions."""
    d = dict(d)
    d["seeds"] = normalize_seeds(d.get("seeds"))
    d["platforms"] = normalize_platforms(d.get("platforms"))
    if "question_platforms" in d:
        d["question_platforms"] = normalize_platforms(d["question_platforms"], "question_platforms") \
            if d["question_platforms"] else []
    d["country"] = normalize_country(d.get("country"))
    d["language"] = normalize_language(d.get("language"))
    d["custom_prefixes"] = [clean_text(p) for p in d.get("custom_prefixes") or [] if isinstance(p, str) and clean_text(p)]
    d["exclude_keywords"] = [normalize_key(p) for p in d.get("exclude_keywords") or [] if isinstance(p, str) and p.strip()]
    try:
        return AutocompleteOptions.model_validate(d)
    except ValidationError as e:
        first = e.errors()[0]
        loc = ".".join(str(x) for x in first["loc"])
        raise AppError(ErrorCode.INVALID_REQUEST, f"{loc}: {first['msg']}") from e
