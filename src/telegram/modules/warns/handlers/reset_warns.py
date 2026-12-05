from typing import Any

from aiogram.types import InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from ass_tg.types.base_abc import ArgFabric
from stfu_tg import Template, UserLink

from sophie_bot.db.models import ChatModel
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.troubleshooters.callbacks import CallbackActionCancel
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler

from ..callbacks import ResetWarnsCallback
from .warns import optional_user


@flags.handler_help(description=l_("Resets all warnings of a user in the current chat."))
class ResetWarnsHandler(SophieMessageHandler):
    @staticmethod
    def filters():
        return (
            CMDFilter(("reset_warns", "del_warns")),
            ~ChatTypeFilter("private"),
            UserRestricting(can_restrict_members=True),
        )

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, ArgFabric]:
        return await optional_user(message, data)

    async def handle(self) -> Any:
        message: Message = self.event
        if message.reply_to_message and message.reply_to_message.from_user:
            target_user_tid = message.reply_to_message.from_user.id
            target_user_name = message.reply_to_message.from_user.first_name
        elif self.data.get("user"):
            target_user: ChatModel = self.data["user"]
            target_user_tid = target_user.tid
            target_user_name = target_user.first_name_or_title
        else:
            return await message.reply(_("Please provide a user to reset warns for."))

        builder = InlineKeyboardBuilder()
        builder.add(
            InlineKeyboardButton(text=_("Confirm"), callback_data=ResetWarnsCallback(user_tid=target_user_tid).pack()),
            InlineKeyboardButton(text=_("Cancel"), callback_data=CallbackActionCancel().pack()),
        )

        return await message.reply(
            str(
                Template(
                    _("Are you sure you want to reset warnings of {user}?"),
                    user=UserLink(target_user_tid, target_user_name),
                )
            ),
            reply_markup=builder.as_markup(),
        )
