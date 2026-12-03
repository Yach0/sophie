from __future__ import annotations

from datetime import UTC, date, datetime
from typing import ClassVar, cast

from beanie import Document, PydanticObjectId, UpdateResponse
from beanie.operators import Inc, Set
from pydantic import Field
from pymongo import ASCENDING, IndexModel
from pymongo.errors import DuplicateKeyError
from pymongo.results import UpdateResult

from sophie_bot.db.models._link_type import Link
from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.ai_features import AIFeature


class AIUsageModel(Document):
    chat: Link[ChatModel]
    pro: bool = Field(default=False, strict=True)
    daily_requests: dict[date, int] = Field(default_factory=dict)
    monthly_requests_by_feature: dict[str, dict[str, int]] = Field(default_factory=dict)
    monthly_credits_by_feature: dict[str, dict[str, int]] = Field(default_factory=dict)

    class Settings:
        name = "ai_usage"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel([("chat.$id", ASCENDING)], unique=True, name="ai_usage_chat_unique"),
        ]

    @staticmethod
    async def get_or_create_usage(chat_iid: PydanticObjectId) -> AIUsageModel | None:
        usage = await AIUsageModel.find_one(AIUsageModel.chat.id == chat_iid)
        if usage:
            return usage

        chat = await ChatModel.get_by_iid(chat_iid)
        return AIUsageModel(chat=chat) if chat else None

    @staticmethod
    async def is_pro(chat_iid: PydanticObjectId) -> bool:
        usage = await AIUsageModel.find_one(AIUsageModel.chat.id == chat_iid)
        return usage.pro if usage else False

    @staticmethod
    async def set_pro(chat_iid: PydanticObjectId, enabled: bool) -> AIUsageModel | None:
        query = AIUsageModel.find_one(AIUsageModel.chat.id == chat_iid)
        updated = await query.update(Set({AIUsageModel.pro: enabled}), response_type=UpdateResponse.NEW_DOCUMENT)
        if updated is not None:
            return updated

        chat = await ChatModel.get_by_iid(chat_iid)
        if not chat:
            return None

        try:
            return await query.upsert(
                Set({AIUsageModel.pro: enabled}),
                on_insert=AIUsageModel(chat=chat, pro=enabled),
                response_type=UpdateResponse.NEW_DOCUMENT,
            )
        except DuplicateKeyError:
            return await query.update(Set({AIUsageModel.pro: enabled}), response_type=UpdateResponse.NEW_DOCUMENT)

    @staticmethod
    async def get_today(chat_iid: PydanticObjectId) -> int:
        usage = await AIUsageModel.find_one(AIUsageModel.chat.id == chat_iid)
        return usage.daily_requests.get(datetime.now(UTC).date(), 0) if usage else 0

    @staticmethod
    async def get_monthly_feature_requests(chat_iid: PydanticObjectId, month_key: str | None = None) -> dict[str, int]:
        month_key = month_key if month_key is not None else datetime.now(UTC).date().strftime("%Y-%m")

        usage = await AIUsageModel.find_one(AIUsageModel.chat.id == chat_iid)
        if not usage:
            return {}

        return usage.monthly_requests_by_feature.get(month_key, {})

    @staticmethod
    async def record_feature_consumption(chat_iid: PydanticObjectId, feature: AIFeature, credit_amount: int) -> None:
        date_today = datetime.now(UTC).date()
        date_key = date_today.isoformat()
        month_key = date_today.strftime("%Y-%m")
        increments = Inc(
            {
                f"daily_requests.{date_key}": 1,
                f"monthly_requests_by_feature.{month_key}.{feature}": 1,
                f"monthly_credits_by_feature.{month_key}.{feature}": credit_amount,
            }
        )
        query = AIUsageModel.find_one(AIUsageModel.chat.id == chat_iid)
        update_result = cast(UpdateResult, await query.update(increments))
        if update_result.matched_count > 0:
            return

        chat = await ChatModel.get_by_iid(chat_iid)
        if not chat:
            return

        on_insert = AIUsageModel(
            chat=chat,
            daily_requests={date_today: 1},
            monthly_requests_by_feature={month_key: {feature: 1}},
            monthly_credits_by_feature={month_key: {feature: credit_amount}},
        )
        try:
            await query.upsert(increments, on_insert=on_insert)
        except DuplicateKeyError:
            await query.update(increments)

    @staticmethod
    async def get_monthly_feature_credits(chat_iid: PydanticObjectId, month_key: str | None = None) -> dict[str, int]:
        month_key = month_key if month_key is not None else datetime.now(UTC).date().strftime("%Y-%m")

        usage = await AIUsageModel.find_one(AIUsageModel.chat.id == chat_iid)
        if not usage:
            return {}

        return usage.monthly_credits_by_feature.get(month_key, {})
