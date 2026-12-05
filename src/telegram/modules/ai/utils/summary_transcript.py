from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC

from babel.dates import format_time

from sophie_bot.utils.i18n import get_i18n
from sophie_bot.utils.i18n import gettext as _
from src.telegram.modules.ai.utils.cache_messages import MessageType

UNKNOWN_TIME = "??:??"


@dataclass(frozen=True, slots=True)
class SummaryTranscript:
    """A rendered transcript and its local mapping from line numbers to messages."""

    text: str
    format_instructions: str
    messages_by_reference: dict[int, MessageType]


def _render_time(message: MessageType) -> str:
    if not message.created_at:
        return UNKNOWN_TIME
    return format_time(message.created_at.astimezone(UTC), format="short", locale=get_i18n().current_locale)


def _build_speaker_labels(messages: tuple[MessageType, ...]) -> dict[int, str]:
    labels: dict[int, str] = {}
    for message in messages:
        if message.user_id not in labels:
            labels[message.user_id] = f"speaker{len(labels) + 1}"
    return labels


def build_summary_transcript(messages: tuple[MessageType, ...]) -> SummaryTranscript:
    speakers = _build_speaker_labels(messages)
    messages_by_reference = dict(enumerate(messages, start=1))
    text = "\n".join(
        f"[{number}] [{_render_time(message)}] [{speakers[message.user_id]}] {' '.join(message.text.split())}"
        for number, message in messages_by_reference.items()
    )
    return SummaryTranscript(
        text=text,
        format_instructions=_(
            "Every transcript line starts with its own number in square brackets, followed by the time and an "
            "anonymous speaker label. Reference source messages by those line numbers."
        ),
        messages_by_reference=messages_by_reference,
    )
