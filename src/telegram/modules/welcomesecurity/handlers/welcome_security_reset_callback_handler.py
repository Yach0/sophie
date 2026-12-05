from __future__ import annotations

from typing import Any

from aiogram import F
from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.utils.i18n import gettext as _
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.feature_flag import FeatureFlagFilter
from src.telegram.modules.welcomesecurity.callbacks import WelcomeSecuritySettingsCB
from src.telegram.modules.welcomesecurity.utils.settings_panel_callback_context import _callback_context
from src.telegram.modules.welcomesecurity.utils.settings_panel_panel_keyboard import _panel_keyboard
from src.telegram.modules.welcomesecurity.utils.settings_panel_panel_text import _panel_text
from src.telegram.utils.handlers import SophieCallbackQueryHandler


class WelcomeSecurityResetCallbackHandler(SophieCallbackQueryHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            WelcomeSecuritySettingsCB.filter(F.action == "reset"),
            UserRestricting(admin=True),
            FeatureFlagFilter("welcome_security_settings_panel", notify_callback=True),
        )

    async def handle(self) -> Any:
        context = await _callback_context(self)
        if context is None:
            return None
        chat, settings, _message = context
        settings.security_note = None
        await settings.save()
        await self.event.answer(_("Settings updated."))
        return await self.edit_text(
            await _panel_text(settings, chat.tid, self.current_locale, redis=self.services.redis),
            reply_markup=_panel_keyboard(settings, chat.iid),
        )
