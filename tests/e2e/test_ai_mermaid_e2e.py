from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import ExitStack
from io import BytesIO
from unittest.mock import AsyncMock, patch

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import EditMessageText, SendMediaGroup, SendPhoto, SendRichMessage, TelegramMethod
from aiogram.types import BufferedInputFile, InputMediaPhoto, InputRichMessage
from aiogram_test_framework import TestClient
from PIL import Image, ImageColor
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from sophie_bot.db.models import ChatModel
from sophie_bot.db.models.ai.ai_mode import AIMode, AIModeModel
from src.telegram.modules.ai.utils.cache_messages import get_cached_messages
from src.telegram.modules.ai.utils.chatbot_response import TELEGRAM_MESSAGE_SAFE_LIMIT
from src.telegram.modules.ai.utils.models.ai_model_plan import AIModelCandidate, build_model_plan
from tests.e2e.helpers import create_test_user_and_group, set_feature
from tests.e2e.test_ai_filter_reply_pipeline import _telegram_rich_response

_PREFIX = "Here is the process.\n\n"
_FENCE = "```mermaid\nflowchart LR\n    A[Start] --> B{Ready?} --> C([Finish])\n```"
_SEQUENCE = "```mermaid\nsequenceDiagram\n    Alice->>Bob: Continue\n```"
_EXPLANATION = ("Each stage needs an explicit confirmation before the process can continue. " * 24).strip()
_SUFFIX = "\n\nThe process has two steps."


@pytest.mark.parametrize(
    ("enabled", "diagram_count", "reject_inline", "streaming", "near_limit"),
    [
        (False, 1, False, True, False),
        (True, 1, False, False, False),
        (True, 5, False, True, True),
        (True, 1, True, False, False),
        (True, 1, True, True, False),
        (True, 5, True, True, True),
    ],
)
async def test_chatbot_mermaid_delivery(
    test_client: TestClient, enabled: bool, diagram_count: int, reject_inline: bool, streaming: bool, near_limit: bool
) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    await AIModeModel.set_mode(chat, AIMode.support)
    await set_feature(test_client, "ai_moderation", False, chat_tid=group.id)
    if enabled:
        await set_feature(test_client, "ai_chatbot_mermaid_attachments", True, chat_tid=group.id)
    fences = "\n\n".join([_FENCE, *([_SEQUENCE] * (diagram_count - 1))])
    explanation = ("Step continues. " * 228).strip() if near_limit else _EXPLANATION

    async def stream(_messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[str]:
        assert ("Sophie renders up to 5 Mermaid blocks" in (info.instructions or "")) is enabled
        yield _PREFIX
        yield fences
        yield f"\n\n{explanation}{_SUFFIX}"

    def respond(_messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        assert ("Sophie renders up to 5 Mermaid blocks" in (info.instructions or "")) is enabled
        return ModelResponse(parts=[TextPart(f"{_PREFIX}{fences}\n\n{explanation}{_SUFFIX}")])

    photos: list[SendPhoto] = []
    albums: list[SendMediaGroup] = []
    inline_replies: list[InputRichMessage] = []

    async def capture[Result](
        make_request: Callable[[Bot, TelegramMethod[Result]], Awaitable[Result]],
        bot: Bot,
        method: TelegramMethod[Result],
    ) -> Result:
        if isinstance(method, SendPhoto):
            photos.append(method)
        elif isinstance(method, SendMediaGroup):
            albums.append(method)
        elif (
            isinstance(method, (SendRichMessage, EditMessageText)) and method.rich_message and method.rich_message.media
        ):
            inline_replies.append(method.rich_message)
            if reject_inline:
                raise TelegramBadRequest(method, "RICH_MESSAGE_PHOTO_URL_INVALID")
        return await make_request(bot, method)

    model = FunctionModel(respond, stream_function=stream, model_name="gpt-4o")
    plan = build_model_plan([AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32000)])
    with ExitStack() as stack:
        _telegram_rich_response(test_client, stack, bind_bot=True)
        stack.enter_context(patch("src.telegram.modules.ai.utils.ai_run.get_ai_model", return_value=model))
        stack.enter_context(
            patch(
                "src.telegram.modules.ai.utils.ai_chatbot_reply.get_chat_default_model_plan", AsyncMock(return_value=plan)
            )
        )
        stack.enter_context(
            patch("src.telegram.modules.ai.utils.ai_quota.estimate_model_credit_cost", AsyncMock(return_value=0))
        )
        stack.enter_context(patch.object(test_client.bot, "send_chat_action", AsyncMock(return_value=True)))
        if not streaming:
            stack.enter_context(
                patch(
                    "src.telegram.modules.ai.utils.ai_chatbot_reply.build_message_streamer", AsyncMock(return_value=None)
                )
            )
        middleware = test_client.bot.session.middleware
        middleware.register(capture)
        stack.callback(middleware.unregister, capture)
        requests = await test_client.send_command(command="ai", args="Draw a diagram", from_user=user, chat=group)

    rich_replies = [request for request in requests if "rich_message" in request.params]
    final = rich_replies[-1]
    payload = final.params["rich_message"]["html"]
    assert _PREFIX.strip() in payload
    assert len(explanation) > 1024
    if not near_limit or reject_inline:
        assert explanation in payload
        assert _SUFFIX.strip() in payload
    if not enabled:
        assert "flowchart LR" in payload
        assert not photos and not albums and not inline_replies
        return

    assert all("flowchart LR" not in request.params["rich_message"]["html"] for request in rich_replies)
    assert "sequenceDiagram" not in payload
    assert len(inline_replies) == 1
    inline = inline_replies[0]
    assert inline.html is not None and inline.media is not None
    assert len(inline.html) <= TELEGRAM_MESSAGE_SAFE_LIMIT
    assert inline.html.index(_PREFIX.strip()) < inline.html.index("<img") < inline.html.index(explanation[:80])
    if near_limit:
        assert explanation not in inline.html
        assert "..." in inline.html
        assert final.response is not None
        redis = test_client.dispatcher.workflow_data["services"].redis
        cached = await get_cached_messages(group.id, redis=redis)
        body = next(item.text for item in cached if item.message_id == final.response.message_id)
        assert body is not None and "<img" not in body
        if reject_inline:
            assert explanation in body
        else:
            assert explanation not in body and "..." in body
    assert len(inline.media) == diagram_count
    assert ("<tg-slideshow>" in inline.html) == (diagram_count > 1)
    for index, item in enumerate(inline.media, 1):
        assert item.id == f"mermaid-{index}"
        assert f'tg://photo?id={item.id}"' in inline.html
        assert isinstance(item.media, InputMediaPhoto) and isinstance(item.media.media, BufferedInputFile)
        with Image.open(BytesIO(item.media.media.data)) as rendered:
            assert rendered.format == "PNG"

    if not reject_inline:
        assert "<img" in payload
        assert not photos and not albums
        return

    assert "<img" not in payload
    if diagram_count == 1:
        assert len(photos) == 1 and not albums
        delivery = photos[0]
        assert delivery.caption is None
        photo = delivery.photo
    else:
        assert len(albums) == 1 and not photos
        delivery = albums[0]
        assert len(delivery.media) == diagram_count
        for item in delivery.media:
            assert isinstance(item, InputMediaPhoto) and item.caption is None
            assert isinstance(item.media, BufferedInputFile)
            with Image.open(BytesIO(item.media.data)) as rendered:
                assert rendered.format == "PNG"
        photo = delivery.media[0].media
    assert final.response is not None
    assert delivery.reply_parameters is not None
    assert delivery.reply_parameters.message_id == final.response.message_id
    assert isinstance(photo, BufferedInputFile)
    with Image.open(BytesIO(photo.data)) as rendered:
        assert rendered.format == "PNG"
        image = rendered.convert("RGB")
        assert image.width > image.height
        assert max(image.size) <= 1400
        assert image.getpixel((0, 0)) == (0, 0, 0)
        colors = set(image.get_flattened_data())
        assert {ImageColor.getrgb(color) for color in ("#303038", "#493B58", "#324941")} <= colors
