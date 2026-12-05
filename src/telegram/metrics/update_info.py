from __future__ import annotations

from typing import Final, TypedDict

from aiogram.types import (
    CallbackQuery,
    ChatJoinRequest,
    ChatMemberUpdated,
    InlineQuery,
    Message,
    TelegramObject,
    Update,
)

from src.shared.config import CONFIG


class UpdateInfo(TypedDict):
    """Labeling attributes extracted from an incoming update."""

    update_type: str
    chat_type: str
    transport: str
    message_kind: str | None


# (message attribute, kind label) — checked in order, first truthy match wins
MESSAGE_KIND_MAP: Final[list[tuple[str, str]]] = [
    ("text", "text"),
    ("photo", "photo"),
    ("video", "video"),
    ("audio", "audio"),
    ("voice", "voice"),
    ("document", "document"),
    ("sticker", "sticker"),
    ("animation", "animation"),
    ("video_note", "video_note"),
    ("contact", "contact"),
    ("location", "location"),
    ("venue", "venue"),
    ("poll", "poll"),
    ("dice", "dice"),
    ("game", "game"),
    ("invoice", "invoice"),
    ("successful_payment", "successful_payment"),
    ("connected_website", "connected_website"),
    ("passport_data", "passport_data"),
    ("proximity_alert_triggered", "proximity_alert"),
    ("forum_topic_created", "forum_topic_created"),
    ("forum_topic_closed", "forum_topic_closed"),
    ("forum_topic_reopened", "forum_topic_reopened"),
    ("general_forum_topic_hidden", "general_forum_topic_hidden"),
    ("general_forum_topic_unhidden", "general_forum_topic_unhidden"),
    ("write_access_allowed", "write_access_allowed"),
    ("user_shared", "user_shared"),
    ("chat_shared", "chat_shared"),
    ("new_chat_members", "new_chat_members"),
    ("left_chat_member", "left_chat_member"),
    ("new_chat_title", "new_chat_title"),
    ("new_chat_photo", "new_chat_photo"),
    ("delete_chat_photo", "delete_chat_photo"),
    ("group_chat_created", "group_chat_created"),
    ("supergroup_chat_created", "supergroup_chat_created"),
    ("channel_chat_created", "channel_chat_created"),
    ("migrate_to_chat_id", "migrate_to_chat_id"),
    ("migrate_from_chat_id", "migrate_from_chat_id"),
    ("pinned_message", "pinned_message"),
]


def get_message_kind(message: Message) -> str:
    """Determine message kind for labeling."""
    for attr, kind in MESSAGE_KIND_MAP:
        if getattr(message, attr, None):
            return kind
    return "other"


def _update_payload(
    event: Update,
) -> tuple[str, Message | CallbackQuery | InlineQuery | ChatMemberUpdated | ChatJoinRequest | None]:
    for update_type, payload in (
        ("message", event.message),
        ("edited_message", event.edited_message),
        ("callback_query", event.callback_query),
        ("inline_query", event.inline_query),
        ("chat_member", event.chat_member),
        ("my_chat_member", event.my_chat_member),
        ("chat_join_request", event.chat_join_request),
    ):
        if payload is not None:
            return update_type, payload
    return "unknown", None


def _payload_type(event: TelegramObject) -> str:
    match event:
        case Message():
            return "message"
        case CallbackQuery():
            return "callback_query"
        case InlineQuery():
            return "inline_query"
        case ChatMemberUpdated():
            return "chat_member"
        case ChatJoinRequest():
            return "chat_join_request"
        case _:
            return "unknown"


def extract_update_info(event: TelegramObject) -> UpdateInfo:
    """Extract update information for labeling."""
    update_type, payload = _update_payload(event) if isinstance(event, Update) else (_payload_type(event), event)
    transport = "webhook" if CONFIG.webhooks_enable else "polling"
    message_kind: str | None = None
    chat_type = "unknown"
    match payload:
        case Message():
            message_kind = get_message_kind(payload)
            chat_type = payload.chat.type if payload.chat else "unknown"
        case CallbackQuery():
            if payload.message and payload.message.chat:
                chat_type = payload.message.chat.type
        case InlineQuery():
            chat_type = "inline"
        case ChatMemberUpdated() | ChatJoinRequest():
            chat_type = payload.chat.type if payload.chat else "unknown"

    return {
        "update_type": update_type,
        "chat_type": chat_type,
        "transport": transport,
        "message_kind": message_kind,
    }


def _get_command_prefix(text: str) -> str | None:
    ordered_prefixes = sorted((str(prefix) for prefix in CONFIG.commands_prefix), key=len, reverse=True)
    for prefix in ordered_prefixes:
        if text.startswith(prefix):
            return prefix

    return None


def extract_command_name(event: TelegramObject) -> str | None:
    """Extract the command name (without prefix or bot mention) from an update, if any."""
    message: Message | None = None

    if isinstance(event, Update):
        message = event.message or event.edited_message
    elif isinstance(event, Message):
        message = event

    if message is None or not message.text:
        return None

    text = message.text.strip()
    command_prefix = _get_command_prefix(text)
    if command_prefix is None:
        return None

    first_token = text.split(" ", maxsplit=1)[0]
    command_without_mention = first_token.split("@", maxsplit=1)[0]
    command_name = command_without_mention.removeprefix(command_prefix).strip().lower()

    return command_name[:50] or None
