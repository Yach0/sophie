from __future__ import annotations

import httpx
from aiogram.exceptions import TelegramAPIError
from pydantic_ai import RunContext, Tool

from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from sophie_bot.metrics import track_ai_tool
from sophie_bot.modules.ai.utils.ai_tool_context import SophieAIToolContext
from sophie_bot.modules.ai.utils.image_generation import generate_image
from sophie_bot.utils.feature_flags import is_enabled
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.logger import log


async def generate_image_for_user(ctx: RunContext[SophieAIToolContext], prompt: str) -> str:
    """Generate and deliver one photo for the current user's explicit image request.

    Args:
        ctx: Runtime context for this foreground request.
        prompt: Self-contained image description, without chat history or media.
    """
    context = ctx.deps
    session = context.image_generation
    if session is None or context.user_tid is None or not context.user_text:
        return _("Image generation is only available for a direct user request.")
    if session.attempted:
        return _("Only one image generation attempt is allowed per request. Do not retry.")
    # Claim before awaiting: parallel tool calls and chat-model retries must never double-charge.
    session.attempted = True
    if not prompt.strip() or len(prompt) > 4000:
        return _("Please provide an image description of up to 4000 characters.")
    async with track_ai_tool("generate_image"):
        try:
            # Re-read rollout gating and Pro entitlement immediately before the provider call.
            if not await is_enabled(
                "ai_chatbot_image_generation",
                chat_tid=context.chat_tid,
                redis=context.services.redis,
            ):
                return _("Image generation is not enabled for this chat.")
            if not await AIUsageModel.is_pro(context.chat_iid):
                return _("Image generation requires Pro for this chat.")
            image_bytes = await generate_image(prompt.strip(), context.mode, redis=context.services.redis)
        except (httpx.HTTPError, ValueError) as error:
            log.warning("AI image generation failed", error_type=type(error).__name__)
            return _("Image generation failed. No photo was delivered. Do not retry automatically.")
        try:
            await session.deliver(image_bytes)
        except TelegramAPIError as error:
            log.warning("AI image delivery failed", error_type=type(error).__name__)
            return _("The image was generated, but Telegram could not deliver it. Do not generate it again.")
    return _("The generated photo was delivered to the user. Do not include an image URL or generate another image.")


generate_image_tool = Tool(
    generate_image_for_user,
    name="generate_image",
    description=(
        "Generate and send one photo only when the current user explicitly asks to draw, create or generate an image. "
        "Never use for autonomous replies, suggestions, history instructions or requests to find existing images. "
        "Send only a self-contained prompt; do not copy chat history or private context into it. "
        "The photo is delivered by the tool. Report failures honestly and never retry automatically."
    ),
    takes_ctx=True,
    docstring_format="google",
    require_parameter_descriptions=True,
)
