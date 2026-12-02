import asyncio
import re
import sys
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import BufferedInputFile, InputMediaDocument, InputMediaPhoto, InputRichMessageMedia, Message
from markdown_it import MarkdownIt
from stfu_tg import Image, Pre, Slideshow

from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.logger import log

_MARKDOWN = MarkdownIt("commonmark", {"html": False})
MAX_MERMAID_DIAGRAMS = 5
_MAX_SOURCE_BYTES = 3600
_RENDER_TIMEOUT_SECONDS = 5
_RENDER_SLOTS = asyncio.Semaphore(2)
_RENDER_WORKER = Path(__file__).with_name("mermaid_render_worker.py")
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True, slots=True)
class MermaidAttachment:
    source: str
    png: bytes


def _mermaid_fences(text: str) -> Iterator[tuple[int, int, str, str]]:
    if "mermaid" not in text.lower():
        return
    for token in _MARKDOWN.parse(text):
        if token.type == "fence" and token.level == 0 and token.info.strip().casefold() == "mermaid" and token.map:
            start, end = token.map
            yield start, end, token.markup, token.content


def _markdown_lines(text: str) -> list[str]:
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def mermaid_preview_text(text: str) -> str:
    fence = next(_mermaid_fences(text), None)
    return "\n".join(_markdown_lines(text)[: fence[0]]) if fence is not None else text


async def _render_png(source: bytes) -> bytes | None:
    try:
        async with asyncio.timeout(_RENDER_TIMEOUT_SECONDS), _RENDER_SLOTS:
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-I",
                "-X",
                "utf8",
                str(_RENDER_WORKER),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                env={},
            )
            try:
                png, _ = await process.communicate(source)
            finally:
                if process.returncode is None:
                    with suppress(ProcessLookupError):
                        process.kill()
                    await process.communicate()
    except (OSError, TimeoutError) as error:
        log.warning("Mermaid attachment renderer failed", error_type=type(error).__name__)
        return None
    if process.returncode != 0 or not png.startswith(_PNG_SIGNATURE):
        log.info("Mermaid attachment render produced no image", returncode=process.returncode)
        return None
    return png


async def prepare_mermaid_attachments(text: str) -> tuple[str, tuple[MermaidAttachment, ...]]:
    lines = _markdown_lines(text)
    diagrams: list[MermaidAttachment] = []
    parts: list[str] = []
    cursor = 0
    attempts = 0
    for start, end, marker, content in _mermaid_fences(text):
        source = content.strip()
        closing_fence = rf" {{0,3}}{re.escape(marker[0])}{{{len(marker)},}}[ \t]*"
        if not source or not re.fullmatch(closing_fence, lines[end - 1]):
            continue
        encoded_source = source.encode()
        if len(encoded_source) > _MAX_SOURCE_BYTES or source.startswith("---") or "%%{" in source:
            continue
        attempts += 1
        if png := await _render_png(encoded_source):
            diagrams.append(MermaidAttachment(source, png))
            parts.extend(lines[cursor:start])
            parts.append("")
            cursor = end
        if attempts >= MAX_MERMAID_DIAGRAMS:
            break

    if not diagrams:
        return text, ()
    parts.extend(lines[cursor:])
    body = "\n".join(parts)
    return (body if body.strip() else _("Mermaid diagram")), tuple(diagrams)


def build_rich_mermaid_media(
    diagrams: tuple[MermaidAttachment, ...],
) -> tuple[Image | Slideshow, list[InputRichMessageMedia]]:
    media = [
        InputRichMessageMedia(
            id=f"mermaid-{index}",
            media=InputMediaPhoto(media=BufferedInputFile(diagram.png, filename=f"diagram-{index}.png")),
        )
        for index, diagram in enumerate(diagrams, 1)
    ]
    images = [Image(f"tg://photo?id={item.id}", alt=_("Mermaid diagram")) for item in media]
    return (images[0] if len(images) == 1 else Slideshow(*images)), media


async def send_mermaid_attachments(message: Message, diagrams: tuple[MermaidAttachment, ...]) -> None:
    if not diagrams:
        return
    images = [
        BufferedInputFile(diagram.png, filename=f"diagram-{index}.png") for index, diagram in enumerate(diagrams, 1)
    ]
    try:
        try:
            if len(images) == 1:
                await message.reply_photo(images[0])
            else:
                await message.reply_media_group([InputMediaPhoto(media=image) for image in images])
        except TelegramBadRequest:
            # Telegram imposes photo aspect ratio and permission limits on PNGs.
            if len(images) == 1:
                await message.reply_document(images[0])
            else:
                await message.reply_media_group([InputMediaDocument(media=image) for image in images])
    except TelegramAPIError as error:
        log.warning("Failed to send Mermaid attachments", error_type=type(error).__name__)
        for diagram in diagrams:
            try:
                await message.reply(Pre(diagram.source, language="mermaid").to_html(), parse_mode="HTML")
            except TelegramAPIError as fallback_error:
                log.warning("Failed to send Mermaid source", error_type=type(fallback_error).__name__)
