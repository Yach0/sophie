from __future__ import annotations

from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from ass_tg.types import BooleanArg, IntArg
from stfu_tg import Code, Doc, KeyValue, Section, Template, Title

from sophie_bot.constants import AI_CREDIT_EMOJI, AI_EMOJI
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from sophie_bot.filters.cmd import CMDFilter
from sophie_bot.filters.user_status import IsOP
from sophie_bot.modules.ai.utils.ai_credit_text import format_credit_amount
from sophie_bot.modules.ai.utils.ai_quota import get_quota_info, reset_period_usage, set_monthly_quota
from sophie_bot.utils import flags
from sophie_bot.utils.handlers import SophieMessageHandler
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_


@flags.args(
    credits=IntArg(l_("Monthly credit amount")),
)
@flags.handler_help(description=l_("Set monthly AI quota for a chat."))
class SetQuota(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("op_ai_set_quota"), IsOP(True)

    async def handle(self) -> Any:
        credit_amount: int = self.data["credits"]
        connection = self.connection

        if credit_amount < 0:
            await self.event.reply(
                str(Template(_("{credit_emoji} amount must be a positive number."), credit_emoji=AI_CREDIT_EMOJI))
            )
            return

        await set_monthly_quota(connection.db_model, credit_amount)
        quota_info = await get_quota_info(
            connection.db_model.iid,
            redis=self.services.redis,
        )

        doc = Doc(
            Title(f"{AI_EMOJI} {_('AI Quota Updated')}"),
            Section(
                KeyValue(_("Monthly quota"), Code(format_credit_amount(credit_amount))),
                KeyValue(
                    _("Remaining"),
                    Code(format_credit_amount(quota_info.remaining_credits)) if quota_info else Code("N/A"),
                ),
                title=Template(_("New quota for {chat}"), chat=connection.title),
            ),
        )
        await self.event.reply(str(doc))


@flags.handler_help(description=l_("Reset AI quota usage for a chat."))
class ResetQuota(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("op_ai_reset_quota"), IsOP(True)

    async def handle(self) -> Any:
        connection = self.connection
        await reset_period_usage(connection.db_model.iid)

        quota_info = await get_quota_info(
            connection.db_model.iid,
            redis=self.services.redis,
        )
        doc = Doc(
            Title(f"{AI_EMOJI} {_('AI Quota Reset')}"),
            Template(_("Quota usage has been reset for this period.")),
            Template(
                _("New remaining: {remaining}"),
                remaining=Code(format_credit_amount(quota_info.remaining_credits)) if quota_info else Code("N/A"),
            ),
        )
        await self.event.reply(str(doc))


@flags.args(enabled=BooleanArg(l_("Pro entitlement")))
@flags.handler_help(description=l_("Set Pro entitlement for the connected chat."))
class SetPro(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("op_ai_pro"), IsOP(True)

    async def handle(self) -> None:
        usage = await AIUsageModel.get_or_create_usage(self.connection.db_model.iid)
        if usage is None:
            return
        enabled: bool = self.data["enabled"]
        if usage.id is None:
            usage.pro = enabled
            await usage.insert()
        else:
            await usage.set({"pro": enabled})
        await self.event.reply(
            Template(_("Pro entitlement for {chat}: {enabled}"), chat=self.connection.title, enabled=enabled).to_html()
        )
