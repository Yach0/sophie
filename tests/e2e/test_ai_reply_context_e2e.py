"""Chatbot trigger coverage for reply references in the model prompt."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import ExitStack
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch
from xml.etree import ElementTree

import pytest
from aiogram.types import Message, RichBlockParagraph, RichMessage, RichTextCustomEmoji, RichTextItalic, Update, User
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import ChatFactory, MessageFactory

from sophie_bot.config import CONFIG
from sophie_bot.db.models.ai.ai_mode import AIMode
from src.telegram.middlewares.connections import ChatConnection
from src.telegram.modules.ai.utils.ai_header import AI_BATTERY_CUSTOM_EMOJI_IDS, AI_CUSTOM_EMOJI_ID
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.modern_context import ModernContext
from src.telegram.services.application import ApplicationServices

HistoryCapture = Callable[..., Awaitable[None]]


def _apply_ai_patches(stack: ExitStack) -> None:
    stack.enter_context(
        patch(
            "src.telegram.modules.ai.middlewares.cache_user_messages.resolve_chat_mode",
            AsyncMock(return_value=AIMode.support),
        )
    )
    stack.enter_context(
        patch(
            "src.telegram.modules.ai.filters.quota.check_quota",
            AsyncMock(return_value=SimpleNamespace(allowed=True)),
        )
    )
    stack.enter_context(patch("src.telegram.modules.ai.filters.quota.get_quota_info", AsyncMock(return_value=None)))
    stack.enter_context(
        patch("src.telegram.modules.ai.middlewares.ai_moderator.is_enabled", AsyncMock(return_value=False))
    )


def _history_capture(
    prompts: list[ElementTree.Element],
    services: ApplicationServices,
) -> HistoryCapture:
    async def capture(
        message: Message,
        connection: ChatConnection,
        user_text: str | None = None,
        **kwargs: Any,
    ) -> None:
        context = SophieAIToolContext(
            connection=connection,
            chat_tid=message.chat.id,
            chat_iid=connection.db_model.iid,
            mode=AIMode.support,
            user_tid=message.from_user.id if message.from_user else None,
            user_text=user_text,
            services=services,
        )
        history = await ModernContext.build(
            message, context, token_budget=8192, instructions="Be helpful", runtime_context=""
        )
        try:
            prompts.append(ElementTree.fromstring("<prompt>" + "".join(history.prompt) + "</prompt>"))
        finally:
            await history.abort()

    return capture


async def _feed_message(test_client: TestClient, message: Message) -> None:
    await test_client.dispatcher.feed_update(
        bot=test_client.bot,
        update=Update(update_id=message.message_id, message=message),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("replied", [True, False])
async def test_ai_command_marks_replied_message_as_reference(test_client: TestClient, replied: bool) -> None:
    group = ChatFactory.create_group(chat_id=-1002900000091, title="AI reply context")
    alice = User(id=929000091, is_bot=False, first_name="Alice")
    bob = User(id=929000092, is_bot=False, first_name="Bob")
    await test_client.send_message(text="init", from_user=alice, chat=group)
    replied_message = MessageFactory.create(text="earlier", from_user=bob, chat=group) if replied else None
    command = MessageFactory.create(
        text="/ai question",
        from_user=alice,
        chat=group,
        reply_to_message=replied_message,
    )
    prompts: list[ElementTree.Element] = []

    with ExitStack() as stack:
        _apply_ai_patches(stack)
        stack.enter_context(
            patch(
                "src.telegram.modules.ai.handlers.ai_cmd.ai_chatbot_reply",
                _history_capture(
                    prompts,
                    test_client.dispatcher.workflow_data["services"],
                ),
            )
        )
        await _feed_message(test_client, command)

    (prompt,) = prompts
    request = prompt.find("./message[@context='current']")
    assert request is not None and request.findtext("text") == "question"
    reference = prompt.find("./message[@context='reference']")
    if replied:
        assert reference is not None and reference.findtext("text") == "earlier"
        assert request.get("reply_to") == reference.get("id")
    else:
        assert reference is None and request.get("reply_to") is None


@pytest.mark.asyncio
@pytest.mark.parametrize("layout", ("tagged_tip", "tag_only"))
async def test_reply_to_ai_without_command_uses_the_answer_body(test_client: TestClient, layout: str) -> None:
    group = ChatFactory.create_group(chat_id=-1002900000092, title="AI follow-up context")
    alice = User(id=929000093, is_bot=False, first_name="Alice")
    sophie = User(id=CONFIG.bot_id, is_bot=True, first_name="Sophie")
    await test_client.send_message(text="init", from_user=alice, chat=group)
    blocks = [
        RichBlockParagraph(
            text=[
                RichTextCustomEmoji(custom_emoji_id=AI_CUSTOM_EMOJI_ID, alternative_text="✨"),
                " Earlier answer",
            ]
        )
    ]
    if layout == "tagged_tip":
        blocks.extend(
            [
                RichBlockParagraph(
                    text=[
                        RichTextCustomEmoji(custom_emoji_id=min(AI_BATTERY_CUSTOM_EMOJI_IDS), alternative_text="🔋"),
                        " 80%",
                    ]
                ),
                RichBlockParagraph(text=RichTextItalic(text="⚠️ Help mode is available.")),
            ]
        )
    rich_message = RichMessage(blocks=blocks)
    ai_message = MessageFactory.create(text="Earlier answer", from_user=sophie, chat=group).model_copy(
        update={
            "rich_message": rich_message,
        }
    )
    follow_up = MessageFactory.create(
        text="follow up",
        from_user=alice,
        chat=group,
        reply_to_message=ai_message,
    )
    prompts: list[ElementTree.Element] = []

    with ExitStack() as stack:
        _apply_ai_patches(stack)
        stack.enter_context(
            patch(
                "src.telegram.modules.ai.handlers.reply.ai_chatbot_reply",
                _history_capture(
                    prompts,
                    test_client.dispatcher.workflow_data["services"],
                ),
            )
        )
        await _feed_message(test_client, follow_up)

    (prompt,) = prompts
    reference = prompt.find("./message[@context='reference']")
    request = prompt.find("./message[@context='current']")
    assert reference is not None and reference.findtext("text") == "Earlier answer"
    assert reference.get("speaker_id") == "assistant"
    assert request is not None and request.findtext("text") == "follow up"
    assert request.get("reply_to") == reference.get("id")
