"""Provider contract: each platform builds a fixed-template request and parses the response."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Suggestion:
    text: str
    rank: int  # 1-based
    platform: str
    query: str
    expansion: str
    relevance: int | None = None
    suggest_type: str | None = None


@dataclass
class RequestSpec:
    url: str  # fixed per provider; user text only goes into params
    params: dict[str, str]
    headers: dict[str, str] = field(default_factory=dict)


class ProviderParseError(Exception):
    """The response did not have the expected shape."""


class ProviderBlocked(Exception):
    """403 / captcha / platform said no. Not retried."""


class Provider(Protocol):
    platform: str
    bucket: str  # rate-limit bucket name

    def build_request(self, query: str, country: str, language: str) -> RequestSpec | None: ...

    def parse(self, status: int, body: str, query: str, expansion: str, limit: int) -> list[Suggestion]: ...


_JSONP = re.compile(r"^[\w.$]+\((.*)\)\s*;?\s*$", re.S)


def load_json(body: str) -> Any:
    """JSON, or the JSON inside a JSONP wrapper like window.google.ac.h([...])."""
    body = body.strip()
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        m = _JSONP.match(body)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError as e:
                raise ProviderParseError(f"bad JSONP: {e}") from e
        raise ProviderParseError("response is not JSON")


def accept_language(language: str, country: str) -> str:
    base = language.split("-")[0]
    return f"{base}-{country}, {base};q=0.9"
