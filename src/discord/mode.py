from __future__ import annotations

import asyncio
import signal
from contextlib import suppress

from redis.asyncio import Redis

from sophie_bot.config import CONFIG, Config
from sophie_bot.services.db import init_db, open_database
from sophie_bot.services.health import heartbeat_loop
from sophie_bot.services.redis import create_redis
from src.discord.client import DiscordClient


async def _heartbeat(client: DiscordClient, redis: Redis) -> None:
    await client.wait_until_ready()
    await heartbeat_loop("discord", redis=redis)


async def run_discord(config: Config) -> None:
    token = config.discord_token
    guild_id = config.discord_guild_id
    if token is None or not token.get_secret_value().strip() or guild_id is None:
        raise ValueError("Discord mode requires DISCORD_TOKEN and DISCORD_GUILD_ID")

    async with open_database(config) as resources, create_redis(config) as redis:
        await init_db(resources.database, config=config, skip_indexes=True)
        async with DiscordClient(guild_id, resources.database, redis) as client:
            heartbeat = asyncio.create_task(_heartbeat(client, redis), name="discord-heartbeat")
            try:
                await client.start(token.get_secret_value())
            finally:
                heartbeat.cancel()
                await asyncio.gather(heartbeat, return_exceptions=True)


async def _discord_main() -> None:
    loop = asyncio.get_running_loop()
    task = asyncio.create_task(run_discord(CONFIG), name="discord-service")
    loop.add_signal_handler(signal.SIGTERM, task.cancel)
    try:
        await task
    finally:
        loop.remove_signal_handler(signal.SIGTERM)


def start_discord_mode() -> None:
    with suppress(KeyboardInterrupt, asyncio.CancelledError):
        asyncio.run(_discord_main())
