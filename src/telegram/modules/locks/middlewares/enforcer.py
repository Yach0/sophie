from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.enums import ChatType
from aiogram.types import Message, TelegramObject

from src.shared.utils.feature_flags import is_enabled
from src.shared.utils.logger import log
from src.telegram.modules.locks.utils.cache import get_cached_locks
from src.telegram.modules.locks.utils.detect_lock import check_locks
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.utils.group_whitelist import is_user_group_whitelisted
from src.telegram.utils.group_whitelist_logging import log_group_whitelist_exemption


class LocksEnforcerMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)
        message: Message = event
        if message.chat.type == ChatType.PRIVATE:
            return await handler(event, data)
        if not message.from_user:
            return await handler(event, data)
        chat_db = data["context"].event_chat
        if not chat_db:
            return await handler(event, data)
        if not await is_enabled("locks", chat_tid=message.chat.id, redis=data["services"].redis):
            return await handler(event, data)
        if await is_user_group_whitelisted(
            message.chat.id,
            message.from_user.id,
            redis=data["services"].redis,
        ):
            await log_group_whitelist_exemption(message.chat.id, message.from_user.id, "message_locks")
            return await handler(event, data)
        if await is_user_admin(message.chat.id, message.from_user.id):
            return await handler(event, data)
        locked_types = await get_cached_locks(
            message.chat.id,
            chat_db.iid,
            redis=data["services"].redis,
        )
        if not locked_types:
            return await handler(event, data)
        # When the media-group middleware aggregated an album, `message` is only the
        # representative item. Check locks against every album message so a locked later
        # item can't slip through when the first item is allowed, and delete the whole
        # album when any item matches.
        album: list[Message] = data.get("album") or [message]
        matched_lock = None
        for candidate in album:
            matched_lock = await check_locks(candidate, locked_types)
            if matched_lock:
                break

        if matched_lock:
            for locked_message in album:
                try:
                    await locked_message.delete()
                except Exception as exc:  # noqa: BLE001  # best-effort delete of locked album message
                    log.debug("Failed to delete locked message", error=str(exc))
            raise SkipHandler
        return await handler(event, data)
