from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Chat, TelegramObject
from beanie import PydanticObjectId
from beanie.odm.fields import Link as BeanieLink
from redis.asyncio import Redis

from sophie_bot.db.models import ChatConnectionModel, ChatConnectionSettingsModel, ChatModel
from sophie_bot.db.models.chat import ChatType
from sophie_bot.utils.i18n import gettext as _
from src.shared.utils.logger import log
from src.telegram.middlewares.request_context import RequestContext
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.services.application import ApplicationServices

_PERMISSION_RECHECK_TTL_SECONDS = 300  # Re-validate connection permissions every 5 minutes


@dataclass
class ChatConnection:
    type: ChatType
    is_connected: bool
    tid: int
    title: str
    db_model: ChatModel


class ConnectionsMiddleware(BaseMiddleware):
    @staticmethod
    async def get_current_chat_info(
        chat: Chat,
        persisted_chat: ChatModel | None = None,
    ) -> ChatConnection:
        title = chat.title if chat.type != "private" and chat.title else _("Private chat")

        db_model = (
            persisted_chat
            if persisted_chat is not None and persisted_chat.tid == chat.id
            else await ChatModel.get_by_tid(chat.id)
        )
        if not db_model:
            if chat.type == "private":
                db_model = ChatModel(
                    tid=chat.id,
                    type=ChatType.private,
                    first_name_or_title=chat.first_name or "User",
                    last_name=chat.last_name,
                    username=chat.username,
                    is_bot=False,
                    last_saw=datetime.now(UTC),
                )
            else:
                db_model = ChatModel(
                    tid=chat.id,
                    type=ChatType[chat.type],
                    first_name_or_title=chat.title or "Group",
                    is_bot=False,
                    last_saw=datetime.now(UTC),
                    username=chat.username,
                )

        return ChatConnection(is_connected=False, tid=chat.id, type=ChatType[chat.type], title=title, db_model=db_model)

    @staticmethod
    async def get_chat_from_db(chat_id: int, is_connected: bool) -> ChatConnection | None:
        chat = await ChatModel.get_by_tid(chat_id)

        if not chat:
            return None

        return ChatConnection(
            is_connected=is_connected, tid=chat.tid, type=chat.type, title=chat.first_name_or_title, db_model=chat
        )

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        services: ApplicationServices = data["services"]
        context: RequestContext = data["context"]
        real_chat: Chat | None = data.get("event_chat")
        if real_chat is None:
            return await handler(event, data)

        # Handle non-private chats
        if real_chat.type != "private":
            log.debug("ConnectionsMiddleware: Non-private chat")
            context.connection = await self.get_current_chat_info(
                real_chat,
                context.event_chat,
            )
            return await handler(event, data)

        connection = await ChatConnectionModel.get_by_user_tid(real_chat.id)

        if not connection or not connection.chat:
            log.debug("ConnectionsMiddleware: Not connected!")
            context.connection = await self.get_current_chat_info(
                real_chat,
                context.event_chat,
            )
            return await handler(event, data)

        # Check expiry
        if connection.expires_at:
            expires_at = connection.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)

            if expires_at < datetime.now(UTC):
                log.debug("ConnectionsMiddleware: Connection expired!")
                connection.chat = None
                connection.expires_at = None
                await connection.save()

                context.connection = await self.get_current_chat_info(
                    real_chat,
                    context.event_chat,
                )
                return await handler(event, data)

        connection_chat = await connection.chat.fetch()
        # Beanie returns the original Link object when target document is missing.
        if isinstance(connection_chat, BeanieLink):
            log.debug("ConnectionsMiddleware: connected, but chat were not found in database, disconnecting...")

            # Disconnect
            connection.chat = None
            connection.expires_at = None
            await connection.save()

            # Notify user
            await common_try(
                data["bot"].send_message(
                    real_chat.id,
                    _(
                        "Connected chat not found in the database. "
                        "You have been disconnected and will remain disconnected."
                    ),
                )
            )

            context.connection = await self.get_current_chat_info(
                real_chat,
                context.event_chat,
            )
            return await handler(event, data)

        # Re-validate that the user still has permission for this connection.
        # Throttled via Redis to avoid a DB query on every single request.
        user_iid: PydanticObjectId = connection.user.ref.id
        # Channels are not valid DM connection targets; clear any existing or legacy
        # channel connections and fall back to the current chat context.
        if connection_chat.type == ChatType.channel:
            connection.chat = None
            connection.expires_at = None
            await connection.save()
            context.connection = await self.get_current_chat_info(real_chat, context.event_chat)
            return await handler(event, data)

        if not await self._is_permission_cached(user_iid, connection_chat.iid, redis=services.redis):
            if not await self._check_connection_permissions(connection_chat.iid, user_iid):
                log.info(
                    "ConnectionsMiddleware: permission denied on re-check, disconnecting",
                    user_iid=str(user_iid),
                    chat_iid=str(connection_chat.iid),
                )
                connection.chat = None
                connection.expires_at = None
                await connection.save()

                await common_try(
                    data["bot"].send_message(
                        real_chat.id,
                        _("You no longer have permission to connect to this chat. You have been disconnected."),
                    )
                )

                context.connection = await self.get_current_chat_info(
                    real_chat,
                    context.event_chat,
                )
                return await handler(event, data)

            await self._cache_permission(user_iid, connection_chat.iid, redis=services.redis)

        log.debug("ConnectionsMiddleware: connected!")
        context.connection = ChatConnection(
            is_connected=True,
            tid=connection_chat.tid,
            type=connection_chat.type,
            title=connection_chat.first_name_or_title,
            db_model=connection_chat,
        )
        context.target_chat = connection_chat
        return await handler(event, data)

    @staticmethod
    async def _check_connection_permissions(chat_iid: PydanticObjectId, user_iid: PydanticObjectId) -> bool:
        """Check if a user still has permission to connect to a chat."""
        if await is_user_admin(chat_iid, user_iid):
            return True
        settings = await ChatConnectionSettingsModel.get_by_chat_iid(chat_iid)
        return not (settings and not settings.allow_users_connect)

    @staticmethod
    def _permission_cache_key(user_iid: PydanticObjectId, chat_iid: PydanticObjectId) -> str:
        return f"conn_perm_ok:{user_iid}:{chat_iid}"

    @staticmethod
    async def _is_permission_cached(
        user_iid: PydanticObjectId,
        chat_iid: PydanticObjectId,
        *,
        redis: Redis,
    ) -> bool:
        """Return True if permissions were recently validated (within TTL)."""
        key = ConnectionsMiddleware._permission_cache_key(user_iid, chat_iid)
        return await redis.exists(key) == 1

    @staticmethod
    async def _cache_permission(
        user_iid: PydanticObjectId,
        chat_iid: PydanticObjectId,
        *,
        redis: Redis,
    ) -> None:
        """Mark permissions as validated for the throttle window."""
        key = ConnectionsMiddleware._permission_cache_key(user_iid, chat_iid)
        await redis.set(key, b"1", ex=_PERMISSION_RECHECK_TTL_SECONDS)
