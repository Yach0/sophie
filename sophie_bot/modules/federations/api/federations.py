from __future__ import annotations

from fastapi import APIRouter

from .routers import bans_router, chats_router, manage_router, subscriptions_router

router = APIRouter(tags=["federations"])
for child_router in (manage_router, chats_router, bans_router, subscriptions_router):
    router.include_router(child_router, prefix="/federations")
