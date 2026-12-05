from __future__ import annotations

from datetime import datetime
from typing import Self

from beanie import PydanticObjectId
from pydantic import BaseModel, Field, model_validator

from sophie_bot.db.models.notes import NoteFile, NoteModel, SaveableParseMode
from sophie_bot.db.models.notes_buttons import Button
from sophie_bot.utils.api.schemas import RestSaveable, validate_rest_rich_payload
from src.telegram.services.telegram_media import ResolvedMedia
from src.telegram.utils.rich_message import StoredRichMessage


class NoteSummaryResponse(RestSaveable):
    id: PydanticObjectId | None = None
    names: tuple[str, ...]
    file: NoteFile | None
    parse_mode: SaveableParseMode | None
    description: str | None
    ai_description: bool
    note_group: str | None
    created_date: datetime | None
    edited_date: datetime | None

    @classmethod
    def from_model(cls, note: NoteModel) -> Self:
        return cls.model_validate(note)


class NoteResponse(NoteSummaryResponse):
    resolved_media: dict[str, ResolvedMedia] = Field(
        default_factory=dict,
        description="Resolved Telegram custom emoji and sticker metadata",
    )


class NotesListResponse(BaseModel):
    notes: list[NoteSummaryResponse]
    resolved_media: dict[str, ResolvedMedia] = Field(
        default_factory=dict,
        description="Resolved Telegram custom emoji and sticker metadata for all notes",
    )


class NoteCreate(RestSaveable):
    names: tuple[str, ...]
    file: NoteFile | None = None
    parse_mode: SaveableParseMode | None = SaveableParseMode.html
    description: str | None = None
    ai_description: bool = False
    note_group: str | None = None

    @model_validator(mode="after")
    def validate_rich_payload(self) -> NoteCreate:
        validate_rest_rich_payload(self)
        return self


class NoteUpdate(BaseModel):
    names: tuple[str, ...] | None = None
    text: str | None = None
    file: NoteFile | None = None
    files: list[NoteFile] | None = None
    buttons: list[list[Button]] | None = None
    parse_mode: SaveableParseMode | None = None
    preview: bool | None = None
    description: str | None = None
    rich_message: StoredRichMessage | None = None
    ai_description: bool | None = None
    note_group: str | None = None


class NoteSettingsUpdate(BaseModel):
    enabled: bool


class NoteSettingsResponse(BaseModel):
    enabled: bool
