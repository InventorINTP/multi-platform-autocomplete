"""Error codes (spec 3.4) and the exception that carries them."""
from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    INVALID_SEEDS = "INVALID_SEEDS"
    TOO_MANY_SEEDS = "TOO_MANY_SEEDS"
    INVALID_REQUEST = "INVALID_REQUEST"
    UNSUPPORTED_PLATFORM = "UNSUPPORTED_PLATFORM"
    UNSUPPORTED_COUNTRY = "UNSUPPORTED_COUNTRY"
    UNSUPPORTED_LANGUAGE = "UNSUPPORTED_LANGUAGE"
    UNAUTHORIZED = "UNAUTHORIZED"
    RATE_LIMITED = "RATE_LIMITED"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    UPSTREAM_BLOCKED = "UPSTREAM_BLOCKED"
    UPSTREAM_TIMEOUT = "UPSTREAM_TIMEOUT"
    PROVIDER_PARSE_ERROR = "PROVIDER_PARSE_ERROR"
    NO_RESULTS = "NO_RESULTS"
    REQUEST_TIMEOUT = "REQUEST_TIMEOUT"
    INTERNAL = "INTERNAL"


# code -> (HTTP status, retryable)
ERROR_HTTP: dict[ErrorCode, tuple[int, bool]] = {
    ErrorCode.INVALID_SEEDS: (422, False),
    ErrorCode.TOO_MANY_SEEDS: (422, False),
    ErrorCode.INVALID_REQUEST: (422, False),
    ErrorCode.UNSUPPORTED_PLATFORM: (422, False),
    ErrorCode.UNSUPPORTED_COUNTRY: (422, False),
    ErrorCode.UNSUPPORTED_LANGUAGE: (422, False),
    ErrorCode.UNAUTHORIZED: (403, False),
    ErrorCode.RATE_LIMITED: (429, True),
    ErrorCode.QUOTA_EXCEEDED: (429, False),
    ErrorCode.UPSTREAM_BLOCKED: (502, True),
    ErrorCode.UPSTREAM_TIMEOUT: (504, True),
    ErrorCode.PROVIDER_PARSE_ERROR: (502, True),
    ErrorCode.NO_RESULTS: (200, False),
    ErrorCode.REQUEST_TIMEOUT: (504, True),
    ErrorCode.INTERNAL: (500, True),
}


class AppError(Exception):
    def __init__(self, code: ErrorCode, message: str, *, retry_after: int | None = None, extra: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after = retry_after
        self.extra = extra or {}

    @property
    def http_status(self) -> int:
        return ERROR_HTTP[self.code][0]

    @property
    def retryable(self) -> bool:
        return ERROR_HTTP[self.code][1]

    def envelope(self, request_id: str | None) -> dict:
        return {"success": False, "request_id": request_id,
                "error": {"code": self.code.value, "message": self.message,
                          "retryable": self.retryable, "retry_after": self.retry_after, **self.extra}}
