"""RapidAPI proxy-secret check and plan mapping (spec 5.3)."""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass

from fastapi import Request

from ac_core.config import Settings
from ac_core.errors import AppError, ErrorCode


@dataclass(frozen=True)
class Plan:
    name: str
    monthly_keywords: int
    rps: float
    max_seeds: int
    max_results: int
    related_searches: bool


DEFAULT_PLANS: dict[str, Plan] = {
    "BASIC": Plan("BASIC", 500, 1, 3, 100, False),
    "PRO": Plan("PRO", 25_000, 3, 25, 2_000, True),
    "ULTRA": Plan("ULTRA", 150_000, 10, 100, 10_000, True),
    "MEGA": Plan("MEGA", 500_000, 20, 100, 10_000, True),
    "CUSTOM": Plan("CUSTOM", 500_000, 20, 100, 10_000, True),
}


def load_plans(settings: Settings) -> dict[str, Plan]:
    plans = dict(DEFAULT_PLANS)
    if settings.plan_config_json.strip():
        for name, cfg in json.loads(settings.plan_config_json).items():
            base = plans.get(name.upper(), DEFAULT_PLANS["CUSTOM"])
            plans[name.upper()] = Plan(name.upper(), int(cfg.get("monthly_keywords", base.monthly_keywords)),
                                       float(cfg.get("rps", base.rps)), int(cfg.get("max_seeds", base.max_seeds)),
                                       int(cfg.get("max_results", base.max_results)),
                                       bool(cfg.get("related_searches", base.related_searches)))
    return plans


@dataclass(frozen=True)
class Caller:
    acct_key: str
    plan: Plan
    direct: bool


def authenticate(request: Request, settings: Settings, plans: dict[str, Plan]) -> Caller:
    secret = request.headers.get("x-rapidapi-proxy-secret")
    if secret is None:
        if settings.allow_direct:
            return Caller("direct", plans.get("ULTRA", DEFAULT_PLANS["ULTRA"]), True)
        raise AppError(ErrorCode.UNAUTHORIZED, "missing X-RapidAPI-Proxy-Secret (call through RapidAPI)")
    if not any(hmac.compare_digest(secret.encode(), s.encode()) for s in settings.secrets()):
        raise AppError(ErrorCode.UNAUTHORIZED, "invalid X-RapidAPI-Proxy-Secret")
    sub = (request.headers.get("x-rapidapi-subscription") or "BASIC").strip().upper()
    plan = plans.get(sub, plans["BASIC"])
    user = request.headers.get("x-rapidapi-user") or "anonymous"
    acct = hashlib.sha256(f"rapidapi|{user}".encode()).hexdigest()[:24]
    return Caller(acct, plan, False)
