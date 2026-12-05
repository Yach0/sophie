from __future__ import annotations

from beanie.odm.operators.update.general import Set
from fastapi import APIRouter, HTTPException

from sophie_bot.db.models.disabling import DisablingModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.dependencies import ChangeInfoAdminDep, ChatDep
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event

from .schemas import DisabledPayload, DisabledResponse

router = APIRouter()


@router.put("/chats/{chat_iid}/disabling", response_model=DisabledResponse)
async def set_disabled_commands(
    chat: ChatDep,
    payload: DisabledPayload,
    user: ChangeInfoAdminDep,
    services: ServicesDep,
) -> DisabledResponse:
    existing = set(await DisablingModel.get_disabled(chat.iid))
    allowed = set(services.modules.disableable_commands) | existing
    invalid = sorted(set(payload.disabled).difference(allowed))
    if invalid:
        raise HTTPException(status_code=422, detail=f"Invalid commands: {', '.join(invalid)}")
    to_disable = list(dict.fromkeys(payload.disabled))

    await DisablingModel.find_one(DisablingModel.chat.id == chat.iid).upsert(
        Set({"cmds": to_disable}),
        on_insert=DisablingModel(chat=chat, cmds=to_disable),
    )
    await log_event(chat, user, LogEvent.COMMAND_DISABLING_UPDATED, {"disabled": to_disable})
    return DisabledResponse(disabled=to_disable)
