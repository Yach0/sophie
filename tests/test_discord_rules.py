from dataclasses import replace
from typing import cast
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from discord import ui

from sophie_bot.discord.client import DiscordClient
from sophie_bot.discord.rules import DiscordRenderedMessage, DiscordRenderer, DiscordRulesCommands, DiscordRulesModal
from sophie_bot.services.application import ApplicationServices
from sophie_bot.utils.feature_flags import set_enabled

GUILD_ID = 101


def interaction(guild_id: int = GUILD_ID, *, manage_guild: bool = True) -> MagicMock:
    result = MagicMock(spec=discord.Interaction)
    result.guild_id = guild_id
    result.locale = discord.Locale.american_english
    result.permissions = discord.Permissions(manage_guild=manage_guild)
    result.response = MagicMock(spec=discord.InteractionResponse)
    result.response.defer = AsyncMock(side_effect=lambda **_: setattr(result.response.is_done, "return_value", True))
    result.response.is_done.return_value = False
    return result


def make_renderer() -> MagicMock:
    renderer = MagicMock(spec=DiscordRenderer)
    renderer.render_message.side_effect = lambda _: MagicMock(
        spec=DiscordRenderedMessage, view=ui.LayoutView(), files=[]
    )
    return renderer


async def test_rules_are_guild_scoped_and_server_managers_can_save(test_services: ApplicationServices) -> None:
    services = replace(test_services, config=test_services.config.model_copy(update={"discord_guild_id": GUILD_ID}))
    await set_enabled("discord_rules", True, redis=services.redis)
    renderer = make_renderer()
    rules = DiscordRulesCommands(services, renderer)
    try:
        wrong_guild = interaction(GUILD_ID + 1)
        assert not await rules.interaction_check(wrong_guild)
        await rules.save(wrong_guild, "wrong guild")
        assert await rules.rules.find_one({"_id": GUILD_ID + 1}) is None

        member = interaction(manage_guild=False)
        await rules.set_rules.callback(rules, member)
        member.response.send_modal.assert_not_awaited()
        await rules.save(member, "forbidden")
        assert await rules.rules.find_one({"_id": GUILD_ID}) is None

        admin = interaction()
        assert await rules.interaction_check(admin)
        await rules.set_rules.callback(rules, admin)
        modal = admin.response.send_modal.await_args.args[0]
        assert isinstance(modal, DiscordRulesModal)
        assert isinstance(renderer.render_modal.call_args.args[1], ui.Label)
        await rules.save(interaction(), "  Be kind.  ")
        await rules.save(interaction(), "Welcome.")
        await rules.show.callback(rules, admin)
        assert "Welcome." in str(renderer.render_message.call_args.args[0])
        assert await rules.rules.find_one({"_id": GUILD_ID}) == {"_id": GUILD_ID, "text": "Welcome."}
        admin.edit_original_response.assert_awaited_once()

        await set_enabled("discord_rules", False, redis=services.redis)
        await rules.save(interaction(), "Changes disabled")
        assert await rules.rules.find_one({"_id": GUILD_ID}) == {"_id": GUILD_ID, "text": "Welcome."}
    finally:
        await rules.rules.delete_one({"_id": GUILD_ID})
        await set_enabled("discord_rules", False, redis=services.redis)


async def test_discord_registers_only_guild_commands(test_services: ApplicationServices) -> None:
    renderer = cast(DiscordRenderer, make_renderer())
    async with DiscordClient(test_services, GUILD_ID, renderer) as client:
        assert client.tree.get_commands() == []
        rules = client.tree.get_command("rules", guild=discord.Object(id=GUILD_ID))
        assert isinstance(rules, DiscordRulesCommands)
        assert [command.name for command in rules.commands] == ["show", "set"]
        assert not client.intents.message_content


async def test_rules_render_with_local_stfu(test_services: ApplicationServices) -> None:
    renderer = cast(DiscordRenderer, pytest.importorskip("stfu_tg.discord.renderer"))
    services = replace(test_services, config=test_services.config.model_copy(update={"discord_guild_id": GUILD_ID}))
    await set_enabled("discord_rules", True, redis=services.redis)
    rules = DiscordRulesCommands(services, renderer)
    try:
        submitted = interaction()
        await rules.save(submitted, "No **spam**. <@42>")
        displayed = interaction(manage_guild=False)
        await rules.show.callback(rules, displayed)
        view = displayed.edit_original_response.await_args.kwargs["view"]
        assert view.to_components() == [{"type": 10, "content": "# Rules\nNo \\*\\*spam\\*\\*. <\u200b@42>"}]
    finally:
        await rules.rules.delete_one({"_id": GUILD_ID})
        await set_enabled("discord_rules", False, redis=services.redis)
