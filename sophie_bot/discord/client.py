from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import discord
from discord import app_commands

from sophie_bot.discord.rules import DiscordRulesCommands
from sophie_bot.services.application import ApplicationServices
from sophie_bot.utils.logger import log


class DiscordClient(discord.Client):
    def __init__(self, services: ApplicationServices, guild_id: int) -> None:
        super().__init__(intents=discord.Intents.none(), allowed_mentions=discord.AllowedMentions.none())
        self.guild = discord.Object(id=guild_id)
        self.tree = app_commands.CommandTree(self)
        self.tree.add_command(DiscordRulesCommands(services), guild=self.guild)

    async def setup_hook(self) -> None:
        await self.tree.sync(guild=self.guild)


def report_exit(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        log.error("Discord client stopped", exc_info=error)
    else:
        log.warning("Discord client disconnected")


@asynccontextmanager
async def run_discord(services: ApplicationServices) -> AsyncGenerator[None]:
    token = services.config.discord_token
    guild_id = services.config.discord_guild_id
    if token is None or guild_id is None:
        if token is not None or guild_id is not None:
            log.warning("Set both DISCORD_TOKEN and DISCORD_GUILD_ID to start Discord")
        yield
        return

    async with DiscordClient(services, guild_id) as client:
        task = asyncio.create_task(client.start(token.get_secret_value()), name="discord-client")
        task.add_done_callback(report_exit)
        try:
            yield
        finally:
            task.remove_done_callback(report_exit)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
