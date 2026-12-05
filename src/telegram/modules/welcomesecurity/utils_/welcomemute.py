from datetime import timedelta

from aiogram import Bot
from redis.asyncio import Redis

from src.telegram.modules.restrictions.utils.restrictions import (
    execute_restriction,
)
from src.telegram.modules.welcomesecurity.utils_.db_time_convert import (
    convert_timedelta_or_str,
)
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils.group_whitelist import is_user_group_whitelisted
from src.telegram.utils.group_whitelist_logging import log_group_whitelist_exemption


async def on_welcomemute(
    group_id: int,
    user_id: int,
    on_time: str | timedelta,
    *,
    bot: Bot,
    redis: Redis,
) -> bool:
    if await is_user_group_whitelisted(group_id, user_id, redis=redis):
        await log_group_whitelist_exemption(group_id, user_id, "welcome_security_welcome_mute")
        return False
    return (
        await execute_restriction(
            bot,
            RestrictionAction.RESTRICT,
            group_id,
            user_id,
            until_date=convert_timedelta_or_str(on_time),
        )
    ).applied
