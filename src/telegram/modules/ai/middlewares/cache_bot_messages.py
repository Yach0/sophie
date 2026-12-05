from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from aiogram import BaseMiddleware
from aiogram.dispatcher.flags import get_flag
from aiogram.types import Message, TelegramObject

from sophie_bot.db.models import ChatModel
from src.shared.config import CONFIG
from src.shared.utils.logger import log
from src.telegram.modules.ai.utils.ai_mode import ModeCapabilities
from src.telegram.modules.ai.utils.cache_messages import cache_message
from src.telegram.modules.ai.utils.self_reply import cut_titlebar, is_ai_message
from src.telegram.shared.message_text import message_text


class CacheBotMessagesMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        result = await handler(event, data)
        chat_db: ChatModel | None = data["context"].event_chat

        capabilities: ModeCapabilities | None = data.get("ai_capabilities")

        # Native chatbot delivery already caches its canonical body alongside native history.
        # Other cache-enabled handlers still need their returned Telegram message cached below.
        if get_flag(data, "ai_chatbot_response", default=None) is not None:
            return result

        sent_message_text = message_text(result) if isinstance(result, Message) else None
        sent_message_id = result.message_id if isinstance(result, Message) else None

        ai_cache_flag = get_flag(data, "ai_cache", default={})
        cache_handler_result = ai_cache_flag.get("cache_handler_result", False)

        to_cache: str | None = sent_message_text if cache_handler_result else None

        if capabilities and capabilities.message_cache and to_cache and sent_message_id and chat_db:
            if isinstance(result, Message) and is_ai_message(result):
                to_cache = cut_titlebar(result)

            log.debug("CacheBotMessagesMiddleware: caching message", message=to_cache)
            created_at = (
                result.date
                if isinstance(result, Message)
                else event.date
                if isinstance(event, Message)
                else datetime.now(UTC)
            )
            await cache_message(
                to_cache,
                chat_db.tid,
                CONFIG.bot_id,
                sent_message_id,
                created_at,
                "Sophie",
                is_bot=True,
                message_thread_id=(result.message_thread_id if isinstance(result, Message) else None),
                handled_by_ai=True,
                eligible_for_proactive_ai=False,
                expected_epoch=data.get("ai_message_cache_epoch"),
                redis=data["services"].redis,
            )

        return result
