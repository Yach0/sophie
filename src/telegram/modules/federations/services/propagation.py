from datetime import UTC, datetime
from typing import Literal

from beanie import PydanticObjectId

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.federations import FederationBan, FederationTask
from sophie_bot.db.models.federations_enums import FederationTaskType
from src.telegram.modules.federations.services.common import normalize_chat_iids


def banned_chat_iids(ban: FederationBan) -> list[PydanticObjectId]:
    return normalize_chat_iids([chat.to_ref() for chat in ban.banned_chats])


async def schedule_ban_propagation(
    ban: FederationBan,
    actor: ChatModel,
    task_type: Literal[FederationTaskType.BAN, FederationTaskType.UNBAN],
    *,
    chat: ChatModel | None = None,
    current_chat_iid: PydanticObjectId | None = None,
    reply_chat_id: int | None = None,
    reply_message_id: int | None = None,
    silent: bool = False,
    banner_anonymous: bool = False,
    unban_chat_iids: list[PydanticObjectId] | None = None,
) -> None:
    await FederationTask(
        fed_id=ban.fed_id,
        task_type=task_type,
        target_user_id=ban.user_id,
        user=actor,
        chat=chat or actor,
        current_chat_iid=current_chat_iid,
        reply_chat_id=reply_chat_id,
        reply_message_id=reply_message_id,
        reason=ban.reason,
        original_message_text=ban.original_message_text,
        silent=silent,
        banner_anonymous=banner_anonymous,
        ban_id=ban.id if task_type == FederationTaskType.BAN else None,
        unban_chat_iids=unban_chat_iids or [],
        created_at=datetime.now(UTC),
    ).insert()
