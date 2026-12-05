from aiogram import F, Router
from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import ReplyKeyboardRemove
from stfu_tg import Bold, Template

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.middlewares.connections import ConnectionsMiddleware
from src.telegram.modules.connections.utils.connection import set_connected_chat
from src.telegram.modules.connections.utils.constants import CONNECTION_DISCONNECT_TEXT
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Disconnects from the current chat."))
class DisconnectCmd(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        # Defined in register
        return ()

    @classmethod
    def register(cls, router: Router):
        router.message.register(cls, CMDFilter("disconnect"), ChatTypeFilter("private"))
        router.message.register(cls, F.text == CONNECTION_DISCONNECT_TEXT, ChatTypeFilter("private"))

    async def handle(self):
        if not self.event.from_user:
            return

        current_connection = self.connection

        if not current_connection.is_connected:
            await self.event.reply(
                _("You are not currently connected to any chat."),
                reply_markup=ReplyKeyboardRemove(),
            )
            return

        user_id = self.event.from_user.id
        await set_connected_chat(user_id, None, redis=self.services.redis)
        self.context.connection = await ConnectionsMiddleware.get_current_chat_info(
            self.event.chat,
            self.context.event_chat,
        )
        self.context.target_chat = self.context.event_chat
        await self.event.reply(
            str(
                Template(
                    _("Successfully disconnected from the {chat_name} chat."), chat_name=Bold(current_connection.title)
                ).to_html()
            ),
            reply_markup=ReplyKeyboardRemove(),
        )
