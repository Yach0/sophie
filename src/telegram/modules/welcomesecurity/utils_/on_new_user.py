import asyncio
from collections.abc import Sequence

from aiogram import Bot
from redis.asyncio import Redis

from sophie_bot.db.models import ChatModel, WSUserModel
from src.telegram.modules.restrictions.utils.restrictions import (
    execute_restriction,
)
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.welcomesecurity.utils_.pending_session import is_current_session
from src.telegram.modules.welcomesecurity.utils_.pending_user_lock import pending_user_lock
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils.group_whitelist import is_user_group_whitelisted
from src.telegram.utils.group_whitelist_logging import log_group_whitelist_exemption


async def _initialize_pending_user(
    new_user: ChatModel,
    chat: ChatModel,
    is_join_request: bool = False,
    *,
    redis: Redis,
    owned_join_message_id: int | None = None,
) -> bool:
    """
    Function initializes welcomesecurity process internally.
    Returns whenever the user was muted.
    """

    if new_user.is_bot:
        return False

    if await is_user_group_whitelisted(chat.tid, new_user.tid, redis=redis):
        await log_group_whitelist_exemption(chat.tid, new_user.tid, "welcome_security_captcha")
        return False

    if await is_user_admin(chat=chat.tid, user=new_user.tid):
        return False

    # Add user to the welcomesecurity database
    ws_user_db = await WSUserModel.ensure_user(new_user, chat, is_join_request)
    # Record exclusive join ownership before the initial mute can fail. A
    # membership boundary alone does not prove that a join was a singleton.
    if (
        not ws_user_db.passed
        and owned_join_message_id is not None
        and ws_user_db.membership_join_message_id == owned_join_message_id
        and await is_current_session(ws_user_db)
    ):
        await ws_user_db.remember_cleanup_messages([owned_join_message_id], [])
    # False when the user already passed verification in this chat
    return not ws_user_db.passed


async def ws_on_new_user(
    new_user: ChatModel,
    chat: ChatModel,
    is_join_request: bool = False,
    *,
    redis: Redis,
) -> bool:
    async with pending_user_lock(chat.tid, new_user.tid, redis=redis):
        return await _initialize_pending_user(new_user, chat, is_join_request, redis=redis)


async def ws_on_new_user_mute(
    new_user: ChatModel,
    chat: ChatModel,
    *,
    bot: Bot,
    redis: Redis,
    owned_join_message_id: int | None = None,
) -> bool:
    async with pending_user_lock(chat.tid, new_user.tid, redis=redis):
        if not await _initialize_pending_user(new_user, chat, redis=redis, owned_join_message_id=owned_join_message_id):
            return False
        return (
            await execute_restriction(
                bot,
                RestrictionAction.MUTE,
                chat.tid,
                new_user.tid,
            )
        ).applied


async def ws_on_new_users_mute(
    new_users: Sequence[ChatModel],
    chat: ChatModel,
    *,
    bot: Bot,
    redis: Redis,
    owned_join_message_id: int | None = None,
) -> list[bool]:
    return await asyncio.gather(
        *(
            ws_on_new_user_mute(new_user, chat, bot=bot, redis=redis, owned_join_message_id=owned_join_message_id)
            for new_user in new_users
        )
    )
