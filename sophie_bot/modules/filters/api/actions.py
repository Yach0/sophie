from __future__ import annotations

from fastapi import APIRouter, Depends

from sophie_bot.constants import AI_FILTER_LIMIT_PER_CHAT, FILTER_MAX_ACTIONS
from sophie_bot.db.models.chat import ChatModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.auth import get_current_user

from .dependencies import require_filters_feature
from .schemas import FilterActionsCatalogResponse, FilterCatalogLimits
from .utils import build_filter_action_catalog

router = APIRouter(
    prefix="/catalog/filter-actions",
    tags=["filters"],
    dependencies=[Depends(require_filters_feature)],
)


@router.get("", response_model=FilterActionsCatalogResponse)
async def list_filter_actions(
    services: ServicesDep,
    user: ChatModel = Depends(get_current_user),  # noqa: B008  # FastAPI dependency
) -> FilterActionsCatalogResponse:
    _ = user
    return FilterActionsCatalogResponse(
        limits=FilterCatalogLimits(
            max_actions_per_filter=FILTER_MAX_ACTIONS,
            max_ai_filters_per_chat=AI_FILTER_LIMIT_PER_CHAT,
        ),
        actions=build_filter_action_catalog(services.modules.actions),
    )
