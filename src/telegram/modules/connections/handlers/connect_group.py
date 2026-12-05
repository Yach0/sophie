from __future__ import annotations

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from sophie_bot.config import CONFIG
from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.connections.utils.connection import (
    check_connection_permissions,
    get_connection_text,
    get_disconnect_markup,
    set_connected_chat,
)
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Connects to the current chat."))
class ConnectGroupCmd(SophieMessageHandler):
    @staticmethod
    def filters():
        return CMDFilter("connect"), ChatTypeFilter("group", "supergroup")

    async def handle(self):
        if not self.event.from_user or self.event.from_user.is_bot:
            await self.event.reply(
                _("Bots and anonymous admins cannot connect to chats. Please use your personal account.")
            )
            return
        user_id = self.event.from_user.id
        chat_id = self.event.chat.id

        user_db = await ChatModel.get_by_tid(user_id)
        if not user_db:
            return

        # Check permissions
        if not await check_connection_permissions(self.connection.db_model.iid, user_db.iid):
            await self.event.reply(_("You are not allowed to connect to this chat."))
            return

        await set_connected_chat(user_id, chat_id, redis=self.services.redis)
        text = await get_connection_text(chat_id, redis=self.services.redis)
        markup = get_disconnect_markup()

        try:
            await self.bot.send_message(user_id, str(text), reply_markup=markup)
            await self.event.reply(
                _("You are connected! Check your DM with Sophie."),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[InlineKeyboardButton(text=_("Open DM"), url=f"https://t.me/{CONFIG.username}")]]
                ),
            )
        except TelegramForbiddenError:
            await self.event.reply(
                _(
                    "You must start the bot in DM first to connect. "
                    "Once you initialize connection with Sophie, you'll be connected."
                ),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[
                        [
                            InlineKeyboardButton(
                                text=_("Start Sophie"), url=f"https://t.me/{CONFIG.username}?start=connect_{chat_id}"
                            )
                        ]
                    ]
                ),
            )
        except TelegramBadRequest as err:
            if "USER_BOT_TO_BOT_DISABLED" in err.message:
                await self.event.reply(
                    _("Bots cannot receive private messages. Please use your personal account to connect.")
                )
                return
            raise
