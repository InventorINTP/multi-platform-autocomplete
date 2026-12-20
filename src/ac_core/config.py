"""Settings from the environment (spec 8, `.env.example`)."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    version: str = "1.0.0"
    log_level: str = "INFO"

    # cache
    cache_backend: str = "sqlite"  # sqlite | redis | memory | kvstore | none
    cache_path: str = "./data/cache.db"
    redis_url: str = ""
    ac_cache_ttl_days: float = 7
    ac_negative_ttl_minutes: float = 10

    # per-host rate limits (requests per second) and concurrency
    rl_google_suggest_rps: float = 15
    rl_youtube_rps: float = 15
    rl_pinterest_rps: float = 10
    rl_amazon_rps: float = 12
    rl_google_serp_rps: float = 1
    ac_aimd_enabled: bool = True
    ac_distributed_rate_limit: bool = False

    # HTTP
    http_timeout_sec: float = 10.0
    serp_timeout_sec: float = 15.0
    total_timeout_sec: float = 180.0
    user_agents: str = ""

    # RapidAPI surface
    rapidapi_proxy_secret: str = ""
    allow_direct: bool = False
    plan_config_json: str = ""
    quota_backend: str = "sqlite"  # sqlite | memory
    quota_path: str = "./data/quota.db"

    run_live_tests: bool = False

    def rps(self) -> dict[str, float]:
        return {"google": self.rl_google_suggest_rps, "youtube": self.rl_youtube_rps,
                "pinterest": self.rl_pinterest_rps, "amazon": self.rl_amazon_rps, "serp": self.rl_google_serp_rps}

    def secrets(self) -> list[str]:
        return [s.strip() for s in self.rapidapi_proxy_secret.split(",") if s.strip()]
