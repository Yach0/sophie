from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.types import TelegramObject, Update

from sophie_bot.utils.logger import log
from src.telegram.middlewares.request_context import RequestContext
from src.telegram.modules.utils_.admin import AdminSnapshotBusyError, ensure_admin_snapshot
from src.telegram.services.application import ApplicationServices


class AdmincacheMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Update):
            return await handler(event, data)

        services: ApplicationServices = data["services"]
        context: RequestContext = data["context"]
        chat = context.event_chat
        if chat is None:
            log.debug("AdmincacheMiddleware: No event chat available, skipping")
        elif chat.tid > 0:
            log.debug("AdmincacheMiddleware: Not a group chat, skipping", chat_id=chat.tid)
        else:
            try:
                await ensure_admin_snapshot(chat, bot=services.bot, redis=services.redis)
            except (AdminSnapshotBusyError, TelegramAPIError, TimeoutError) as error:
                log.warning("Failed to refresh bot admin cache", chat_id=chat.tid, error=str(error))
        return await handler(event, data)
