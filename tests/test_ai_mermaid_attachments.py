from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendDocument, SendMediaGroup, SendPhoto
from aiogram.types import InputMediaDocument, InputMediaPhoto, Message

from src.telegram.modules.ai.utils.delivery import mermaid_attachments
from src.telegram.modules.ai.utils.delivery.mermaid_attachments import (
    MermaidAttachment,
    mermaid_preview_text,
    prepare_mermaid_attachments,
    send_mermaid_attachments,
)


@pytest.mark.parametrize(
    "text",
    [
        "```mermaid\nflowchart LR; A --> B",
        "````text\n```mermaid\nflowchart LR; A --> B\n```\n````",
        ":::details Code sample\n```mermaid\nflowchart LR; A --> B\n```\n:::",
        "```mermaid\n---\nconfig: {}\n---\nflowchart LR; A --> B\n```",
    ],
)
async def test_mermaid_does_not_render_incomplete_or_ineligible_blocks(
    monkeypatch: pytest.MonkeyPatch, text: str
) -> None:
    render = AsyncMock()
    monkeypatch.setattr(mermaid_attachments, "_render_png", render)

    assert await prepare_mermaid_attachments(text) == (text, (), 0)
    render.assert_not_called()


async def test_mermaid_preserves_failed_blocks_and_caps_render_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    render = AsyncMock(side_effect=[None, b"png", b"png", b"png", b"png"])
    monkeypatch.setattr(mermaid_attachments, "_render_png", render)
    failed = "```mermaid\ninvalid\n```"
    valid = "~~~Mermaid\nflowchart LR; A --> B\n~~~"
    skipped = "```mermaid\nflowchart LR; B --> C\n```"

    text, diagrams, offset = await prepare_mermaid_attachments("\n\n".join([failed, *([valid] * 4), skipped]))

    assert failed in text
    assert skipped in text
    assert text[:offset].strip() == failed
    assert "A --> B" not in text
    assert diagrams == (MermaidAttachment("flowchart LR; A --> B", b"png"),) * 4
    assert render.await_count == 5


def test_mermaid_preview_hides_incomplete_diagram_source() -> None:
    assert mermaid_preview_text("Introduction\n\n```mermaid\nflowchart LR; A -->") == "Introduction\n"


async def test_mermaid_attachment_falls_back_to_source_when_uploads_are_rejected() -> None:
    message = MagicMock(spec=Message)
    message.reply_photo = AsyncMock(side_effect=TelegramBadRequest(SendPhoto(chat_id=1, photo="file"), "rejected"))
    message.reply_document = AsyncMock(
        side_effect=TelegramBadRequest(SendDocument(chat_id=1, document="file"), "rejected")
    )
    message.reply = AsyncMock()

    await send_mermaid_attachments(message, (MermaidAttachment("flowchart LR; A[<test>] --> B", b"png"),))

    message.reply_photo.assert_awaited_once()
    message.reply_document.assert_awaited_once()
    message.reply.assert_awaited_once()
    assert "A[&lt;test&gt;]" in message.reply.await_args.args[0]


async def test_mermaid_album_falls_back_to_grouped_documents() -> None:
    message = MagicMock(spec=Message)
    rejected_album = SendMediaGroup(chat_id=1, media=[InputMediaPhoto(media="first"), InputMediaPhoto(media="second")])
    message.reply_media_group = AsyncMock(side_effect=[TelegramBadRequest(rejected_album, "rejected"), []])
    diagrams = (MermaidAttachment("first", b"first"), MermaidAttachment("second", b"second"))

    await send_mermaid_attachments(message, diagrams)

    photos, documents = (call.args[0] for call in message.reply_media_group.await_args_list)
    assert len(photos) == len(documents) == 2
    assert all(isinstance(item, InputMediaPhoto) for item in photos)
    assert all(isinstance(item, InputMediaDocument) for item in documents)
    assert [item.media.data for item in documents] == [b"first", b"second"]
    message.reply_photo.assert_not_called()
    message.reply_document.assert_not_called()
