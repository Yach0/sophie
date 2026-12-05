from __future__ import annotations

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from ass_tg.types import EqualsArg, OptionalArg
from ass_tg.types.base_abc import ArgFabric

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.utils_.telegram_exceptions import NOT_ENOUGH_RIGHTS
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Pins the replied message, silently unless loud or notify is given."))
class PinHandler(SophieMessageHandler):
    @staticmethod
    def filters():
        return (
            CMDFilter(("pin",)),
            UserRestricting(can_pin_messages=True),
            BotHasPermissions(can_pin_messages=True),
        )

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, ArgFabric]:
        return {
            "loud": OptionalArg(EqualsArg("loud", l_("loud"))),
            "notify": OptionalArg(EqualsArg("notify", l_("notify"))),
        }

    async def handle(self):
        message = self.event
        if not message.reply_to_message:
            await message.reply(_("You need to reply to a message to pin it."))
            return

        # Determine notification (silent by default unless loud/notify is used)
        loud = self.data["loud"] or self.data["notify"]
        disable_notification = not loud

        try:
            await self.services.bot.pin_chat_message(
                chat_id=message.chat.id,
                message_id=message.reply_to_message.message_id,
                disable_notification=disable_notification,
            )
        except TelegramBadRequest as err:
            if NOT_ENOUGH_RIGHTS in err.message:
                await message.reply(_("I don't have enough rights to pin messages in this chat."))
            else:
                raise
