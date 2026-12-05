from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import Message
from ass_tg.types import OptionalArg

from sophie_bot.db.models import ChatModel
from sophie_bot.db.models.communities import CommunityTask
from sophie_bot.db.models.communities_enums import CommunityTaskType
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.args.users import SophieUserArg
from src.telegram.filters.admin_rights import BotHasPermissions, UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.communities.services import CommunityBanService, CommunityManageService
from src.telegram.modules.communities.utils.ban_docs import build_unban_reply_doc
from src.telegram.modules.federations.services.common import normalize_chat_iids
from src.telegram.modules.restrictions.utils.restrictions import (
    execute_restriction,
)
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


@flags.handler_help(description=l_("Unban a user from the whole community."))
class CommunityUnbanHandler(SophieMessageHandler):
    """Unban a user across every chat of the current chat's community."""

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter(("uncban", "cunban")),
            UserRestricting(can_restrict_members=True),
            BotHasPermissions(can_restrict_members=True),
        )

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, Any]:
        return {
            "user": OptionalArg(SophieUserArg(l_("User"), allow_unknown_id=True)),
        }

    async def handle(self) -> Any:
        if not self.event.from_user:
            await self.event.reply(_("This command can only be used by users."))
            return

        current_chat = self.connection.db_model
        community = await CommunityManageService.get_community_for_chat(current_chat, services=self.services)
        if not community:
            await self.event.reply(_("This chat is not part of a community."))
            return

        user: ChatModel | None = self.data.get("user")
        if not user:
            reply_message = self.event.reply_to_message
            reply_from_user = reply_message.from_user if reply_message else None
            if not reply_from_user:
                await self.event.reply(_("Please specify a user or reply to a user's message."))
                return
            user = await ChatModel.get_by_tid(reply_from_user.id) or ChatModel.get_user_model(reply_from_user)

        banner = await ChatModel.get_by_tid(self.event.from_user.id)
        if not banner:
            await self.event.reply(_("Could not resolve the command user. Please try again."))
            return

        existing_ban = await CommunityBanService.is_user_banned(community.community_tid, user.tid)
        if not existing_ban:
            await self.event.reply(_("This user is not banned in this community."))
            return

        # Snapshot the chats the user was actually banned in before the record is removed.
        unban_chat_iids = (
            normalize_chat_iids([chat.to_ref() for chat in existing_ban.banned_chats])
            if existing_ban.banned_chats
            else []
        )

        await CommunityBanService.unban_user(community.community_tid, user.tid)

        # Unban in the current chat right away; the scheduler propagates to the rest.
        immediate_chat_unbanned = (
            await execute_restriction(
                self.services.bot,
                RestrictionAction.UNBAN,
                self.event.chat.id,
                user.tid,
            )
        ).applied

        doc = build_unban_reply_doc(
            community,
            user,
            self.event.from_user.id,
            self.event.from_user.first_name,
            propagating=True,
            immediate_chat_unbanned=immediate_chat_unbanned,
        )
        reply_msg = await common_try(
            self.event.reply(doc.to_html()),
            reply_not_found=lambda: self.event.answer(doc.to_html()),
        )

        await CommunityTask(
            community_tid=community.community_tid,
            task_type=CommunityTaskType.UNBAN,
            target_user_id=user.tid,
            user=banner.iid,
            chat=current_chat.iid,
            current_chat_iid=current_chat.iid,
            reply_chat_id=self.event.chat.id,
            reply_message_id=reply_msg.message_id if reply_msg else None,
            unban_chat_iids=unban_chat_iids,
            created_at=datetime.now(UTC),
        ).insert()
