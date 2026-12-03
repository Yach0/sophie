from datetime import UTC, datetime
from typing import Annotated, ClassVar, Literal

from beanie import Document, Indexed, UpdateResponse
from beanie.odm.operators.find.comparison import Eq
from beanie.odm.operators.find.logical import Or
from beanie.odm.operators.update.general import Set
from pydantic import Field
from pymongo import IndexModel

from sophie_bot.db.models._link_type import Link
from sophie_bot.db.models.chat import ChatModel

AuthSource = Literal["user", "static_operator", "api_token"]


class RefreshTokenModel(Document):
    token_hash: Annotated[str, Indexed(unique=True)]
    user: Link[ChatModel]
    expires_at: datetime
    scopes: list[str] = Field(default_factory=list)
    auth_source: AuthSource = "user"
    credential_id: str | None = None
    session_expires_at: datetime | None = None
    family_id: Annotated[str, Indexed()] = Field(default_factory=lambda data: data["token_hash"])
    rotated_at: datetime | None = None
    replacement_token_hash: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "refresh_tokens"
        indexes: ClassVar = [
            IndexModel("expires_at", expireAfterSeconds=0),
        ]

    @classmethod
    async def claim_rotation(cls, token_hash: str, replacement_hash: str, now: datetime) -> "RefreshTokenModel | None":
        return await cls.find_one(
            cls.token_hash == token_hash,
            Eq(cls.rotated_at, None),
            cls.expires_at > now,
        ).update(
            Set({cls.rotated_at: now, cls.replacement_token_hash: replacement_hash}),
            response_type=UpdateResponse.NEW_DOCUMENT,
        )

    async def revoke_family(self) -> None:
        await RefreshTokenModel.find(
            Or(RefreshTokenModel.family_id == self.family_id, RefreshTokenModel.token_hash == self.family_id)
        ).delete()

    async def release_rotation(self) -> None:
        await RefreshTokenModel.find_one(
            RefreshTokenModel.id == self.id,
            RefreshTokenModel.replacement_token_hash == self.replacement_token_hash,
        ).update(Set({RefreshTokenModel.rotated_at: None, RefreshTokenModel.replacement_token_hash: None}))
