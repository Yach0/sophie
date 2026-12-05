from __future__ import annotations

from fastapi import APIRouter

from sophie_bot.db.models.notes import CURRENT_SAVEABLE_VERSION, Saveable
from sophie_bot.db.models.rules import RulesModel
from sophie_bot.utils.api.dependencies import ChangeInfoAdminDep, ChatDep
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event

from .schemas import RulesPayload, RulesResponse

router = APIRouter()


@router.put("/chats/{chat_iid}/rules", response_model=RulesResponse)
async def set_rules(
    chat: ChatDep,
    payload: RulesPayload,
    user: ChangeInfoAdminDep,
) -> RulesResponse:
    if not payload.text and not payload.rich_message and not payload.file and not payload.files and not payload.buttons:
        await RulesModel.del_rules(chat.iid)
        await log_event(chat, user, LogEvent.RULES_UPDATED, {"cleared": True})
        return RulesResponse()

    saveable = Saveable(
        text=payload.text or "",
        file=payload.file,
        files=payload.files,
        buttons=payload.buttons,
        parse_mode=payload.parse_mode,
        preview=payload.preview,
        rich_message=payload.rich_message,
        version=CURRENT_SAVEABLE_VERSION,
    )
    rules = await RulesModel.set_rules(chat.iid, saveable)
    await log_event(chat, user, LogEvent.RULES_UPDATED)
    return RulesResponse.model_validate(rules)
