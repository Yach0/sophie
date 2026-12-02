from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import ExitStack
from io import BytesIO
from unittest.mock import AsyncMock, patch

import pytest
from aiogram import Bot
from aiogram.methods import SendMediaGroup, SendPhoto, TelegramMethod
from aiogram.types import BufferedInputFile, InputMediaPhoto
from aiogram_test_framework import TestClient
from PIL import Image, ImageColor
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from sophie_bot.db.models import ChatModel
from sophie_bot.db.models.ai.ai_mode import AIMode, AIModeModel
from sophie_bot.modules.ai.utils.ai_model_plan import AIModelCandidate, build_model_plan
from tests.e2e.helpers import create_test_user_and_group, set_feature
from tests.e2e.test_ai_filter_reply_pipeline import _telegram_rich_response

_PREFIX = "Here is the process.\n\n"
_FENCE = "```mermaid\nflowchart LR\n    A[Start] --> B{Ready?} --> C([Finish])\n```"
_SEQUENCE = "```mermaid\nsequenceDiagram\n    Alice->>Bob: Continue\n```"
_EXPLANATION = ("Each stage needs an explicit confirmation before the process can continue. " * 24).strip()
_SUFFIX = "\n\nThe process has two steps."


@pytest.mark.parametrize(("enabled", "diagram_count"), [(False, 1), (True, 1), (True, 2)])
async def test_chatbot_mermaid_png_attachment(test_client: TestClient, enabled: bool, diagram_count: int) -> None:
    user, group, _user_model = await create_test_user_and_group(test_client)
    chat = await ChatModel.get_by_tid(group.id)
    assert chat is not None
    await AIModeModel.set_mode(chat, AIMode.support)
    await set_feature(test_client, "ai_moderation", False, chat_tid=group.id)
    if enabled:
        await set_feature(test_client, "ai_chatbot_mermaid_attachments", True, chat_tid=group.id)
    fences = f"{_FENCE}\n\n{_SEQUENCE}" if diagram_count == 2 else _FENCE

    async def stream(_messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[str]:
        assert ("Sophie renders up to two blocks" in (info.instructions or "")) is enabled
        yield _PREFIX
        yield fences
        yield f"\n\n{_EXPLANATION}{_SUFFIX}"

    def respond(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[TextPart(f"{_PREFIX}{fences}\n\n{_EXPLANATION}{_SUFFIX}")])

    photos: list[SendPhoto] = []
    albums: list[SendMediaGroup] = []

    async def capture[Result](
        make_request: Callable[[Bot, TelegramMethod[Result]], Awaitable[Result]],
        bot: Bot,
        method: TelegramMethod[Result],
    ) -> Result:
        if isinstance(method, SendPhoto):
            photos.append(method)
        elif isinstance(method, SendMediaGroup):
            albums.append(method)
        return await make_request(bot, method)

    model = FunctionModel(respond, stream_function=stream, model_name="gpt-4o")
    plan = build_model_plan([AIModelCandidate(model=model, model_name=model.model_name, context_window_tokens=32000)])
    with ExitStack() as stack:
        _telegram_rich_response(test_client, stack, bind_bot=True)
        stack.enter_context(patch("sophie_bot.modules.ai.utils.ai_run.get_ai_model", return_value=model))
        stack.enter_context(
            patch(
                "sophie_bot.modules.ai.utils.ai_chatbot_reply.get_chat_default_model_plan", AsyncMock(return_value=plan)
            )
        )
        stack.enter_context(
            patch("sophie_bot.modules.ai.utils.ai_quota.estimate_model_credit_cost", AsyncMock(return_value=0))
        )
        stack.enter_context(patch.object(test_client.bot, "send_chat_action", AsyncMock(return_value=True)))
        test_client.bot.session.middleware(capture)
        requests = await test_client.send_command(command="ai", args="Draw a diagram", from_user=user, chat=group)

    rich_replies = [request for request in requests if "rich_message" in request.params]
    final = rich_replies[-1]
    payload = final.params["rich_message"]["html"]
    assert _PREFIX.strip() in payload
    assert len(_EXPLANATION) > 1024
    assert _EXPLANATION in payload
    assert _SUFFIX.strip() in payload
    if not enabled:
        assert "flowchart LR" in payload
        assert not photos and not albums
        return

    assert all("flowchart LR" not in request.params["rich_message"]["html"] for request in rich_replies)
    assert "sequenceDiagram" not in payload
    assert "<img" not in payload
    if diagram_count == 1:
        assert len(photos) == 1 and not albums
        delivery = photos[0]
        assert delivery.caption is None
        photo = delivery.photo
    else:
        assert len(albums) == 1 and not photos
        delivery = albums[0]
        assert len(delivery.media) == 2
        flowchart, sequence = delivery.media
        assert isinstance(flowchart, InputMediaPhoto) and isinstance(sequence, InputMediaPhoto)
        assert flowchart.caption is None and sequence.caption is None
        photo = flowchart.media
        assert isinstance(sequence.media, BufferedInputFile)
        with Image.open(BytesIO(sequence.media.data)) as rendered:
            assert rendered.format == "PNG"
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
