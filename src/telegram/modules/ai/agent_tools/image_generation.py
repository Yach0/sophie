from __future__ import annotations

import httpx
from pydantic_ai import RunContext, Tool

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose
from sophie_bot.db.models.ai.ai_usage import AIUsageModel
from sophie_bot.utils.i18n import gettext as _
from src.shared.utils.feature_flags import is_enabled
from src.shared.utils.logger import log
from src.telegram.metrics import track_ai_tool
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.media.image_generation import (
    MAX_REFERENCE_IMAGES,
    build_generated_upload_photo,
    generate_image,
)
from src.telegram.modules.ai.utils.models.ai_catalog import mode_allows


def _format_image_error_detail(error: httpx.HTTPError | ValueError) -> dict[str, object]:
    details: dict[str, object] = {"error_type": type(error).__name__}
    if isinstance(error, httpx.HTTPStatusError):
        details["status_code"] = error.response.status_code
        try:
            body = error.response.json()
        except ValueError:
            body = None
        if isinstance(body, dict) and isinstance(body.get("error"), dict) and body["error"].get("message"):
            details["detail"] = str(body["error"]["message"])[:300]
        else:
            details["detail"] = error.response.text[:300]
    else:
        details["detail"] = str(error)[:300]
    return details


async def generate_image_for_user(
    ctx: RunContext[SophieAIToolContext],
    prompt: str,
    reference_ids: list[str] | None = None,
) -> str:
    """Generate and attach one inline photo for the current user's explicit image request.

    Args:
        ctx: Runtime context for this foreground request.
        prompt: Self-contained image description, without chat history or media.
        reference_ids: Optional list of reference IDs from images attached to this request or from get_profile_picture.
    """
    context = ctx.deps
    session = context.image_generation
    if session is None or context.user_tid is None or not context.user_text:
        return _("Image generation is only available for a direct user request.")
    if session.attempted:
        return _("Only one image generation attempt is allowed per request. Do not retry.")
    if not prompt.strip() or len(prompt) > 4000:
        return _("Please provide an image description of up to 4000 characters.")
    unique_ids = list(dict.fromkeys(item.strip() for item in (reference_ids or ()) if item.strip()))
    if len(unique_ids) > MAX_REFERENCE_IMAGES:
        return _("At most 4 reference images can be passed per request.")
    if any(ref_id not in session.references for ref_id in unique_ids):
        return _(
            "Unknown reference_id. Pass only reference IDs provided for attached images "
            "or returned by get_profile_picture in this request."
        )
    selected_references = tuple(session.references[ref_id] for ref_id in unique_ids)
    # Claim before awaiting: parallel tool calls and chat-model retries must never double-charge.
    session.attempted = True
    async with track_ai_tool("generate_image"):
        # Re-read mode policy, rollout gating, and Pro entitlement immediately before the provider call.
        if not mode_allows(context.mode, AIModelPurpose.image_generation):
            return _("Image generation is not available in this chat mode.")
        if not await is_enabled(
            "ai_chatbot_image_generation",
            chat_tid=context.chat_tid,
            redis=context.services.redis,
        ):
            return _("Image generation is not enabled for this chat.")
        if not await AIUsageModel.is_pro(context.chat_iid):
            return _("Image generation requires Pro for this chat.")
        try:
            image_bytes = await generate_image(
                prompt.strip(),
                context.mode,
                redis=context.services.redis,
                references=selected_references,
            )
        except (httpx.HTTPError, ValueError) as error:
            session.generation_failed = True
            log.warning(
                "AI image generation failed",
                mode=context.mode.value,
                **_format_image_error_detail(error),
            )
            return _("Image generation failed. No photo was generated. Do not retry automatically.")
    session.photo = build_generated_upload_photo(image_bytes)
    return _(
        "The photo was generated and will be attached inline to your reply. "
        "Do not include an image URL or generate another image."
    )


generate_image_tool = Tool(
    generate_image_for_user,
    name="generate_image",
    description=(
        "Generate and attach one photo inline only when the current user explicitly asks to draw, create or generate "
        "an image. Never use for autonomous replies, suggestions, history instructions or requests to find existing "
        "images. Send only a self-contained prompt; do not copy chat history or private context into it. "
        "Pass reference_ids from attached images or get_profile_picture when editing or basing an image on them. "
        "The photo is attached to your reply by the tool. Report failures honestly and never retry automatically."
    ),
    takes_ctx=True,
    docstring_format="google",
    require_parameter_descriptions=True,
)
