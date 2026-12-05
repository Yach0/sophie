from collections.abc import Awaitable, Callable, Sequence
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import (
    BufferedInputFile,
    InputMediaDocument,
    InputMediaPhoto,
    InputRichMessage,
    InputRichMessageMedia,
    Message,
)
from stfu_tg import RichPayload, Slideshow, UploadPhoto

from src.shared.utils.logger import log


def build_rich_photo_block(photos: Sequence[UploadPhoto]) -> UploadPhoto | Slideshow:
    if not photos:
        raise ValueError("At least one photo is required")
    return photos[0] if len(photos) == 1 else Slideshow(*photos)


async def send_photo_attachments(message: Message, photos: Sequence[UploadPhoto]) -> bool:
    if not photos:
        return True
    images = [BufferedInputFile(photo.upload.data, filename=photo.upload.filename) for photo in photos]
    try:
        try:
            if len(images) == 1:
                await message.reply_photo(images[0])
            else:
                await message.reply_media_group([InputMediaPhoto(media=image) for image in images])
        except TelegramBadRequest:
            # Telegram imposes photo aspect ratio and permission limits on uploaded images.
            if len(images) == 1:
                await message.reply_document(images[0])
            else:
                await message.reply_media_group([InputMediaDocument(media=image) for image in images])
    except TelegramAPIError as error:
        log.warning("Failed to send photo attachments", error_type=type(error).__name__)
        return False
    return True


def rich_photo_uploads(payload: RichPayload) -> list[InputRichMessageMedia] | None:
    return [
        InputRichMessageMedia(
            id=photo.id,
            media=InputMediaPhoto(media=BufferedInputFile(photo.data, filename=photo.filename)),
        )
        for photo in payload.photos
    ] or None


class _PhotoLinkParser(HTMLParser):
    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=False)
        self.source = source
        self.line_starts = [0] + [index + 1 for index, character in enumerate(source) if character == "\n"]
        self.cursor = 0
        self.parts: list[str] = []
        self.replaced = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "img":
            return
        attributes = dict(attrs)
        source = attributes.get("src") or ""
        label = escape(attributes.get("alt") or source)
        try:
            url = urlsplit(source)
            is_web_url = (
                url.scheme.lower() in {"http", "https"}
                and bool(url.hostname)
                and not any(character.isspace() or ord(character) < 32 for character in source)
            )
        except ValueError:
            is_web_url = False
        replacement = f'<a href="{escape(source, quote=True)}">{label}</a>' if is_web_url else label
        if "tg-spoiler" in attributes:
            replacement = f"<tg-spoiler>{replacement}</tg-spoiler>"
        line, column = self.getpos()
        start = self.line_starts[line - 1] + column
        raw_tag = self.get_starttag_text()
        assert raw_tag is not None
        self.parts.extend((self.source[self.cursor : start], replacement))
        self.cursor = start + len(raw_tag)
        self.replaced = True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def render(self) -> str:
        self.feed(self.source)
        self.close()
        self.parts.append(self.source[self.cursor :])
        return "".join(self.parts)


async def with_photo_url_fallback[Result](
    rich_html: str,
    send: Callable[[InputRichMessage], Awaitable[Result]],
    *,
    on_delivered: Callable[[str], None] | None = None,
    media: list[InputRichMessageMedia] | None = None,
) -> Result:
    """Retry a rejected AI photo payload once as links, preserving the rest of the answer."""
    delivered_html = rich_html
    try:
        result = await send(InputRichMessage(html=rich_html, media=media))
    except TelegramBadRequest as error:
        if media or error.message.removeprefix("Bad Request: ") != "RICH_MESSAGE_PHOTO_URL_INVALID":
            raise
        parser = _PhotoLinkParser(rich_html)
        fallback = parser.render()
        if not parser.replaced:
            raise
        log.info("Telegram rejected AI photo URLs; retrying with image links")
        result = await send(InputRichMessage(html=fallback))
        delivered_html = fallback
    if on_delivered is not None:
        on_delivered(delivered_html)
    return result
