from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from stfu_tg import Template, UserLink

from sophie_bot.utils.i18n import gettext as _
from src.shared.utils.logger import log
from src.telegram.modules.communities.services import CommunityBanService, CommunityManageService
from src.telegram.modules.restrictions.utils.restrictions import (
    execute_restriction,
)
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils.group_whitelist import is_user_group_whitelisted
from src.telegram.utils.group_whitelist_logging import log_group_whitelist_exemption


class CommunityBanMiddleware(BaseMiddleware):
    """Enforce community bans on users who post in a community chat after being banned."""

    @staticmethod
    async def is_cbanned(message: Message, data: dict[str, Any]) -> bool:
        if message.sender_chat:
            return False
        if message.chat.type not in {"group", "supergroup"}:
            return False
        if not message.from_user:
            return False

        chat_db = data["context"].event_chat
        user_db = data["context"].actor
        if not chat_db or not user_db:
            return False
        if chat_db.community_tid is None:
            return False

        user_id = user_db.tid
        user_name = message.from_user.first_name
        chat_id = chat_db.tid

        community = await CommunityManageService.get_community_for_chat(chat_db, services=data["services"])
        if not community:
            return False

        if await is_user_group_whitelisted(chat_id, user_id, redis=data["services"].redis):
            await log_group_whitelist_exemption(chat_id, user_id, "community_ban_enforcement")
            return False
        if await is_user_admin(chat_db.iid, user_db.iid):
            return False

        ban = await CommunityBanService.is_user_banned(community.community_tid, user_id)
        if not ban:
            return False

        log.debug(f"Enforcing cban on {user_id} in {chat_id}")

        if not (
            await execute_restriction(
                data["services"].bot,
                RestrictionAction.BAN,
                chat_id,
                user_id,
            )
        ).applied:
            return True

        doc = Template(
            _("{user} is banned in this community."),
            user=UserLink(user_id, user_name),
        )
        if ban.reason:
            doc += Template(_("Reason: {text}"), text=ban.reason)

        await common_try(message.reply(str(doc)))

        # Record the chat where the ban was now applied.
        if chat_db.iid not in [banned_chat.to_ref().id for banned_chat in ban.banned_chats]:
            ban.banned_chats.append(chat_db)
            await ban.save()

        return True

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and await self.is_cbanned(event, data):
            return None

        return await handler(event, data)
