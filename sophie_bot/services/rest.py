from __future__ import annotations

from collections.abc import Mapping
from http import HTTPStatus
from typing import Annotated, cast

import structlog
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import ClientDisconnect
from starlette.responses import Response
from starlette.types import ASGIApp, ExceptionHandler

from sophie_bot.utils.api.errors import ApiErrorResponse
from sophie_bot.utils.api.rate_limiter import get_client_ip
from src.shared.config import CONFIG, Config
from src.telegram.services.application import ApplicationServices

logger = structlog.get_logger(__name__)

MAX_REQUEST_SIZE = 1_000_000  # 1MB default

# Paths exempt from global rate limiting (health checks, probes)
RATE_LIMIT_EXEMPT_PATHS: frozenset[str] = frozenset({"/health"})

# Global rate limit: requests per IP per window
GLOBAL_RATE_LIMIT = 300
GLOBAL_RATE_WINDOW = 60  # seconds


def get_services(request: Request) -> ApplicationServices:
    return cast(ApplicationServices, request.app.state.services)


ServicesDep = Annotated[ApplicationServices, Depends(get_services)]


# Liveness endpoint mounted from the core app (not an optional module) so the
# container health probe keeps working even when a module is disabled via config.
health_router = APIRouter(prefix="/health", tags=["health"])


@health_router.get("")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


class I18nMiddleware(BaseHTTPMiddleware):
    """Middleware to set up i18n context for REST API requests."""

    @staticmethod
    async def dispatch(request: Request, call_next: RequestResponseEndpoint) -> Response:
        locales = get_services(request).locales
        locale = locales.default_locale
        accept_language = request.headers.get("accept-language")
        if accept_language:
            language_code = accept_language.split(",")[0].split("-")[0]
            if language_code in locales.i18n.available_locales:
                locale = language_code
        with locales.i18n.context(), locales.i18n.use_locale(locale):
            return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware to add security headers to all responses."""

    @staticmethod
    async def dispatch(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response


def api_error(
    status_code: int,
    detail: object,
    *,
    headers: Mapping[str, str] | None = None,
    code: str | None = None,
    message: str | None = None,
) -> JSONResponse:
    try:
        status = HTTPStatus(status_code)
        status_code_name = status.name.lower()
        reason = status.phrase
    except ValueError:
        status_code_name = f"http_{status_code}"
        reason = "HTTP error"
    return JSONResponse(
        status_code=status_code,
        content=ApiErrorResponse(
            code=code or status_code_name,
            message=message or (detail if isinstance(detail, str) else reason),
            detail=jsonable_encoder(detail),
        ).model_dump(mode="json"),
        headers=headers,
    )


async def handle_http_error(_request: Request, error: HTTPException) -> Response:
    return api_error(error.status_code, error.detail, headers=error.headers)


async def handle_validation_error(_request: Request, error: RequestValidationError) -> Response:
    return api_error(422, error.errors(), code="validation_error", message="Request validation failed")


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Middleware to limit request body size to prevent DoS attacks.

    Checks both the Content-Length header (fast path) and actual body size
    to prevent bypasses via chunked transfer encoding.
    """

    def __init__(self, app: ASGIApp, max_size: int = MAX_REQUEST_SIZE) -> None:
        super().__init__(app)
        self.max_size = max_size

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
                if declared_size < 0:
                    raise ValueError
            except ValueError:
                return api_error(400, "Invalid Content-Length header")
            if declared_size > self.max_size:
                return api_error(413, "Request body too large")

        body = bytearray()
        try:
            async for chunk in request.stream():
                if len(body) + len(chunk) > self.max_size:
                    return api_error(413, "Request body too large")
                body.extend(chunk)
        except ClientDisconnect:
            return api_error(400, "Request body was interrupted")

        # Starlette replays the cached body to downstream ASGI consumers.
        request._body = bytes(body)
        return await call_next(request)


class GlobalRateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware to enforce a global per-IP rate limit across all endpoints.

    Design decision: fail-open on Redis outage.
    If Redis is unavailable, requests are allowed through rather than blocking
    all traffic. This is an intentional availability-over-security tradeoff
    appropriate for a Telegram bot API. Redis failures are logged and counted
    via the `global_rate_limit_redis_failures` metric so operators can set up
    alerts on sustained outages.
    """

    _redis_failure_count: int = 0

    @staticmethod
    async def dispatch(request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path in RATE_LIMIT_EXEMPT_PATHS:
            return await call_next(request)

        client_ip = get_client_ip(request)
        key = f"global_rate_limit:{client_ip}"

        redis = get_services(request).redis
        try:
            async with redis.pipeline() as pipeline:
                pipeline.incr(key)
                # NX avoids extending the fixed window on every request.
                pipeline.expire(key, GLOBAL_RATE_WINDOW, nx=True)
                results = await pipeline.execute()

            current_count = results[0]
            if current_count > GLOBAL_RATE_LIMIT:
                ttl = await redis.ttl(key)
                logger.warning(
                    "Global rate limit exceeded",
                    client_ip=client_ip,
                    path=request.url.path,
                )
                return api_error(429, "Too many requests", headers={"Retry-After": str(max(ttl, 1))})
        except RedisError:
            # Fail-open: allow the request through rather than blocking all
            # traffic. Track failure count for operator alerting.
            GlobalRateLimitMiddleware._redis_failure_count += 1
            logger.exception(
                "Global rate limiter Redis error, allowing request through",
                redis_failure_count=GlobalRateLimitMiddleware._redis_failure_count,
            )

        return await call_next(request)


def create_app(config: Config = CONFIG) -> FastAPI:
    production = config.environment == "production"
    app = FastAPI(
        title="Sophie API",
        version="1.0.0",
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )
    app.state.config = config
    app.add_exception_handler(HTTPException, cast(ExceptionHandler, handle_http_error))
    app.add_exception_handler(RequestValidationError, cast(ExceptionHandler, handle_validation_error))

    app.include_router(health_router)

    # I18n middleware
    app.add_middleware(I18nMiddleware)  # type: ignore[arg-type]

    app.add_middleware(RequestSizeLimitMiddleware, max_size=MAX_REQUEST_SIZE)  # type: ignore[arg-type]
    app.add_middleware(GlobalRateLimitMiddleware)  # type: ignore[arg-type]

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,  # type: ignore[arg-type]
        allow_origins=[origin for origin in config.api_cors_origins if origin != "*"],
        allow_origin_regex=r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?"
        if "*" in config.api_cors_origins
        else None,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "Accept-Language",
            "X-Requested-With",
            "X-Sophie-Embed",
        ],
    )

    app.add_middleware(SecurityHeadersMiddleware)  # type: ignore[arg-type]

    return app
