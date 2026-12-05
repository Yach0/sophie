from __future__ import annotations

from dataclasses import dataclass

from aiogram.types import Message

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose
from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.ai.ai_moderator import AIModeratorModel, DetectionLevel
from sophie_bot.db.models.chat import ChatModel
from src.shared.utils.feature_flags import get_chat_override, get_value
from src.shared.utils.logger import log
from src.telegram.modules.ai.utils.ai_errors import AIErrorContext, ai_error_boundary
from src.telegram.modules.ai.utils.ai_mode import get_chat_mode
from src.telegram.modules.ai.utils.models.ai_catalog import resolve_native_model
from src.telegram.modules.ai.utils.moderation.categories import MODERATION_CATEGORIES_TRANSLATES, ModerationCategory
from src.telegram.modules.ai.utils.moderation.providers import (
    MistralModerationProvider,
    ModerationProvider,
    OpenAIModerationProvider,
)
from src.telegram.modules.ai.utils.moderation.thresholds import (
    get_category_level,
    resolve_level_multipliers,
    resolve_thresholds,
)
from src.telegram.modules.ai.utils.modern_context import build_message_prompt
from src.telegram.services.application import ApplicationServices


@dataclass(frozen=True)
class ModerationResult:
    triggered: frozenset[ModerationCategory]
    triggered_native: frozenset[str]
    scores: dict[str, float]

    @property
    def flagged(self) -> bool:
        return bool(self.triggered)


async def get_moderation_provider(
    chat_tid: int | None = None,
    *,
    services: ApplicationServices,
) -> ModerationProvider:
    chat = await ChatModel.get_by_tid(chat_tid) if chat_tid is not None else None
    mode = await get_chat_mode(chat.iid) if chat is not None else AIMode.support
    provider_pin = None
    if chat_tid is not None:
        # Keep existing chat/rollout membership effective while defaults move to the matrix.
        # get_value materializes any legacy rollout pin using the existing rollout policy.
        await get_value("ai_moderation_provider", chat_tid=chat_tid, redis=services.redis)
        provider_pin = await get_chat_override("ai_moderation_provider", chat_tid, redis=services.redis)
    model = await resolve_native_model(
        mode,
        AIModelPurpose.moderation,
        redis=services.redis,
        provider_name=str(provider_pin) if provider_pin is not None else None,
    )
    if model.provider.name == "mistral":
        return MistralModerationProvider(model.api_name)
    return OpenAIModerationProvider(model.api_name)


@ai_error_boundary(AIErrorContext(operation="moderation", origin="automatic"))
async def check_moderator(
    message: Message,
    settings: AIModeratorModel | None = None,
    chat_tid: int | None = None,
    *,
    services: ApplicationServices,
) -> ModerationResult:
    prompt = await build_message_prompt(message, services=services, normalize_texts=True)
    texts = [part for part in prompt if isinstance(part, str) and part]

    provider = await get_moderation_provider(chat_tid, services=services)
    scores = await provider.classify(texts, redis=services.redis)
    if not scores:
        return ModerationResult(triggered=frozenset(), triggered_native=frozenset(), scores={})

    resolved_thresholds = await resolve_thresholds(provider, chat_tid, redis=services.redis)
    multipliers = await resolve_level_multipliers(chat_tid, redis=services.redis)

    # The chat's detection level scales the score rather than the threshold, so one category can be
    # made more or less sensitive without disturbing the operator-tuned per-provider thresholds.
    adjusted: dict[str, float] = {}
    for native in provider.native_categories:
        level = get_category_level(settings, native.category.value)
        if level == DetectionLevel.OFF:
            continue
        adjusted[native.key] = scores.get(native.key, 0.0) * multipliers[level]

    triggered_native = frozenset(key for key, score in adjusted.items() if score >= resolved_thresholds[key])
    triggered = frozenset(native.category for native in provider.native_categories if native.key in triggered_native)

    log.debug(
        "AI moderation evaluated message",
        provider=provider.name,
        flagged=bool(triggered),
        triggered=sorted(triggered),
        triggered_native=sorted(triggered_native),
        scores=scores,
        adjusted_scores=adjusted,
        thresholds=resolved_thresholds,
        input_count=len(texts),
    )

    return ModerationResult(triggered=triggered, triggered_native=triggered_native, scores=scores)


__all__ = (
    "MODERATION_CATEGORIES_TRANSLATES",
    "ModerationCategory",
    "ModerationResult",
    "check_moderator",
    "get_moderation_provider",
)
