from __future__ import annotations

from typing import Protocol, TypedDict

import discord
from discord import app_commands, ui
from pymongo.asynchronous.collection import AsyncCollection
from stfu_tg import Doc, Heading, Template
from stfu_tg.doc import Element

from sophie_bot.filters.feature_flag import FeatureFlagFilter
from sophie_bot.services.application import ApplicationServices
from sophie_bot.services.i18n import i18n
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.logger import log

MAX_RULES_LENGTH = 1800


class DiscordStoredRules(TypedDict):
    _id: int
    text: str


class DiscordRenderedMessage(Protocol):
    view: ui.LayoutView
    files: list[discord.File]


class DiscordRenderer(Protocol):
    def render_message(self, message: Element, /) -> DiscordRenderedMessage: ...

    def render_modal(self, modal: ui.Modal, *items: ui.Item) -> ui.Modal: ...


class DiscordRulesCommands(app_commands.Group):
    def __init__(self, services: ApplicationServices, renderer: DiscordRenderer) -> None:
        super().__init__(name="rules", description=_("Manage server rules."), guild_only=True)
        self.services = services
        self.renderer = renderer
        self.rules: AsyncCollection[DiscordStoredRules] = services.db.database.get_collection("discord_rules")
        self.enabled = FeatureFlagFilter("discord_rules")
        self.show.description = _("Show this server's rules.")
        self.set_rules.description = _("Edit this server's rules.")

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if (
            interaction.guild_id is not None
            and interaction.guild_id == self.services.config.discord_guild_id
            and await self.enabled.matches(redis=self.services.redis)
        ):
            return True
        with i18n.use_locale(interaction.locale.value.replace("-", "_")):
            await self.reply(interaction, Doc(_("This feature is currently disabled.")), ephemeral=True)
        return False

    async def reply(self, interaction: discord.Interaction, message: Element, *, ephemeral: bool) -> None:
        rendered = self.renderer.render_message(message)
        if interaction.response.is_done():
            await interaction.edit_original_response(view=rendered.view, attachments=rendered.files)
        else:
            await interaction.response.send_message(view=rendered.view, files=rendered.files, ephemeral=ephemeral)

    async def report_error(self, interaction: discord.Interaction, error: Exception) -> None:
        log.error("Discord rules interaction failed", exc_info=error)
        with i18n.use_locale(interaction.locale.value.replace("-", "_")):
            await self.reply(interaction, Doc(_("Something went wrong. Please try again.")), ephemeral=True)

    async def on_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        await self.report_error(interaction, error)

    @app_commands.command(name="show")
    async def show(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        rules = await self.rules.find_one({"_id": interaction.guild_id})
        with i18n.use_locale(interaction.locale.value.replace("-", "_")):
            message = Doc(Heading(_("Rules")), rules["text"]) if rules else Doc(_("No rules are set for this chat."))
            await self.reply(interaction, message, ephemeral=False)

    @app_commands.command(name="set")
    async def set_rules(self, interaction: discord.Interaction) -> None:
        with i18n.use_locale(interaction.locale.value.replace("-", "_")):
            if not interaction.permissions.manage_guild:
                await self.reply(interaction, Doc(_("You need the Manage Server permission.")), ephemeral=True)
                return
            await interaction.response.send_modal(DiscordRulesModal(self))

    async def save(self, interaction: discord.Interaction, text: str) -> None:
        with i18n.use_locale(interaction.locale.value.replace("-", "_")):
            if not interaction.permissions.manage_guild:
                await self.reply(interaction, Doc(_("You need the Manage Server permission.")), ephemeral=True)
                return
            if not await self.interaction_check(interaction) or interaction.guild_id is None:
                return
            text = text.strip()
            if not 0 < len(text) <= MAX_RULES_LENGTH:
                await self.reply(
                    interaction,
                    Template(_("Enter between 1 and {limit} characters."), limit=MAX_RULES_LENGTH),
                    ephemeral=True,
                )
                return
            await interaction.response.defer(ephemeral=True)
            await self.rules.update_one({"_id": interaction.guild_id}, {"$set": {"text": text}}, upsert=True)
            await self.reply(interaction, Doc(_("Rules saved.")), ephemeral=True)


class DiscordRulesModal(ui.Modal):
    def __init__(self, commands: DiscordRulesCommands) -> None:
        super().__init__(title=_("Edit server rules"), timeout=300)
        self.commands = commands
        self.rules = ui.TextInput(style=discord.TextStyle.paragraph, max_length=MAX_RULES_LENGTH)
        commands.renderer.render_modal(self, ui.Label(text=_("Rules"), component=self.rules))

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await self.commands.save(interaction, self.rules.value)

    async def on_error(self, interaction: discord.Interaction, error: Exception) -> None:
        await self.commands.report_error(interaction, error)
