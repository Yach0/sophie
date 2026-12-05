import contextlib
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Self

import pytest
from fakeredis import FakeAsyncRedis
from fastapi import Depends, FastAPI, HTTPException
from httpx2 import ASGITransport, AsyncClient
from redis.exceptions import RedisError

from sophie_bot.utils.api.rate_limiter import get_client_ip, rate_limit
from src.shared.config import CONFIG

RATE_LIMIT_KEY = "rate_limit:/api/test:203.0.113.10"


class FakePipeline:
    def __init__(self, execute_result: list[int] | None = None, execute_error: Exception | None = None) -> None:
        self.execute_result = execute_result or [1]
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
        return self.execute_result


class FakeRedis:
    def __init__(self, pipeline: FakePipeline, ttl_result: int = 30, ttl_error: Exception | None = None) -> None:
        self.pipeline_instance = pipeline
        self.ttl_result = ttl_result
        self.ttl_error = ttl_error
        self.ttl_keys: list[str] = []

    def pipeline(self) -> FakePipeline:
        return self.pipeline_instance

    async def ttl(self, key: str) -> int:
        self.ttl_keys.append(key)
        if self.ttl_error:
            raise self.ttl_error
        return self.ttl_result


def make_request(
    headers: dict[str, str] | None = None,
    client_host: str | None = "203.0.113.10",
    path: str = "/api/test",
    redis: object | None = None,
) -> SimpleNamespace:
    client = SimpleNamespace(host=client_host) if client_host else None
    return SimpleNamespace(
        headers=headers or {},
        scope={},
        client=client,
        url=SimpleNamespace(path=path),
        app=SimpleNamespace(
            state=SimpleNamespace(
                services=SimpleNamespace(redis=redis),
            )
        ),
    )


def test_get_client_ip_prefers_real_ip_header() -> None:
    # Proxy headers are only trusted when the direct connection comes from a trusted proxy (127.0.0.1)
    request = make_request(headers={"x-real-ip": " 198.51.100.5 "}, client_host="127.0.0.1")

    assert get_client_ip(request) == "198.51.100.5"


def test_get_client_ip_ignores_real_ip_header_from_untrusted_client() -> None:
    # Headers from non-trusted IPs must not override the direct connection IP
    request = make_request(headers={"x-real-ip": " 198.51.100.5 "})

    assert get_client_ip(request) == "203.0.113.10"


def test_get_client_ip_uses_last_untrusted_forwarded_for_value() -> None:
    # Proxy headers are only trusted when the direct connection comes from a trusted proxy (127.0.0.1)
    request = make_request(headers={"x-forwarded-for": "198.51.100.6, 198.51.100.7"}, client_host="127.0.0.1")

    assert get_client_ip(request) == "198.51.100.7"


def test_get_client_ip_ignores_forwarded_for_from_untrusted_client() -> None:
    # X-Forwarded-For from a non-trusted IP must not override the direct connection IP
    request = make_request(headers={"x-forwarded-for": "198.51.100.6, 198.51.100.7"})

    assert get_client_ip(request) == "203.0.113.10"


def test_get_client_ip_falls_back_to_unknown_without_client() -> None:
    request = make_request(client_host=None)

    assert get_client_ip(request) == "unknown"


@pytest.mark.asyncio
async def test_rate_limit_records_request_in_redis() -> None:
    pipeline = FakePipeline(execute_result=[2])
    redis = FakeRedis(pipeline=pipeline)

    await rate_limit(limit=3, window=45)(make_request(redis=redis))

    expected_key = "rate_limit:/api/test:203.0.113.10"
    assert pipeline.incr_keys == [expected_key]
    # nx=True: the TTL must only be set when the counter has none, never refreshed
    assert pipeline.expire_calls == [(expected_key, 45, True)]
    assert redis.ttl_keys == []


@pytest.mark.asyncio
async def test_rate_limit_raises_with_retry_after_when_limit_exceeded() -> None:
    pipeline = FakePipeline(execute_result=[4])
    redis = FakeRedis(pipeline=pipeline, ttl_result=12)

    with pytest.raises(HTTPException) as exc_info:
        await rate_limit(limit=3, window=60)(make_request(redis=redis))

    assert exc_info.value.status_code == 429
    assert exc_info.value.detail == "Too many requests"
    assert exc_info.value.headers == {"Retry-After": "12"}
    assert redis.ttl_keys == ["rate_limit:/api/test:203.0.113.10"]


@pytest.mark.asyncio
async def test_rate_limit_fails_open_when_pipeline_errors() -> None:
    pipeline = FakePipeline(execute_error=RedisError("redis unavailable"))
    redis = FakeRedis(pipeline=pipeline)

    await rate_limit(limit=1, window=60)(make_request(redis=redis))

    assert redis.ttl_keys == []


@pytest.mark.asyncio
async def test_rate_limit_fails_open_when_ttl_lookup_errors() -> None:
    pipeline = FakePipeline(execute_result=[2])
    redis = FakeRedis(pipeline=pipeline, ttl_error=RedisError("ttl failed"))

    await rate_limit(limit=1, window=60)(make_request(redis=redis))

    assert redis.ttl_keys == ["rate_limit:/api/test:203.0.113.10"]


@pytest.fixture
async def real_redis() -> AsyncIterator[FakeAsyncRedis]:
    redis = FakeAsyncRedis()
    yield redis
    await redis.aclose()


@pytest.mark.asyncio
async def test_rate_limit_allowed_request_does_not_extend_window(real_redis: FakeAsyncRedis) -> None:
    request = make_request(redis=real_redis)
    await rate_limit(limit=3, window=60)(request)

    # fakeredis has no advanceable clock; shrinking the TTL stands in for elapsed time.
    await real_redis.expire(RATE_LIMIT_KEY, 10)
    await rate_limit(limit=3, window=60)(request)

    assert await real_redis.ttl(RATE_LIMIT_KEY) <= 10


@pytest.mark.asyncio
async def test_rate_limit_rejected_request_does_not_extend_window(real_redis: FakeAsyncRedis) -> None:
    request = make_request(redis=real_redis)
    for _attempt in range(3):
        await rate_limit(limit=3, window=60)(request)

    await real_redis.expire(RATE_LIMIT_KEY, 10)
    with pytest.raises(HTTPException) as exc_info:
        await rate_limit(limit=3, window=60)(request)

    assert exc_info.value.status_code == 429
    # A 429 must not push the window back, otherwise the client can never escape the lockout.
    assert await real_redis.ttl(RATE_LIMIT_KEY) <= 10


@pytest.mark.asyncio
async def test_rate_limit_counter_resets_after_window_expires(real_redis: FakeAsyncRedis) -> None:
    request = make_request(redis=real_redis)
    for _attempt in range(4):
        with contextlib.suppress(HTTPException):
            await rate_limit(limit=3, window=60)(request)

    await real_redis.delete(RATE_LIMIT_KEY)

    await rate_limit(limit=3, window=60)(request)
    assert await real_redis.ttl(RATE_LIMIT_KEY) == 60


def test_trusted_proxy_cidr_uses_last_untrusted_hop(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(CONFIG, "trusted_proxies", ["10.0.0.0/8"])
    request = make_request(
        client_host="10.0.0.10",
        headers={"x-forwarded-for": "198.51.100.1, 203.0.113.10, 10.1.2.3"},
    )
    assert get_client_ip(request) == "203.0.113.10"


@pytest.mark.asyncio
async def test_rate_limit_has_no_query_overrides(real_redis: FakeAsyncRedis) -> None:
    app = FastAPI()
    app.state.services = SimpleNamespace(redis=real_redis)

    @app.get("/limited", dependencies=[Depends(rate_limit(limit=1, window=60))])
    async def limited() -> dict[str, bool]:
        return {"ok": True}

    assert "parameters" not in app.openapi()["paths"]["/limited"]["get"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://panel.test") as client:
        assert (await client.get("/limited")).status_code == 200
        assert (await client.get("/limited", params={"limit": 999, "window": 0})).status_code == 429
