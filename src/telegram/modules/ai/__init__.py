from __future__ import annotations

from aiogram import Router
from aiogram.dispatcher.flags import get_flag
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from stfu_tg import Doc

from sophie_bot.constants import AI_EMOJI
from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules import ModuleManifest, track_scheduler_callback
from src.telegram.modules.ai.handlers.ai_addfilter import AIFilterAddHandler
from src.telegram.modules.ai.handlers.ai_cmd import AiCmd
from src.telegram.modules.ai.handlers.aimode import AIModeSelectCallback, AIModeSetting
from src.telegram.modules.ai.handlers.aimoderator import (
    AIModeratorCategoryToggle,
    AIModeratorControl,
    AIModeratorEnabledToggle,
    AIModeratorSetting,
)
from src.telegram.modules.ai.handlers.autotranslate_setting import (
    AIAutotrans,
    AutoTranslateLanguageHandler,
)
from src.telegram.modules.ai.handlers.feature_setting import (
    AIChatSummariesPinSetting,
    AIChatSummariesSetting,
    AINoteTitlesSetting,
)
from src.telegram.modules.ai.handlers.memory import (
    AIMemoryBrowse,
    AIMemoryClearHandler,
    AIMemoryDelete,
    AIMemoryEditHandler,
    AIMemoryEditReply,
    AIMemoryPageHandler,
)
from src.telegram.modules.ai.handlers.mention import AiMentionHandler
from src.telegram.modules.ai.handlers.op_catalog import OpAIModel, OpAIModels, OpAIProvider, OpAIProviders
from src.telegram.modules.ai.handlers.op_prices import OpAIPricesHandler
from src.telegram.modules.ai.handlers.op_quota import ResetQuota, SetPro, SetQuota
from src.telegram.modules.ai.handlers.op_stats import OpAIStatsHandler
from src.telegram.modules.ai.handlers.pm import (
    AiPmHandle,
    AiPmHelpMode,
    AiPmInitialize,
    AiPmNormalMode,
    AiPmStop,
)
from src.telegram.modules.ai.handlers.reply import AiReplyHandler
from src.telegram.modules.ai.handlers.research import ResearchCmd
from src.telegram.modules.ai.handlers.reset_context import AIContextReset
from src.telegram.modules.ai.handlers.summary_time import AIChatSummariesTimeSetting
from src.telegram.modules.ai.handlers.translate import AiTranslate
from src.telegram.modules.ai.handlers.usage import AiUsage
from src.telegram.modules.ai.magic_handlers.modern_action import (
    AIReplyAction,
    build_action_wizard_specs,
)
from src.telegram.modules.ai.middlewares.ai_moderator import AiModeratorMiddleware
from src.telegram.modules.ai.middlewares.ai_status import AiStatusMiddleware
from src.telegram.modules.ai.middlewares.auto_translate import AiAutoTranslateMiddleware
from src.telegram.modules.ai.middlewares.cache_bot_messages import (
    CacheBotMessagesMiddleware,
)
from src.telegram.modules.ai.middlewares.cache_user_messages import (
    CacheUserMessagesMiddleware,
)
from src.telegram.modules.ai.schedules.generate_chat_summaries import GenerateChatSummaries
from src.telegram.modules.ai.schedules.write_memory import WriteMemory
from src.telegram.modules.ai.texts import AI_POLICY
from src.telegram.modules.ai.utils.memory.evidence_memory import require_memory_policy_migration
from src.telegram.modules.ai.utils.models.ai_catalog import load_catalog
from src.telegram.services.application import ApplicationServices

from .api import api_router

__all__ = ["api_router", "router"]

router = Router(name="ai")


async def initialize(services: ApplicationServices) -> None:
    await require_memory_policy_migration()
    await load_catalog(redis=services.redis)


async def setup_bot(bot_router: Router, _services: ApplicationServices) -> None:
    excluded_commands = tuple(
        event_filter.callback
        for handler in bot_router.message.handlers
        if get_flag(handler, "ai_cache", default={}).get("exclude_user_command")
        for event_filter in handler.filters or ()
        if isinstance(event_filter.callback, CMDFilter)
    )
    bot_router.message.outer_middleware(CacheUserMessagesMiddleware(excluded_commands))
    bot_router.message.middleware(CacheBotMessagesMiddleware())
    bot_router.message.outer_middleware(AiModeratorMiddleware())
    bot_router.message.outer_middleware(AiStatusMiddleware())
    bot_router.message.outer_middleware(AiAutoTranslateMiddleware())


def setup_scheduler(scheduler: AsyncIOScheduler, services: ApplicationServices) -> None:
    scheduler.add_job(
        track_scheduler_callback(WriteMemory(services).handle, services),
        "interval",
        minutes=10,
        jobstore="ram",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        track_scheduler_callback(GenerateChatSummaries(services).handle, services),
        "cron",
        minute="*",
        timezone="UTC",
        jobstore="ram",
    )


module_manifest = ModuleManifest(
    name="ai",
    bot_router_factory=lambda: Router(name=router.name),
    api_router_factory=lambda: api_router,
    handlers=(
        OpAIStatsHandler,
        OpAIPricesHandler,
        OpAIProviders,
        OpAIProvider,
        OpAIModels,
        OpAIModel,
        AIModeSetting,
        AIModeSelectCallback,
        AIModeratorControl,
        AIModeratorSetting,
        AIModeratorEnabledToggle,
        AIModeratorCategoryToggle,
        AIAutotrans,
        AutoTranslateLanguageHandler,
        AIChatSummariesSetting,
        AIChatSummariesPinSetting,
        AIChatSummariesTimeSetting,
        AINoteTitlesSetting,
        AIFilterAddHandler,
        AiPmInitialize,
        AIContextReset,
        AIMemoryBrowse,
        AIMemoryDelete,
        AIMemoryEditHandler,
        AIMemoryEditReply,
        AIMemoryPageHandler,
        AIMemoryClearHandler,
        ResearchCmd,
        AiTranslate,
        AiUsage,
        SetQuota,
        SetPro,
        ResetQuota,
        AiReplyHandler,
        AiPmNormalMode,
        AiPmHelpMode,
        AiPmStop,
        AiPmHandle,
        AiCmd,
        AiMentionHandler,
    ),
    initialize=initialize,
    setup_bot=setup_bot,
    setup_scheduler=setup_scheduler,
    title=l_("Sophie AI"),
    emoji=AI_EMOJI,
    description=l_("Rainbow sparkles and shininess"),
    info=LazyProxy(
        lambda: Doc(
            l_("Sophie supports quite a few ways to use AI features."),
            l_("From a simple chat-bot, to the automatic translator. Have fun."),
            " ",
            AI_POLICY,
            l_("Please note that each chat has a limited monthly AI quota."),
            l_("Use /ai_usage to check your remaining quota."),
        )
    ),
    modern_actions=(AIReplyAction,),
    build_action_wizards=build_action_wizard_specs,
)
