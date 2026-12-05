from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from sophie_bot.db.models.ai.ai_mode import AIMode
from src.telegram.modules.ai.utils.ai_mode import get_capabilities
from src.telegram.modules.ai.utils.ai_restriction_reasons import should_generate_ai_reason


@pytest.mark.parametrize("mode", list(AIMode))
async def test_ai_reason_availability_follows_whether_ai_is_enabled(
    monkeypatch: pytest.MonkeyPatch, mode: AIMode
) -> None:
    feature_enabled = AsyncMock(return_value=True)
    monkeypatch.setattr("src.telegram.modules.ai.utils.ai_restriction_reasons.is_enabled", feature_enabled)
    monkeypatch.setattr(
        "src.telegram.modules.ai.utils.ai_restriction_reasons.resolve_chat_capabilities",
        AsyncMock(return_value=get_capabilities(mode)),
    )
    chat = SimpleNamespace(tid=-100123)
    redis = object()
    services = SimpleNamespace(redis=redis)

    assert await should_generate_ai_reason(
        chat,
        services=services,
    ) is (mode is not AIMode.disabled)
    feature_enabled.assert_awaited_once_with(
        "ai_moderation_reasons",
        chat_tid=chat.tid,
        redis=redis,
    )


async def test_ai_reason_feature_flag_disables_generation_in_an_enabled_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resolve_capabilities = AsyncMock(return_value=get_capabilities(AIMode.support))
    monkeypatch.setattr(
        "src.telegram.modules.ai.utils.ai_restriction_reasons.is_enabled",
        AsyncMock(return_value=False),
    )
    monkeypatch.setattr(
        "src.telegram.modules.ai.utils.ai_restriction_reasons.resolve_chat_capabilities",
        resolve_capabilities,
    )

    services = SimpleNamespace(redis=object())
    assert not await should_generate_ai_reason(
        SimpleNamespace(tid=-100123),
        services=services,
    )
    resolve_capabilities.assert_not_awaited()
