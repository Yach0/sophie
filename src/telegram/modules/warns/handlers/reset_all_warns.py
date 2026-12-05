from typing import Any

from aiogram.types import InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.troubleshooters.callbacks import CallbackActionCancel
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler

from ..callbacks import ResetAllWarnsCallback


@flags.handler_help(description=l_("Resets all warnings of all users in the current chat."))
class ResetAllWarnsHandler(SophieMessageHandler):
    @staticmethod
    def filters():
        return (
            CMDFilter(("reset_all_warns", "del_all_warns")),
            ~ChatTypeFilter("private"),
            UserRestricting(can_restrict_members=True),
        )

    async def handle(self) -> Any:
        message: Message = self.event

        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text=_("Confirm"), callback_data=ResetAllWarnsCallback().pack()),
            InlineKeyboardButton(text=_("Cancel"), callback_data=CallbackActionCancel().pack()),
        )

        return await message.reply(
            _("Are you sure you want to reset ALL warnings in this chat?"), reply_markup=builder.as_markup()
        )
