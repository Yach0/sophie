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


@flags.handler_help(description=l_("Mutes the user in the chat."))
class MuteUserHandler(BaseRestrictionHandler):
    bot_action_text: ClassVar[str | LazyProxy] = l_("I cannot mute myself.")
    self_action_text: ClassVar[str | LazyProxy] = l_("You cannot mute yourself.")
    admin_action_text: ClassVar[str | LazyProxy] = l_("I cannot mute an admin.")
    failed_action_text: ClassVar[str | LazyProxy] = l_(
        "Failed to mute the user. Make sure I have the right permissions."
    )
    actor_label: ClassVar[str | LazyProxy] = l_("Muted by")
    result_title: ClassVar[str | LazyProxy] = l_("User muted")
    event_type: ClassVar[LogEvent] = LogEvent.USER_MUTED
    restriction_action: ClassVar[RestrictionAction] = RestrictionAction.MUTE

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("mute"),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )


@flags.handler_help(description=l_("Temporarily mutes the user in the chat."))
class TempMuteUserHandler(BaseRestrictionHandler):
    bot_action_text: ClassVar[str | LazyProxy] = l_("I cannot mute myself.")
    self_action_text: ClassVar[str | LazyProxy] = l_("You cannot mute yourself.")
    admin_action_text: ClassVar[str | LazyProxy] = l_("I cannot mute an admin.")
    failed_action_text: ClassVar[str | LazyProxy] = l_(
        "Failed to mute the user. Make sure I have the right permissions."
    )
    actor_label: ClassVar[str | LazyProxy] = l_("Muted by")
    result_title: ClassVar[str | LazyProxy] = l_("User temporarily muted")
    event_type: ClassVar[LogEvent] = LogEvent.USER_MUTED
    restriction_action: ClassVar[RestrictionAction] = RestrictionAction.MUTE
    with_duration: ClassVar[bool] = True

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("tmute"),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )
