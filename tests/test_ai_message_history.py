from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from aiogram import Router
from aiogram.types import (
    Chat,
    Message,
    RichBlockParagraph,
    RichMessage,
    RichTextCustomEmoji,
    TelegramObject,
    User,
)

from sophie_bot.config import CONFIG
from src.telegram.modules.ai.handlers.ai_cmd import AiCmd
from src.telegram.modules.ai.handlers.pm import AiPmHandle
from src.telegram.modules.ai.handlers.reply import AiReplyHandler
from src.telegram.modules.ai.middlewares.cache_bot_messages import CacheBotMessagesMiddleware
from src.telegram.modules.ai.utils import modern_context
from src.telegram.modules.ai.utils.ai_header import AI_BATTERY_CUSTOM_EMOJI_IDS, AI_CUSTOM_EMOJI_ID
from src.telegram.utils.handlers import SophieMessageHandler


@pytest.mark.asyncio
@pytest.mark.parametrize("handler_type", [AiCmd, AiReplyHandler, AiPmHandle])
async def test_chatbot_response_caches_only_the_answer(
    handler_type: type[SophieMessageHandler], monkeypatch: pytest.MonkeyPatch, test_redis: object
) -> None:
    router = Router()
    handler_type.register(router)
    sent = Message(
        message_id=51,
        date=datetime.now(UTC),
        chat=Chat(id=-100123, type="supergroup"),
        text="✨ (🙂 Search, 🙂 Memory) Answer\n🔋 50%",
    )
    cached = AsyncMock()
    monkeypatch.setattr("src.telegram.modules.ai.middlewares.cache_bot_messages.cache_message", cached)

    async def reply(_event: TelegramObject, _data: dict[str, Any]) -> Message:
        await cached("Answer")
        return sent

    result = await CacheBotMessagesMiddleware()(
        reply,
        sent,
        {
            "handler": router.message.handlers[-1],
            "context": SimpleNamespace(event_chat=SimpleNamespace(tid=sent.chat.id)),
            "ai_capabilities": SimpleNamespace(message_cache=True),
            "services": SimpleNamespace(redis=test_redis),
        },
    )

    assert result is sent
    cached.assert_awaited_once_with("Answer")


def _rich_answer_message(body: str) -> Message:
    return Message(
        message_id=51,
        date=datetime.now(UTC),
        chat=Chat(id=-100123, type="supergroup"),
        from_user=User(id=CONFIG.bot_id, is_bot=True, first_name="Sophie"),
        text="Plain fallback",
        rich_message=RichMessage(
            blocks=[
                RichBlockParagraph(
                    text=[
                        RichTextCustomEmoji(custom_emoji_id=AI_CUSTOM_EMOJI_ID, alternative_text="✨"),
                        " " + body,
                    ]
                ),
                RichBlockParagraph(
                    text=[
                        RichTextCustomEmoji(custom_emoji_id=min(AI_BATTERY_CUSTOM_EMOJI_IDS), alternative_text="🔋"),
                        " 95%",
                    ]
                ),
            ]
        ),
    )


@pytest.mark.parametrize("custom_text", ["✨ Already-body\n🔋 90%", ""])
def test_custom_message_content_overrides_are_already_answer_bodies(custom_text: str) -> None:
    message = _rich_answer_message("Displayed answer")

    assert modern_context.extract_message_content(message, custom_text, False, True) == custom_text


def test_actual_sophie_rich_message_content_excludes_display_decoration() -> None:
    body = "Answer\nSecond line\n🔋 92% of charge remains"
    message = _rich_answer_message(body)

    assert modern_context.extract_message_content(message, None, False, True) == body


def test_other_senders_rich_message_content_is_not_stripped() -> None:
    message = _rich_answer_message("User content")

    assert modern_context.extract_message_content(message, None, False, False) == "✨ User content\n🔋 95%"


@pytest.mark.asyncio
async def test_cache_middleware_extracts_body_at_rich_message_boundary(
    monkeypatch: pytest.MonkeyPatch, test_services: object
) -> None:
    body = "Answer\nSecond line\n🔋 92% of charge remains"
    sent = _rich_answer_message(body)
    cached = AsyncMock()
    monkeypatch.setattr("src.telegram.modules.ai.middlewares.cache_bot_messages.cache_message", cached)

    async def reply(_event: TelegramObject, _data: dict[str, Any]) -> Message:
        return sent

    await CacheBotMessagesMiddleware()(
        reply,
        sent,
        {
            "handler": SimpleNamespace(flags={"ai_cache": {"cache_handler_result": True}}),
            "context": SimpleNamespace(event_chat=SimpleNamespace(tid=sent.chat.id)),
            "ai_capabilities": SimpleNamespace(message_cache=True),
            "services": test_services,
        },
    )

    cached.assert_awaited_once()
    assert cached.await_args.args[0] == body
