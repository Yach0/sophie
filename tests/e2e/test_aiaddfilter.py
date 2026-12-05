from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import ChatFactory
from pydantic_ai.usage import RunUsage

from sophie_bot.db.models.ai.ai_mode import AIMode
from src.telegram.modules.ai.json_schemas.filter_suggestions import (
    AIFilterSuggestion,
    AIFilterSuggestionsResponse,
)
from src.telegram.modules.ai.utils.ai_errors import AIRequestFailed
from tests.e2e.helpers import grant_admin


@pytest.mark.asyncio
async def test_aiaddfilter_returns_suggestions(test_client: TestClient) -> None:
    group_chat = ChatFactory.create_group(chat_id=-1002600000004, title="AI Filter Suggestions")
    admin_wrapper = test_client.create_user(user_id=926000004, first_name="Admin", username="admin_user")

    await test_client.send_message(text="init", from_user=admin_wrapper.user, chat=group_chat)
    await grant_admin(group_chat.id, admin_wrapper.user.id)

    ai_result = SimpleNamespace(
        output=AIFilterSuggestionsResponse(
            suggestions=[
                AIFilterSuggestion(
                    handler="re:crypto|btc|bitcoin|blockchain",
                    description="Matches common crypto-related words",
                    note="Recommended",
                    recommended=True,
                ),
                AIFilterSuggestion(
                    handler="word:crypto scam",
                    description="Matches the whole phrase",
                    note="Only matches whole words, not partial",
                    recommended=False,
                ),
                AIFilterSuggestion(
                    handler="ai:messages promoting cryptocurrency or crypto scams",
                    description="Uses semantic matching",
                    note="Uses AI quota",
                    recommended=False,
                ),
            ]
        ),
        usage=RunUsage(),
    )

    with (
        patch(
            "src.telegram.modules.ai.middlewares.cache_user_messages.resolve_chat_mode",
            AsyncMock(return_value=AIMode.support),
        ),
        # The AI moderator runs whenever the chat's mode enables it, and would reach the network.
        patch("src.telegram.modules.ai.middlewares.ai_moderator.is_enabled", AsyncMock(return_value=False)),
        patch(
            "src.telegram.modules.ai.filters.quota.check_quota",
            AsyncMock(return_value=SimpleNamespace(allowed=True)),
        ),
        patch("src.telegram.modules.ai.filters.quota.get_quota_info", AsyncMock(return_value=None)),
        patch(
            "src.telegram.modules.ai.handlers.ai_addfilter.get_chat_default_model_plan",
            AsyncMock(return_value=SimpleNamespace(model_name="test-model")),
        ),
        patch(
            "src.telegram.modules.ai.handlers.ai_addfilter.run_structured_task",
            AsyncMock(return_value=ai_result),
        ),
    ):
        requests = await test_client.send_command(
            command="aiaddfilter",
            from_user=admin_wrapper.user,
            chat=group_chat,
            args="block crypto spam",
        )

    assert requests, "Bot should respond with AI-generated filter suggestions"
    response_text = requests[-1].text or ""
    assert "re:crypto|btc|bitcoin|blockchain" in response_text
    assert "word:crypto scam" in response_text
    assert "ai:messages promoting cryptocurrency or crypto scams" in response_text
    assert "/add_filter" in response_text


@pytest.mark.asyncio
async def test_aiaddfilter_returns_generic_error_when_ai_fails(test_client: TestClient) -> None:
    group_chat = ChatFactory.create_group(chat_id=-1002600000005, title="AI Filter Failure")
    admin_wrapper = test_client.create_user(user_id=926000005, first_name="Admin", username="admin_user_two")

    await test_client.send_message(text="init", from_user=admin_wrapper.user, chat=group_chat)
    await grant_admin(group_chat.id, admin_wrapper.user.id)

    with (
        patch(
            "src.telegram.modules.ai.middlewares.cache_user_messages.resolve_chat_mode",
            AsyncMock(return_value=AIMode.support),
        ),
        # The AI moderator runs whenever the chat's mode enables it, and would reach the network.
        patch("src.telegram.modules.ai.middlewares.ai_moderator.is_enabled", AsyncMock(return_value=False)),
        patch(
            "src.telegram.modules.ai.filters.quota.check_quota",
            AsyncMock(return_value=SimpleNamespace(allowed=True)),
        ),
        patch("src.telegram.modules.ai.filters.quota.get_quota_info", AsyncMock(return_value=None)),
        patch(
            "src.telegram.modules.ai.handlers.ai_addfilter.get_chat_default_model_plan",
            AsyncMock(return_value=SimpleNamespace(model_name="test-model")),
        ),
        patch(
            "src.telegram.modules.ai.handlers.ai_addfilter.run_structured_task",
            AsyncMock(side_effect=AIRequestFailed("fake-sentry-id")),
        ),
    ):
        requests = await test_client.send_command(
            command="aiaddfilter",
            from_user=admin_wrapper.user,
            chat=group_chat,
            args="block crypto spam",
        )

    assert requests, "Bot should reply with a generic error when AI generation fails"
