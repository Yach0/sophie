from __future__ import annotations

from typing import Annotated

from beanie.odm.operators.update.general import Set
from fastapi import APIRouter, Depends, HTTPException

from sophie_bot.db.models.locks import LocksModel
from sophie_bot.services.rest import get_services
from sophie_bot.utils.api.dependencies import ChangeInfoAdminDep, ChatDep
from src.telegram.modules.locks.utils.cache import invalidate_locks_cache
from src.telegram.modules.locks.utils.lock_types import is_supported_lock_type
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event
from src.telegram.services.application import ApplicationServices

from .schemas import LocksPayload, LocksResponse

router = APIRouter()


@router.put("/chats/{chat_iid}/locks", response_model=LocksResponse)
async def set_locked_types(
    chat: ChatDep,
    payload: LocksPayload,
    user: ChangeInfoAdminDep,
    services: Annotated[ApplicationServices, Depends(get_services)],
) -> LocksResponse:
    invalid = sorted({lock_type for lock_type in payload.locked if not is_supported_lock_type(lock_type)})
    if invalid:
        raise HTTPException(status_code=422, detail=f"Invalid lock types: {', '.join(invalid)}")
    locked = set(payload.locked)

    await LocksModel.find_one(LocksModel.chat.id == chat.iid).upsert(
        Set({"locked_types": locked}),
        on_insert=LocksModel(chat=chat, locked_types=locked),
    )
    await invalidate_locks_cache(chat.tid, redis=services.redis)

    await log_event(chat, user, LogEvent.LOCKS_UPDATED, {"locked": sorted(locked)})
    return LocksResponse(locked=sorted(locked))
