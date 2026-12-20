"""FastAPI app for RapidAPI.

    uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
"""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ac_core.cache import make_cache
from ac_core.config import Settings
from ac_core.errors import AppError, ErrorCode
from ac_core.pipeline import Pipeline

from .auth import load_plans
from .quotas import QuotaStore, RpsLimiter
from .routes import router

DESCRIPTION = """Bulk keyword suggestions from the search boxes of Google, YouTube, Pinterest and Amazon, with
A–Z prefix/suffix expansion, question keywords (how, what, why, best, vs), People Also Ask and related searches.
No login, no API keys, no Google Ads token. Results are suggestions, not search volume."""


def create_app(settings: Settings | None = None, *, pipeline: Pipeline | None = None,
               quota: QuotaStore | None = None, rps: RpsLimiter | None = None) -> FastAPI:
    settings = settings or Settings()
    logging.basicConfig(level=settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield

    app = FastAPI(title="All-in-One Keyword Autocomplete API", version=settings.version, description=DESCRIPTION,
                  lifespan=lifespan)
    app.state.settings = settings
    app.state.plans = load_plans(settings)
    app.state.pipeline = pipeline or Pipeline(settings, cache=make_cache(settings.cache_backend, path=settings.cache_path,
                                                                         redis_url=settings.redis_url))
    app.state.quota = quota or QuotaStore(settings.quota_path if settings.quota_backend == "sqlite" else ":memory:")
    app.state.rps = rps or RpsLimiter()

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = "req_" + uuid.uuid4().hex[:16]
        resp = await call_next(request)
        resp.headers["X-Request-Id"] = request.state.request_id
        return resp

    def rid(request: Request) -> str | None:
        return getattr(request.state, "request_id", None)

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
        return JSONResponse(exc.envelope(rid(request)), status_code=exc.http_status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
        code = ErrorCode.INVALID_SEEDS if loc.startswith("seeds") else ErrorCode.INVALID_REQUEST
        return JSONResponse(AppError(code, f"{loc}: {first.get('msg', 'invalid')}").envelope(rid(request)), 422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return JSONResponse({"success": False, "request_id": rid(request),
                             "error": {"code": "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR",
                                       "message": str(exc.detail), "retryable": False, "retry_after": None}},
                            exc.status_code)

    @app.exception_handler(Exception)
    async def internal(request: Request, exc: Exception):
        logging.getLogger("app").exception("unhandled")
        return JSONResponse(AppError(ErrorCode.INTERNAL, "internal error").envelope(rid(request)), 500)

    app.include_router(router)
    return app


app = create_app()
