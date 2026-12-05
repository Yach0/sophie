from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager, suppress
from random import choice
from typing import Any

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InputRichMessage, InputRichMessageMedia, Message
from redis.asyncio import Redis
from stfu_tg import Doc, Italic, Template, render_rich_payload
from stfu_tg.doc import Element

from sophie_bot.utils.feature_flags import get_value
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.logger import log
from src.telegram.modules.ai.utils.ai_header import build_ai_progress_doc
from src.telegram.modules.ai.utils.ai_progress import random_ai_thinking_text
from src.telegram.modules.ai.utils.ai_tool import AI_TOOLS_BY_NAME
from src.telegram.modules.ai.utils.chatbot_response import build_reply_doc, resolve_reply_mention_index
from src.telegram.modules.ai.utils.delivery.ai_send import editable_reply_markup, send_ai_rich_message
from src.telegram.modules.ai.utils.delivery.mermaid_attachments import mermaid_preview_text
from src.telegram.modules.ai.utils.delivery.rich_delivery import rich_photo_uploads, with_photo_url_fallback
from src.telegram.modules.ai.utils.mention_usernames import MentionIndex, MentionPolicy
from src.telegram.modules.ai.utils.research import (
    ResearchProgressStage,
    random_research_progress_text,
)

_DEFAULT_STREAM_BACKOFF_SECONDS = 1.5
_MIN_STREAM_BACKOFF_SECONDS = 0.5
# Telegram's limit also includes the animated marker, action status and three custom emoji.
_MAX_STREAM_TEXT_LENGTH = 4096 - 512


def _coerce_stream_backoff_seconds(value: object) -> float:
    if value is None:
        return _DEFAULT_STREAM_BACKOFF_SECONDS
    if isinstance(value, (int, float, str)):
        return max(float(value), _MIN_STREAM_BACKOFF_SECONDS)
    raise TypeError(f"Unsupported streaming backoff value: {value!r}")


def _truncate_stream_text(output_text: str) -> str:
    if len(output_text) <= _MAX_STREAM_TEXT_LENGTH:
        return output_text
    return f"{output_text[: _MAX_STREAM_TEXT_LENGTH - 3]}..."


class ChatbotMessageStreamer:
    def __init__(
        self,
        source_message: Message,
        status: Element | str | None,
        throttle_seconds: float,
        *,
        redis: Redis,
        strip_alien_html_tags: bool = False,
        mermaid_attachments: bool = False,
        mention_policy: MentionPolicy = MentionPolicy.OPAQUE,
        speaker_names: Sequence[tuple[int, str]] = (),
    ) -> None:
        self.source_message = source_message
        self.redis = redis
        self.mention_index: MentionIndex | None = None
        self._mention_index_resolved = False
        self.placeholder = status or ""
        self.status: Element | None = None
        self.inline_reasoning: Element | None = None
        self.activity_history: list[Element | str] = []
        self.activity_started = False
        self.reasoning_seen = False
        self.throttle_seconds = throttle_seconds
        self.strip_alien_html_tags = strip_alien_html_tags
        self.mermaid_attachments = mermaid_attachments
        self.mention_policy = mention_policy
        self.speaker_names = speaker_names
        self.response_message: Message | None = None
        self.final_message_sent = False
        self.latest_text: str = ""
        self.last_sent_text: str = ""
        self.last_sent_at: float = 0.0
        # Track the source and successful payload; photo fallback can change the latter.
        self._last_rendered_rich: str | None = None
        self._last_sent_rich: str | None = None
        self._last_sent_reply_markup: InlineKeyboardMarkup | None = None
        self._pending_update_task: asyncio.Task[None] | None = None

    async def send_thinking_message(self) -> None:
        doc = self._build_progress_doc(self.placeholder)
        self.response_message = await send_ai_rich_message(
            self.source_message, doc, on_delivered=self._record_delivered_rich
        )
        self._last_rendered_rich = doc.to_rich()
        self._last_sent_reply_markup = None

    async def stream(self, text: str) -> None:
        if self.mermaid_attachments:
            text = mermaid_preview_text(text)
        if not text.strip():
            return

        draft_text = _truncate_stream_text(text)
        had_status = self.status is not None
        had_activity = bool(self.activity_history)
        self.status = None
        self.inline_reasoning = None
        self.activity_history.clear()
        self.latest_text = draft_text
        if draft_text == self.last_sent_text:
            if had_status or had_activity:
                await self._refresh_progress()
            else:
                await self._cancel_pending_update()
            return
        if self._throttled():
            await self._schedule_pending_update()
            return

        await self._cancel_pending_update()
        await self._flush_draft()

    async def stream_reasoning(self, reasoning_text: str) -> None:
        """Show the first nonempty reasoning pass as a private progress activity."""
        if self.response_message is None or self.reasoning_seen or not reasoning_text.strip():
            return
        if not self.latest_text and not self.activity_started:
            self.inline_reasoning = Italic(_("Reasoning..."))
        else:
            self.activity_history.append(_("Reasoning..."))
        self.reasoning_seen = True
        self.activity_started = True
        self.status = None
        await self._refresh_progress()

    async def update_thinking_for_tool(self, tool_name: str) -> None:
        tool = AI_TOOLS_BY_NAME.get(tool_name)
        activity = (
            str(choice(tool.activity_texts)) if tool is not None and tool.activity_texts else _("Working on it...")
        )
        await self.update_processing_activity(activity)

    async def update_processing_activity(self, activity: str) -> None:
        self.activity_started = True
        self.activity_history.append(activity)
        self.status = None
        await self._refresh_progress()

    async def update_retrying(self, attempt: int, total_attempts: int) -> None:
        self.activity_history.append(
            Template(_("Retrying ({attempt}/{total_attempts})..."), attempt=attempt, total_attempts=total_attempts)
        )
        self.activity_started = True
        self.status = None
        await self._refresh_progress()

    async def update_research_progress(self, stage: ResearchProgressStage) -> None:
        await self._update_status(Italic(random_research_progress_text(stage)))

    async def send_final(self, doc: Doc, **reply_kwargs: Any) -> Message:
        await self._cancel_pending_update()
        payload = render_rich_payload(doc)
        rendered_rich = payload.html
        reply_markup = editable_reply_markup(reply_kwargs.get("reply_markup"))
        if reply_markup is not None and not reply_markup.inline_keyboard:
            reply_markup = None
        if self.response_message is None:
            self.response_message = await send_ai_rich_message(
                self.source_message,
                doc,
                on_delivered=self._record_delivered_rich,
                **reply_kwargs,
            )
            self._last_rendered_rich = rendered_rich
            self._last_sent_reply_markup = reply_markup
            self.final_message_sent = True
            return self.response_message

        if "reply_markup" not in reply_kwargs:
            reply_markup = self._last_sent_reply_markup
        response_message = self.response_message
        result = await self._edit_rich_message(
            response_message, rendered_rich, reply_markup=reply_markup, rich_media=rich_photo_uploads(payload)
        )
        self.final_message_sent = True
        return result if isinstance(result, Message) else self.response_message

    async def stop(self) -> None:
        """Cancel a deferred draft edit when the run ends without a normal final reply."""
        await self._cancel_pending_update()

    async def delete_progress(self) -> None:
        """Delete unfinished progress placeholder message if present."""
        if self.response_message is not None:
            await self._editing_bot().delete_message(
                chat_id=self.response_message.chat.id,
                message_id=self.response_message.message_id,
            )

    # ── Private helpers ────────────────────────────────────────────────────────

    def _throttled(self) -> bool:
        """Text and progress edits share one operator-tunable rate limit."""
        return time.monotonic() - self.last_sent_at < self.throttle_seconds

    async def _schedule_pending_update(self) -> None:
        if self._pending_update_task is not None:
            if not self._pending_update_task.done():
                return
            await self._cancel_pending_update()

        delay = max(0.0, self.throttle_seconds - (time.monotonic() - self.last_sent_at))
        self._pending_update_task = asyncio.create_task(self._send_pending_after(delay))

    async def _send_pending_after(self, delay: float) -> None:
        await asyncio.sleep(delay)
        await self._flush_draft(force=True)

    async def _cancel_pending_update(self) -> None:
        task = self._pending_update_task
        self._pending_update_task = None
        if task is None or task is asyncio.current_task():
            return
        if not task.done():
            task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    async def _flush_draft(self, *, force: bool = False) -> None:
        if not self.latest_text or self.latest_text == self.last_sent_text:
            return
        if not force and self._throttled():
            await self._schedule_pending_update()
            return
        await self._update(await self._render_doc(self.latest_text))
        self.last_sent_text = self.latest_text

    async def _render_doc(self, text: str) -> Doc:
        if self.mention_policy != MentionPolicy.OPAQUE and not self._mention_index_resolved and "@" in text:
            self.mention_index = await resolve_reply_mention_index(
                self.source_message.chat.id,
                mention_policy=self.mention_policy,
                speaker_names=self.speaker_names,
            )
            self._mention_index_resolved = True
        body = await build_reply_doc(
            None,
            text,
            model=None,
            result=None,
            explicit_debug_mode=False,
            chat_tid=self.source_message.chat.id,
            redis=self.redis,
            mention_index=self.mention_index,
            strip_alien_html_tags=self.strip_alien_html_tags,
            mention_policy=self.mention_policy,
            speaker_names=self.speaker_names,
        )
        return self._build_progress_doc(body)

    def _build_progress_doc(self, body: Element | str) -> Doc:
        return build_ai_progress_doc(
            body,
            activity_history=self.activity_history,
        )

    async def _update_status(self, status: Element) -> None:
        self.activity_started = True
        self.status = status
        await self._refresh_progress()

    async def _refresh_progress(self) -> None:
        await self._cancel_pending_update()

        # The agent can call a tool after narrating, so keep the draft under the new trace.
        draft_text = self.latest_text or self.last_sent_text
        doc = (
            await self._render_doc(draft_text)
            if draft_text
            else self._build_progress_doc(self.inline_reasoning or ("" if self.activity_started else self.placeholder))
        )
        await self._update(doc)
        self.last_sent_text = draft_text

    def _editing_bot(self) -> Bot:
        bot = self.response_message.bot if self.response_message else None
        bot = bot or self.source_message.bot
        if bot is None:
            raise RuntimeError("No bot attached to AI progress message")
        return bot

    def _record_delivered_rich(self, rich_html: str) -> None:
        self._last_sent_rich = rich_html

    async def _edit_rich_message(
        self,
        response_message: Message,
        rendered_rich: str,
        *,
        reply_markup: InlineKeyboardMarkup | None = None,
        rich_media: list[InputRichMessageMedia] | None = None,
    ) -> Message | bool:
        # Reuse the successful fallback for the same source, including keyboard-only edits.
        rich_html = self._last_sent_rich if rendered_rich == self._last_rendered_rich else rendered_rich
        assert rich_html is not None

        async def edit(rich_message: InputRichMessage) -> Message | bool:
            if (
                not rich_media
                and rich_message.html == self._last_sent_rich
                and reply_markup == self._last_sent_reply_markup
            ):
                return response_message
            return await self._editing_bot().edit_message_text(
                chat_id=response_message.chat.id,
                message_id=response_message.message_id,
                rich_message=rich_message,
                reply_markup=reply_markup,
            )

        previous_rich = self._last_sent_rich
        result = await with_photo_url_fallback(
            rich_html, edit, on_delivered=self._record_delivered_rich, media=rich_media
        )
        # An equivalent link render must not discard the known photo fallback.
        if rendered_rich != previous_rich:
            self._last_rendered_rich = rendered_rich
        self._last_sent_reply_markup = reply_markup
        return result

    async def _update(self, doc: Doc) -> None:
        """Edit the placeholder in place; Telegram edit failures propagate to the caller."""
        rendered_rich = doc.to_rich()
        if self.response_message is None:
            self.response_message = await send_ai_rich_message(
                self.source_message, doc, on_delivered=self._record_delivered_rich
            )
            self._last_rendered_rich = rendered_rich
            self._last_sent_reply_markup = None
        else:
            await self._edit_rich_message(self.response_message, rendered_rich)

        self.last_sent_at = time.monotonic()


@asynccontextmanager
async def chatbot_streaming_session(streamer: ChatbotMessageStreamer | None) -> AsyncGenerator[None]:
    """Preserve reply failures through cleanup; propagate cleanup failures otherwise."""
    completed = False
    try:
        yield
        completed = True
    finally:
        original_error = sys.exception()
        if streamer is not None:
            try:
                await streamer.stop()
            except BaseException as error:
                # Cleanup must not replace an active failure, including cancellation.
                if original_error is None:
                    raise
                log.warning("chatbot_streaming_session: Failed to stop streamer", error=str(error))
            finally:
                if not completed and not streamer.final_message_sent and streamer.response_message is not None:
                    try:
                        await streamer.delete_progress()
                    except BaseException as error:
                        if original_error is None:
                            raise
                        log.warning("chatbot_streaming_session: Failed to delete unfinished progress", error=str(error))


async def build_message_streamer(
    message: Message,
    explicit_debug_mode: bool,
    *,
    redis: Redis,
    strip_alien_html_tags: bool = False,
    mermaid_attachments: bool = False,
) -> ChatbotMessageStreamer | None:
    if explicit_debug_mode:
        return None

    backoff = await get_value("ai_chatbot_streaming_backoff_seconds", chat_tid=message.chat.id, redis=redis)
    streamer = ChatbotMessageStreamer(
        source_message=message,
        status=random_ai_thinking_text(),
        throttle_seconds=_coerce_stream_backoff_seconds(backoff),
        redis=redis,
        strip_alien_html_tags=strip_alien_html_tags,
        mermaid_attachments=mermaid_attachments,
    )
    await streamer.send_thinking_message()
    return streamer
