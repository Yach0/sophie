from contextlib import AsyncExitStack
from datetime import UTC, datetime

from aiogram.exceptions import TelegramAPIError

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.greetings import (
    WELCOMESECURITY_EXPIRE_DEFAULT_TIME,
    GreetingsModel,
)
from sophie_bot.db.models.ws_user import WSUserModel
from src.shared.utils.feature_flags import is_enabled
from src.shared.utils.logger import log
from src.telegram.metrics.welcome import track_captcha_failed
from src.telegram.modules.greetings.utils.delete_noise import delete_noise
from src.telegram.modules.restrictions.utils.restrictions import execute_restriction
from src.telegram.modules.welcomesecurity.utils_.pending_session import is_current_session
from src.telegram.modules.welcomesecurity.utils_.pending_user_lock import pending_user_lock
from src.telegram.services.application import ApplicationServices
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils.group_whitelist import is_user_group_whitelisted
from src.telegram.utils.group_whitelist_logging import log_group_whitelist_exemption


class KickUnpassedUsers:
    def __init__(self, services: ApplicationServices) -> None:
        self.services = services

    async def process_user(self, ws_user: WSUserModel) -> None:
        if ws_user.passed:
            log.debug("kick_unpassed_users: skipping ws_user, already passed", ws_user_tid=str(ws_user.id))
            return
        if not ws_user.id:
            log.error("kick_unpassed_users: skipping ws_user due to missing id", ws_user_tid=str(ws_user.id))
            return
        try:
            user = await ChatModel.get_by_iid(ws_user.user.ref.id)
            group = await ChatModel.get_by_iid(ws_user.group.ref.id)
        except AttributeError as error:
            log.warning(
                "kick_unpassed_users: skipping ws_user due to invalid link references",
                ws_user_tid=str(ws_user.id),
                error=str(error),
            )
            await ws_user.delete()
            return
        if user is None or group is None:
            log.warning(
                "kick_unpassed_users: skipping ws_user due to missing linked user/group",
                ws_user_tid=str(ws_user.id),
            )
            await ws_user.delete()
            return
        async with AsyncExitStack() as stack:
            try:
                await stack.enter_async_context(pending_user_lock(group.tid, user.tid, redis=self.services.redis))
            except TimeoutError as error:
                log.warning(
                    "kick_unpassed_users: skipping contended pending user",
                    ws_user_tid=str(ws_user.id),
                    user=user.tid,
                    group=group.tid,
                    error=str(error),
                )
                return
            current_ws_user = await WSUserModel.is_user(ws_user.user.ref.id, ws_user.group.ref.id)
            if current_ws_user is None or current_ws_user.passed:
                log.debug("kick_unpassed_users: skipping stale ws_user", ws_user_tid=str(ws_user.id))
                return
            if (
                current_ws_user.id != ws_user.id
                or current_ws_user.membership_id != ws_user.membership_id
                or current_ws_user.membership_join_message_id != ws_user.membership_join_message_id
                or current_ws_user.added_at != ws_user.added_at
            ):
                return
            await self._process_current_user(current_ws_user, user, group)

    async def _process_current_user(self, ws_user: WSUserModel, user: ChatModel, group: ChatModel) -> None:
        if not ws_user.id:
            log.error("kick_unpassed_users: skipping ws_user due to missing id", ws_user_tid=str(ws_user.id))
            return
        if not await is_current_session(ws_user):
            return
        if await is_user_group_whitelisted(group.tid, user.tid, redis=self.services.redis):
            await log_group_whitelist_exemption(group.tid, user.tid, "welcome_security_captcha_autokick")
            if not await is_current_session(ws_user):
                return
            result = await execute_restriction(
                self.services.bot,
                RestrictionAction.UNMUTE,
                group.tid,
                user.tid,
            )
            if result.applied:
                log.debug("kick_unpassed_users: removing exempt user from pending captcha", user=user.tid)
                await ws_user.delete()
            return
        if not await is_enabled("welcomecaptcha_autokick", chat_tid=group.tid, redis=self.services.redis):
            log.debug("kick_unpassed_users: skipped because auto-kick feature flag is disabled", group=group.tid)
            return

        log.debug("kick_unpassed_users: processing user", user=user.id, group=group.id)
        added_at = ws_user.added_at or ws_user.id.generation_time
        if added_at.tzinfo is None:
            added_at = added_at.replace(tzinfo=UTC)
        greetings = await GreetingsModel.get_by_chat_iid(group.iid)
        expiry = (
            greetings.welcome_security.expire
            if greetings.welcome_security and greetings.welcome_security.expire
            else WELCOMESECURITY_EXPIRE_DEFAULT_TIME
        )
        if datetime.now(UTC) - added_at <= expiry:
            log.debug("kick_unpassed_users: skipping ws_user, too young", ws_user_tid=str(ws_user.id))
            return
        if not ws_user.added_at:
            log.warning("kick_unpassed_users: skipping ws_user due to missing added_at", ws_user_tid=str(ws_user.id))
            await ws_user.delete()
            return

        if not await is_current_session(ws_user):
            return

        track_captcha_failed("timeout")
        action_succeeded = False
        if ws_user.is_join_request:
            try:
                # A request has no join/leave service message and is declined, never kicked.
                action_succeeded = await self.services.bot.decline_chat_join_request(
                    chat_id=group.tid, user_id=user.tid
                )
                log.info("kick_unpassed_users: declined join request", user=user.tid, group=group.tid)
            except TelegramAPIError as error:
                log.warning(
                    "kick_unpassed_users: failed to decline join request",
                    user=user.tid,
                    group=group.tid,
                    error=str(error),
                )
        else:
            result = await execute_restriction(self.services.bot, RestrictionAction.KICK, group.tid, user.tid)
            action_succeeded = result.applied
            if action_succeeded:
                log.info("kick_unpassed_users: kicked user", user=user.tid, group=group.tid)

        if action_succeeded and await is_current_session(ws_user, allow_departed=True):
            # Enforcement is finished even if cleanup fails. Do not kick again for a
            # missing/undeletable message or an unexpected cleanup API error.
            await ws_user.delete()
            for message_id in ws_user.cleanup_message_ids:
                await delete_noise(self.services.bot, group.tid, message_id)
            for message_id in ws_user.cleanup_ephemeral_message_ids:
                await delete_noise(self.services.bot, group.tid, message_id, receiver_user_tid=user.tid)

    async def handle(self) -> None:
        log.debug("kick_unpassed_users: starting")
        async for ws_user in WSUserModel.find({"passed": False}):  # skipcq: PYL-E1133
            await self.process_user(ws_user)
        log.debug("kick_unpassed_users: finished")
