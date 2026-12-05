from __future__ import annotations

from typing import ClassVar

from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.restrictions.handlers.base import BaseRestrictionHandler
from src.telegram.modules.utils_.clear_pending_user import clear_pending_user
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils import flags


@flags.handler_help(description=l_("Unmutes the user in the chat."))
class UnmuteUserHandler(BaseRestrictionHandler):
    bot_action_text: ClassVar[str | LazyProxy] = l_("I cannot unmute myself.")
    self_action_text: ClassVar[str | LazyProxy] = l_("You cannot unmute yourself.")
    failed_action_text: ClassVar[str | LazyProxy] = l_(
        "Failed to unmute the user. Make sure I have the right permissions."
    )
    actor_label: ClassVar[str | LazyProxy] = l_("Unmuted by")
    result_title: ClassVar[str | LazyProxy] = l_("User unmuted")
    event_type: ClassVar[LogEvent] = LogEvent.USER_UNMUTED
    restriction_action: ClassVar[RestrictionAction] = RestrictionAction.UNMUTE
    check_admin: ClassVar[bool] = False
    gen_ai_reason: ClassVar[bool] = False

    @staticmethod
    async def _after_restriction_applied(chat_tid: int, user_tid: int) -> None:
        await clear_pending_user(user_tid, chat_tid)

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("unmute"),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )
