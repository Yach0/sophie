import json
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import ClassVar, Self

import pytest
from fakeredis import FakeAsyncRedis
from fastapi import Request
from httpx2 import ASGITransport, AsyncClient
from redis.exceptions import RedisError
from starlette.responses import Response
from starlette.types import Receive, Scope, Send

from sophie_bot.services.rest import (
    GLOBAL_RATE_LIMIT,
    GLOBAL_RATE_WINDOW,
    MAX_REQUEST_SIZE,
    GlobalRateLimitMiddleware,
    I18nMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
    create_app,
)
from src.shared.config import CONFIG


async def dummy_app(scope: Scope, receive: Receive, send: Send) -> None:
    return None


def make_request(
    headers: dict[str, str] | None = None,
    method: str = "GET",
    body: bytes = b"",
    path: str = "/api/test",
    services: object | None = None,
) -> SimpleNamespace:
    async def request_stream() -> AsyncIterator[bytes]:
        yield body

    return SimpleNamespace(
        headers=headers or {},
        method=method,
        stream=request_stream,
        url=SimpleNamespace(path=path),
        client=SimpleNamespace(host="203.0.113.55"),
        app=SimpleNamespace(
            state=SimpleNamespace(
                services=services,
            )
        ),
    )


async def ok_response(request: object) -> Response:
    return Response("ok")


@pytest.mark.asyncio
async def test_request_size_limit_rejects_large_content_length() -> None:
    middleware = RequestSizeLimitMiddleware(dummy_app, max_size=5)

    response = await middleware.dispatch(make_request(headers={"content-length": "6"}), ok_response)

    assert response.status_code == 413
    assert json.loads(response.body)["detail"] == "Request body too large"


@pytest.mark.asyncio
async def test_request_size_limit_rejects_invalid_content_length() -> None:
    middleware = RequestSizeLimitMiddleware(dummy_app, max_size=5)

    response = await middleware.dispatch(make_request(headers={"content-length": "invalid"}), ok_response)

    assert response.status_code == 400
    assert json.loads(response.body)["detail"] == "Invalid Content-Length header"


@pytest.mark.asyncio
async def test_request_size_limit_checks_chunked_body_size() -> None:
    middleware = RequestSizeLimitMiddleware(dummy_app, max_size=5)

    response = await middleware.dispatch(make_request(method="POST", body=b"too-large"), ok_response)

    assert response.status_code == 413
    assert json.loads(response.body)["detail"] == "Request body too large"


@pytest.mark.asyncio
async def test_request_size_limit_allows_small_requests() -> None:
    middleware = RequestSizeLimitMiddleware(dummy_app, max_size=5)

    response = await middleware.dispatch(make_request(method="POST", body=b"small"), ok_response)

    assert response.status_code == 200
    assert response.body == b"ok"


@pytest.mark.asyncio
async def test_security_headers_middleware_adds_hardening_headers() -> None:
    middleware = SecurityHeadersMiddleware(dummy_app)

    response = await middleware.dispatch(make_request(), ok_response)

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    assert response.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"


class FakeI18n:
    available_locales: ClassVar = {"en", "uk"}

    def __init__(self) -> None:
        self.used_locales: list[str] = []

    @contextmanager
    def context(self) -> Iterator[None]:
        yield

    @contextmanager
    def use_locale(self, locale: str) -> Iterator[None]:
        self.used_locales.append(locale)
        yield


@pytest.mark.asyncio
async def test_i18n_middleware_uses_supported_accept_language() -> None:
    fake_i18n = FakeI18n()
    middleware = I18nMiddleware(dummy_app)
    services = SimpleNamespace(
        locales=SimpleNamespace(
            i18n=fake_i18n,
            default_locale="en",
        )
    )

    response = await middleware.dispatch(
        make_request(
            headers={"accept-language": "uk-UA, en;q=0.8"},
            services=services,
        ),
        ok_response,
    )

    assert response.status_code == 200
    assert fake_i18n.used_locales == ["uk"]


class FakePipeline:
    def __init__(self, current_count: int, execute_error: Exception | None = None) -> None:
        self.current_count = current_count
        self.execute_error = execute_error
        self.incr_keys: list[str] = []
        self.expire_calls: list[tuple[str, int, bool]] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        return None

    def incr(self, key: str) -> None:
        self.incr_keys.append(key)

    def expire(self, key: str, window: int, nx: bool = False) -> None:
        self.expire_calls.append((key, window, nx))

    async def execute(self) -> list[int]:
        if self.execute_error:
            raise self.execute_error
        return [self.current_count]


class FakeRedis:
    def __init__(self, pipeline: FakePipeline, ttl_result: int = 30) -> None:
        self.pipeline_instance = pipeline
        self.ttl_result = ttl_result
        self.ttl_keys: list[str] = []

    def pipeline(self) -> FakePipeline:
        return self.pipeline_instance

    async def ttl(self, key: str) -> int:
        self.ttl_keys.append(key)
        return self.ttl_result


@pytest.mark.asyncio
async def test_global_rate_limit_skips_exempt_paths() -> None:
    pipeline = FakePipeline(current_count=GLOBAL_RATE_LIMIT + 1)
    fake_redis = FakeRedis(pipeline)
    middleware = GlobalRateLimitMiddleware(dummy_app)

    response = await middleware.dispatch(
        make_request(
            path="/health",
            services=SimpleNamespace(redis=fake_redis),
        ),
        ok_response,
    )

    assert response.status_code == 200
    assert pipeline.incr_keys == []


@pytest.mark.asyncio
async def test_global_rate_limit_records_allowed_request() -> None:
    pipeline = FakePipeline(current_count=GLOBAL_RATE_LIMIT)
    fake_redis = FakeRedis(pipeline)
    middleware = GlobalRateLimitMiddleware(dummy_app)

    response = await middleware.dispatch(
        make_request(services=SimpleNamespace(redis=fake_redis)),
        ok_response,
    )

    expected_key = "global_rate_limit:203.0.113.55"
    assert response.status_code == 200
    assert pipeline.incr_keys == [expected_key]
    # nx=True: the TTL must only be set when the counter has none, never refreshed
    assert pipeline.expire_calls == [(expected_key, GLOBAL_RATE_WINDOW, True)]
    assert fake_redis.ttl_keys == []


@pytest.mark.asyncio
async def test_global_rate_limit_rejects_request_over_limit() -> None:
    pipeline = FakePipeline(current_count=GLOBAL_RATE_LIMIT + 1)
    fake_redis = FakeRedis(pipeline, ttl_result=9)
    middleware = GlobalRateLimitMiddleware(dummy_app)

    response = await middleware.dispatch(
        make_request(services=SimpleNamespace(redis=fake_redis)),
        ok_response,
    )

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "9"
    assert json.loads(response.body)["detail"] == "Too many requests"
    assert fake_redis.ttl_keys == ["global_rate_limit:203.0.113.55"]


@pytest.mark.asyncio
async def test_global_rate_limit_does_not_extend_window_on_subsequent_requests() -> None:
    fake_redis = FakeAsyncRedis()
    middleware = GlobalRateLimitMiddleware(dummy_app)
    request = make_request(services=SimpleNamespace(redis=fake_redis))
    key = "global_rate_limit:203.0.113.55"

    await middleware.dispatch(request, ok_response)
    # fakeredis has no advanceable clock; shrinking the TTL stands in for elapsed time.
    await fake_redis.expire(key, 10)
    await middleware.dispatch(request, ok_response)

    assert await fake_redis.ttl(key) <= 10
    await fake_redis.aclose()


@pytest.mark.asyncio
async def test_global_rate_limit_rejected_request_does_not_extend_window() -> None:
    fake_redis = FakeAsyncRedis()
    middleware = GlobalRateLimitMiddleware(dummy_app)
    request = make_request(services=SimpleNamespace(redis=fake_redis))
    key = "global_rate_limit:203.0.113.55"

    await fake_redis.set(key, GLOBAL_RATE_LIMIT)
    await fake_redis.expire(key, 10)

    response = await middleware.dispatch(request, ok_response)

    assert response.status_code == 429
    # A 429 must not push the window back, otherwise the client can never escape the lockout.
    assert await fake_redis.ttl(key) <= 10
    await fake_redis.aclose()


@pytest.mark.asyncio
async def test_global_rate_limit_fails_open_on_redis_errors() -> None:
    pipeline = FakePipeline(current_count=0, execute_error=RedisError("redis down"))
    fake_redis = FakeRedis(pipeline)
    middleware = GlobalRateLimitMiddleware(dummy_app)
    GlobalRateLimitMiddleware._redis_failure_count = 0

    response = await middleware.dispatch(
        make_request(services=SimpleNamespace(redis=fake_redis)),
        ok_response,
    )

    assert response.status_code == 200
    assert GlobalRateLimitMiddleware._redis_failure_count == 1


def test_create_app_adds_expected_middleware_and_health_route() -> None:
    app = create_app()

    middleware_classes = {middleware.cls for middleware in app.user_middleware}
    assert I18nMiddleware in middleware_classes
    assert SecurityHeadersMiddleware in middleware_classes
    assert GlobalRateLimitMiddleware in middleware_classes
    assert RequestSizeLimitMiddleware in middleware_classes
    assert app.url_path_for("health_check") == "/health"


@pytest.mark.asyncio
async def test_size_middleware_replays_valid_chunks_and_stops_oversize_streams() -> None:
    app = create_app()
    app.state.services = SimpleNamespace(
        redis=FakeRedis(FakePipeline(1)),
        locales=SimpleNamespace(default_locale="en", i18n=FakeI18n()),
    )

    @app.post("/content")
    async def read_content(request: Request) -> dict[str, int]:
        return {"length": len(await request.body())}

    async def valid_chunks() -> AsyncIterator[bytes]:
        yield b"first"
        yield b"second"

    async def oversized_chunks() -> AsyncIterator[bytes]:
        yield b"x" * MAX_REQUEST_SIZE
        yield b"x"
        pytest.fail("The middleware read another chunk after exceeding its size limit")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://panel.test") as client:
        assert (await client.post("/content", content=valid_chunks())).json() == {"length": 11}
        rejected = await client.post("/content", content=oversized_chunks())
        assert rejected.status_code == 413
        assert rejected.headers["X-Content-Type-Options"] == "nosniff"
        assert rejected.json()["code"] == "content_too_large"


@pytest.mark.asyncio
async def test_production_docs_disabled_and_early_errors_include_security_headers() -> None:
    app = create_app(
        CONFIG.model_copy(update={"environment": "production", "api_cors_origins": ["https://panel.test"]})
    )
    app.state.services = SimpleNamespace(
        redis=FakeRedis(FakePipeline(1)),
        locales=SimpleNamespace(default_locale="en", i18n=FakeI18n()),
    )
    assert "/health" in app.openapi()["paths"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://panel.test") as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert (await client.get(path)).status_code == 404
        invalid = await client.post("/health", headers={"Content-Length": "-1"})
        assert invalid.status_code == 400
        assert invalid.headers["X-Content-Type-Options"] == "nosniff"
        assert invalid.json()["message"] == "Invalid Content-Length header"

        app.state.services.redis = FakeRedis(FakePipeline(GLOBAL_RATE_LIMIT + 1))
        limited = await client.get("/docs")
        assert limited.status_code == 429
        assert limited.headers["X-Content-Type-Options"] == "nosniff"
