from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters.command import CommandException
from aiogram.fsm.context import FSMContext
from aiogram.types import Chat, Message, TelegramObject, User
from beanie import PydanticObjectId
from stfu_tg import Doc

from sophie_bot.config import CONFIG
from sophie_bot.constants import FILTERS_MAX_TRIGGERS, FILTERS_SILENT_MODE_DELETE_DELAY_SECONDS
from sophie_bot.db.models import FiltersModel
from sophie_bot.utils.exception import SophieException
from sophie_bot.utils.feature_flags import is_enabled
from sophie_bot.utils.logger import log
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.ai.utils.ai_header import build_ai_message_doc
from src.telegram.modules.ai.utils.delivery.ai_send import send_ai_rich_message
from src.telegram.modules.filters.utils_.handle_action import (
    get_effective_filter_actions,
    handle_effective_filter_action,
)
from src.telegram.modules.filters.utils_.match_handler import match_filter_handler
from src.telegram.modules.filters.utils_.stats import record_filter_action
from src.telegram.modules.help.utils.extract_info import get_all_cmds_raw
from src.telegram.modules.utils_.admin import is_user_admin
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.modules.utils_.wizard import WizardFSM
from src.telegram.services.application import ApplicationServices
from src.telegram.shared.actions import ActionResult
from src.telegram.utils.telegram import is_bot_authored_message


class EnforceFiltersMiddleware(BaseMiddleware):
    @staticmethod
    def _get_all_cmds(
        services: ApplicationServices,
    ) -> tuple[str, ...]:
        return get_all_cmds_raw(services.modules.help_modules)

    async def _is_to_drop(
        self,
        message: Message,
        state: FSMContext | None,
        *,
        services: ApplicationServices,
    ) -> bool:
        sender: User | Chat | None = message.sender_chat or message.from_user

        if is_bot_authored_message(message):
            log.debug("EnforceFiltersMiddleware: bot-authored message, dropping...")
            return True

        if not sender:
            log.debug("EnforceFiltersMiddleware: no sender, dropping...")
            return True

        if message.chat.type not in {"group", "supergroup"}:
            log.debug("EnforceFiltersMiddleware: not a group, dropping...")
            return True

        if state and WizardFSM.__name__ in (await state.get_state() or ""):
            log.debug("EnforceFiltersMiddleware: wizard input state, dropping...")
            return True

        # Outer middlewares run before filters, so parse and validate the command here.
        text = message.text
        chat_id = message.chat.id
        if text and len(text) > 3 and any(text.startswith(prefix) for prefix in CONFIG.commands_prefix):
            command_filter = CMDFilter(self._get_all_cmds(services), ignore_mention=False)
            try:
                await command_filter.parse_command(text, services.bot)
            except CommandException:
                return False

            if await is_user_admin(chat_id, sender.id):
                log.debug("EnforceFiltersMiddleware: admin and command, dropping...")
                return True

        return False

    @staticmethod
    async def _handle_filter_actions(
        filter_item: FiltersModel, triggered_actions: list[str], message: Message, data: dict[str, Any]
    ) -> tuple[list[str], list[ActionResult]]:
        log.debug("EnforceFiltersMiddleware: handling filter actions...")

        triggered: list[str] = []
        messages = []

        # Inject filter ID into data for logging purposes
        data["filter_id"] = str(filter_item.id)

        for action in get_effective_filter_actions(filter_item):
            if action.name in triggered_actions:
                log.debug("EnforceFiltersMiddleware: already triggered action, dropping...")
                continue

            log.debug("EnforceFiltersMiddleware: handling action", action=action.name)

            action_message = await handle_effective_filter_action(message, action, data, filter_item)
            if action_message:
                messages.append(action_message)
            triggered.append(action.name)

        return triggered, messages

    @staticmethod
    async def _handle_action_messages(
        message: Message,
        messages: list[ActionResult],
        *,
        services: ApplicationServices,
        ai_matched: bool = False,
        pending_enforcements: list[tuple[PydanticObjectId, FiltersModel]] | None = None,
    ) -> list[int]:
        """Sends the aggregated filter text and returns the IDs of every message the bot produced.

        Actions that deliver their own message(s) (notes/replies carrying buttons or files, rules)
        return them instead of text, so they only contribute their IDs and stay out of the doc.
        """
        sent_message_ids: list[int] = []
        header = "🔋" if ai_matched else None

        body = Doc()

        for msg in messages:
            if isinstance(msg, Message):
                sent_message_ids.append(msg.message_id)
                continue

            if isinstance(msg, list) and all(isinstance(item, Message) for item in msg):
                sent_message_ids.extend(item.message_id for item in msg)
                continue

            body += " "
            body += msg

        if not body:
            return sent_message_ids

        doc = build_ai_message_doc(header, body)

        async def send_message() -> Message:
            return await services.bot.send_message(chat_id=message.chat.id, text=doc.to_html())

        if ai_matched:
            reply = await common_try(send_ai_rich_message(message, doc), reply_not_found=send_message)
        else:
            reply = await common_try(message.reply(doc.to_html()), reply_not_found=send_message)
        if isinstance(reply, Message):
            sent_message_ids.append(reply.message_id)
            for chat_iid, filter_item in pending_enforcements or []:
                await record_filter_action(chat_iid, filter_item, redis=services.redis)

        return sent_message_ids

    async def _process_filter(
        self, message: Message, data: dict[str, Any], matched_filter: FiltersModel, triggered_groups=None
    ) -> tuple[list[str], list[ActionResult]]:
        if triggered_groups is None:
            triggered_groups = []
        if get_effective_filter_actions(matched_filter):
            return await self._handle_filter_actions(matched_filter, triggered_groups, message, data)
        raise SophieException("EnforceFiltersMiddleware: no actions found")

    async def _process_filters(self, message: Message, data: dict[str, Any]):
        chat_db = data["context"].event_chat
        if chat_db is None:
            log.debug("EnforceFiltersMiddleware: chat_db is None, skipping...")
            return

        all_filters = await FiltersModel.get_filters(chat_db.iid)
        if not all_filters:
            return

        matched_filters: list[FiltersModel] = []
        user_in_group = data["context"].user_in_group
        ai_filters: list[FiltersModel] = []
        for filter_item in all_filters:
            if not get_effective_filter_actions(filter_item):
                log.debug("Skipping filter without actions", filter_id=str(filter_item.id), chat_iid=str(chat_db.iid))
                continue
            if filter_item.handler.startswith("ai:"):
                ai_filters.append(filter_item)
                continue

            matched = await match_filter_handler(
                message,
                filter_item.handler,
                user_in_group=user_in_group,
                enable_lock_types=filter_item.effective_version >= 2,
                chat_iid=chat_db.iid,
                services=data["services"],
            )
            if matched:
                matched_filters.append(filter_item)

        if not matched_filters and ai_filters:
            matched = await match_filter_handler(
                message,
                ai_filters[0].handler,
                user_in_group=user_in_group,
                enable_lock_types=ai_filters[0].effective_version >= 2,
                chat_iid=chat_db.iid,
                services=data["services"],
            )
            if matched:
                matched_filters.append(ai_filters[0])
            if len(ai_filters) > 1:
                log.debug("EnforceFiltersMiddleware: skipping extra AI filters for this message")

        data["filter_stats_pending"] = []
        all_messages = []
        triggered_groups: list[str] = []  # Handled action groups, to stop same actions from repeating
        silent = False

        for idx, matched_filter in enumerate(matched_filters):
            if idx >= FILTERS_MAX_TRIGGERS:
                log.debug("EnforceFiltersMiddleware: triggered maximum number of filters, dropping...")
                break

            actions, messages = await self._process_filter(
                message, data, matched_filter, triggered_groups=triggered_groups
            )
            all_messages.extend(messages)
            triggered_groups.extend(action for action in actions if action)
            silent = silent or matched_filter.silent

        sent_message_ids: list[int] = []
        if all_messages:
            ai_matched = any(matched.handler.startswith("ai:") for matched in matched_filters)
            sent_message_ids = await self._handle_action_messages(
                message,
                all_messages,
                services=data["services"],
                ai_matched=ai_matched,
                pending_enforcements=data["filter_stats_pending"],
            )
            data["ai_filter_handled"] = ai_matched

        # A single reply aggregates every triggered filter, so one silent filter makes the whole exchange silent
        if silent and await is_enabled(
            "filters_silent_mode",
            chat_tid=message.chat.id,
            redis=data["services"].redis,
        ):
            data["services"].deletions.schedule(
                message.chat.id,
                [message.message_id, *sent_message_ids],
                delay_seconds=FILTERS_SILENT_MODE_DELETE_DELAY_SECONDS,
            )

        # If filter triggered - skip other handlers
        if matched_filters:
            raise SkipHandler

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        log.debug("EnforceFiltersMiddleware: checking filters...")

        if not isinstance(event, Message):
            raise SophieException("EnforceFiltersMiddleware: not a message")

        if await self._is_to_drop(
            event,
            data.get("state"),
            services=data["services"],
        ):
            log.debug("EnforceFiltersMiddleware: dropping...")
            return await handler(event, data)

        if not await is_enabled(
            "filters",
            chat_tid=event.chat.id,
            redis=data["services"].redis,
        ):
            log.debug("EnforceFiltersMiddleware: filters feature disabled globally, skipping...")
            return await handler(event, data)

        await self._process_filters(event, data)

        return await handler(event, data)
