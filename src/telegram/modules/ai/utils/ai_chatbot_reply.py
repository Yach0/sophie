from __future__ import annotations

from collections.abc import Sequence
from contextlib import AsyncExitStack
from secrets import token_urlsafe
from typing import Any

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from pydantic_ai.models import Model
from redis.exceptions import RedisError
from sentry_sdk.ai import set_conversation_id
from stfu_tg import Doc
from stfu_tg.doc import Element

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose
from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.i18n import gettext as _
from src.shared.config import CONFIG
from src.shared.utils.feature_flags import is_enabled
from src.shared.utils.logger import log
from src.telegram.metrics import track_ai_conversation
from src.telegram.middlewares.connections import ChatConnection
from src.telegram.modules.ai.callbacks import AIMemoryEditCallback
from src.telegram.modules.ai.utils.ai_chat_models import get_chat_default_model_plan, resolve_chat_service_tier
from src.telegram.modules.ai.utils.ai_errors import (
    AIErrorContext,
    AIRequestFailed,
    ai_error_boundary,
    ai_request_failed_message,
    is_silent_ai_error,
)
from src.telegram.modules.ai.utils.ai_mode import get_capabilities
from src.telegram.modules.ai.utils.ai_retry_status import ai_retry_status
from src.telegram.modules.ai.utils.ai_run import AIAgentResult
from src.telegram.modules.ai.utils.ai_tool import AITool
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.cache_messages import build_cached_ai_reply, get_context_epoch_key
from src.telegram.modules.ai.utils.chatbot_agent import (
    ChatbotRunCallbacks,
    ChatbotRunRequest,
    run_chatbot,
)
from src.telegram.modules.ai.utils.chatbot_context import prepare_chatbot_history
from src.telegram.modules.ai.utils.chatbot_debug import build_chatbot_debug_file
from src.telegram.modules.ai.utils.chatbot_response import (
    TELEGRAM_MESSAGE_SAFE_LIMIT,
    build_chatbot_header,
    build_reply_doc,
    model_display_name,
    resolve_reply_mention_index,
    select_mention_policy,
    truncate_output,
    used_tool_labels,
)
from src.telegram.modules.ai.utils.delivery.ai_send import editable_reply_markup, send_ai_rich_message
from src.telegram.modules.ai.utils.delivery.chatbot_streaming import (
    ChatbotMessageStreamer,
    build_message_streamer,
    chatbot_streaming_session,
)
from src.telegram.modules.ai.utils.delivery.mermaid_attachments import (
    build_mermaid_upload_photos,
    prepare_mermaid_attachments,
    send_mermaid_attachments,
)
from src.telegram.modules.ai.utils.delivery.rich_delivery import build_rich_photo_block, send_photo_attachments
from src.telegram.modules.ai.utils.help_tip import (
    build_help_mode_keyboard,
    build_help_mode_tip,
    should_offer_help_mode,
)
from src.telegram.modules.ai.utils.media.image_generation import ImageGenerationSession
from src.telegram.modules.ai.utils.memory.evidence_memory import repair_pending_memory_context
from src.telegram.modules.ai.utils.memory.memory_edits import (
    CONFIRM_MEMORY_EDIT_TTL,
    MemoryEditPreview,
    MemoryEditRequest,
    memory_edit_key,
)
from src.telegram.modules.ai.utils.memory.memory_view import memory_edit_confirmation
from src.telegram.modules.ai.utils.mention_usernames import MentionPolicy
from src.telegram.modules.ai.utils.models.ai_model_factory import registered_context_window_tokens
from src.telegram.modules.ai.utils.models.ai_model_plan import AIModelCandidate, AIModelPlan, build_model_plan
from src.telegram.modules.ai.utils.modern_context import ModernContext
from src.telegram.modules.ai.utils.research import build_research_markdown_file, retrieve_latest_research_response
from src.telegram.services.application import ApplicationServices

__all__ = ("ai_chatbot_reply",)


async def _send_chatbot_debug_document(
    message: Message,
    history: ModernContext,
    result: AIAgentResult[str] | None,
    model_plan: AIModelPlan,
    context: SophieAIToolContext,
    *,
    service_tier: str | None,
) -> None:
    try:
        document = await build_chatbot_debug_file(history, result, model_plan, context, service_tier=service_tier)
        await message.reply_document(document, caption=_("LLM diagnostics"))
    except (TelegramAPIError, RedisError, TypeError, ValueError) as error:
        log.warning("Failed to deliver LLM diagnostics attachment", error_type=type(error).__name__)


def _is_explicit_debug_mode(message: Message, user_text: str | None, debug_mode: bool) -> bool:
    if debug_mode:
        return True
    if "^llm_debug" in (user_text or message.text or ""):
        from_user = message.from_user
        return from_user is not None and from_user.id in CONFIG.operators
    return False


async def _resolve_model_plan(
    connection: ChatConnection,
    model: Model | None,
    mode: AIMode,
    *,
    services: ApplicationServices,
) -> AIModelPlan:
    """The chatbot's candidates for this chat, with a caller's own model pinned in front."""
    plan = await get_chat_default_model_plan(
        connection.db_model.iid,
        chat_tid=connection.db_model.tid,
        mode=mode,
        redis=services.redis,
    )
    if model is None:
        return plan
    pinned = AIModelCandidate(
        model=model,
        model_name=model.model_name,
        context_window_tokens=registered_context_window_tokens(model.model_name),
    )
    return build_model_plan([pinned, *plan.candidates])


def _truncate_to_boundary(text: str, max_length: int) -> str:
    if len(text) <= max_length:
        return text
    if max_length <= 3:
        return text[:max_length]

    truncated_text = text[: max_length - 3]
    split_index = max(
        truncated_text.rfind("\n\n"),
        truncated_text.rfind("\n"),
        truncated_text.rfind(". "),
        truncated_text.rfind(" "),
    )
    if split_index >= max_length // 2:
        truncated_text = truncated_text[:split_index]
    return truncated_text.rstrip() + "..."


async def _build_fitting_reply_doc(
    header: Element | str | None,
    output_text: str,
    model: Model | None,
    result: AIAgentResult[str] | None,
    explicit_debug_mode: bool,
    chat_tid: int,
    tool_labels: Sequence[AITool] = (),
    strip_alien_html_tags: bool = False,
    *,
    services: ApplicationServices,
    mention_policy: MentionPolicy = MentionPolicy.OPAQUE,
    speaker_names: Sequence[tuple[int, str]] = (),
    inline_block: tuple[int, Element] | None = None,
    rich_suffix: Element | None = None,
) -> tuple[Doc, str]:
    """Return the fitted document and its public Rich body, independently of native history.

    Rich serialization preserves every delivered table cell; Markdown can trim
    ragged rows to the header width. Serialize only the fitted body to exclude UI.
    """
    fitted_output_text = output_text
    mention_index = (
        await resolve_reply_mention_index(
            chat_tid,
            mention_policy=mention_policy,
            speaker_names=speaker_names,
        )
        if mention_policy != MentionPolicy.OPAQUE and "@" in output_text
        else None
    )
    for _attempt_index in range(8):
        doc = await build_reply_doc(
            header,
            fitted_output_text,
            model,
            result,
            explicit_debug_mode,
            chat_tid=chat_tid,
            mention_index=mention_index,
            redis=services.redis,
            tool_labels=tool_labels,
            strip_alien_html_tags=strip_alien_html_tags,
            mention_policy=mention_policy,
            speaker_names=speaker_names,
            inline_block=inline_block,
        )
        reply_doc = Doc(*doc, rich_suffix) if rich_suffix is not None else doc
        html_length = len(reply_doc.to_rich() if inline_block is not None else reply_doc.to_html())
        if html_length <= TELEGRAM_MESSAGE_SAFE_LIMIT:
            return reply_doc, doc.body.to_rich()

        overflow = html_length - TELEGRAM_MESSAGE_SAFE_LIMIT
        next_length = len(fitted_output_text) - overflow - 128
        if next_length >= len(fitted_output_text):
            next_length = len(fitted_output_text) - 256
        if next_length <= 0:
            break
        fitted_output_text = _truncate_to_boundary(fitted_output_text, next_length)

    fitted_output_text = _truncate_to_boundary(fitted_output_text, max(0, min(len(fitted_output_text), 512)))
    doc = await build_reply_doc(
        header,
        fitted_output_text,
        model,
        result,
        explicit_debug_mode,
        chat_tid=chat_tid,
        mention_index=mention_index,
        redis=services.redis,
        tool_labels=tool_labels,
        strip_alien_html_tags=strip_alien_html_tags,
        mention_policy=mention_policy,
        speaker_names=speaker_names,
        inline_block=inline_block,
    )
    return (Doc(*doc, rich_suffix) if rich_suffix is not None else doc), doc.body.to_rich()


async def _send_chatbot_ai_failure_reply(
    message: Message,
    message_streamer: ChatbotMessageStreamer | None,
    error: AIRequestFailed,
    **reply_kwargs: Any,
) -> Message | None:
    if is_silent_ai_error(error):
        if message_streamer is not None:
            await message_streamer.stop()
            await message_streamer.delete_progress()
        return None
    failure_message = ai_request_failed_message(error=error)
    if message_streamer and message_streamer.response_message is not None:
        await message_streamer.stop()
        edited_message = await message_streamer.response_message.edit_text(
            text=failure_message["text"],
            disable_web_page_preview=True,
            reply_markup=editable_reply_markup(reply_kwargs.get("reply_markup")),
        )
        if isinstance(edited_message, Message):
            return edited_message
        return message_streamer.response_message

    return await message.reply(**failure_message, disable_web_page_preview=True, **reply_kwargs)


async def _send_memory_edit_confirmation(
    message: Message,
    streamer: ChatbotMessageStreamer | None,
    preview: MemoryEditPreview,
    *,
    chat: ChatModel,
    services: ApplicationServices,
    **kwargs: Any,
) -> None:
    proposal = preview.proposal
    await repair_pending_memory_context(chat, redis=services.redis)
    if int(await services.redis.get(get_context_epoch_key(chat.tid)) or 0) != proposal.epoch:
        document = Doc(_("Memory changed while processing. Please ask again."))
        if streamer:
            await streamer.send_final(document, **kwargs)
        else:
            await send_ai_rich_message(message, document, reply_markup=kwargs.get("reply_markup"))
        return

    token = token_urlsafe(12)
    await services.redis.set(
        memory_edit_key(message.chat.id, token),
        proposal.model_dump_json(),
        ex=CONFIRM_MEMORY_EDIT_TTL,
    )
    builder = InlineKeyboardBuilder()
    builder.button(text=_("Confirm memory change"), callback_data=AIMemoryEditCallback(token=token, action="confirm"))
    builder.button(text=_("Cancel"), callback_data=AIMemoryEditCallback(token=token, action="cancel"))
    buttons = builder.adjust(1).as_markup()
    document = memory_edit_confirmation(preview)
    kwargs["reply_markup"] = buttons
    if streamer:
        await streamer.send_final(document, **kwargs)
    else:
        await send_ai_rich_message(message, document, reply_markup=buttons)


@ai_error_boundary(AIErrorContext(operation="response", origin="explicit"))
async def ai_chatbot_reply(
    message: Message,
    connection: ChatConnection,
    user_text: str | None = None,
    debug_mode: bool = False,
    model: Model | None = None,
    mode: AIMode = AIMode.support,
    *,
    services: ApplicationServices,
    **kwargs: Any,
) -> Any:
    """
    Sends a reply from AI based on user input and message history.
    """
    if not await is_enabled("ai_chatbot", chat_tid=message.chat.id, redis=services.redis):
        return None

    if not connection.db_model:
        return None

    memory_capable = get_capabilities(mode).memory
    await repair_pending_memory_context(connection.db_model, redis=services.redis)
    evidence_enabled = await is_enabled(
        "ai_memory_retrieval", chat_tid=message.chat.id, redis=services.redis
    ) or await is_enabled("ai_memory_controls", chat_tid=message.chat.id, redis=services.redis)
    context_epoch = int(await services.redis.get(get_context_epoch_key(message.chat.id)) or 0)
    async with track_ai_conversation(), AsyncExitStack() as cleanup:
        set_conversation_id(str(connection.db_model.iid))
        explicit_debug_mode = _is_explicit_debug_mode(message, user_text, debug_mode)
        model_plan = await _resolve_model_plan(connection, model, mode, services=services)
        model = model_plan.primary
        strip_alien_html_tags = await is_enabled(
            "ai_chatbot_strip_alien_html_tags",
            chat_tid=message.chat.id,
            redis=services.redis,
        )
        mermaid_attachments = await is_enabled(
            "ai_chatbot_mermaid_attachments", chat_tid=message.chat.id, redis=services.redis
        )
        message_streamer = await build_message_streamer(
            message,
            explicit_debug_mode,
            redis=services.redis,
            strip_alien_html_tags=strip_alien_html_tags,
            mermaid_attachments=mermaid_attachments,
        )
        await cleanup.enter_async_context(chatbot_streaming_session(message_streamer))
        cleanup.enter_context(ai_retry_status(message_streamer.update_retrying if message_streamer else None))
        context = SophieAIToolContext(
            connection=connection,
            chat_tid=connection.tid,
            chat_iid=connection.db_model.iid,
            mode=mode,
            user_text=user_text if user_text is not None else message.text or message.caption,
            image_generation=ImageGenerationSession() if message.from_user and not message.from_user.is_bot else None,
            topic_id=message.message_thread_id,
            reply_to_message_id=message.reply_to_message.message_id if message.reply_to_message else None,
            user_tid=message.from_user.id if message.from_user else None,
            memory_edit=(
                MemoryEditRequest.from_message(message, context_epoch)
                if evidence_enabled and memory_capable and message.chat.id == connection.tid
                else None
            ),
            research_progress_callback=(message_streamer.update_research_progress if message_streamer else None),
            services=services,
        )
        try:
            history = await prepare_chatbot_history(
                message,
                context,
                model_plan=model_plan,
                on_activity=(message_streamer.update_processing_activity if message_streamer else None),
            )
        except AIRequestFailed as err:
            return await _send_chatbot_ai_failure_reply(message, message_streamer, err, **kwargs)
        cleanup.push_async_callback(history.abort)
        mention_policy = select_mention_policy(context.mode)
        speaker_names = history.mention_speaker_names
        if message_streamer:
            message_streamer.mention_policy = mention_policy
            message_streamer.speaker_names = speaker_names
        service_tier = await resolve_chat_service_tier(
            AIModelPurpose.chatbot,
            chat_tid=message.chat.id,
            redis=services.redis,
        )
        on_tool_call = message_streamer.update_thinking_for_tool if message_streamer else None
        on_reasoning_stream = message_streamer.stream_reasoning if message_streamer else None
        try:
            result = await run_chatbot(
                ChatbotRunRequest(
                    context=context,
                    history=history,
                    model_plan=model_plan,
                    service_tier=service_tier,
                    mermaid_attachments=mermaid_attachments,
                    callbacks=ChatbotRunCallbacks(
                        on_text_stream=(message_streamer.stream if message_streamer and not evidence_enabled else None),
                        on_tool_call=on_tool_call,
                        on_reasoning_stream=on_reasoning_stream,
                        on_retry=(message_streamer.update_retrying if message_streamer else None),
                    ),
                )
            )
        except AIRequestFailed as err:
            if context.memory_edit and context.memory_edit.preview:
                await _send_memory_edit_confirmation(
                    message,
                    message_streamer,
                    context.memory_edit.preview,
                    chat=connection.db_model,
                    services=services,
                    **kwargs,
                )
                return None
            if explicit_debug_mode:
                await _send_chatbot_debug_document(
                    message, history, None, model_plan, context, service_tier=service_tier
                )
            return await _send_chatbot_ai_failure_reply(message, message_streamer, err, **kwargs)

        # Failover may have moved the reply off the model the streamer opened with, so the charge and
        # the header both follow the model that actually answered.
        model = result.served_model or model

        if explicit_debug_mode:
            await _send_chatbot_debug_document(message, history, result, model_plan, context, service_tier=service_tier)

        show_model_name = await is_enabled(
            "ai_chatbot_show_model_name",
            chat_tid=message.chat.id,
            redis=services.redis,
        )
        header = await build_chatbot_header(
            connection.db_model.iid,
            model_label=model_display_name(model) if show_model_name else None,
            redis=services.redis,
        )
        research_response = (
            retrieve_latest_research_response(result.new_messages)
            if await is_enabled(
                "ai_chatbot_research_quote",
                chat_tid=message.chat.id,
                redis=services.redis,
            )
            else None
        )
        output_text = str(result.output)
        image_session = context.image_generation
        if image_session is not None and image_session.attempted and image_session.photo is None:
            # Replace accumulated narration with the actual outcome before rendering and caching.
            output_text = _("Image generation failed. No photo was generated.")
        diagrams = ()
        first_diagram_offset = 0
        if mermaid_attachments:
            output_text, diagrams, first_diagram_offset = await prepare_mermaid_attachments(output_text)
        generated_photo = context.image_generation.photo if context.image_generation is not None else None
        if generated_photo is not None and not output_text.strip():
            output_text = _("Generated image")
        output_text = truncate_output(header, output_text)
        tool_labels = used_tool_labels(result.new_messages)

        async def fit_reply(
            *, inline_block: tuple[int, Element] | None = None, rich_suffix: Element | None = None
        ) -> tuple[Doc, str]:
            return await _build_fitting_reply_doc(
                header,
                output_text,
                model,
                result,
                explicit_debug_mode=False,  # Provider diagnostics are delivered in the attachment.
                chat_tid=message.chat.id,
                services=services,
                tool_labels=tool_labels,
                strip_alien_html_tags=strip_alien_html_tags,
                mention_policy=mention_policy,
                speaker_names=speaker_names,
                inline_block=inline_block,
                rich_suffix=rich_suffix,
            )

        doc, fitted_output_text = await fit_reply()
        help_tip = None
        if await should_offer_help_mode(
            message,
            mode,
            result.new_messages,
            redis=services.redis,
        ):
            help_tip = build_help_mode_tip()
            doc += help_tip
            # A private AI session already carries its own reply keyboard, and a message can only
            # have one: there the tip is reachable from that keyboard instead.
            if not kwargs.get("reply_markup"):
                kwargs["reply_markup"] = build_help_mode_keyboard(message)

        mermaid_photos = build_mermaid_upload_photos(diagrams)
        generated_photos = (generated_photo,) if generated_photo is not None else ()
        inline_photos = (*mermaid_photos, *generated_photos)
        inline_reply = None
        if inline_photos:
            inline_offset = first_diagram_offset if diagrams else len(output_text)
            inline_doc, inline_body = await fit_reply(
                inline_block=(inline_offset, build_rich_photo_block(inline_photos)),
                rich_suffix=help_tip,
            )
            if len(inline_doc.to_rich()) <= TELEGRAM_MESSAGE_SAFE_LIMIT:
                inline_reply = (inline_doc, inline_body)

        await repair_pending_memory_context(connection.db_model, redis=services.redis)
        if int(await services.redis.get(get_context_epoch_key(message.chat.id)) or 0) != context_epoch:
            changed = Doc(_("Memory changed while processing. Please ask again."))
            if message_streamer:
                return await message_streamer.send_final(changed, **kwargs)
            return await message.reply(changed.to_html())

        async def send_final(reply: Doc) -> Message:
            if message_streamer:
                return await message_streamer.send_final(reply, **kwargs)
            return await send_ai_rich_message(message, reply, reply_markup=kwargs.get("reply_markup"))

        final_message = None
        if inline_reply is not None:
            inline_doc, inline_body = inline_reply
            try:
                final_message = await send_final(inline_doc)
            except (TelegramBadRequest, TelegramForbiddenError) as error:
                log.info("Telegram rejected inline rich photos", error_type=type(error).__name__)
            else:
                fitted_output_text = inline_body
                diagrams = ()
                generated_photos = ()
        if final_message is None:
            final_message = await send_final(doc)

        await history.finish_run(
            result.new_messages,
            final_message,
            cached_message=build_cached_ai_reply(message, final_message, fitted_output_text),
        )
        await send_photo_attachments(final_message, generated_photos)
        await send_mermaid_attachments(final_message, diagrams)
        if research_response is not None:
            await final_message.reply_document(build_research_markdown_file(research_response), caption=_("Research"))
        if context.memory_edit and context.memory_edit.preview:
            await _send_memory_edit_confirmation(
                message,
                None,
                context.memory_edit.preview,
                chat=connection.db_model,
                services=services,
            )
        return final_message
