from __future__ import annotations

from typing import Any

from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import Message
from ass_tg.types import OptionalArg, TextArg

from sophie_bot.constants import TELEGRAM_ANONYMOUS_ADMIN_BOT_ID
from sophie_bot.db.models import ChatModel, Federation
from sophie_bot.db.models.federations_enums import FederationTaskType
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.args.users import SophieUserArg
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.ai.utils.ai_restriction_reasons import generate_restriction_reason
from src.telegram.modules.federations.exceptions import FederationBanValidationError
from src.telegram.modules.federations.handlers.base import FederationCommandHandler
from src.telegram.modules.federations.services import FederationBanService
from src.telegram.modules.federations.services.common import normalize_chat_iids
from src.telegram.modules.federations.services.permissions import FederationPermissionService
from src.telegram.modules.federations.services.propagation import schedule_ban_propagation
from src.telegram.modules.federations.utils.ban_docs import build_ban_reply_doc
from src.telegram.modules.restrictions.utils.logging import extract_offending_message_text
from src.telegram.modules.restrictions.utils.restrictions import (
    execute_restriction,
)
from src.telegram.modules.utils_.admin import resolve_anonymous_admin_candidates
from src.telegram.modules.utils_.anonymous_admin import normalize_admin_title
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.shared.actions import RestrictionAction
from src.telegram.utils import flags


@flags.handler_help(description=l_("Ban a user from the federation."))
class FederationBanHandler(FederationCommandHandler):
    """Handler for banning users from federations."""

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (CMDFilter("fban"),)

    @classmethod
    async def handler_args(cls, message: Message | None, data: dict) -> dict[str, Any]:
        """Define arguments for the fban command."""
        base_args = await super().handler_args(message, data)
        base_args.update(
            {
                "user": OptionalArg(SophieUserArg(l_("User"), allow_unknown_id=True)),
                "reason": OptionalArg(TextArg(l_("?Reason"))),
            }
        )
        return base_args

    async def handle_federation_command(self, federation: Federation) -> Any:
        """Ban user from federation."""
        if not self.event.from_user:
            await self.event.reply(_("This command can only be used by users."))
            return

        user: ChatModel | None = self.data.get("user")
        reason: str | None = self.data.get("reason")

        if not user:
            reply_message = self.event.reply_to_message
            reply_from_user = reply_message.from_user if reply_message else None
            if not reply_from_user:
                await self.event.reply(_("Please specify a user or reply to a user's message."))
                return
            user = await ChatModel.get_by_tid(reply_from_user.id)
            if not user:
                user = ChatModel.get_user_model(reply_from_user)

        user_tid = user.tid
        current_chat = self.connection.db_model

        resolved = await self._resolve_banner(current_chat)
        if resolved is None:
            return
        banner, banner_is_anonymous = resolved

        # Permission check
        if not await FederationPermissionService.can_ban_in_federation(federation, banner.tid):
            await self.event.reply(_("You don't have permission to ban users in this federation."))
            return

        original_message_text = extract_offending_message_text(self.event.reply_to_message)

        # Generate AI reason if none provided and replying to a message (federations don't include group rules)
        if not reason and self.event.reply_to_message:
            replied_text = original_message_text
            ai_reason = await generate_restriction_reason(
                self.connection.db_model,
                message_text=replied_text,
                include_rules=False,
                services=self.services,
            )
            if ai_reason:
                reason = ai_reason

        # Ban user (DB record - the FedBan middleware enforces the ban immediately,
        # before the scheduler proactively kicks the user from the federation's chats)
        try:
            ban = await FederationBanService.ban_user(
                federation,
                user_tid,
                banner.iid,
                reason,
                original_message_text,
                redis=self.services.redis,
            )
        except FederationBanValidationError as err:
            await self.event.reply(str(err))
            return

        # Is current chat part of the federation?
        federation_chat_iids = (
            normalize_chat_iids([chat.to_ref() for chat in federation.chats]) if federation.chats else []
        )
        chat_part_of_federation: bool = current_chat.iid in federation_chat_iids

        # Ban in the current chat right away so a spamming user is stopped on the spot,
        # before the scheduler propagates the ban across the rest of the federation.
        immediate_chat_banned = False
        if chat_part_of_federation:
            immediate_chat_banned = (
                await execute_restriction(
                    self.services.bot,
                    RestrictionAction.BAN,
                    self.event.chat.id,
                    user_tid,
                )
            ).applied
            if immediate_chat_banned:
                existing_chat_iids = set(normalize_chat_iids([chat.to_ref() for chat in ban.banned_chats]))
                if current_chat.iid not in existing_chat_iids:
                    ban.banned_chats.append(current_chat)
                    await ban.save()

        # Immediate (in-progress) response; the scheduler edits it with the final counts.
        # Detect silent mode from the parsed command name so it works with any command
        # prefix (e.g. /sfban, !sfban, .sfban) and an optional @mention.
        command_obj = self.data.get("command")
        silent = bool(command_obj and command_obj.command == "sfban")
        doc = build_ban_reply_doc(
            federation,
            user,
            self.event.from_user.id,
            self.event.from_user.first_name,
            reason,
            silent,
            propagating=True,
            immediate_chat_banned=immediate_chat_banned,
            banner_anonymous=banner_is_anonymous,
        )

        reply_msg = await common_try(
            self.event.reply(doc.to_html()),
            reply_not_found=lambda: self.event.answer(doc.to_html()),
        )

        if silent:
            messages_to_delete = [self.event.message_id]
            if self.event.reply_to_message:
                messages_to_delete.append(self.event.reply_to_message.message_id)
            self.services.deletions.schedule(self.event.chat.id, messages_to_delete)

        # Propagate the ban across the rest of the federation + subscriber chain in the scheduler.
        await schedule_ban_propagation(
            ban,
            banner,
            FederationTaskType.BAN,
            chat=current_chat,
            current_chat_iid=current_chat.iid if chat_part_of_federation else None,
            reply_chat_id=self.event.chat.id,
            reply_message_id=reply_msg.message_id if reply_msg else None,
            silent=silent,
            banner_anonymous=banner_is_anonymous,
        )

    async def _resolve_banner(self, current_chat: ChatModel) -> tuple[ChatModel, bool] | None:
        """Resolve the real user behind the command as the banner.

        Returns ``(banner, banner_is_anonymous)``, or ``None`` when the banner could not
        be resolved (a user-facing reply has already been sent in that case).

        For an anonymous admin (Telegram's anonymous-admin bot as sender, with the
        group as ``sender_chat``), resolve the real admin behind the custom author
        signature for the federation permission check and fed log.
        """
        from_user = self.event.from_user
        assert from_user is not None  # guarded by the caller

        is_anonymous_sender = (
            from_user.id == TELEGRAM_ANONYMOUS_ADMIN_BOT_ID
            and self.event.sender_chat is not None
            and self.event.sender_chat.id == current_chat.tid
        )
        if is_anonymous_sender:
            return await self._resolve_anonymous_banner(current_chat)

        banner = await ChatModel.get_by_tid(from_user.id)
        if not banner:
            await self.event.reply(_("Could not resolve the command user. Please try again."))
            return None
        return banner, False

    async def _resolve_anonymous_banner(self, current_chat: ChatModel) -> tuple[ChatModel, bool] | None:
        title = normalize_admin_title(self.event.author_signature)
        if not title:
            await self.event.reply(_("Anonymous admin must have a custom admin title to use this command."))
            return None

        candidates = await resolve_anonymous_admin_candidates(current_chat.iid, title)
        if not candidates:
            await self.event.reply(
                _("Could not resolve this anonymous admin title. Refresh admin cache or use a unique title.")
            )
            return None
        if len(candidates) > 1:
            await self.event.reply(
                _("Multiple anonymous admins share this title. Use a unique title to run this command.")
            )
            return None

        banner = await candidates[0].user.fetch()
        if not isinstance(banner, ChatModel):
            await self.event.reply(_("Could not resolve the command user. Please try again."))
            return None
        return banner, True


@flags.handler_help(description=l_("Ban a user from the federation. Deletes related messages after 10 seconds."))
class SilentFederationBanHandler(FederationBanHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (CMDFilter("sfban"),)
