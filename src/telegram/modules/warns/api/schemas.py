from pydantic import BaseModel, Field

from sophie_bot.constants import WARN_MAX_ACTIONS
from src.telegram.shared.actions import StoredAction


class WarnResponse(BaseModel):
    id: str
    user_id: int
    admin_id: int | None = None
    reason: str | None
    date: str | None


class WarnSettingsResponse(BaseModel, from_attributes=True):
    max_warns: int
    expiration_seconds: int | None
    on_each_warn_actions: list[StoredAction]
    on_max_warn_actions: list[StoredAction]


class WarnSettingsUpdate(BaseModel):
    max_warns: int | None = Field(None, ge=2, le=10000)
    expiration_seconds: int | None = Field(None, ge=60, le=315360000)
    on_each_warn_actions: list[StoredAction] | None = Field(None, max_length=WARN_MAX_ACTIONS)
    on_max_warn_actions: list[StoredAction] | None = Field(None, max_length=WARN_MAX_ACTIONS)
