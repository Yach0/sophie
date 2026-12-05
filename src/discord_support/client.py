from __future__ import annotations

import discord
from discord import app_commands
from pymongo.asynchronous.database import AsyncDatabase
from redis.asyncio import Redis

from src.discord_support.modules.rules import DiscordRulesCommands, DiscordStoredRules


class DiscordClient(discord.Client):
    def __init__(self, database: AsyncDatabase[DiscordStoredRules], redis: Redis) -> None:
        super().__init__(intents=discord.Intents.none(), allowed_mentions=discord.AllowedMentions.none())
        self.tree = app_commands.CommandTree(self)
        self.tree.add_command(DiscordRulesCommands(database, redis))

    async def setup_hook(self) -> None:
        await self.tree.sync()
