from fastapi import APIRouter

from .create import router as create_router
from .delete import router as delete_router
from .get import router as get_router
from .settings import router as settings_router
from .update import router as update_router

notes_router = APIRouter(tags=["notes"])
for router in (settings_router, get_router, create_router, update_router, delete_router):
    notes_router.include_router(router, prefix="/chats/{chat_iid}/notes")

__all__ = ["notes_router"]
