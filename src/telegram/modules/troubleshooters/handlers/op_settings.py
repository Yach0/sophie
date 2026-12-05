from typing import Any

from ass_tg.types import IntArg
from stfu_tg import Template

from sophie_bot.db.models import BetaModeModel, GlobalSettings
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.user_status import IsOP
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.args(
    percentage=IntArg(),
)
@flags.handler_help(description=l_("Sets the beta rollout percentage for new chats."))
class SetBetaPercentage(SophieMessageHandler):
    @staticmethod
    def filters():
        return CMDFilter("op_set_beta"), IsOP(True)

    async def handle(self) -> Any:
        percentage: int = self.data["percentage"]

        if percentage < 0 or percentage > 100:
            return await self.event.reply(_("Please enter a number between 0 and 100."))

        model = await GlobalSettings.set_by_key("beta_percentage", percentage)
        return await self.event.reply(
            Template(
                _("The beta percentage has been set to {percentage}% for all new chats."),
                percentage=model.value,
            ).to_html()
        )


@flags.handler_help(description=l_("Resets the current beta or stable mode for all chats."))
class ResetBetaChats(SophieMessageHandler):
    @staticmethod
    def filters():
        return CMDFilter("op_reset_beta"), IsOP(True)

    async def handle(self) -> Any:
        await BetaModeModel.all_chats_reset_current_mode()
        return await self.event.reply(_("The chosen beta mode has been reset for all chats."))
