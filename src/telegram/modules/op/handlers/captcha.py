from __future__ import annotations

from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import BufferedInputFile

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.user_status import IsOP
from src.telegram.modules.welcomesecurity.utils_.emoji_captcha import EmojiCaptcha
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Generate a test emoji captcha."))
class OpCaptchaHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("op_captcha"), IsOP(True)

    async def handle(self) -> Any:
        captcha = EmojiCaptcha()
        await self.services.bot.send_photo(
            chat_id=self.event.chat.id,
            photo=BufferedInputFile(captcha.image, "captcha.jpeg"),
        )
