from __future__ import annotations

from typing import Any

from aiogram import F
from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.utils.i18n import gettext as _
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.feature_flag import FeatureFlagFilter
from src.telegram.modules.welcomesecurity.callbacks import WelcomeSecuritySettingsCB
from src.telegram.modules.welcomesecurity.utils.settings_panel_callback_context import _callback_context
from src.telegram.modules.welcomesecurity.utils.settings_panel_duration_keyboard import _duration_keyboard
from src.telegram.utils.handlers import SophieCallbackQueryHandler


class WelcomeSecurityExpiryCallbackHandler(SophieCallbackQueryHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            WelcomeSecuritySettingsCB.filter(F.action == "expiry"),
            UserRestricting(admin=True),
            FeatureFlagFilter("welcome_security_settings_panel", notify_callback=True),
        )

    async def handle(self) -> Any:
        context = await _callback_context(self)
        if context is None:
            return None
        chat, settings, _message = context
        await self.event.answer()
        return await self.edit_text(
            _("Choose CAPTCHA expiry. Members are kicked and join requests are declined after this time."),
            reply_markup=_duration_keyboard(settings, chat.iid, self.current_locale, expiry=True),
        )
