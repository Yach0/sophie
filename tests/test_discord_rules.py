from unittest.mock import AsyncMock, MagicMock, patch

import discord

from src.discord_support.client import DiscordClient
from src.discord_support.modules.rules import DiscordRulesCommands, DiscordRulesModal
from src.telegram.services.application import ApplicationServices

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


async def test_rules_are_guild_scoped_and_server_managers_can_save(test_services: ApplicationServices) -> None:
    services = test_services
    rules = DiscordRulesCommands(services.db.database, services.redis)
    try:
        other_guild = interaction(GUILD_ID + 1)
        assert await rules.interaction_check(other_guild)
        await rules.save(other_guild, "Other rules")
        assert await rules.rules.find_one({"_id": GUILD_ID + 1}) == {"_id": GUILD_ID + 1, "text": "Other rules"}

        member = interaction(manage_guild=False)
        await rules.set_rules.callback(rules, member)
        member.response.send_modal.assert_not_awaited()
        await rules.save(member, "forbidden")
        assert await rules.rules.find_one({"_id": GUILD_ID}) is None
        assert member.response.send_message.await_count == 2
        assert all(call.kwargs["ephemeral"] is True for call in member.response.send_message.await_args_list)

        admin = interaction()
        assert await rules.interaction_check(admin)
        await rules.set_rules.callback(rules, admin)
        modal = admin.response.send_modal.await_args.args[0]
        assert isinstance(modal, DiscordRulesModal)
        assert modal.to_components()[0]["component"]["type"] == discord.ComponentType.text_input.value
        await rules.save(interaction(), "  Be kind.  ")
        await rules.save(interaction(), "Welcome.")
        await rules.show.callback(rules, admin)
        view = admin.edit_original_response.await_args.kwargs["view"]
        assert view.to_components() == [{"type": 10, "content": "# Rules\nWelcome."}]
        assert await rules.rules.find_one({"_id": GUILD_ID}) == {"_id": GUILD_ID, "text": "Welcome."}
        other_viewer = interaction(GUILD_ID + 1)
        await rules.show.callback(rules, other_viewer)
        assert other_viewer.edit_original_response.await_args.kwargs["view"].to_components() == [
            {"type": 10, "content": "# Rules\nOther rules"}
        ]
        admin.edit_original_response.assert_awaited_once()
    finally:
        await rules.rules.delete_one({"_id": GUILD_ID})
        await rules.rules.delete_one({"_id": GUILD_ID + 1})


async def test_discord_registers_global_commands(test_services: ApplicationServices) -> None:
    async with DiscordClient(test_services.db.database, test_services.redis) as client:
        rules = client.tree.get_command("rules")
        assert isinstance(rules, DiscordRulesCommands)
        assert [command.name for command in rules.commands] == ["show", "set"]
        assert not client.intents.message_content
        with patch.object(client.tree, "sync", new=AsyncMock()) as sync:
            await client.setup_hook()
            sync.assert_awaited_once_with()


async def test_rules_render_with_stfu(test_services: ApplicationServices) -> None:
    services = test_services
    rules = DiscordRulesCommands(services.db.database, services.redis)
    try:
        submitted = interaction()
        await rules.save(submitted, "No **spam**. <@42>")
        displayed = interaction(manage_guild=False)
        await rules.show.callback(rules, displayed)
        view = displayed.edit_original_response.await_args.kwargs["view"]
        assert view.to_components() == [{"type": 10, "content": "# Rules\nNo \\*\\*spam\\*\\*. <\u200b@42>"}]
    finally:
        await rules.rules.delete_one({"_id": GUILD_ID})
