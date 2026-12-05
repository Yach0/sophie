from __future__ import annotations

import time
from typing import Any, Self

import pytest

from sophie_bot import healthcheck
from src.shared.services import health
from src.shared.services.health import check_heartbeat, write_heartbeat


async def test_write_then_check_is_fresh(test_redis: object) -> None:
    await write_heartbeat("bot", redis=test_redis)

    assert (
        await check_heartbeat(
            "bot",
            max_age_seconds=health.HEARTBEAT_TTL_SECONDS,
            redis=test_redis,
        )
        is True
    )


async def test_check_missing_component_is_unhealthy(
    test_redis: object,
) -> None:
    assert (
        await check_heartbeat(
            "scheduler",
            max_age_seconds=health.HEARTBEAT_TTL_SECONDS,
            redis=test_redis,
        )
        is False
    )


async def test_check_stale_heartbeat_is_unhealthy(
    test_redis: object,
) -> None:
    stale_ts = int(time.time()) - (health.HEARTBEAT_TTL_SECONDS + 60)
    await test_redis.set(
        health._heartbeat_key("bot"),
        stale_ts,
        ex=health.HEARTBEAT_TTL_SECONDS,
    )

    assert (
        await check_heartbeat(
            "bot",
            max_age_seconds=health.HEARTBEAT_TTL_SECONDS,
            redis=test_redis,
        )
        is False
    )


async def test_write_heartbeat_sets_ttl(test_redis: object) -> None:
    await write_heartbeat("bot", redis=test_redis)

    ttl = await test_redis.ttl(health._heartbeat_key("bot"))
    assert 0 < ttl <= health.HEARTBEAT_TTL_SECONDS


def test_heartbeat_key_is_namespaced_by_instance_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health.CONFIG, "instance_name", "stable")
    assert health._heartbeat_key("bot") == "sophie:health:stable:bot"


async def test_heartbeat_does_not_leak_across_instances(
    monkeypatch: pytest.MonkeyPatch,
    test_redis: object,
) -> None:
    monkeypatch.setattr(health.CONFIG, "instance_name", "beta")
    await write_heartbeat("bot", redis=test_redis)
    assert (
        await check_heartbeat(
            "bot",
            max_age_seconds=health.HEARTBEAT_TTL_SECONDS,
            redis=test_redis,
        )
        is True
    )

    monkeypatch.setattr(health.CONFIG, "instance_name", "stable")
    assert (
        await check_heartbeat(
            "bot",
            max_age_seconds=health.HEARTBEAT_TTL_SECONDS,
            redis=test_redis,
        )
        is False
    )


@pytest.mark.parametrize("mode", ["bot", "discord"])
async def test_cli_live_mode_uses_heartbeat(
    mode: str,
    monkeypatch: pytest.MonkeyPatch,
    test_redis: object,
) -> None:
    monkeypatch.setattr(healthcheck.CONFIG, "mode", mode)
    monkeypatch.setattr(healthcheck, "create_redis", lambda _config: test_redis)
    await write_heartbeat(mode, redis=test_redis)

    healthy, status = await healthcheck._run()

    assert healthy is True
    assert mode in status


async def test_cli_scheduler_mode_unhealthy_without_heartbeat(
    monkeypatch: pytest.MonkeyPatch,
    test_redis: object,
) -> None:
    monkeypatch.setattr(healthcheck.CONFIG, "mode", "scheduler")
    monkeypatch.setattr(healthcheck, "create_redis", lambda _config: test_redis)

    healthy, status = await healthcheck._run()

    assert healthy is False
    assert "scheduler" in status


async def test_cli_rest_mode_dispatches_to_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(healthcheck.CONFIG, "mode", "rest")

    called: dict[str, bool] = {}

    async def fake_check_rest() -> tuple[bool, str]:
        called["rest"] = True
        return True, "rest: ok"

    monkeypatch.setattr(healthcheck, "_check_rest", fake_check_rest)

    healthy, status = await healthcheck._run()

    assert called.get("rest") is True
    assert healthy is True
    assert status == "rest: ok"


async def test_cli_unknown_mode_is_unhealthy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(healthcheck.CONFIG, "mode", "nostart")

    healthy, _status = await healthcheck._run()

    assert healthy is False


async def test_cli_rest_check_healthy(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        status_code = 200

        @staticmethod
        def json() -> dict[str, str]:
            return {"status": "ok"}

    class FakeClient:
        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            """Initialize fake client."""

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        @staticmethod
        async def get(_url: str) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr(healthcheck.httpx2, "AsyncClient", FakeClient)

    healthy, status = await healthcheck._check_rest()

    assert healthy is True
    assert status == "rest: ok"


def test_rest_probe_host_maps_wildcard_bind_to_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(healthcheck.CONFIG, "api_listen", "0.0.0.0")
    assert healthcheck._rest_probe_host() == "127.0.0.1"


def test_rest_probe_host_keeps_explicit_bind(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(healthcheck.CONFIG, "api_listen", "10.0.0.5")
    assert healthcheck._rest_probe_host() == "10.0.0.5"


def test_format_host_brackets_ipv6_literal() -> None:
    assert healthcheck._format_host("::1") == "[::1]"


def test_format_host_keeps_ipv4_and_hostnames_untouched() -> None:
    assert healthcheck._format_host("127.0.0.1") == "127.0.0.1"
    assert healthcheck._format_host("api.example.com") == "api.example.com"
