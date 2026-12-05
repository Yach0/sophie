from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from aiogram.dispatcher.event.bases import SkipHandler
from fakeredis import FakeAsyncRedis
from pydantic_ai.usage import RunUsage

from sophie_bot.db.models import AIQuotaModel, AIUsageModel
from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.utils.ai_features import AI_FEATURE_CHATBOT, AI_FEATURE_TRANSLATE
from src.telegram.modules.ai.filters.quota import AIQuotaFilter
from src.telegram.modules.ai.utils.ai_quota import _ensure_period, get_period_end
from src.telegram.modules.ai.utils.ai_usage_service import charge_ai_usage
from src.telegram.modules.ai.utils.models.ai_model_pricing import estimate_model_credit_cost
from src.telegram.services.application import ApplicationServices


async def _create_chat(chat_tid: int, title: str) -> ChatModel:
    chat = ChatModel(
        tid=chat_tid,
        type=ChatType.group,
        first_name_or_title=title,
        last_name=None,
        username=None,
        language_code=None,
        is_bot=False,
        last_saw=datetime.now(UTC),
    )
    await chat.save()
    return chat


@pytest.mark.asyncio
async def test_charge_ai_usage_weights_credits_by_model_price(db_init: object, test_redis: object, test_services: object) -> None:
    cheap_chat = await _create_chat(-1001001, "Cheap")
    expensive_chat = await _create_chat(-1001002, "Expensive")
    usage = RunUsage(input_tokens=100, output_tokens=100)

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            "src.telegram.modules.ai.utils.models.ai_model_pricing.get_model_pricing",
            AsyncMock(side_effect=[(0.15, 0.60), (0.40, 4.00)]),
        )

        await charge_ai_usage(cheap_chat.iid, AI_FEATURE_CHATBOT, SimpleNamespace(model_name="mistralai/mistral-small-2603"), usage, redis=test_redis)
        await charge_ai_usage(expensive_chat.iid, AI_FEATURE_CHATBOT, SimpleNamespace(model_name="openai/gpt-5-mini"), usage, redis=test_redis)

    all_quotas = await AIQuotaModel.find_all().to_list()
    quotas_by_chat = {str(quota.chat.ref.id): quota for quota in all_quotas}
    cheap_quota = quotas_by_chat[str(cheap_chat.iid)]
    expensive_quota = quotas_by_chat[str(expensive_chat.iid)]
    assert cheap_quota.used_credits == 2
    assert expensive_quota.used_credits == 10


@pytest.mark.asyncio
async def test_estimate_model_credit_cost_uses_openrouter_fallback(monkeypatch: pytest.MonkeyPatch, test_redis: object, test_services: object) -> None:
    async def fake_pricing_cache(
        **kwargs: object,
    ) -> dict[str, tuple[float | None, float | None]]:
        return {"custom/test-model": (0.30, 1.20)}

    monkeypatch.setattr(
        "src.telegram.modules.ai.utils.models.ai_model_pricing._load_openrouter_pricing_cache",
        fake_pricing_cache,
    )

    estimated_credits = await estimate_model_credit_cost("custom/test-model", 200, 100, 100, redis=test_redis)
    assert estimated_credits == 4


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reset_at",
    [datetime(2026, 5, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC), datetime(2024, 3, 1, tzinfo=UTC)],
)
async def test_checking_quota_resets_only_at_utc_month_boundary(
    db_init: object,
    monkeypatch: pytest.MonkeyPatch,
    reset_at: datetime,
) -> None:
    chat = await _create_chat(-1001003, "Reset")
    before_reset = reset_at - timedelta(microseconds=1)
    period_start = before_reset.date().replace(day=1)
    quota = AIQuotaModel(
        chat=chat,
        period_start=period_start,
        used_credits=123,
        exhausted_notified_period_start=period_start,
        exhausted_notified_at=before_reset,
    )
    clock = Mock(wraps=datetime)
    clock.now.return_value = before_reset
    monkeypatch.setattr("src.telegram.modules.ai.utils.ai_quota.datetime", clock)
    save = AsyncMock(return_value=quota)
    monkeypatch.setattr(AIQuotaModel, "save", save)

    await _ensure_period(quota)
    assert quota.used_credits == 123
    assert quota.period_start == period_start
    assert quota.exhausted_notified_period_start == period_start
    assert quota.exhausted_notified_at == before_reset
    save.assert_not_awaited()
    clock.now.assert_called_with(UTC)

    clock.now.return_value = reset_at
    refreshed = await _ensure_period(quota)
    assert refreshed.used_credits == 0
    assert refreshed.period_start == reset_at.date()
    assert refreshed.exhausted_notified_period_start is None
    assert refreshed.exhausted_notified_at is None
    save.assert_awaited_once()
    clock.now.assert_called_with(UTC)


@pytest.mark.asyncio
async def test_quota_filter_notifies_only_once_per_period(db_init: object, test_redis: object, test_services: object) -> None:
    chat = await _create_chat(-1001004, "Exhausted")
    period_start = datetime.now(UTC).date().replace(day=1)
    period_end = get_period_end(period_start)
    quota = AIQuotaModel(chat=chat, period_start=period_start, monthly_credits=1, used_credits=1)

    message = AsyncMock()
    message.reply = AsyncMock()
    quota_filter = AIQuotaFilter(AI_FEATURE_TRANSLATE)

    with (
        pytest.MonkeyPatch.context() as monkeypatch,
        pytest.raises(SkipHandler),
    ):
        monkeypatch.setattr(AIQuotaModel, "save", AsyncMock(return_value=quota))
        monkeypatch.setattr(
            "src.telegram.modules.ai.filters.quota.check_quota",
            AsyncMock(return_value=SimpleNamespace(allowed=False, remaining=0, exhausted=True)),
        )
        monkeypatch.setattr(
            "src.telegram.modules.ai.filters.quota.get_quota_info",
            AsyncMock(return_value=SimpleNamespace(period_start=period_start, period_end=period_end, total_credits=1)),
        )
        monkeypatch.setattr(
            "src.telegram.modules.ai.filters.quota.AIQuotaModel.get_for_chat", AsyncMock(return_value=quota)
        )
        await quota_filter(
            message,
            SimpleNamespace(event_chat=chat),
            test_services,
        )

    with (
        pytest.MonkeyPatch.context() as monkeypatch,
        pytest.raises(SkipHandler),
    ):
        monkeypatch.setattr(AIQuotaModel, "save", AsyncMock(return_value=quota))
        monkeypatch.setattr(
            "src.telegram.modules.ai.filters.quota.check_quota",
            AsyncMock(return_value=SimpleNamespace(allowed=False, remaining=0, exhausted=True)),
        )
        monkeypatch.setattr(
            "src.telegram.modules.ai.filters.quota.get_quota_info",
            AsyncMock(return_value=SimpleNamespace(period_start=period_start, period_end=period_end, total_credits=1)),
        )
        monkeypatch.setattr(
            "src.telegram.modules.ai.filters.quota.AIQuotaModel.get_for_chat", AsyncMock(return_value=quota)
        )
        await quota_filter(
            message,
            SimpleNamespace(event_chat=chat),
            test_services,
        )

    assert message.reply.await_count == 1
    assert quota.exhausted_notified_period_start == period_start
    assert quota.exhausted_notified_at is not None


@pytest.mark.asyncio
async def test_charge_ai_usage_records_requests_and_credits(db_init: object, test_redis: object, test_services: object) -> None:
    chat = await _create_chat(-1001005, "Tracking")
    usage = RunUsage(input_tokens=100, output_tokens=100)

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            "src.telegram.modules.ai.utils.models.ai_model_pricing.get_model_pricing",
            AsyncMock(return_value=(0.15, 0.60)),
        )
        await charge_ai_usage(
            chat.iid,
            AI_FEATURE_CHATBOT,
            SimpleNamespace(model_name="mistralai/mistral-small-2603"),
            usage,
            redis=test_redis,
        )

    ai_usage = await AIUsageModel.find_one(AIUsageModel.chat.id == chat.iid)
    assert ai_usage is not None

    month_key = datetime.now(UTC).date().strftime("%Y-%m")
    assert ai_usage.daily_requests[datetime.now(UTC).date()] == 1
    assert ai_usage.monthly_requests_by_feature[month_key][AI_FEATURE_CHATBOT] == 1
    assert ai_usage.monthly_credits_by_feature[month_key][AI_FEATURE_CHATBOT] == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("input_tokens", "output_tokens", "expected_credits"),
    [(0, 100, 10), (100, 0, 2)],
)
async def test_charge_ai_usage_bills_input_only_and_output_only_runs(
    db_init: object,
    test_redis: FakeAsyncRedis,
    test_services: ApplicationServices,
    monkeypatch: pytest.MonkeyPatch,
    input_tokens: int,
    output_tokens: int,
    expected_credits: int,
) -> None:
    chat = await _create_chat(-1001006, "Zero token counts")
    usage = RunUsage(input_tokens=input_tokens, output_tokens=output_tokens)
    monkeypatch.setattr(
        "src.telegram.modules.ai.utils.models.ai_model_pricing.get_model_pricing",
        AsyncMock(return_value=(0.30, 6.00)),
    )

    await charge_ai_usage(
        chat.iid,
        AI_FEATURE_CHATBOT,
        SimpleNamespace(model_name="test/zero-counts"),
        usage,
        redis=test_redis,
    )

    quota = await AIQuotaModel.find_one(AIQuotaModel.chat.id == chat.iid)
    ai_usage = await AIUsageModel.find_one(AIUsageModel.chat.id == chat.iid)
    assert quota is not None
    assert ai_usage is not None
    assert quota.used_credits == expected_credits
    today = datetime.now(UTC).date()
    month_key = today.strftime("%Y-%m")
    assert ai_usage.daily_requests[today] == 1
    assert ai_usage.monthly_requests_by_feature[month_key][AI_FEATURE_CHATBOT] == 1
    assert ai_usage.monthly_credits_by_feature[month_key][AI_FEATURE_CHATBOT] == expected_credits
