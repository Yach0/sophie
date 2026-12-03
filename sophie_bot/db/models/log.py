from datetime import UTC, datetime
from typing import Any, ClassVar

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from sophie_bot.db.models._link_type import Link
from sophie_bot.db.models.chat import ChatModel


class LogModel(Document):
    chat: Link[ChatModel]
    user: Link[ChatModel]
    event: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    details: dict[str, Any] = Field(default_factory=dict)

    class Settings:
        name = "logs"
        indexes: ClassVar = [IndexModel([("chat.$id", ASCENDING), ("timestamp", DESCENDING)])]
