from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import InlineKeyboardButton, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from stfu_tg import Bold, Doc, Template

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.i18n import gettext as _
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.middlewares.connections import ConnectionsMiddleware
from src.telegram.modules.connections.utils.connection import check_connection_permissions, set_connected_chat
from src.telegram.modules.connections.utils.constants import CONNECTION_DISCONNECT_TEXT
from src.telegram.modules.notes.callbacks import PrivateNotesStartUrlCallback
from src.telegram.modules.notes.filters.pm_notes import PMNotesFilter
from src.telegram.modules.notes.handlers.list import LIST_CMDS, NotesList
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(exclude=True)
class PrivateNotesRedirectHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return ~ChatTypeFilter("private"), CMDFilter(LIST_CMDS), PMNotesFilter()

    async def handle(self) -> Any:
        text = _("Please connect to the chat to interact with chat notes")
        buttons = InlineKeyboardBuilder()

        connection = self.connection
        buttons.add(
            InlineKeyboardButton(
                text=_("🔌 Connect"),
                url=PrivateNotesStartUrlCallback(chat_id=connection.tid).pack(),
            )
        )
        await self.event.reply(text, reply_markup=buttons.as_markup())


class PrivateNotesConnectHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (PrivateNotesStartUrlCallback.filter(),)

    async def handle(self) -> Any:
        if not self.event.from_user:
            return None

        user_id = self.event.from_user.id
        command_start: PrivateNotesStartUrlCallback = self.data["command_start"]
        chat_id = command_start.chat_id

        chat = await ChatModel.get_by_tid(chat_id)
        user = self.data["context"].actor
        if not chat or not await check_connection_permissions(chat.iid, user.iid):
            return await self.event.reply(_("You are not allowed to connect to this chat."))

        # Connect to the chat
        await set_connected_chat(user_id, chat_id, redis=self.services.redis)
        if not (connection := await ConnectionsMiddleware.get_chat_from_db(chat_id, is_connected=True)):
            return await self.event.reply(
                _("Chat not found in the database. Please try to disconnect and connect again.")
            )

        self.context.connection = connection
        self.context.target_chat = connection.db_model

        doc = Doc(
            Bold(Template(_("Connected to chat {chat_name} successfully!"), chat_name=connection.title)),
            Template(_("Use {command} to disconnect"), command="/disconnect"),
            _("⏳ This connection will last for 48 hours."),
        )

        markup = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=str(CONNECTION_DISCONNECT_TEXT))]], resize_keyboard=True
        )

        await self.event.reply(str(doc), reply_markup=markup)

        # List notes
        return await NotesList(self.event, **self.data)
