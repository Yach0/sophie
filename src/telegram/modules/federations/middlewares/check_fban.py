import html
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from stfu_tg import Template, UserLink

from sophie_bot.utils.i18n import gettext as _
from src.shared.utils.logger import log
from src.telegram.modules.federations.services import FederationBanService, FederationManageService
from src.telegram.modules.federations.services.common import normalize_chat_iids
from src.telegram.modules.restrictions.utils.restrictions import (
    execute_restriction,
)
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils.group_whitelist import is_user_group_whitelisted
from src.telegram.utils.group_whitelist_logging import log_group_whitelist_exemption


class FedBanMiddleware(BaseMiddleware):
    @staticmethod
    async def is_fbanned(message: Message, data: dict[str, Any]) -> bool:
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

        user_id = user_db.tid
        user_name = message.from_user.first_name
        chat_id = chat_db.tid

        log.debug(f"Enforcing fban check on {user_id} in {chat_id}")

        # Get federation for this chat
        federation = await FederationManageService.get_federation_for_chat(chat_db.iid, redis=data["services"].redis)
        if not federation:
            return False

        if await is_user_group_whitelisted(chat_id, user_id, redis=data["services"].redis):
            await log_group_whitelist_exemption(chat_id, user_id, "federation_ban_enforcement")
            return False
        if await is_user_admin(chat_db.iid, user_db.iid):
            return False

        # Check if user is banned in this federation or subscription chain
        ban_info = await FederationBanService.is_user_banned_in_chain(
            federation.fed_id,
            user_id,
            redis=data["services"].redis,
        )
        if not ban_info:
            return False

        ban, banning_fed = ban_info

        # Determine which federation actually banned the user
        if banning_fed.fed_id == federation.fed_id:
            # Banned in this federation
            doc = Template(
                _("{user} has been banned in the current federation <b>{fed_name}</b>."),
                user=UserLink(user_id, user_name),
                fed_name=html.escape(federation.fed_name, False),
            )
        else:
            # Banned in a subscribed federation
            doc = Template(
                _("Banned via subscribed federation <b>{fed_name}</b>."),
                user=UserLink(user_id, user_name),
                fed_name=html.escape(banning_fed.fed_name, False),
            )

        if ban.reason:
            doc += Template(_("Reason: {text}"), text=ban.reason)

        if not (
            await execute_restriction(
                data["services"].bot,
                RestrictionAction.BAN,
                chat_id,
                user_id,
            )
        ).applied:
            return True

        await common_try(message.reply(str(doc)))

        # Update banned_chats list
        if not ban.banned_chats:
            ban.banned_chats = []
        if chat_db.iid not in normalize_chat_iids([banned_chat.to_ref() for banned_chat in ban.banned_chats]):
            ban.banned_chats.append(chat_db)
            await ban.save()

        return True

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and await self.is_fbanned(event, data):
            return None

        return await handler(event, data)
