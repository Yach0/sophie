from __future__ import annotations

from typing import ClassVar

from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.restrictions.handlers.base import BaseRestrictionHandler
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils import flags


@flags.handler_help(description=l_("Kicks the user from the chat. The user would be able to join back."))
class KickUserHandler(BaseRestrictionHandler):
    bot_action_text: ClassVar[str | LazyProxy] = l_("I cannot kick myself.")
    self_action_text: ClassVar[str | LazyProxy] = l_("You cannot kick yourself.")
    admin_action_text: ClassVar[str | LazyProxy] = l_("I cannot kick an admin.")
    failed_action_text: ClassVar[str | LazyProxy] = l_(
        "Failed to kick the user. Make sure I have the right permissions."
    )
    actor_label: ClassVar[str | LazyProxy] = l_("Kicked by")
    result_title: ClassVar[str | LazyProxy] = l_("User kicked")
    event_type: ClassVar[LogEvent] = LogEvent.USER_KICKED
    restriction_action: ClassVar[RestrictionAction] = RestrictionAction.KICK

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("kick"),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )
