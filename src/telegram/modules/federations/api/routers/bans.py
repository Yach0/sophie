from __future__ import annotations

from typing import Annotated

from beanie.odm.operators.find.comparison import In
from fastapi import APIRouter, Depends, HTTPException, Query, status

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.federations import FederationBan
from sophie_bot.db.models.federations_enums import FederationTaskType
from sophie_bot.services.rest import get_services
from sophie_bot.utils.api.auth import CurrentAuth
from src.telegram.modules.federations.exceptions import FederationBanValidationError
from src.telegram.modules.federations.services import FederationBanService, FederationManageService
from src.telegram.modules.federations.services.propagation import banned_chat_iids, schedule_ban_propagation
from src.telegram.services.application import ApplicationServices

from ..schemas import FederationBanCreate, FederationBanResponse, FederationBansPageResponse
from .common import _require_ban_id, _require_federation_admin

router = APIRouter()
ServicesDep = Annotated[ApplicationServices, Depends(get_services)]


@router.get("/{fed_id}/bans")
async def list_federation_bans(
    fed_id: str,
    auth: CurrentAuth,
    limit: int = Query(50, ge=1, le=200, description="Maximum number of bans to return"),
    offset: int = Query(0, ge=0, description="Number of bans to skip"),
) -> FederationBansPageResponse:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_admin(federation, auth)

    total = await FederationBan.find(FederationBan.fed_id == fed_id).count()
    bans = await FederationBanService.get_federation_bans(fed_id, limit=limit, offset=offset)
    items = await _serialize_bans(bans)
    return FederationBansPageResponse(
        items=items, total=total, limit=limit, offset=offset, has_more=offset + len(items) < total
    )


async def _serialize_bans(bans: list[FederationBan]) -> list[FederationBanResponse]:
    if not bans:
        return []
    linked_ids = {ban.by.to_ref().id for ban in bans}
    linked_ids.update(chat.to_ref().id for ban in bans for chat in ban.banned_chats or [])
    chats = await ChatModel.find(In(ChatModel.iid, list(linked_ids))).to_list()
    tids = {chat.iid: chat.tid for chat in chats}
    return [
        FederationBanResponse(
            ban_iid=_require_ban_id(ban),
            user_id=ban.user_id,
            banned_chats=[tids[chat_id] for chat in ban.banned_chats or [] if (chat_id := chat.to_ref().id) in tids],
            time=ban.time,
            by=tids.get(ban.by.to_ref().id, 0),
            reason=ban.reason,
            origin_fed=ban.origin_fed,
        )
        for ban in bans
    ]


@router.post("/{fed_id}/bans", response_model=FederationBanResponse)
async def ban_user(
    fed_id: str,
    payload: FederationBanCreate,
    auth: CurrentAuth,
    services: ServicesDep,
) -> FederationBanResponse:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_admin(federation, auth)

    target_user = await ChatModel.get_by_tid(payload.user_id)
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found")

    try:
        ban = await FederationBanService.ban_user(
            federation,
            payload.user_id,
            auth.user.iid,
            payload.reason,
            redis=services.redis,
        )
    except FederationBanValidationError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    await schedule_ban_propagation(ban, auth.user, FederationTaskType.BAN)

    items = await _serialize_bans([ban])
    return items[0]


@router.delete("/{fed_id}/bans/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unban_user(
    fed_id: str,
    user_id: int,
    auth: CurrentAuth,
    services: ServicesDep,
) -> None:
    federation = await FederationManageService.get_federation_by_id(fed_id)
    if not federation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Federation not found")
    await _require_federation_admin(federation, auth)

    ban = await FederationBanService.is_user_banned(fed_id, user_id)
    if ban is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ban not found")
    unban_chat_iids = banned_chat_iids(ban)
    success, ban_info = await FederationBanService.unban_user(fed_id, user_id, redis=services.redis)
    if not success and ban_info:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ban originated from subscription")
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ban not found")
    await schedule_ban_propagation(ban, auth.user, FederationTaskType.UNBAN, unban_chat_iids=unban_chat_iids)
