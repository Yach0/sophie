from __future__ import annotations

from pymongo.asynchronous.database import AsyncDatabase
from redis.asyncio import Redis

import discord
from discord import app_commands
from src.discord.rules import DiscordRulesCommands, DiscordStoredRules


class DiscordClient(discord.Client):
    def __init__(self, guild_id: int, database: AsyncDatabase[DiscordStoredRules], redis: Redis) -> None:
        super().__init__(intents=discord.Intents.none(), allowed_mentions=discord.AllowedMentions.none())
        self.guild = discord.Object(id=guild_id)
        self.tree = app_commands.CommandTree(self)
        self.tree.add_command(DiscordRulesCommands(guild_id, database, redis), guild=self.guild)

    async def setup_hook(self) -> None:
        await self.tree.sync(guild=self.guild)
