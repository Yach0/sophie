from __future__ import annotations

import ujson
from stfu_tg import Code

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.user_status import IsOP
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Prints the message event as JSON."))
class EventHandler(SophieMessageHandler):
    @staticmethod
    def filters():
        return CMDFilter(("event",)), IsOP(True)

    async def handle(self):
        event_data = self.event.model_dump()
        text = ujson.dumps(event_data, indent=2, default=str)

        await self.event.reply(str(Code(text)))
