from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    Message,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from ass_tg.types import OptionalArg
from stfu_tg import Doc, Title
from stfu_tg.doc import Element

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.chat_connections import ChatConnectionModel
from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.shared.utils.feature_flags import is_enabled
from src.telegram.args.chats import SophieChatArg
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.filters.cmd import CMDFilter
from src.telegram.middlewares.connections import ConnectionsMiddleware
from src.telegram.modules.connections.utils.connection import (
    check_connection_permissions,
    get_connection_text,
    get_disconnect_markup,
    set_connected_chat,
)
from src.telegram.modules.connections.utils.texts import CONNECTION_OBSOLETE_NOTICE
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieCallbackQueryHandler, SophieMessageHandler


class ConnectToChatCb(CallbackData, prefix="connect_to_chat_cb"):
    chat_id: int


@flags.handler_help(description=l_("Connects to the chat."))
class ConnectDMCmd(SophieMessageHandler):
    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict:
        return {"chat": OptionalArg(SophieChatArg(l_("Chat")))}

    @staticmethod
    def filters():
        return CMDFilter("connect"), ChatTypeFilter("private")

    async def handle(self):
        if not self.event.from_user:
            return
        user_db: ChatModel = self.data["context"].actor

        # If chat arg is provided
        if chat_arg := self.data.get("chat"):
            chat_iid = chat_arg.iid
            if not await check_connection_permissions(chat_iid, user_db.iid):
                await self.event.reply(_("You are not allowed to connect to this chat."))
                return
            await self.do_connect(self.event.from_user.id, chat_arg.tid)
            return

        # No arg, show buttons
        conn = await ChatConnectionModel.get_by_user_tid(self.event.from_user.id)

        obsolete_notice: str | LazyProxy | Element | None = (
            CONNECTION_OBSOLETE_NOTICE
            if await is_enabled("connection_webapp_notice", redis=self.services.redis)
            else None
        )

        doc = Doc(
            Title(_("Connections")),
            obsolete_notice,
            _("Select a chat to connect to:"),
        )

        buttons = InlineKeyboardBuilder()

        if conn and conn.history:
            # Resolve all references in one query so deleted chats can be removed durably.
            chats_by_iid = {
                chat.id: chat
                for chat in await ChatModel.find(
                    {"_id": {"$in": [h_chat.to_ref().id for h_chat in conn.history]}}
                ).to_list()
            }
            valid_history = []
            for h_chat in reversed(conn.history):
                chat = chats_by_iid.get(h_chat.to_ref().id)
                if chat is None:
                    continue
                valid_history.append(h_chat)
                if len(valid_history) <= 5:
                    buttons.add(
                        InlineKeyboardButton(
                            text=chat.first_name_or_title, callback_data=ConnectToChatCb(chat_id=chat.tid).pack()
                        )
                    )

            if len(valid_history) != len(conn.history):
                conn.history = list(reversed(valid_history))
                await conn.save()

        buttons.adjust(1)
        await self.event.reply(str(doc), reply_markup=buttons.as_markup())

    async def do_connect(self, user_id: int, chat_id: int) -> None:
        await set_connected_chat(user_id, chat_id, redis=self.services.redis)
        connection = await ConnectionsMiddleware.get_chat_from_db(
            chat_id,
            is_connected=True,
        )
        if connection is not None:
            self.context.connection = connection
            self.context.target_chat = connection.db_model
        text = await get_connection_text(chat_id, redis=self.services.redis)
        markup = get_disconnect_markup()
        await self.event.reply(str(text), reply_markup=markup)


class ConnectCallback(SophieCallbackQueryHandler):
    @staticmethod
    def filters():
        return (ConnectToChatCb.filter(),)

    async def handle(self):
        user_db: ChatModel = self.data["context"].actor
        chat_tid = self.data["callback_data"].chat_id

        chat = await ChatModel.get_by_tid(chat_tid)
        if not chat:
            await self.event.answer(_("Chat not found in database."), show_alert=True)
            return

        # Check permissions
        if not await check_connection_permissions(chat.iid, user_db.iid):
            await self.event.answer(_("You are not allowed to connect to this chat."), show_alert=True)
            return

        await set_connected_chat(self.event.from_user.id, chat_tid, redis=self.services.redis)
        connection = await ConnectionsMiddleware.get_chat_from_db(
            chat_tid,
            is_connected=True,
        )
        if connection is not None:
            self.context.connection = connection
            self.context.target_chat = connection.db_model
        text = await get_connection_text(chat_tid, redis=self.services.redis)
        markup = get_disconnect_markup()

        if self.event.message:
            await self.event.message.answer(text.to_html(), reply_markup=markup)
