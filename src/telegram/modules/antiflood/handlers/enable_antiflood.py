from __future__ import annotations

from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.db.models.antiflood import AntifloodModel
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.feature_flag import FeatureFlagFilter
from src.telegram.modules.utils_.status_handler import StatusBoolHandlerABC
from src.telegram.utils import flags


@flags.handler_help(description=l_("Enable or disable antiflood protection."))
@flags.disableable(name="antiflood")
class EnableAntifloodHandler(StatusBoolHandlerABC):
    """Handler for toggling antiflood protection on/off."""

    header_text = l_("📈 Antiflood")
    change_command = "enable_antiflood"

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter(("enable_antiflood", "antiflood_enable")),
            UserRestricting(admin=True),
            FeatureFlagFilter("antiflood"),
        )

    async def get_status(self) -> bool:
        if not self.connection.db_model:
            return False
        settings = await AntifloodModel.find_one(AntifloodModel.chat.id == self.connection.db_model.iid)
        return bool(settings and settings.enabled)

    async def set_status(self, new_status: bool) -> None:
        if not self.connection.db_model:
            return
        chat_iid = self.connection.db_model.iid
        settings = await AntifloodModel.find_one(AntifloodModel.chat.id == chat_iid)

        if settings:
            settings.enabled = new_status
            await settings.save()
        elif new_status:
            # Create new settings only if enabling
            new_settings = AntifloodModel(chat=self.connection.db_model, enabled=True)
            await new_settings.save()
