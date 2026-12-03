from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from sophie_bot.db.models.chat import ChatModel
from sophie_bot.utils.api.auth import get_chat_or_404, rest_require_admin

ChatDep = Annotated[ChatModel, Depends(get_chat_or_404)]
ReadAdminDep = Annotated[ChatModel, Depends(rest_require_admin())]
ChangeInfoAdminDep = Annotated[ChatModel, Depends(rest_require_admin(permission="can_change_info"))]
RestrictAdminDep = Annotated[ChatModel, Depends(rest_require_admin(permission="can_restrict_members"))]
OwnerAdminDep = Annotated[ChatModel, Depends(rest_require_admin(require_owner=True))]
