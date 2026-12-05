from __future__ import annotations

from typing import ClassVar, cast

from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.openrouter import OpenRouterModel, OpenRouterModelSettings
from pydantic_ai.settings import ModelSettings
from redis.asyncio import Redis

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose, AIProviderKind
from sophie_bot.db.models.ai.ai_mode import AIMode
from src.shared.utils.feature_flags import get_value
from src.telegram.modules.ai.utils.models.ai_catalog import (
    CatalogModel,
    ResolvedRole,
    catalog,
    get_catalog,
    resolve_roles,
)
from src.telegram.modules.ai.utils.models.ai_model_plan import AIModelCandidate, AIModelPlan, build_model_plan
from src.telegram.modules.ai.utils.models.ai_providers import get_openai_provider, get_openrouter_provider


class _ModelCache:
    models: ClassVar[dict[str, Model]] = {}
    version: ClassVar[str | None] = ""


# Default reasoning effort applied to every model to keep token costs down. Models that do not
# support reasoning simply ignore the parameter on OpenRouter; per-model extra_params win on conflict.
_DEFAULT_REASONING_EFFORT = "low"


def _build_openrouter_settings(
    model: CatalogModel | None, reasoning_effort: str | None
) -> OpenRouterModelSettings | None:
    extra_params: dict[str, object] = {}
    if model is None or model.supports_reasoning:
        extra_params["openrouter_reasoning"] = {"effort": reasoning_effort or _DEFAULT_REASONING_EFFORT}
    if model and model.extra_params:
        extra_params.update(model.extra_params)
    # Catalog settings are provider-owned dynamic data; TypedDict constructors do not validate them.
    return cast(OpenRouterModelSettings, extra_params) if extra_params else None


def _build_openai_settings(model: CatalogModel) -> ModelSettings | None:
    # OpenRouter-only keys such as openrouter_reasoning mean nothing to a plain OpenAI-compatible
    # endpoint, so only explicit per-model extra_params are forwarded here.
    return cast(ModelSettings, dict(model.extra_params)) if model.extra_params else None


def _build_model(model_name: str, reasoning_effort: str | None) -> Model:
    """Build a model from the catalog.

    A name absent from the catalog — an ad-hoc value set through an ``ai_*_model`` flag — goes to
    the OpenRouter provider as-is.
    """
    model = catalog().models.get(model_name)

    if model and model.provider.kind is AIProviderKind.openai_compatible:
        return OpenAIChatModel(
            model.api_name,
            provider=get_openai_provider(model.provider),
            settings=_build_openai_settings(model),
        )

    provider = model.provider if model else catalog().providers.get("openrouter")
    return OpenRouterModel(
        model.api_name if model else model_name,
        provider=get_openrouter_provider(provider),
        settings=_build_openrouter_settings(model, reasoning_effort),
    )


def get_ai_model(model_name: str, reasoning_effort: str | None = None) -> Model:
    # A built model holds a provider client and its settings, both of which a catalog reload may
    # have changed, so the cache is dropped whenever the snapshot it was built from is replaced.
    version = catalog().version
    if version != _ModelCache.version:
        _ModelCache.models.clear()
        _ModelCache.version = version

    # The same model can serve several roles at different reasoning efforts, so the effort is part
    # of the cache key.
    key = f"{model_name}\x00{reasoning_effort or ''}"
    if key not in _ModelCache.models:
        _ModelCache.models[key] = _build_model(model_name, reasoning_effort)
    return _ModelCache.models[key]


def registered_context_window_tokens(model_name: str) -> int | None:
    """The loaded registry capacity, never a provider profile or an inferred default.

    A runnable model exposes its upstream name, which may differ from its registry name.
    An exact, unambiguous upstream-name match therefore also identifies a registered model.
    """
    models = catalog().models
    if registered := models.get(model_name):
        return registered.context_window_tokens
    matches = [model for model in models.values() if model.api_name == model_name]
    return matches[0].context_window_tokens if len(matches) == 1 else None


def pinned_candidate(model_name: str) -> AIModelCandidate:
    """A candidate for a model named by an ``ai_*_model`` flag rather than by a catalog role.

    The name may be a catalog model or an ad-hoc one the catalog has never heard of. The former
    keeps its declared capabilities; the latter is assumed capable, because that is what an operator
    pinning a model by hand gets today and narrowing it would silently skip their choice.
    """
    catalog_model = catalog().models.get(model_name)
    return AIModelCandidate(
        model=get_ai_model(model_name),
        model_name=model_name,
        supports_images=catalog_model.supports_images if catalog_model else True,
        context_window_tokens=registered_context_window_tokens(model_name),
    )


def role_candidate(role: ResolvedRole) -> AIModelCandidate:
    """A candidate built for the role it came from, so its reasoning effort travels with it.

    The role's service tier travels with it too, unresolved: failover may move a request onto a
    candidate whose role declares a different tier, and that is the tier the provider must be asked
    for and bill against.
    """
    return AIModelCandidate(
        model=get_ai_model(role.model_name, reasoning_effort=role.reasoning_effort),
        model_name=role.model_name,
        supports_images=role.supports_images,
        service_tier=role.service_tier,
        context_window_tokens=role.context_window_tokens,
    )


def single_model_plan(model_name: str) -> AIModelPlan:
    """A plan for a purpose the catalog does not carry roles for, so it is pinned by flag alone.

    It has one candidate rather than none, so such a purpose still runs through the same failover
    machinery as every other and picks up the last-resort model when its one model fails.
    """
    return AIModelPlan(candidates=(pinned_candidate(model_name),))


async def build_purpose_plan(
    mode: AIMode,
    purpose: AIModelPurpose,
    override_name: str = "",
    *,
    redis: Redis,
) -> AIModelPlan:
    """The ordered candidates serving a (mode, purpose), with a flag-pinned model in front.

    A pin still wins, but it leads the list rather than replacing it: the pinned model runs
    first and the mode's own candidates stay behind it as the failover chain the pin never had.
    Missing catalog roles remain an operator mistake and fail loudly.

    """
    roles = (
        (await get_catalog(redis=redis)).roles_for(mode, purpose)
        if override_name
        else await resolve_roles(mode, purpose, redis=redis)
    )

    return build_model_plan(
        [
            *((pinned_candidate(override_name),) if override_name else ()),
            *(role_candidate(role) for role in roles),
        ]
    )


async def get_proactive_replies_model_plan(chat_tid: int | None = None, *, redis: Redis) -> AIModelPlan:
    return single_model_plan(
        str(
            await get_value(
                "ai_proactive_replies_model",
                chat_tid=chat_tid,
                redis=redis,
            )
        )
    )
