import html
from datetime import UTC, datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.dispatcher.event.handler import CallbackType
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import ChatJoinRequest, InlineKeyboardButton, InlineKeyboardMarkup, Message

from sophie_bot.constants import WELCOMESECURITY_JOIN_TIMEOUT_MINUTES
from sophie_bot.db.models import ChatModel, GreetingsModel, RulesModel, WSUserModel
from sophie_bot.utils.i18n import gettext as _
from src.shared.config import CONFIG
from src.shared.utils.feature_flags import is_enabled
from src.shared.utils.logger import log
from src.telegram.modules.antispam.service import AntispamService
from src.telegram.modules.greetings.default_welcome import get_default_join_request_message
from src.telegram.modules.notes.utils.send import send_saveable
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.modules.utils_.legacy_buttons import LEGACY_WELCOME_SECURITY_BUTTON_PREFIX, build_legacy_start_payload
from src.telegram.modules.utils_.telegram_exceptions import (
    CHANNELS_TOO_MUCH,
    CHAT_ADMIN_REQUIRED,
    HIDE_REQUESTER_MISSING,
    USER_ALREADY_PARTICIPANT,
    USER_CHANNELS_TOO_MUCH,
)
from src.telegram.modules.welcomesecurity.utils_.initiate_captcha import CaptchaDMBlockedError, initiate_captcha
from src.telegram.modules.welcomesecurity.utils_.on_new_user import ws_on_new_user
from src.telegram.modules.welcomesecurity.utils_.pending_session import is_current_session
from src.telegram.modules.welcomesecurity.utils_.pending_user_lock import pending_user_lock
from src.telegram.utils.group_whitelist import is_user_group_whitelisted
from src.telegram.utils.group_whitelist_logging import log_group_whitelist_exemption
from src.telegram.utils.handlers import SophieBaseHandler


async def send_dm_unblock_message(chat_tid: int, *, bot: Bot) -> Message:
    payload = build_legacy_start_payload(LEGACY_WELCOME_SECURITY_BUTTON_PREFIX, chat_tid)
    start_url = f"https://t.me/{CONFIG.username}?start={payload}"

    return await bot.send_message(
        chat_id=chat_tid,
        text=str(
            _(
                "I can't send the verification captcha because you've blocked Sophie in direct messages. "
                "Please unblock me, then open the DM below to continue."
            )
        ),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=_("Open DM with Sophie"), url=start_url)]]
        ),
    )


class ChatJoinRequestHandler(SophieBaseHandler[ChatJoinRequest]):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return ()

    @classmethod
    def register(cls, router):
        router.chat_join_request.register(cls, *cls.filters())

    async def handle(self) -> Any:
        if self.event.chat.type == ChatType.CHANNEL:
            return

        chat_tid = self.event.chat.id
        user_tid = self.event.from_user.id

        async def _approve_request() -> None:
            try:
                await common_try(self.event.approve())
            except TelegramBadRequest as err:
                if USER_ALREADY_PARTICIPANT in err.message:
                    return

                log.warning("Could not approve join request", err=err)

                if CHANNELS_TOO_MUCH in err.message or USER_CHANNELS_TOO_MUCH in err.message:
                    await self.event.decline()
                    return
                if CHAT_ADMIN_REQUIRED in err.message:
                    return
                if HIDE_REQUESTER_MISSING in err.message:
                    return
                raise

        # Admins bypass Welcome Security even when it is not enabled for regular users.
        if await is_user_admin(chat_tid, user_tid):
            # Approve immediately
            await _approve_request()
            return

        # Get chat model
        chat = await ChatModel.get_by_tid(chat_tid)
        if not chat:
            return

        protection = await AntispamService.for_chat(self.services, chat)
        if protection is not None and await protection.protect(self.event.from_user, request=self.event, joining=True):
            return

        # Get greetings model
        greetings = await GreetingsModel.get_by_chat_iid(chat.iid)

        # Check if join request is too old (bot was down/lagging)
        # If too old, skip captcha enforcement and approve immediately
        if self.event.date:
            time_diff = datetime.now(UTC) - self.event.date
            if time_diff > timedelta(minutes=WELCOMESECURITY_JOIN_TIMEOUT_MINUTES):
                await _approve_request()
                return

        # Check if welcomesecurity is enabled
        if not (greetings.welcome_security and greetings.welcome_security.enabled):
            # If welcome security is not enabled, don't auto-approve
            # Let admins handle the approval manually
            return

        if not await is_enabled("welcomecaptcha", chat_tid=chat.tid, redis=self.services.redis):
            await _approve_request()
            return

        # The group whitelist bypasses only active CAPTCHA enforcement. When Welcome
        # Security is disabled, join requests remain pending for manual approval above.
        if await is_user_group_whitelisted(chat_tid, user_tid, redis=self.services.redis):
            await log_group_whitelist_exemption(chat_tid, user_tid, "welcome_security_join_request_captcha")
            await _approve_request()
            return

        # Get user model
        user = await ChatModel.get_by_tid(user_tid)
        if not user:
            return

        # Mute the user (similar to ws_on_new_user)
        muted = await ws_on_new_user(user, chat, is_join_request=True, redis=self.services.redis)
        if not muted:
            await _approve_request()
            return
        async with pending_user_lock(chat.tid, user.tid, redis=self.services.redis):
            pending = await WSUserModel.is_user(user.iid, chat.iid)
            if (
                pending is None
                or pending.passed
                or not pending.is_join_request
                or not await is_current_session(pending)
            ):
                return
            await self.send_request_prompt(chat, user, greetings, pending)

    async def send_request_prompt(
        self, chat: ChatModel, user: ChatModel, greetings: GreetingsModel, pending: WSUserModel
    ) -> None:
        chat_tid = chat.tid
        sent_messages: list[Message] = []
        join_request_saveable = greetings.join_request_message or get_default_join_request_message()
        rules = await RulesModel.get_rules(chat.iid)

        chat_title = getattr(chat, "first_name_or_title", None) or getattr(chat, "title", None) or str(chat.tid)
        chat_nick = getattr(chat, "username", None) or chat_title
        additional_fillings = {
            "rules": rules.text or "" if rules else _("No chat rules, have fun!"),
            "chatid": str(chat.tid),
            "chatname": html.escape(str(chat_title), quote=False),
            "chatnick": html.escape(str(chat_nick), quote=False),
        }

        join_request_message_key = f"join_request_message:{chat.iid}:{user.iid}"
        try:
            await initiate_captcha(
                user,
                chat,
                is_join_request=True,
                bot=self.services.bot,
                dispatcher=self.data["dispatcher"],
            )
            sent_message = await send_saveable(
                None,
                chat_tid,
                join_request_saveable,
                additional_fillings=additional_fillings,
                user=self.event.from_user,
                owner_chat_tid=chat_tid,
                bot=self.services.bot,
                collect_sent=sent_messages,
            )
        except CaptchaDMBlockedError:
            sent_message = await send_dm_unblock_message(chat_tid, bot=self.services.bot)
            sent_messages.append(sent_message)
        finally:
            await pending.remember_cleanup_messages([message.message_id for message in sent_messages], [])

        if greetings.clean_welcome and greetings.clean_welcome.enabled and greetings.clean_welcome.last_msg:
            await common_try(
                self.services.bot.delete_message(chat_id=chat_tid, message_id=greetings.clean_welcome.last_msg)
            )

        if sent_message:
            await self.services.redis.set(
                f"chat_ws_message:{chat.iid}:{user.iid}",
                sent_message.message_id,
                ex=172800,
            )
            await self.services.redis.set(
                join_request_message_key,
                sent_message.message_id,
                ex=172800,
            )
