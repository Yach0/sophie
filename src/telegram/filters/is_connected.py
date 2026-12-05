from typing import Any

from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.enums import ChatType
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message
from stfu_tg import Doc

from sophie_bot.utils.i18n import gettext as _
from src.telegram.filters.chat_status import ChatTypeFilter
from src.telegram.middlewares.request_context import RequestContext


class IsConnectedFilter(Filter):
    def __init__(self, allow_abort: bool = True):
        self.allow_abort = allow_abort
        super().__init__()

    async def __call__(  # ty: ignore[incompatible-mutable-override]
        self,
        event: Message | CallbackQuery,
        context: RequestContext,
    ) -> bool:
        connection = context.connection
        return bool(connection and connection.is_connected and event.from_user)


class GroupOrConnectedFilter(Filter):
    """Filters cases when it's a group or connected to a group in PM."""

    def __init__(self, allow_abort: bool = True, require_admin: bool = False):
        self.allow_abort = allow_abort
        self.require_admin = require_admin
        super().__init__()

    async def __call__(  # ty: ignore[incompatible-mutable-override]
        self, event: Message | CallbackQuery, context: RequestContext, *args: Any, **kwargs: Any
    ) -> bool | dict[str, Any]:
        if await ChatTypeFilter(ChatType.GROUP, ChatType.SUPERGROUP).__call__(
            event, *args, **kwargs
        ) or await IsConnectedFilter(self.allow_abort).__call__(event, context):
            return True

        if self.allow_abort:
            document = Doc(
                _("This command can only be used in a group or while being connected to a group in PM."),
                _("Refer to /help for more information about connections."),
            )
            if isinstance(event, CallbackQuery):
                await event.answer(document.to_html(), show_alert=True)
            else:
                await event.reply(document.to_html())
            raise SkipHandler

        return False
