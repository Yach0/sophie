from __future__ import annotations

import re

from aiogram.exceptions import TelegramAPIError
from pydantic_ai import BinaryContent, RunContext, Tool, ToolReturn
from stfu_tg import Template

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.utils.i18n import gettext as _
from src.shared.utils.feature_flags import is_enabled
from src.shared.utils.logger import log
from src.telegram.metrics import track_ai_tool
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.media.image_generation import (
    MAX_REFERENCE_IMAGES,
    detect_image_media_type,
)
from src.telegram.modules.ai.utils.models.ai_catalog import mode_allows

MAX_PROFILE_PHOTO_BYTES = 5 * 1024 * 1024
_NON_MEMBER_STATUSES = frozenset({"left", "kicked"})


async def _resolve_target_user_tid(context: SophieAIToolContext, person: str | None) -> int | None:
    if context.user_tid is None:
        return None
    if person is None or not person.strip():
        return context.user_tid

    raw = person.strip()
    if raw.startswith("@"):
        # Only resolve @username within a group chat and confirm membership so DM callers cannot probe strangers.
        if context.chat_tid == context.user_tid:
            return None
        username = raw.removeprefix("@")
        if not re.fullmatch(r"[A-Za-z0-9_]{3,64}", username):
            return None
        candidate = await ChatModel.find_one(
            ChatModel.type == ChatType.private,
            {"username": {"$regex": f"^{re.escape(username)}$", "$options": "i"}},
        )
        if candidate is None or candidate.tid <= 0 or candidate.tid not in context.message_author_tids:
            return None
        try:
            member = await context.services.bot.get_chat_member(context.chat_tid, candidate.tid)
        except TelegramAPIError:
            return None
        if member.status in _NON_MEMBER_STATUSES:
            return None
        return candidate.tid

    if context.speaker_reference_decoder is None or raw.startswith("tg://"):
        return None
    normalized = f"[{raw}]" if re.fullmatch(r"[A-Z]{2,}", raw) else raw
    decoded = context.speaker_reference_decoder(normalized)
    match = re.fullmatch(r"tg://user\?id=(\d+)", decoded)
    if match is None:
        return None
    target_tid = int(match[1])
    if target_tid == context.user_tid:
        return target_tid
    if context.chat_tid == context.user_tid or target_tid not in context.message_author_tids:
        return None
    return target_tid


async def get_profile_picture_for_user(
    ctx: RunContext[SophieAIToolContext],
    person: str | None = None,
) -> ToolReturn | str:
    """Fetch the current Telegram profile picture of an author in the conversation.

    Args:
        ctx: Runtime context for this foreground request.
        person: Speaker ID from an authored message ([AA], AA, uN) or that chat member's @username.
            Omit to inspect the requesting user's own profile picture.
    """
    context = ctx.deps
    session = context.image_generation
    if session is None or context.user_tid is None or not context.user_text:
        return _("Profile picture inspection is only available for a direct user request.")

    async with track_ai_tool("get_profile_picture"):
        if not mode_allows(context.mode, AIModelPurpose.image_generation):
            return _("Profile picture inspection is not available in this chat mode.")
        if not await is_enabled(
            "ai_chatbot_image_generation",
            chat_tid=context.chat_tid,
            redis=context.services.redis,
        ):
            return _("Profile picture inspection is not enabled for this chat.")
        if not await AIUsageModel.is_pro(context.chat_iid):
            return _("Profile picture inspection requires Pro for this chat.")

        target_tid = await _resolve_target_user_tid(context, person)
        if target_tid is None:
            return _("Use the speaker ID of someone with a message in the conversation, or omit person for yourself.")

        if existing_id := session.reference_ids_by_user.get(target_tid):
            cached = session.references[existing_id]
            return ToolReturn(
                return_value=str(
                    Template(
                        _(
                            "Profile picture already loaded as reference '{reference_id}'. "
                            "You can describe it or pass it in generate_image reference_ids."
                        ),
                        reference_id=existing_id,
                    )
                ),
                content=[
                    f"Profile picture ({existing_id}):",
                    BinaryContent(data=cached.data, media_type=cached.media_type),
                ],
            )

        if len(session.references) >= MAX_REFERENCE_IMAGES:
            return str(
                Template(
                    _("At most {limit} profile pictures can be inspected per request."),
                    limit=MAX_REFERENCE_IMAGES,
                )
            )

        bot = context.services.bot
        try:
            profile_photos = await bot.get_user_profile_photos(user_id=target_tid, limit=1)
        except TelegramAPIError as error:
            log.warning("Failed to fetch Telegram profile photos", error_type=type(error).__name__)
            return _("Could not fetch the user's profile picture from Telegram.")

        if not profile_photos.photos or not profile_photos.photos[0]:
            return _("No visible profile picture is available for this user.")

        candidates = [
            photo_size
            for photo_size in profile_photos.photos[0]
            if (photo_size.file_size or 0) <= MAX_PROFILE_PHOTO_BYTES
        ]
        if not candidates:
            return _("The user's profile picture is too large to inspect.")

        try:
            downloaded = await bot.download(candidates[-1].file_id)
        except TelegramAPIError as error:
            log.warning("Failed to download Telegram profile photo", error_type=type(error).__name__)
            return _("Could not download the user's profile picture from Telegram.")

        if downloaded is None:
            return _("Could not download the user's profile picture from Telegram.")
        photo_bytes = downloaded.read()
        if not photo_bytes or len(photo_bytes) > MAX_PROFILE_PHOTO_BYTES:
            return _("The user's profile picture could not be read or is too large.")

        media_type = detect_image_media_type(photo_bytes)
        reference_id = session.add_reference(target_tid, photo_bytes, media_type)
        if reference_id is None:
            return str(
                Template(
                    _("At most {limit} profile pictures can be inspected per request."),
                    limit=MAX_REFERENCE_IMAGES,
                )
            )

    return ToolReturn(
        return_value=str(
            Template(
                _(
                    "Profile picture loaded as reference '{reference_id}'. "
                    "You can describe it or pass it in generate_image reference_ids."
                ),
                reference_id=reference_id,
            )
        ),
        content=[
            f"Profile picture ({reference_id}):",
            BinaryContent(data=photo_bytes, media_type=media_type),
        ],
    )


get_profile_picture_tool = Tool(
    get_profile_picture_for_user,
    name="get_profile_picture",
    description=(
        "View the current Telegram profile picture of a speaker with a message in the conversation, "
        "returning it for visual inspection and as a reference_id usable in generate_image."
    ),
    takes_ctx=True,
    docstring_format="google",
    require_parameter_descriptions=True,
)
