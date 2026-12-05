from __future__ import annotations

from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import Message
from ass_tg.types import OptionalArg
from stfu_tg import Code, Doc, KeyValue, Section, Template, Title, VList

from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.db.models.federations import Federation
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.federations.args.fed_id import FedIdArg
from src.telegram.modules.federations.services import (
    FederationBanService,
    FederationChatService,
    FederationManageService,
)
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Get information about a federation."))
@flags.disableable(name="fedinfo")
class FederationInfoHandler(SophieMessageHandler):
    """Handler for getting federation information."""

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (CMDFilter(("fed_info", "finfo")),)

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, Any]:
        return {"fed_id": OptionalArg(FedIdArg(l_("?Federation ID")))}

    async def handle(self) -> Any:
        """Get information about a federation."""
        fed_id_arg: Federation | None = self.data.get("fed_id")

        if fed_id_arg:
            # Show info for specific federation
            await self._show_federation_info(fed_id_arg)
        elif self.connection.type == ChatType.private:
            # In private chat, show all user's federations
            await self._show_user_federations()
        else:
            # In group chat, show current chat's federation
            await self._show_chat_federation()

    async def _show_federation_info(self, federation: Federation) -> None:
        """Show information about a specific federation."""
        chat_count = await FederationChatService.get_federation_chat_count(federation.fed_id, redis=self.services.redis)
        ban_count = await FederationBanService.get_federation_ban_count(federation.fed_id, redis=self.services.redis)

        # Resolve creator
        creator = await ChatModel.get_by_iid(federation.creator.ref.id)
        creator_text = creator.tid if creator else _("Unknown")

        doc = Doc(
            Title(_("🏛 Federation Information")),
            KeyValue(_("Name"), federation.fed_name),
            KeyValue(_("ID"), Code(federation.fed_id)),
            KeyValue(_("Owner"), creator_text),
            KeyValue(_("Chats"), chat_count),
            KeyValue(_("Banned users"), ban_count),
        )

        # Add subscription information
        if federation.subscribed:
            subscription_items = []
            for sub_fed_id in federation.subscribed:
                sub_fed = await FederationManageService.get_federation_by_id(sub_fed_id)
                fed_name = sub_fed.fed_name if sub_fed else _("Unknown")
                fed_id = sub_fed.fed_id if sub_fed else sub_fed_id

                subscription_items.append(KeyValue(fed_name, fed_id))

            doc += Section(VList(*subscription_items), title=_("Subscribed to"))

        await self.event.reply(str(doc))

    async def _show_user_federations(self) -> None:
        """Show all federations owned by the user."""
        if not self.event.from_user:
            await self.event.reply(_("This command can only be used by users."))
            return

        user_iid = self.data["context"].actor.id
        federations = await FederationManageService.get_federations_by_creator(user_iid)

        if not federations:
            await self.event.reply(_("You don't own any federations."))
            return

        if len(federations) == 1:
            # Show detailed info for single federation
            await self._show_federation_info(federations[0])
            return

        # Show list of federations with guidance for multiple federations
        federation_list = VList(*(KeyValue(federation.fed_name, Code(federation.fed_id)) for federation in federations))

        doc = Doc(
            Title(_("🏛 Your Federations")),
            Template(_("You own {count} federations:"), count=str(len(federations))),
            federation_list,
            "",
            _("To get detailed information about a specific federation, use:"),
            Template(_("{cmd}"), cmd=Code("/finfo <federation_id>")),
        )
        await self.event.reply(str(doc))

    async def _show_chat_federation(self) -> None:
        """Show federation information for the current chat."""
        chat = await ChatModel.get_by_tid(self.connection.tid)
        if not chat:
            await self.event.reply(_("Chat not found in database"))
            return
        chat_iid = chat.iid
        federation = await FederationManageService.get_federation_for_chat(chat_iid, redis=self.services.redis)

        if not federation:
            await self.event.reply(_("This chat is not in any federation."))
            return

        await self._show_federation_info(federation)
