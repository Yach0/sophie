from __future__ import annotations

from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import BufferedInputFile, Message
from ass_tg.types import OneOf, OptionalArg, TextArg, WordArg
from ass_tg.types.base_abc import ArgFabric

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.user_status import IsOP
from src.telegram.utils import flags
from src.telegram.utils.emoji_banner import EmojiBanner
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Generates an emoji banner image with the given text."))
class OpBannerHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("op_banner"), IsOP(True)

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, ArgFabric]:
        # emojis is a single token; text is freeform; color is optional and validated via ASS OneOf
        return {
            "emojis": WordArg("Emoji(s)"),
            "color": OptionalArg(OneOf(("pink", "red", "blue", "green"))),
            "text": TextArg("Text", parse_entities=True),
        }

    async def handle(self) -> Any:
        emojis: str = self.data["emojis"]
        text: str = self.data["text"]
        color: str | None = self.data.get("color")

        img = EmojiBanner.render(emojis, text, color=color)
        await self.services.bot.send_photo(chat_id=self.event.chat.id, photo=BufferedInputFile(img, "banner.jpeg"))
