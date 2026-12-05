from __future__ import annotations

from datetime import datetime
from typing import Annotated

from beanie.odm.operators.find.comparison import In
from fastapi import APIRouter, Query
from pydantic import BaseModel

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.log import LogModel
from sophie_bot.utils.api.dependencies import ChatDep, ReadAdminDep
from src.telegram.modules.logging.events import LOG_EVENT_STRINGS

router = APIRouter(prefix="/chats/{chat_iid}/logs", tags=["logging"])


class LogResponse(BaseModel):
    id: str
    user_id: int
    user_name: str
    event: str
    event_display: str
    timestamp: datetime
    details: dict


class LogsPageResponse(BaseModel):
    items: list[LogResponse]
    total: int
    limit: int
    offset: int
    has_more: bool


@router.get("")
async def get_chat_logs(
    chat: ChatDep,
    _user: ReadAdminDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LogsPageResponse:
    total = await LogModel.find(LogModel.chat.id == chat.iid).count()
    logs = (
        await LogModel.find(LogModel.chat.id == chat.iid, fetch_links=False)
        .sort("-timestamp")
        .skip(offset)
        .limit(limit)
        .to_list()
    )
    user_ids = list({log.user.to_ref().id for log in logs})
    users = await ChatModel.find(In(ChatModel.iid, user_ids)).to_list() if user_ids else []
    users_by_id = {user.iid: user for user in users}

    response = []
    for log in logs:
        user = users_by_id.get(log.user.to_ref().id)

        response.append(
            LogResponse(
                id=str(log.id),
                user_id=user.tid if user else 0,
                user_name=user.first_name_or_title if user else "Unknown",
                event=log.event,
                event_display=str(LOG_EVENT_STRINGS.get(log.event, log.event)),
                timestamp=log.timestamp,
                details=log.details,
            )
        )

    return LogsPageResponse(
        items=response, total=total, limit=limit, offset=offset, has_more=offset + len(response) < total
    )
