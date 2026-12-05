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


@flags.handler_help(description=l_("Bans the user from the chat."))
class BanUserHandler(BaseRestrictionHandler):
    bot_action_text: ClassVar[str | LazyProxy] = l_("I cannot ban myself.")
    self_action_text: ClassVar[str | LazyProxy] = l_("You cannot ban yourself.")
    admin_action_text: ClassVar[str | LazyProxy] = l_("I cannot ban an admin.")
    failed_action_text: ClassVar[str | LazyProxy] = l_(
        "Failed to ban the user. Make sure I have the right permissions."
    )
    actor_label: ClassVar[str | LazyProxy] = l_("Banned by")
    result_title: ClassVar[str | LazyProxy] = l_("User banned")
    event_type: ClassVar[LogEvent] = LogEvent.USER_BANNED
    restriction_action: ClassVar[RestrictionAction] = RestrictionAction.BAN
    check_federation_ban: ClassVar[bool] = True

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("ban"),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )


@flags.handler_help(description=l_("Temporarily bans the user from the chat."))
class TempBanUserHandler(BaseRestrictionHandler):
    bot_action_text: ClassVar[str | LazyProxy] = l_("I cannot ban myself.")
    self_action_text: ClassVar[str | LazyProxy] = l_("You cannot ban yourself.")
    admin_action_text: ClassVar[str | LazyProxy] = l_("I cannot ban an admin.")
    failed_action_text: ClassVar[str | LazyProxy] = l_(
        "Failed to ban the user. Make sure I have the right permissions."
    )
    actor_label: ClassVar[str | LazyProxy] = l_("Banned by")
    result_title: ClassVar[str | LazyProxy] = l_("User temporarily banned")
    event_type: ClassVar[LogEvent] = LogEvent.USER_BANNED
    restriction_action: ClassVar[RestrictionAction] = RestrictionAction.BAN
    with_duration: ClassVar[bool] = True
    check_federation_ban: ClassVar[bool] = True

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter("tban"),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )
