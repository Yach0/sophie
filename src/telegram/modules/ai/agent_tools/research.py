from __future__ import annotations

from pydantic_ai import RunContext, Tool

from src.telegram.metrics import track_ai_tool
from src.telegram.modules.ai.json_schemas.research import ResearchFinalResponse
from src.telegram.modules.ai.utils.ai_tool_context import SophieAIToolContext
from src.telegram.modules.ai.utils.research import run_research_workflow


async def research_topic(ctx: RunContext[SophieAIToolContext], topic: str) -> ResearchFinalResponse:
    """Run multistage web research and return a summary with sources.

    Args:
        ctx: Runtime context for the current chat.
        topic: Topic or question to research.
    """
    async with track_ai_tool("research_topic"):
        result = await run_research_workflow(
            topic,
            ctx.deps.connection,
            progress_callback=ctx.deps.research_progress_callback,
            services=ctx.deps.services,
        )
        return result.response


research_topic_tool = Tool(
    research_topic,
    name="research_topic",
    description="Run multistage web research and return a summary with sources.",
    takes_ctx=True,
    docstring_format="google",
    require_parameter_descriptions=True,
)
