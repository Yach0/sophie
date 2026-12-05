from __future__ import annotations

from typing import Any

from aiogram.types import CallbackQuery, Message
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.messages import UserContent
from stfu_tg import Italic, Section
from stfu_tg.doc import Doc, Element

from sophie_bot.constants import AI_EMOJI
from sophie_bot.db.models import ChatModel
from sophie_bot.utils.ai_features import AI_FEATURE_FILTER
from sophie_bot.utils.exception import SophieException
from sophie_bot.utils.feature_flags import is_enabled
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.middlewares.connections import ChatConnection
from src.telegram.modules.ai.filters.quota import AIQuotaFilter
from src.telegram.modules.ai.utils.ai_chat_models import get_chat_default_model_plan
from src.telegram.modules.ai.utils.ai_chatbot_reply import (
    _build_fitting_reply_doc,
    _send_chatbot_ai_failure_reply,
)
from src.telegram.modules.ai.utils.ai_errors import AIErrorContext, AIRequestFailed, ai_error_boundary
from src.telegram.modules.ai.utils.ai_run import AIRequestOptions, run_ai_stream, run_ai_text
from src.telegram.modules.ai.utils.ai_usage_service import charge_ai_usage
from src.telegram.modules.ai.utils.cache_messages import (
    build_cached_ai_reply,
    get_cached_messages,
    get_context_epoch_key,
    store_cached_message,
)
from src.telegram.modules.ai.utils.chatbot_response import build_chatbot_header, model_display_name, truncate_output
from src.telegram.modules.ai.utils.delivery.ai_send import send_ai_rich_message
from src.telegram.modules.ai.utils.delivery.chatbot_streaming import build_message_streamer, chatbot_streaming_session
from src.telegram.modules.ai.utils.media.transform_animation import ANIMATION_INSTRUCTION
from src.telegram.modules.ai.utils.modern_context import (
    BackgroundMediaBudget,
    ModernContext,
    build_cached_message_parts,
    build_message_prompt,
    render_messages_for_prompt,
)
from src.telegram.modules.utils_.action_config_wizard import (
    ActionSetupTryAgainException,
    ActionWizardSetting,
    ActionWizardSpec,
)
from src.telegram.services.application import ApplicationServices
from src.telegram.shared.actions import ActionDefinition, ModernActionABC, mark_action_completed

FILTER_REPLY_CONTEXT_LIMIT = 35
FILTER_REPLY_MEDIA_LIMIT = 4


async def _build_filter_reply_prompt(message: Message, *, services: ApplicationServices) -> list[UserContent]:
    chat_tid = message.chat.id
    reply_id = message.reply_to_message.message_id if message.reply_to_message else None
    rows = [
        row
        for row in await get_cached_messages(chat_tid, limit=FILTER_REPLY_CONTEXT_LIMIT, redis=services.redis)
        if (row.message_thread_id or 0) == (message.message_thread_id or 0)
        and row.message_id < message.message_id
        and row.message_id != reply_id
    ]
    references, _message_ids = await ModernContext.private_batch(rows, services=services)
    prompt: list[UserContent] = []
    if references:
        prompt.append(f"<recent_chat>\n{render_messages_for_prompt(references)}\n</recent_chat>")

    media_rows = [(row, reference) for row, reference in zip(rows, references, strict=True) if row.media]
    budget = BackgroundMediaBudget()
    for row, reference in media_rows[-FILTER_REPLY_MEDIA_LIMIT:]:
        assert row.media is not None
        parts = await build_cached_message_parts(
            row.media.as_message(row, chat_tid),
            f"Attachment for reference message {reference.message_id}:",
            bot=services.bot,
            redis=services.redis,
            budget=budget,
        )
        if len(parts) > 1:
            prompt.extend(parts)

    prompt.append("Current request (after any directly replied-to message):")
    prompt.extend(await build_message_prompt(message, services=services))
    return prompt


class AIReplyActionDataModel(BaseModel):
    prompt: str


async def set_reply_text(event: Message | CallbackQuery, _data: dict[str, Any]) -> AIReplyActionDataModel:
    if isinstance(event, CallbackQuery):
        raise TypeError("This handlers setup_confirm can only be used with messages")

    prompt = event.text

    if not prompt:
        raise ActionSetupTryAgainException(_("Please enter AI prompt"))

    return AIReplyActionDataModel(prompt=prompt)


async def reply_action_setup_message(_event: Message | CallbackQuery, _data: dict[str, Any]) -> Element:
    return Doc(
        _("Please send me the AI instruction to proceed!"),
        _("The AI will try to remember the chat context and will respond accordingly!"),
        _("For example, you can combine it with the warn filter: 'Tell the user how bad it is to speak profanity'"),
    )


def build_action_wizard_specs() -> dict[str, ActionWizardSpec]:
    setting = ActionWizardSetting(
        title=l_("Reply to message"),
        setup_message=reply_action_setup_message,
        setup_confirm=set_reply_text,
    )
    return {
        AI_REPLY_ACTION.name: ActionWizardSpec(
            interactive_setup=setting,
            settings=lambda _data: {
                "reply_text": ActionWizardSetting(
                    title=l_("Change AI prompt"),
                    icon=AI_EMOJI,
                    setup_message=reply_action_setup_message,
                    setup_confirm=set_reply_text,
                )
            },
        )
    }


AI_REPLY_ACTION = ActionDefinition[AIReplyActionDataModel](
    name="ai_text",
    icon=AI_EMOJI,
    title=l_("AI Response"),
    data_object=AIReplyActionDataModel,
    allow_warns=True,
    has_interactive_setup=True,
)


class AIReplyAction(ModernActionABC[AIReplyActionDataModel]):
    definition = AI_REPLY_ACTION

    @staticmethod
    def description(data: AIReplyActionDataModel) -> Element | str:
        return Section(Italic(data.prompt), title=_("Send an AI Respond with prompt"), title_underline=False)

    @ai_error_boundary(AIErrorContext(operation="response", origin="automatic"))
    async def handle(
        self, message: Message, data: dict[str, Any], filter_data: AIReplyActionDataModel
    ) -> Message | None:
        connection: ChatConnection = data["context"].connection

        if not (chat_db := await ChatModel.get_by_tid(connection.tid)):
            raise SophieException("Chat not found in database")

        if not (
            (message.text or message.caption)
            and await AIQuotaFilter(AI_FEATURE_FILTER).__call__(
                message,
                data["context"],
                data["services"],
            )
        ):
            return None

        services: ApplicationServices = data["services"]
        epoch_key = get_context_epoch_key(message.chat.id)
        context_epoch = int(await services.redis.get(epoch_key) or 0)
        prompt = await _build_filter_reply_prompt(message, services=services)
        model_plan = await get_chat_default_model_plan(
            connection.db_model.iid,
            chat_tid=connection.db_model.tid,
            redis=services.redis,
        )

        strip_alien_html_tags = await is_enabled(
            "ai_chatbot_strip_alien_html_tags", chat_tid=message.chat.id, redis=services.redis
        )
        message_streamer = await build_message_streamer(
            message, False, redis=services.redis, strip_alien_html_tags=strip_alien_html_tags
        )
        async with chatbot_streaming_session(message_streamer):
            agent = Agent(
                model_plan.primary,
                name="filter:ai_response",
                output_type=str,
                system_prompt=(
                    filter_data.prompt,
                    ANIMATION_INSTRUCTION,
                    "Use recent chat messages and attachments as reference only. Respond to the current request.",
                ),
            )
            request_options = AIRequestOptions(user_tracking_id=chat_db.iid)
            try:
                if message_streamer:
                    result = await run_ai_stream(
                        agent,
                        user_prompt=prompt,
                        request_options=request_options,
                        model_plan=model_plan,
                        on_text_stream=message_streamer.stream,
                        on_reasoning_stream=message_streamer.stream_reasoning,
                        on_retry=message_streamer.update_retrying,
                    )
                else:
                    result = await run_ai_text(
                        agent,
                        user_prompt=prompt,
                        request_options=request_options,
                        model_plan=model_plan,
                    )
            except AIRequestFailed as error:
                return await _send_chatbot_ai_failure_reply(message, message_streamer, error)

            if result.usage and result.usage.total_tokens:
                await charge_ai_usage(
                    chat_db.iid,
                    AI_FEATURE_FILTER,
                    result.served_model or model_plan.primary,
                    result.usage,
                    redis=data["services"].redis,
                )

            model = result.served_model or model_plan.primary
            show_model_name = await is_enabled(
                "ai_chatbot_show_model_name", chat_tid=message.chat.id, redis=services.redis
            )
            header = await build_chatbot_header(
                connection.db_model.iid,
                model_label=model_display_name(model) if show_model_name else None,
                redis=services.redis,
            )
            output_text = truncate_output(header, str(result.output))
            doc, fitted_output_text = await _build_fitting_reply_doc(
                header,
                output_text,
                model,
                result,
                False,
                chat_tid=message.chat.id,
                services=services,
                strip_alien_html_tags=strip_alien_html_tags,
            )
            if message_streamer:
                final_message = await message_streamer.send_final(doc)
            else:
                final_message = await send_ai_rich_message(message, doc)
            if isinstance(final_message, Message):
                mark_action_completed(data)
            await store_cached_message(
                build_cached_ai_reply(message, final_message, fitted_output_text),
                message.chat.id,
                redis=services.redis,
                expected_epoch=context_epoch,
            )
            return final_message
