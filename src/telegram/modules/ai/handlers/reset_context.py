from typing import Any

from aiogram import F, Router
from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.db.models import AIMemoryModel
from sophie_bot.db.models.ai.ai_evidence_memory import AIEvidenceMemoryModel
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.ai.callbacks import AIResetContext
from src.telegram.modules.ai.filters.ai_mode import AICapabilityFilter
from src.telegram.modules.ai.fsm.pm import AI_PM_RESET
from src.telegram.modules.ai.utils.memory.evidence_memory import clear_memory, mutate_memory
from src.telegram.modules.ai.utils.modern_context import ModernContext
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Reset the chat's AI context and AI memory."))
@flags.ai_cache(exclude_user_command=True)
class AIContextReset(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("ai_reset"), UserRestricting(admin=True), AICapabilityFilter()

    @staticmethod
    def filters_alt() -> tuple[CallbackType, ...]:
        return F.text == AI_PM_RESET, UserRestricting(admin=True), AICapabilityFilter()

    @staticmethod
    def filters_callback() -> tuple[CallbackType, ...]:
        return AIResetContext.filter(), UserRestricting(admin=True), AICapabilityFilter()

    @classmethod
    def register(cls, router: Router) -> None:
        router.message.register(cls, *cls.filters(), flags={"args": cls.handler_args})
        router.message.register(cls, *cls.filters_alt(), flags={"args": cls.handler_args})

    async def handle(self) -> Any:
        await ModernContext.reset(self.connection.tid, redis=self.services.redis)

        if self.connection.db_model:
            await AIMemoryModel.clear(self.connection.db_model.iid)
            if await AIEvidenceMemoryModel.find_one(AIEvidenceMemoryModel.chat.id == self.connection.db_model.iid):
                await mutate_memory(self.connection.db_model, clear_memory, redis=self.services.redis)

        return await self.event.reply(
            _("🔄 AI context and AI memory were successfully reset. AI will now operate in a clean state.")
        )
