from contextlib import AsyncExitStack
from math import ceil
from typing import Any, Final

from aiogram import Router
from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import Message
from aiogram.utils.text_decorations import HtmlDecoration
from ass_tg.types import TextArg
from pydantic_ai.messages import UserContent
from redis.asyncio import Redis
from stfu_tg import (
    BlockQuote,
    Bold,
    Doc,
    PreformattedHTML,
    Section,
    Template,
)
from stfu_tg.doc import Element

from sophie_bot.config import CONFIG
from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose
from sophie_bot.utils.ai_features import AI_FEATURE_AUTO_TRANSLATE, AI_FEATURE_TRANSLATE
from sophie_bot.utils.feature_flags import get_value
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from sophie_bot.utils.logger import log
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.ai.filters.ai_mode import AICapabilityFilter
from src.telegram.modules.ai.filters.quota import AIQuotaFilter
from src.telegram.modules.ai.json_schemas.translate import AITranslateResponseSchema
from src.telegram.modules.ai.utils.ai_chat_models import (
    get_chat_translations_model_plan,
    resolve_chat_service_tier,
)
from src.telegram.modules.ai.utils.ai_errors import (
    AIErrorContext,
    AIRequestFailed,
    ai_error_boundary,
    ai_request_failed_message,
    is_silent_ai_error,
)
from src.telegram.modules.ai.utils.ai_header import (
    ai_credit_header,
    build_ai_message_doc,
)
from src.telegram.modules.ai.utils.ai_progress import random_ai_thinking_text
from src.telegram.modules.ai.utils.ai_quota import get_quota_info
from src.telegram.modules.ai.utils.ai_tasks import AIStructuredTask, run_structured_task
from src.telegram.modules.ai.utils.delivery.ai_send import send_ai_rich_message
from src.telegram.modules.ai.utils.delivery.chatbot_streaming import ChatbotMessageStreamer, chatbot_streaming_session
from src.telegram.modules.ai.utils.media.transform_animation import ANIMATION_INSTRUCTION
from src.telegram.modules.ai.utils.media.transform_audio import transform_voice_to_text
from src.telegram.modules.ai.utils.modern_context import build_message_prompt
from src.telegram.modules.ai.utils.self_reply import cut_titlebar
from src.telegram.modules.notes.utils.extract_markdown_entities import extract_markdown_entities
from src.telegram.services.application import ApplicationServices
from src.telegram.shared.message_text import message_text
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler

# Telegram's expandable blockquote is useful when a translation is likely to
# exceed three visible lines. Actual wrapping varies by client, font, and
# device, so this is deliberately a conservative character-based estimate.
_TRANSLATION_MAX_VISIBLE_LINES: Final[int] = 3
_TRANSLATION_ESTIMATED_CHARS_PER_VISIBLE_LINE: Final[int] = 40


def _translation_likely_exceeds_visible_lines(text: str) -> bool:
    """Estimate whether translation text will exceed Telegram's visible-line limit."""
    if not text:
        return False

    estimated_visible_lines = sum(
        max(1, ceil(len(line.rstrip("\r")) / _TRANSLATION_ESTIMATED_CHARS_PER_VISIBLE_LINE))
        for line in text.split("\n")
    )
    return estimated_visible_lines > _TRANSLATION_MAX_VISIBLE_LINES


async def _resolve_translation_input(
    event: Message,
    data: dict,
    *,
    services: ApplicationServices,
) -> tuple[str, bool]:
    """Determine what text to translate and whether it's voice."""
    is_autotranslate: bool = data.get("autotranslate", False)

    is_voice = False
    reply_audio = (event.reply_to_message.voice or event.reply_to_message.audio) if event.reply_to_message else None
    if reply_audio and not is_autotranslate:
        to_translate = await transform_voice_to_text(
            reply_audio,
            bot=services.bot,
            redis=services.redis,
        )
        is_voice = True
    elif event.reply_to_message and not is_autotranslate:
        reply = event.reply_to_message
        sticker_emoji = reply.sticker.emoji if reply.sticker else ""
        reply_text = (
            cut_titlebar(reply) if reply.from_user and reply.from_user.id == CONFIG.bot_id else message_text(reply)
        )
        to_translate = reply_text or reply.caption or sticker_emoji or ""
    elif data.get("voice"):
        to_translate = ""
        is_voice = True
    else:
        to_translate = data.get("text", "")

    return to_translate, is_voice


async def _start_translation_progress(message: Message, *, redis: Redis) -> ChatbotMessageStreamer:
    streamer = ChatbotMessageStreamer(
        message,
        status=random_ai_thinking_text(),
        throttle_seconds=0,
        redis=redis,
    )
    await streamer.send_thinking_message()
    return streamer


def _build_translate_reply_doc(
    translated: AITranslateResponseSchema,
    language_name: str,
    is_autotranslate: bool = False,
    is_voice: bool = False,
    quota_header: Element | None = None,
) -> Doc:
    """Format the translation response document."""
    default_header = "🌐" if is_autotranslate else "🔋"
    visible_text, entities = extract_markdown_entities(translated.translated_text)
    return build_ai_message_doc(
        quota_header or default_header,
        (
            Bold(
                Template(
                    _("From {from_lang} to {to_lang}"),
                    from_lang=f"{translated.origin_language_emoji} {translated.origin_language_name}",
                    to_lang=language_name,
                )
            )
            if not is_voice
            else None
        ),
        BlockQuote(
            PreformattedHTML(HtmlDecoration().unparse(visible_text, entities)),
            expandable=_translation_likely_exceeds_visible_lines(visible_text),
        ),
        (
            Section(translated.translation_explanations, title=_("Translation Notes"))
            if translated.translation_explanations and translated.translation_explanations.strip()
            else None
        ),
    )


async def text_or_reply(message: Message | None, _data: dict):
    if message and message.reply_to_message:
        return {}
    return {
        "text": TextArg(l_("Text to translate")),
    }


@flags.handler_help(
    alias_to_modules=["language"],
    description=l_(
        "Translates the given (or replied) text to the chat's selected language. Also transcribes the "
        "replied voice message to text."
    ),
)
@flags.status(value="typing")
@flags.disableable(name="translate")
@flags.ai_cache(cache_handler_result=True)
class AiTranslate(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter(("ai_translate", "translate", "tr")), AICapabilityFilter(), AIQuotaFilter(AI_FEATURE_TRANSLATE)

    @classmethod
    def register(cls, router: Router) -> None:
        router.message.register(cls, *cls.filters(), flags={"args": text_or_reply})

    @ai_error_boundary(AIErrorContext(operation="translation", origin="explicit"))
    async def handle(self) -> Any:
        async with AsyncExitStack() as cleanup:
            await self._translate(cleanup)

    async def _translate(self, cleanup: AsyncExitStack) -> None:
        is_autotranslate: bool = self.data.get("autotranslate", False)

        language_name = self.data["i18n"].current_locale_display

        reply_to_message = self.event.reply_to_message
        progress_streamer: ChatbotMessageStreamer | None = None
        if reply_to_message and (reply_to_message.voice or reply_to_message.audio) and not is_autotranslate:
            progress_streamer = await _start_translation_progress(self.event, redis=self.services.redis)
            await cleanup.enter_async_context(chatbot_streaming_session(progress_streamer))
            await progress_streamer.update_processing_activity(_("Transcribing voice message..."))

        to_translate, is_voice = await _resolve_translation_input(self.event, self.data, services=self.services)

        reply_has_translatable_media = bool(
            reply_to_message
            and (
                reply_to_message.photo
                or reply_to_message.sticker
                or reply_to_message.animation
                or reply_to_message.video
                or reply_to_message.video_note
                or (reply_to_message.document and reply_to_message.document.mime_type == "image/gif")
            )
        )

        if not to_translate.strip() and not reply_has_translatable_media:
            if self.data.get("silent_error"):
                return
            progress_message = progress_streamer.response_message if progress_streamer else None
            if progress_message and self.event.bot:
                await self.event.bot.edit_message_text(
                    chat_id=progress_message.chat.id,
                    message_id=progress_message.message_id,
                    text=_("Please provide text to translate."),
                )
            else:
                await self.event.reply(_("Please provide text to translate."))
            return

        if not is_autotranslate and progress_streamer is None:
            progress_streamer = await _start_translation_progress(self.event, redis=self.services.redis)
            await cleanup.enter_async_context(chatbot_streaming_session(progress_streamer))

        user_prompt: list[UserContent] = [to_translate]
        instructions: list[str] = []
        if reply_to_message and (
            reply_to_message.photo
            or reply_to_message.sticker
            or reply_to_message.animation
            or reply_to_message.video
            or reply_to_message.video_note
            or (reply_to_message.document and reply_to_message.document.mime_type == "image/gif")
        ):
            instructions.append(
                Template(
                    _("If applicable, translate the photo to {language_name}"), language_name=language_name
                ).to_html()
            )
            instructions.append(ANIMATION_INSTRUCTION)
            user_prompt = await build_message_prompt(
                reply_to_message,
                services=self.services,
                on_activity=(progress_streamer.update_processing_activity if progress_streamer else None),
            )

        translator_prompt = str(
            await get_value("ai_translate_system_prompt", chat_tid=self.event.chat.id, redis=self.services.redis)
        )
        instructions.append(
            "\n".join(
                (
                    translator_prompt,
                    Template(
                        _("Translate the following text to {language_name}:\n{to_translate}"),
                        language_name=language_name,
                        to_translate=to_translate,
                    ).to_html(),
                )
            )
        )

        model_plan = await get_chat_translations_model_plan(
            self.connection.db_model.iid,
            chat_tid=self.connection.db_model.tid,
            mode=self.data.get("ai_mode"),
            redis=self.services.redis,
        )
        service_tier = await resolve_chat_service_tier(
            AIModelPurpose.translation,
            chat_tid=self.event.chat.id,
            redis=self.services.redis,
        )

        if progress_streamer:
            await progress_streamer.update_processing_activity(_("Translating..."))

        try:
            result = await run_structured_task(
                AIStructuredTask(
                    output_type=AITranslateResponseSchema,
                    name="translation:auto" if is_autotranslate else "translation:manual",
                    feature=AI_FEATURE_AUTO_TRANSLATE if is_autotranslate else AI_FEATURE_TRANSLATE,
                ),
                model_plan,
                user_prompt,
                instructions=instructions,
                chat_iid=self.connection.db_model.iid,
                chat_tid=self.event.chat.id,
                service_tier=service_tier,
                redis=self.services.redis,
            )
            translated = result.output
        except AIRequestFailed as err:
            if is_silent_ai_error(err):
                return
            error_message = ai_request_failed_message(error=err, title=_("Error generating translation"))
            progress_message = progress_streamer.response_message if progress_streamer else None
            if progress_message and self.event.bot:
                await self.event.bot.edit_message_text(
                    chat_id=progress_message.chat.id,
                    message_id=progress_message.message_id,
                    **error_message,
                )
            else:
                await self.event.reply(**error_message)
            return

        # Prevent extra translating
        if is_autotranslate and not is_voice and not translated.needs_translation:
            log.debug("AiTranslate: AI do not think it needs translation, skipping.")
            return
        if is_autotranslate and to_translate.lower().strip() == translated.translated_text.lower().strip():
            log.debug("AiTranslate: AI gave the exact same text, skipping.")
            return

        quota_info = await get_quota_info(
            self.connection.db_model.iid,
            redis=self.services.redis,
        )
        quota_header = None
        if quota_info and quota_info.total_credits > 0:
            quota_percentage = int((quota_info.remaining_credits / quota_info.total_credits) * 100)
            quota_header = ai_credit_header(quota_percentage)

        doc = _build_translate_reply_doc(
            translated,
            language_name,
            is_autotranslate,
            is_voice,
            quota_header,
        )

        if progress_streamer:
            await progress_streamer.send_final(doc)
            return
        await send_ai_rich_message(self.event, doc)
