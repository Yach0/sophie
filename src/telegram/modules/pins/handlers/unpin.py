from __future__ import annotations

from aiogram.types import Message
from ass_tg.types import EqualsArg, OptionalArg
from ass_tg.types.base_abc import ArgFabric

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Unpins the replied message, or every pinned message with all."))
class UnpinHandler(SophieMessageHandler):
    @staticmethod
    def filters():
        return (
            CMDFilter(("unpin",)),
            UserRestricting(can_pin_messages=True),
            BotHasPermissions(can_pin_messages=True),
        )

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, ArgFabric]:
        return {
            "all": OptionalArg(EqualsArg("all", l_("all"))),
        }

    async def handle(self):
        message = self.event
        chat_id = message.chat.id

        if self.data.get("all"):
            await self.services.bot.unpin_all_chat_messages(chat_id)
            return

        # If unpinning a specific message
        message_id = None
        if message.reply_to_message:
            message_id = message.reply_to_message.message_id

        await self.services.bot.unpin_chat_message(chat_id, message_id=message_id)
