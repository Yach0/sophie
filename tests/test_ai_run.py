from __future__ import annotations

import json
from collections.abc import AsyncGenerator, AsyncIterable, AsyncIterator, Awaitable, Callable, Iterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Any, cast

import httpx2
import pytest
from openai import AsyncOpenAI
from pydantic import BaseModel
from pydantic_ai import (
    Agent,
    FunctionToolCallEvent,
    PartDeltaEvent,
    PartEndEvent,
    PartStartEvent,
    RunContext,
    TextPart,
    TextPartDelta,
    ThinkingPart,
    ThinkingPartDelta,
)
from pydantic_ai.exceptions import ModelHTTPError, UsageLimitExceeded
from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
    UserContent,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.openrouter import OpenRouterModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.openrouter import OpenRouterProvider
from pydantic_ai.usage import RunUsage, UsageLimits

from src.telegram.modules.ai.utils import ai_run
from src.telegram.modules.ai.utils.ai_errors import AIRequestFailed
from src.telegram.modules.ai.utils.ai_run import (
    AIRequestOptions,
    build_model_settings,
    run_ai_stream,
    run_ai_structured,
    run_ai_text,
)
from src.telegram.modules.ai.utils.models.ai_model_plan import (
    AIModelCandidate,
    AIModelPlan,
    build_model_plan,
    request_has_images,
)


@pytest.fixture(autouse=True)
def no_network_fallback(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> None:
    if request.node.name == "test_the_last_resort_is_not_tried_twice_for_a_second_reasoning_effort":
        return
    monkeypatch.setattr(ai_run, "_last_resort_candidate", lambda candidates: None)


class StructuredOutput(BaseModel):
    value: str


@pytest.fixture
def no_stream_debounce(monkeypatch: Any) -> Iterator[None]:
    """Emit every accumulated update, so assertions see the full callback sequence."""
    monkeypatch.setattr(ai_run, "_STREAM_DEBOUNCE_SECONDS", 0.0)
    yield


def _part_round(part_cls: Any, delta_cls: Any, chunks: tuple[str, ...]) -> list[Any]:
    """Events for one model response that streams a single part of the given kind."""
    return [
        PartStartEvent(index=0, part=part_cls(content="")),
        *(PartDeltaEvent(index=0, delta=delta_cls(content_delta=chunk)) for chunk in chunks),
        PartEndEvent(index=0, part=part_cls(content="".join(chunks))),
    ]


def text_round(*chunks: str) -> list[Any]:
    return _part_round(TextPart, TextPartDelta, chunks)


def thinking_round(*chunks: str) -> list[Any]:
    return _part_round(ThinkingPart, ThinkingPartDelta, chunks)


def tool_call(tool_name: str) -> FunctionToolCallEvent:
    return FunctionToolCallEvent(part=ToolCallPart(tool_name=tool_name, args={}))


class FakeRunResult:
    usage = RunUsage(input_tokens=1, output_tokens=2, requests=1)

    def __init__(self, output: str) -> None:
        self.output = output

    def all_messages(self) -> list[ModelRequest | ModelResponse]:
        return [ModelResponse(parts=[TextPart(content=self.output)])]

    def new_messages(self) -> list[ModelRequest | ModelResponse]:
        return [ModelResponse(parts=[TextPart(content=self.output)])]


class FakeRunAgent:
    def __init__(self, model: TestModel | None = None) -> None:
        self.model = model or TestModel()
        self.run_kwargs: dict[str, Any] | None = None

    async def run(self, **kwargs: Any) -> FakeRunResult:
        self.run_kwargs = kwargs
        return FakeRunResult("hello")


class FakeEventAgent:
    """Replays scripted events through a Pydantic AI event stream handler."""

    def __init__(self, events: list[Any], final_output: str, raises: Exception | None = None) -> None:
        self.model = TestModel()
        self.events = events
        self.final_output = final_output
        self.raises = raises
        self.run_kwargs: dict[str, Any] | None = None

    async def run(self, **kwargs: Any) -> FakeRunResult:
        self.run_kwargs = kwargs
        event_stream_handler = kwargs["event_stream_handler"]

        async def stream() -> AsyncIterable[Any]:
            for event in self.events:
                yield event
            if self.raises is not None:
                raise self.raises

        context = RunContext(
            deps=None,
            model=self.model,
            usage=RunUsage(),
            prompt=kwargs["user_prompt"],
            messages=list(kwargs.get("message_history") or []),
        )
        await event_stream_handler(context, stream())
        return FakeRunResult(self.final_output)


class FakeStreamResult:
    usage = RunUsage(input_tokens=1, output_tokens=2, requests=1)

    @staticmethod
    async def stream_text(delta: bool, debounce_by: float) -> AsyncIterable[str]:
        assert delta is True
        assert debounce_by == 0.2
        for chunk in ("hel", "lo"):
            yield chunk

    @staticmethod
    async def get_output() -> str:
        return "hello"

    @staticmethod
    def all_messages() -> list[ModelRequest | ModelResponse]:
        return []

    @staticmethod
    def new_messages() -> list[ModelRequest | ModelResponse]:
        return []


class FakeStreamingAgent:
    def __init__(self) -> None:
        self.model = TestModel()

    @asynccontextmanager
    async def run_stream(self, **kwargs: Any) -> AsyncGenerator[FakeStreamResult]:
        event_handler = kwargs["event_stream_handler"]
        await event_handler(
            None,
            _tool_events("search", "search", "notes"),
        )
        yield FakeStreamResult()


async def _tool_events(*tool_names: str) -> AsyncIterable[FunctionToolCallEvent]:
    for tool_name in tool_names:
        yield tool_call(tool_name)


def test_build_model_settings_injects_openai_extra_body() -> None:
    model_settings = build_model_settings(
        {"temperature": 0, "extra_body": {"existing": "kept"}},
        AIRequestOptions(user_tracking_id="chat-iid", session_id="session-id", service_tier="flex"),
    )

    assert model_settings == {
        "temperature": 0,
        "extra_body": {
            "existing": "kept",
            "user": "chat-iid",
            "session_id": "session-id",
            "service_tier": "flex",
        },
    }


async def test_run_ai_text_wraps_output_usage_and_messages() -> None:
    agent = Agent(TestModel(custom_output_text="hello"), output_type=str)

    result = await run_ai_text(agent, "Say hello")

    assert result.output == "hello"
    assert result.usage.requests == 1
    assert result.message_history
    assert result.retries == 0


async def test_nonstreamed_chatbot_reports_each_tool_execution() -> None:
    agent = FakeEventAgent([tool_call("web_search"), tool_call("web_search")], "Done")
    actions: list[str] = []

    async def on_before_tool_call(tool_name: str) -> None:
        actions.append(tool_name)

    result = await run_ai_text(
        cast(Agent[Any, str], agent),
        "Search twice",
        on_before_tool_call=on_before_tool_call,
    )

    assert result.output == "Done"
    assert actions == ["web_search", "web_search"]


async def test_run_ai_structured_wraps_typed_output() -> None:
    agent = Agent(TestModel(custom_output_args={"value": "ok"}), output_type=StructuredOutput)

    result = await run_ai_structured(agent, "Return structured output")

    assert result.output == StructuredOutput(value="ok")
    assert result.usage.total_tokens


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("model_limit", [None, 0, 11])
async def test_native_requests_preserve_provider_generation_ceiling(streaming: bool, model_limit: int | None) -> None:
    observed: list[dict[str, object]] = []

    def request(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        observed.append(dict(info.model_settings or {}))
        return ModelResponse(parts=[TextPart("bounded")])

    async def stream(messages: list[ModelMessage], info: AgentInfo) -> AsyncGenerator[str]:
        observed.append(dict(info.model_settings or {}))
        yield "bounded"

    model = FunctionModel(
        request, stream_function=stream, settings={"max_tokens": model_limit} if model_limit is not None else None
    )
    agent = Agent(model)
    if streaming:

        async def on_text(text: str) -> None:
            pass

        await run_ai_stream(agent, "hello", on_text, usage_limits=UsageLimits(output_tokens_limit=37))
    else:
        await run_ai_text(agent, "hello", usage_limits=UsageLimits(output_tokens_limit=37))
    assert observed == [{"max_tokens": model_limit if model_limit is not None else 37, "max_retries": 4, "timeout": 15}]


async def test_run_ai_stream_completes_tool_loop_and_uses_final_output(no_stream_debounce: None) -> None:
    streamed_text: list[str] = []
    tool_calls: list[str] = []

    async def on_text_stream(text: str) -> None:
        streamed_text.append(text)

    async def on_tool_call(tool_name: str) -> None:
        tool_calls.append(tool_name)

    agent = FakeEventAgent(
        events=[
            *text_round("Let me check ", "the docs."),
            tool_call("sophie_help"),
            tool_call("sophie_help"),
            *text_round("Antiflood ", "works like this."),
        ],
        final_output="Antiflood works like this.",
    )

    result = await run_ai_stream(
        cast(Agent[Any, str], agent),
        user_prompt="How does antiflood work?",
        on_text_stream=on_text_stream,
        on_tool_call=on_tool_call,
    )

    assert result.output == "Antiflood works like this."
    assert tool_calls == ["sophie_help"]
    assert streamed_text[-1] == result.output
    assert "Let me check the docs." in streamed_text


async def test_run_ai_stream_does_not_duplicate_restarted_text_part(no_stream_debounce: None) -> None:
    streamed_text: list[str] = []

    async def on_text_stream(text: str) -> None:
        streamed_text.append(text)

    formatted_answer = "Testing mode: *beep boop*"
    agent = FakeEventAgent(
        events=[
            *text_round(formatted_answer),
            *text_round("Testing mode: beep boop"),
        ],
        final_output=formatted_answer,
    )

    result = await run_ai_stream(
        cast(Agent[Any, str], agent),
        user_prompt="Reply once",
        on_text_stream=on_text_stream,
    )

    assert result.output == formatted_answer
    assert streamed_text[-1] == formatted_answer


async def test_run_ai_stream_forces_latest_text_before_a_tool_call() -> None:
    callback_order: list[tuple[str, str]] = []

    async def on_text_stream(text: str) -> None:
        callback_order.append(("text", text))

    async def on_tool_call(tool_name: str) -> None:
        callback_order.append(("tool", tool_name))

    agent = FakeEventAgent(
        events=[*text_round("Let me check ", "the docs."), tool_call("sophie_help")],
        final_output="Let me check the docs.",
    )

    await run_ai_stream(
        cast(Agent[Any, str], agent),
        user_prompt="How does antiflood work?",
        on_text_stream=on_text_stream,
        on_tool_call=on_tool_call,
    )

    tool_index = callback_order.index(("tool", "sophie_help"))
    assert callback_order[tool_index - 1] == ("text", "Let me check the docs.")


@pytest.mark.asyncio
async def test_run_ai_stream_flushes_reasoning_before_a_tool_call() -> None:
    callback_order: list[tuple[str, str]] = []

    async def on_text_stream(_text: str) -> None:
        return None

    async def on_reasoning_stream(text: str) -> None:
        callback_order.append(("reasoning", text))

    async def on_before_tool_call(tool_name: str) -> None:
        callback_order.append(("tool", tool_name))

    agent = FakeEventAgent(
        events=[
            *thinking_round("First five words ", "and the rest of the reasoning."),
            tool_call("web_search"),
            tool_call("sophie_help"),
        ],
        final_output="Answer",
    )

    await run_ai_stream(
        cast(Agent[Any, str], agent),
        user_prompt="Research this",
        on_text_stream=on_text_stream,
        on_reasoning_stream=on_reasoning_stream,
        on_before_tool_call=on_before_tool_call,
    )

    tool_index = callback_order.index(("tool", "web_search"))
    assert callback_order[tool_index - 1] == ("reasoning", "First five words and the rest of the reasoning.")
    assert callback_order.count(("reasoning", "First five words and the rest of the reasoning.")) == 1


async def test_run_ai_stream_routes_thinking_away_from_the_answer(no_stream_debounce: None) -> None:
    streamed_text: list[str] = []
    streamed_reasoning: list[str] = []

    async def on_text_stream(text: str) -> None:
        streamed_text.append(text)

    async def on_reasoning_stream(text: str) -> None:
        streamed_reasoning.append(text)

    agent = FakeEventAgent(
        events=[*thinking_round("The user ", "wants antiflood."), *text_round("Antiflood works.")],
        final_output="Antiflood works.",
    )

    result = await run_ai_stream(
        cast(Agent[Any, str], agent),
        user_prompt="How does antiflood work?",
        on_text_stream=on_text_stream,
        on_reasoning_stream=on_reasoning_stream,
    )

    assert result.output == "Antiflood works."
    assert streamed_reasoning[-1] == "The user wants antiflood."
    assert all("wants antiflood" not in text for text in streamed_text)


async def test_run_ai_stream_propagates_usage_limit_after_partial_stream(no_stream_debounce: None) -> None:
    agent = FakeEventAgent(
        events=text_round("Partial answer"),
        final_output="",
        raises=UsageLimitExceeded("request limit exceeded"),
    )
    streamed_text: list[str] = []

    async def on_text_stream(text: str) -> None:
        streamed_text.append(text)

    with pytest.raises(UsageLimitExceeded):
        await run_ai_stream(
            cast(Agent[Any, str], agent),
            user_prompt="How does antiflood work?",
            on_text_stream=on_text_stream,
        )

    assert streamed_text == ["Partial answer"]


class NamedTestModel(TestModel):
    """A ``TestModel`` that reports a name of its own.

    Every ``TestModel`` calls itself ``test``, and a chain identifies its models by name, so
    same-named stand-ins would look like one model to the last-resort dedup.
    """

    def __init__(self, model_name: str) -> None:
        super().__init__()
        self._name = model_name

    @property
    def model_name(self) -> str:
        return self._name


def candidate(
    model_name: str,
    *,
    supports_images: bool = True,
    service_tier: str | None = None,
) -> AIModelCandidate:
    return AIModelCandidate(
        model=NamedTestModel(model_name),
        model_name=model_name,
        supports_images=supports_images,
        service_tier=service_tier,
    )


async def run_chain(
    operation: Callable[[AIModelCandidate], Awaitable[str]],
    *candidates: AIModelCandidate,
) -> tuple[str, AIModelCandidate]:
    def request_for(active: AIModelCandidate) -> FunctionModel:
        async def request(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
            return ModelResponse(parts=[TextPart(await operation(active))])

        return FunctionModel(request, model_name=active.model_name)

    native_candidates = tuple(replace(active, model=request_for(active)) for active in candidates)
    plan = AIModelPlan(native_candidates)
    result = await run_ai_text(Agent(plan.primary), "hello", model_plan=plan)
    (served,) = [
        original
        for original, native in zip(candidates, native_candidates, strict=True)
        if native.model is result.served_model
    ]
    return result.output, served


def no_last_resort(monkeypatch: Any) -> None:
    """Drop the closing candidate, so a test asserts on exactly the chain it declared."""
    monkeypatch.setattr(ai_run, "_last_resort_candidate", lambda candidates: None)


async def test_a_usage_limit_stops_the_chain() -> None:
    """Sophie's own budget ended the run; the next model would only spend more of it."""
    attempted: list[AIModelCandidate] = []

    async def operation(active: AIModelCandidate) -> str:
        attempted.append(active)
        raise UsageLimitExceeded("request limit exceeded")

    with pytest.raises(UsageLimitExceeded):
        await run_chain(operation, candidate("primary"), candidate("backup"))
    assert len(attempted) == 1


async def test_an_empty_answer_hands_over_to_the_next_candidate() -> None:
    primary = candidate("primary")
    backup = candidate("backup")

    async def operation(active: AIModelCandidate) -> str:
        return "" if active is primary else "a real answer"

    result, served = await run_chain(operation, primary, backup)

    assert result == "a real answer"
    assert served is backup


async def test_the_last_candidates_empty_answer_is_returned() -> None:
    """An empty answer is still an answer; turning the end of the chain into an error would not be."""
    primary = candidate("primary")

    async def operation(active: AIModelCandidate) -> str:
        return " "

    result, served = await run_chain(operation, primary)

    assert result == " "
    assert served is primary


def test_the_agents_own_model_leads_and_the_last_resort_closes(monkeypatch: Any) -> None:
    agent_model = NamedTestModel("agent")
    last_resort = candidate("last-resort")
    monkeypatch.setattr(ai_run, "_last_resort_candidate", lambda candidates: last_resort)
    plan = AIModelPlan(candidates=(candidate("plan"),))

    resolved = ai_run.resolve_candidates(agent_model, plan, has_images=False)

    assert [item.model_name for item in resolved] == ["agent", "plan", "last-resort"]


def test_the_agents_model_keeps_the_settings_of_the_plan_entry_it_came_from(monkeypatch: Any) -> None:
    """Otherwise the primary would lose the tier its own role declared the moment plans got involved."""
    no_last_resort(monkeypatch)
    primary = candidate("primary", service_tier="flex")
    plan = AIModelPlan(candidates=(primary,))

    resolved = ai_run.resolve_candidates(primary.model, plan, has_images=False)

    assert resolved == [primary]


def test_a_candidate_ruled_out_for_images_cannot_return_through_the_agent(monkeypatch: Any) -> None:
    no_last_resort(monkeypatch)
    text_only = candidate("text-only", supports_images=False)
    visual = candidate("visual")
    plan = AIModelPlan(candidates=(text_only, visual))

    # The agent was built with the plan's primary, which is exactly the model an image turn must skip.
    assert ai_run.resolve_candidates(text_only.model, plan, has_images=True) == [visual]
    assert ai_run.resolve_candidates(text_only.model, plan, has_images=False) == [text_only, visual]


def test_a_hand_picked_model_the_plan_never_had_still_leads(monkeypatch: Any) -> None:
    """Only a model the plan deliberately ruled out is dropped; a caller's own choice is not."""
    no_last_resort(monkeypatch)
    hand_picked = NamedTestModel("hand-picked")
    visual = candidate("visual")
    plan = AIModelPlan(candidates=(visual,))

    resolved = ai_run.resolve_candidates(hand_picked, plan, has_images=True)

    assert [item.model_name for item in resolved] == ["hand-picked", "visual"]


def test_a_long_chain_is_capped(monkeypatch: Any) -> None:
    """An operator may declare more candidates than one request should ever wait through."""
    last_resort = candidate("last-resort")
    monkeypatch.setattr(ai_run, "_last_resort_candidate", lambda candidates: last_resort)
    plan = AIModelPlan(candidates=tuple(candidate(f"model-{index}") for index in range(6)))

    resolved = ai_run.resolve_candidates(plan.candidates[0].model, plan, has_images=False)

    assert len(resolved) == ai_run.AI_MAX_MODEL_ATTEMPTS
    # The cap never costs the safety net: the cheap model still closes the chain.
    assert resolved[-1] is last_resort


def test_the_last_resort_is_not_tried_twice_for_a_second_reasoning_effort(monkeypatch: Any) -> None:
    """A catalog entry for the last-resort model is the same upstream model, whatever effort it uses."""
    fallback_model = NamedTestModel("upstream/last-resort")
    monkeypatch.setattr(ai_run, "get_ai_model", lambda model_name: fallback_model)
    # Same catalog name, a different object because the role asked for another reasoning effort.
    role_entry = AIModelCandidate(
        model=NamedTestModel("upstream/last-resort"), model_name=ai_run.AI_FALLBACK_MODEL_NAME
    )

    assert ai_run._last_resort_candidate([role_entry]) is None
    assert ai_run._last_resort_candidate([candidate("something-else")]) is not None


def test_the_attempted_candidates_tier_is_the_one_sent_upstream() -> None:
    """Failover must not bill a second model at the first one's tier."""
    request_options = AIRequestOptions(session_id="s", service_tier="flex")

    inherited = ai_run._candidate_request_options(request_options, candidate("plain"))
    overridden = ai_run._candidate_request_options(request_options, candidate("priority", service_tier="priority"))
    opted_out = ai_run._candidate_request_options(request_options, candidate("free", service_tier="none"))

    assert inherited is request_options
    assert overridden is not None and overridden.service_tier == "priority"
    assert overridden.session_id == "s"
    assert opted_out is not None and opted_out.service_tier is None


def test_an_image_in_the_prompt_is_detected() -> None:
    png = BinaryContent(data=b"\x89PNG", media_type="image/png")

    assert request_has_images([png])
    assert request_has_images(["just text"]) is False
    assert request_has_images("just text") is False
    assert request_has_images(None) is False


def test_audio_is_not_an_image() -> None:
    """Audio reaches the model transcribed to text, which every candidate can read."""
    assert request_has_images([BinaryContent(data=b"RIFF", media_type="audio/wav")]) is False


def test_an_image_folded_into_the_history_is_detected() -> None:
    png = BinaryContent(data=b"\x89PNG", media_type="image/png")
    history = [ModelRequest(parts=[UserPromptPart(content=[png])])]

    assert request_has_images("follow-up question", history)


def test_a_plan_drops_a_model_that_already_appears_earlier() -> None:
    first = TestModel()
    duplicate = TestModel()
    plan = build_model_plan(
        [
            AIModelCandidate(model=first, model_name="same"),
            AIModelCandidate(model=duplicate, model_name="same"),
            AIModelCandidate(model=TestModel(), model_name="other"),
        ]
    )

    assert plan.model_names == ("same", "other")
    assert plan.primary is first


def test_an_empty_plan_cannot_serve_a_request() -> None:
    with pytest.raises(ValueError, match="no candidates"):
        _ = AIModelPlan().primary


def test_an_all_text_only_plan_still_tries_rather_than_refusing() -> None:
    """Better a model that may not see the image than no answer at all — the pre-filtering behaviour."""
    text_only = AIModelCandidate(model=TestModel(), model_name="text-only", supports_images=False)
    plan = AIModelPlan(candidates=(text_only,))

    assert plan.eligible(has_images=True) == (text_only,)


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("recovery", ["retry", "timeout", "fallback"])
async def test_request_recovery_keeps_completed_tool_results(streaming: bool, recovery: str) -> None:
    payloads: list[dict[str, object]] = []
    mutations: list[int] = []
    continuations: list[Sequence[ModelRequest | ModelResponse]] = []

    async def project(
        candidate: AIModelCandidate, continuation: Sequence[ModelRequest | ModelResponse]
    ) -> tuple[list[UserContent], list[ModelRequest | ModelResponse]]:
        continuations.append(continuation)
        return ["make the change"], [ModelRequest(parts=[UserPromptPart(candidate.model_name + " history")])]

    def handle(request: httpx2.Request) -> httpx2.Response:
        payload = json.loads(request.content)
        payloads.append(payload)
        if len(payloads) == 2:
            if recovery == "timeout":
                raise httpx2.ReadTimeout("Request timed out.", request=request)
            status = 503 if recovery == "retry" else 400
            return httpx2.Response(status, headers={"retry-after-ms": "1"}, json={"error": {"message": "unavailable"}})
        message: dict[str, object] = {"role": "assistant", "content": "done"}
        if len(payloads) == 1:
            call = {"id": "mutation", "type": "function", "function": {"name": "mutate", "arguments": '{"amount":1}'}}
            if streaming:
                call["index"] = 0
            message = {"role": "assistant", "tool_calls": [call]}
        else:
            assert any(
                message["role"] == "tool" and message["content"] == "completed" for message in payload["messages"]
            )
        response = {
            "id": "offline",
            "created": 0,
            "model": payload["model"],
            "object": "chat.completion.chunk" if streaming else "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "delta" if streaming else "message": message,
                    "finish_reason": "tool_calls" if "tool_calls" in message else "stop",
                }
            ],
        }
        if streaming:
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text="data: " + json.dumps(response) + "\n\ndata: [DONE]\n\n",
            )
        return httpx2.Response(200, json=response)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as client:
        provider = OpenAIProvider(api_key="offline", http_client=client)
        primary = OpenAIChatModel("primary", provider=provider, settings={"temperature": 0.1})
        backup = OpenAIChatModel("backup", provider=provider, settings={"temperature": 0.7})
        plan = AIModelPlan(
            (
                AIModelCandidate(primary, "primary", service_tier="flex"),
                AIModelCandidate(backup, "backup", service_tier="none"),
            )
        )
        agent = Agent(primary)

        @agent.tool_plain
        async def mutate(amount: int) -> str:
            mutations.append(amount)
            return "completed"

        async def on_text(text: str) -> None:
            pass

        options = AIRequestOptions(context_projection=project, service_tier="default")
        history = [ModelResponse(parts=[TextPart("old history")])]
        if streaming:
            result = await run_ai_stream(
                agent, "make the change", on_text, message_history=history, model_plan=plan, request_options=options
            )
        else:
            result = await run_ai_text(
                agent, "make the change", message_history=history, model_plan=plan, request_options=options
            )

    assert result.output == "done"
    assert mutations == [1]
    assert len(payloads) == 3
    assert len(continuations[-1]) == 2
    assert result.usage.requests == 2
    assert any(isinstance(part, ToolReturnPart) for message in result.new_messages for part in message.parts)
    if recovery in {"retry", "timeout"}:
        assert payloads[1] == payloads[2]
        assert result.served_model is primary
    else:
        assert result.served_model is backup
        assert payloads[0]["service_tier"] == "flex"
        assert "service_tier" not in payloads[-1]
        assert payloads[-1]["temperature"] == 0.7
        assert payloads[-1]["messages"][0]["content"] == "backup history"


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("recovers", [False, True])
@pytest.mark.parametrize("timeout_type", [httpx2.ReadTimeout, httpx2.ConnectTimeout])
async def test_provider_timeouts_allow_five_attempts(
    streaming: bool,
    recovers: bool,
    timeout_type: type[httpx2.TimeoutException],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0

    def retry_delay(*_args: object, **_kwargs: object) -> float:
        return 0

    monkeypatch.setattr(AsyncOpenAI, "_calculate_retry_timeout", retry_delay)

    def handle(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        assert request.extensions["timeout"] == {"connect": 15, "read": 15, "write": 15, "pool": 15}
        if attempts < 5 or not recovers:
            raise timeout_type("Request timed out.", request=request)
        response = {
            "id": "offline",
            "created": 0,
            "model": "primary",
            "object": "chat.completion.chunk" if streaming else "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "delta" if streaming else "message": {"role": "assistant", "content": "done"},
                    "finish_reason": "stop",
                }
            ],
        }
        if streaming:
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text="data: " + json.dumps(response) + "\n\ndata: [DONE]\n\n",
            )
        return httpx2.Response(200, json=response)

    async def on_text(text: str) -> None:
        pass

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as client:
        agent = Agent(OpenAIChatModel("primary", provider=OpenAIProvider(api_key="offline", http_client=client)))

        async def run() -> str:
            if streaming:
                result = await run_ai_stream(agent, "hello", on_text)
            else:
                result = await run_ai_text(agent, "hello")
            return result.output

        if recovers:
            assert await run() == "done"
        else:
            with pytest.raises(AIRequestFailed):
                await run()

    assert attempts == 5


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("request_limit", [1, 2, 8])
@pytest.mark.parametrize("project_context", [False, True])
async def test_request_budget_reserves_a_tool_free_final_answer(
    streaming: bool, request_limit: int, project_context: bool
) -> None:
    calls: list[AgentInfo] = []
    effects: list[int] = []
    streamed: list[str] = []
    history = [
        ModelRequest(parts=[UserPromptPart("Earlier context")]),
        ModelResponse(parts=[TextPart("Earlier answer")]),
    ]

    async def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        calls.append(info)
        returns = [part for message in messages for part in message.parts if isinstance(part, ToolReturnPart)]
        assert [part.content for part in returns] == [f"completed {amount}" for amount in effects]
        assert any(
            isinstance(part, TextPart) and part.content == "Earlier answer"
            for message in messages
            for part in message.parts
        )
        assert [tool.name for tool in info.function_tools] == ["mutate"]
        if (info.model_settings or {}).get("tool_choice") != "none":
            return ModelResponse(
                parts=[
                    TextPart("Working.\n"),
                    ToolCallPart("mutate", {"amount": len(calls)}, tool_call_id=f"call-{len(calls)}"),
                ]
            )
        assert "available information" in str(messages).lower()
        assert not info.model_request_parameters.native_tools
        return ModelResponse(parts=[TextPart("Finished from completed results")])

    async def stream(messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[str | DeltaToolCalls]:
        response = await respond(messages, info)
        for part_index, part in enumerate(response.parts):
            if isinstance(part, TextPart):
                yield part.content
            elif isinstance(part, ToolCallPart):
                yield {
                    part_index: DeltaToolCall(
                        name=part.tool_name, json_args=part.args_as_json_str(), tool_call_id=part.tool_call_id
                    )
                }

    agent = Agent(FunctionModel(respond, stream_function=stream))

    @agent.tool_plain
    async def mutate(amount: int) -> str:
        effects.append(amount)
        return f"completed {amount}"

    async def on_text(text: str) -> None:
        streamed.append(text)

    async def project(
        candidate: AIModelCandidate, continuation: Sequence[ModelRequest | ModelResponse]
    ) -> tuple[list[UserContent], list[ModelRequest | ModelResponse]]:
        return ["Make changes"], history

    options = AIRequestOptions(context_projection=project if project_context else None)
    limits = UsageLimits(request_limit=request_limit)
    if streaming:
        result = await run_ai_stream(
            agent, "Make changes", on_text, message_history=history, usage_limits=limits, request_options=options
        )
        assert streamed[-1] == result.output
    else:
        result = await run_ai_text(
            agent, "Make changes", message_history=history, usage_limits=limits, request_options=options
        )

    assert result.output == "Working.\n" * (request_limit - 1) + "Finished from completed results"
    assert all(result.output.startswith(update) for update in streamed)
    assert len(calls) == result.usage.requests == request_limit
    assert effects == list(range(1, request_limit))
    assert result.usage.tool_calls == request_limit - 1
    assert (
        sum(message.usage.input_tokens for message in result.new_messages if isinstance(message, ModelResponse))
        == result.usage.input_tokens
    )
    assert (
        sum(message.usage.output_tokens for message in result.new_messages if isinstance(message, ModelResponse))
        == result.usage.output_tokens
    )
    assert result.usage.total_tokens > 0
    assert (
        len([part for message in result.new_messages for part in message.parts if isinstance(part, ToolReturnPart)])
        == request_limit - 1
    )
    assert result.message_history[-len(result.new_messages) :] == result.new_messages
    assert "available information" in str(result.new_messages).lower()
    assert result.request_usage_limits is limits
    assert result.last_model_request is not None
    assert result.last_model_request.model_settings is not None
    assert result.last_model_request.model_settings["tool_choice"] == "none"


async def test_reserved_request_sends_tool_schemas_with_claude_history() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        payload = json.loads(request.content)
        assert [tool["function"]["name"] for tool in payload["tools"]] == ["mutate"]
        assert payload["tool_choice"] == "none"
        (call,) = [call for message in payload["messages"] for call in message.get("tool_calls") or ()]
        assert call["function"]["name"] == "mutate"
        assert {
            "role": "tool",
            "tool_call_id": call["id"],
            "content": "completed",
        } in payload["messages"]
        return httpx2.Response(
            200,
            json={
                "id": "offline",
                "created": 0,
                "model": payload["model"],
                "object": "chat.completion",
                "provider": "Anthropic",
                "choices": [
                    {"index": 0, "message": {"role": "assistant", "content": "Finished"}, "finish_reason": "stop"}
                ],
            },
        )

    history = [
        ModelRequest(parts=[UserPromptPart("Make a change")]),
        ModelResponse(parts=[ToolCallPart("mutate", {"amount": 1}, tool_call_id="original")]),
        ModelRequest(parts=[ToolReturnPart("mutate", "completed", tool_call_id="original")]),
        ModelResponse(parts=[TextPart("I made the change")]),
    ]
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as client:
        provider = OpenRouterProvider(api_key="offline", http_client=client)
        agent = Agent(OpenRouterModel("anthropic/claude-sonnet-4.6", provider=provider))

        @agent.tool_plain
        async def mutate(amount: int) -> str:
            pytest.fail("The reserved request must not run a tool")

        result = await run_ai_text(
            agent, "Summarize", message_history=history, usage_limits=UsageLimits(request_limit=1)
        )

    assert result.output == "Finished"


@pytest.mark.parametrize("streaming", [False, True])
async def test_final_request_cannot_execute_tools_even_if_model_ignores_disabling(streaming: bool) -> None:
    effects: list[int] = []
    calls = 0

    async def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal calls
        calls += 1
        return ModelResponse(parts=[ToolCallPart("mutate", {"amount": calls}, tool_call_id=f"call-{calls}")])

    async def stream(messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[DeltaToolCalls]:
        response = await respond(messages, info)
        part = cast(ToolCallPart, response.parts[0])
        yield {0: DeltaToolCall(name=part.tool_name, json_args=part.args_as_json_str(), tool_call_id=part.tool_call_id)}

    agent = Agent(FunctionModel(respond, stream_function=stream))

    @agent.tool_plain
    async def mutate(amount: int) -> str:
        effects.append(amount)
        return "completed"

    async def on_text(text: str) -> None:
        pass

    with pytest.raises(UsageLimitExceeded):
        if streaming:
            await run_ai_stream(agent, "Make changes", on_text, usage_limits=UsageLimits(request_limit=2))
        else:
            await run_ai_text(agent, "Make changes", usage_limits=UsageLimits(request_limit=2))

    assert calls == 2
    assert effects == [1]


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("budget", ["normal", "unlimited", "tokens", "tool_calls", "provider"])
async def test_request_reservation_preserves_normal_completion_and_other_failures(streaming: bool, budget: str) -> None:
    calls: list[AgentInfo] = []
    effects: list[int] = []

    async def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        calls.append(info)
        assert info.function_tools
        assert (info.model_settings or {}).get("tool_choice") != "none"
        if budget == "provider":
            raise ModelHTTPError(401, "offline", {"error": "unauthorized"})
        if len(calls) == 1:
            return ModelResponse(parts=[ToolCallPart("mutate", {"amount": 1}, tool_call_id="first")])
        return ModelResponse(parts=[TextPart("Normal answer")])

    async def stream(messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[str | DeltaToolCalls]:
        response = await respond(messages, info)
        for part in response.parts:
            if isinstance(part, TextPart):
                yield part.content
            elif isinstance(part, ToolCallPart):
                yield {
                    0: DeltaToolCall(
                        name=part.tool_name, json_args=part.args_as_json_str(), tool_call_id=part.tool_call_id
                    )
                }

    agent = Agent(FunctionModel(respond, stream_function=stream))

    @agent.tool_plain
    async def mutate(amount: int) -> str:
        effects.append(amount)
        return "completed"

    async def on_text(text: str) -> None:
        pass

    limits = UsageLimits(
        request_limit=None if budget == "unlimited" else 8,
        output_tokens_limit=0 if budget == "tokens" else None,
        tool_calls_limit=0 if budget == "tool_calls" else None,
    )

    async def run() -> ai_run.AIAgentResult[str]:
        if streaming:
            return await run_ai_stream(agent, "Make changes", on_text, usage_limits=limits)
        return await run_ai_text(agent, "Make changes", usage_limits=limits)

    if budget in {"normal", "unlimited"}:
        result = await run()
        assert result.output == "Normal answer"
        assert result.usage.requests == len(calls) == 2
        assert effects == [1]
    else:
        error_type = ModelHTTPError if budget == "provider" else UsageLimitExceeded
        with pytest.raises(error_type):
            await run()
        assert len(calls) == 1
        assert effects == []
