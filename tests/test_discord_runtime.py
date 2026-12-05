import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.discord_support import mode
from src.shared.config import Config
from src.shared.db.feature_flag import FeatureFlagOverride


@pytest.mark.parametrize("token", [None, "", "  "])
async def test_discord_requires_token(token: str | None) -> None:
    config = Config(mode="discord", discord_token=token)
    with pytest.raises(ValueError, match="DISCORD_TOKEN"):
        await mode.run_discord(config)


async def test_discord_owns_connection_and_closes_resources_on_gateway_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = Config(mode="discord", discord_token="fixture", token="unused")
    database = object()
    events: list[str] = []
    heartbeat_started = asyncio.Event()
    client = SimpleNamespace(wait_until_ready=AsyncMock(), start=AsyncMock())

    @asynccontextmanager
    async def open_database(config: Config) -> AsyncIterator[SimpleNamespace]:
        try:
            yield SimpleNamespace(database=database)
        finally:
            events.append("mongo closed")

    @asynccontextmanager
    async def create_redis(config: Config) -> AsyncIterator[object]:
        try:
            yield redis
        finally:
            events.append("redis closed")

    @asynccontextmanager
    async def open_client(db: object, cache: object) -> AsyncIterator[SimpleNamespace]:
        assert (db, cache) == (database, redis)
        try:
            yield client
        finally:
            events.append("discord closed")

    async def start(token: str) -> None:
        assert token == "fixture"
        await heartbeat_started.wait()
        raise RuntimeError("gateway failed")

    async def heartbeat_loop(component: str, *, redis: object) -> None:
        assert component == "discord"
        client.wait_until_ready.assert_awaited_once()
        heartbeat_started.set()
        try:
            await asyncio.Event().wait()
        finally:
            events.append("heartbeat stopped")

    redis = object()
    client.start.side_effect = start
    init_db = AsyncMock()
    monkeypatch.setattr(mode, "open_database", open_database)
    monkeypatch.setattr(mode, "create_redis", create_redis)
    monkeypatch.setattr(mode, "DiscordClient", open_client)
    monkeypatch.setattr(mode, "init_db", init_db)
    monkeypatch.setattr(mode, "heartbeat_loop", heartbeat_loop)

    async with asyncio.timeout(2):
        with pytest.raises(RuntimeError, match="gateway failed"):
            await mode.run_discord(config)

    init_db.assert_awaited_once_with(database, [FeatureFlagOverride], config=config, skip_indexes=True)
    assert events == ["heartbeat stopped", "discord closed", "redis closed", "mongo closed"]
