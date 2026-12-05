from beanie import PydanticObjectId
from fastapi import APIRouter, HTTPException

from sophie_bot.db.models.warns import WarnModel
from sophie_bot.utils.api.dependencies import ChatDep, RestrictAdminDep
from src.telegram.modules.logging.events import LogEvent
from src.telegram.modules.logging.utils import log_event

router = APIRouter(tags=["warns"])


@router.delete("/chats/{chat_iid}/warns/{warn_iid}", status_code=204)
async def delete_warn(chat: ChatDep, warn_iid: PydanticObjectId, user: RestrictAdminDep) -> None:
    warn = await WarnModel.find_one(WarnModel.id == warn_iid, WarnModel.chat.id == chat.iid)
    if not warn:
        raise HTTPException(status_code=404, detail="Warning not found")

    await warn.delete()
    await log_event(chat, user, LogEvent.WARN_REMOVED, {"warn_iid": str(warn_iid)})
