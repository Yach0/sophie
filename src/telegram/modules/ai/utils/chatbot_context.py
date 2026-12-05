from __future__ import annotations

import sentry_sdk
from aiogram.types import Message

from sophie_bot.utils.i18n import gettext as _
from src.shared.utils.feature_flags import get_value
from src.shared.utils.logger import log
from src.telegram.modules.ai.utils.ai_errors import AIErrorContext, ai_request_failed_from_error
from src.telegram.modules.ai.utils.ai_run import modern_context_candidates
from src.telegram.modules.ai.utils.ai_tokens import ModelTokenBudget, load_token_counter
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.chatbot_agent import coerce_usage_limit
from src.telegram.modules.ai.utils.models.ai_model_plan import AIModelPlan
from src.telegram.modules.ai.utils.modern_context import ActivityCallback, ModernContext


async def prepare_chatbot_history(
    message: Message,
    context: SophieAIToolContext,
    *,
    model_plan: AIModelPlan,
    request_context: str = "",
    on_activity: ActivityCallback | None = None,
) -> ModernContext:
    with sentry_sdk.start_span(name="Prepare chatbot history", attributes={"sentry.op": "ai.context"}) as span:
        configured_budget = int(
            await get_value("ai_chatbot_modern_context_tokens", chat_tid=context.chat_tid, redis=context.services.redis)
        )
        output_budget = (
            coerce_usage_limit(
                await get_value(
                    "ai_chatbot_response_tokens_limit", chat_tid=context.chat_tid, redis=context.services.redis
                )
            )
            or 2048
        )
        try:
            candidates = modern_context_candidates(model_plan)
        except ValueError as error:
            log.error("Modern chatbot context configuration is invalid: %s", error)
            raise ai_request_failed_from_error(
                error,
                AIErrorContext(operation="context"),
                user_facing_message=_(
                    "AI context is not configured correctly. Ask the bot operator to configure "
                    "context_window_tokens for every chatbot model, including the fallback model."
                ),
            ) from error
        # Provider-specific tool schemas and chat templates are not exact local text
        # counts; leave explicit headroom, in addition to media/message framing allowances.
        token_budgets = [
            ModelTokenBudget.for_model(
                await load_token_counter(candidate.model.model_name),
                candidate.require_context_window_tokens(),
                configured_budget,
                output_budget,
            )
            for candidate in candidates
        ]
        history = await ModernContext.build(
            message,
            context,
            token_budget=token_budgets[0].input_tokens,
            token_budgets=token_budgets,
            request_context=request_context,
            on_activity=on_activity,
        )
        span.set_attribute("ai.mode", context.mode.value)
        span.set_attribute("ai.history_messages", len(history.message_history))
        return history
