from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import sentry_sdk
from beanie import Document
from redis.asyncio import Redis

from sophie_bot.db.models.ai.ai_catalog import (
    AICatalogModelModel,
    AICatalogProviderModel,
    AIModelPurpose,
    AIProviderKind,
)
from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.utils.logger import log

# Bumped on every catalog mutation. Processes compare it against the version their snapshot was
# built from, so an operator change reaches the bot, scheduler and API without a restart.
_VERSION_KEY = "sophie:ai:catalog_version"

# Which purposes each mode can actually use — a group mode never needs a private-chat model, a
# private-chat mode has no group to moderate or summarise, and only the help mode inspects Sophie's
# own source. This is the single source of truth for both resolution and the operator panel: a
# (mode, purpose) outside this map is not a real combination, so it is never resolved, never shown
# as a table cell, and never offered as a role to assign.
MODE_PURPOSES: dict[AIMode, frozenset[AIModelPurpose]] = {
    AIMode.entertainment: frozenset(
        {
            AIModelPurpose.moderation,
            AIModelPurpose.chatbot,
            AIModelPurpose.image_generation,
            AIModelPurpose.translation,
            AIModelPurpose.filters,
            AIModelPurpose.summary,
            AIModelPurpose.memory_writer,
            AIModelPurpose.moderation_reason,
            AIModelPurpose.research,
        }
    ),
    AIMode.moderation: frozenset(
        {
            AIModelPurpose.moderation,
            AIModelPurpose.chatbot,
            AIModelPurpose.image_generation,
            AIModelPurpose.translation,
            AIModelPurpose.filters,
            AIModelPurpose.moderation_reason,
            AIModelPurpose.research,
        }
    ),
    AIMode.support: frozenset(
        {
            # Transcription is a shared service for audio and video in every chat mode.
            # Its operator selection lives in this single matrix cell.
            AIModelPurpose.transcription,
            AIModelPurpose.moderation,
            AIModelPurpose.chatbot,
            AIModelPurpose.image_generation,
            AIModelPurpose.translation,
            AIModelPurpose.filters,
            AIModelPurpose.summary,
            AIModelPurpose.moderation_reason,
            AIModelPurpose.research,
        }
    ),
    AIMode.sophie_pm: frozenset(
        {
            AIModelPurpose.chatbot,
            AIModelPurpose.image_generation,
            AIModelPurpose.translation,
            AIModelPurpose.research,
        }
    ),
    AIMode.sophie_help: frozenset(
        {AIModelPurpose.chatbot, AIModelPurpose.sophie_inspect, AIModelPurpose.image_generation}
    ),
}

# The modes that resolve catalog models, in display order. Excludes ``disabled`` (runs no AI).
CATALOG_MODES: tuple[AIMode, ...] = tuple(MODE_PURPOSES)


def mode_allows(mode: AIMode, purpose: AIModelPurpose) -> bool:
    return purpose in MODE_PURPOSES.get(mode, frozenset())


@dataclass(frozen=True, slots=True)
class CatalogProvider:
    name: str
    kind: AIProviderKind
    base_url: str | None
    api_key: str


@dataclass(frozen=True, slots=True)
class CatalogModel:
    name: str
    provider: CatalogProvider
    api_name: str
    supports_reasoning: bool
    extra_params: dict[str, object] | None
    supports_images: bool = True
    context_window_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ResolvedRole:
    model_name: str
    service_tier: str | None
    reasoning_effort: str | None
    # Copied off the model the role belongs to, so a candidate carries everything the runtime needs
    # to decide whether it may serve a given request without reaching back into the catalog.
    supports_images: bool = True
    priority: int = 0
    context_window_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class AICatalog:
    version: str = ""
    providers: Mapping[str, CatalogProvider] = field(default_factory=dict)
    models: Mapping[str, CatalogModel] = field(default_factory=dict)
    # (mode, purpose) -> the ordered candidates serving it, best first. One entry is the common case;
    # more make a failover chain.
    roles: Mapping[tuple[AIMode, AIModelPurpose], tuple[ResolvedRole, ...]] = field(default_factory=dict)

    def roles_for(self, mode: AIMode, purpose: AIModelPurpose) -> tuple[ResolvedRole, ...]:
        return self.roles.get((mode, purpose), ())

    def role_for(self, mode: AIMode, purpose: AIModelPurpose) -> ResolvedRole | None:
        """The highest-priority candidate, for the callers that only need one model."""
        candidates = self.roles_for(mode, purpose)
        return candidates[0] if candidates else None

    def model_name_for(self, mode: AIMode, purpose: AIModelPurpose) -> str | None:
        role = self.role_for(mode, purpose)
        return role.model_name if role else None

    def model_names_for(self, mode: AIMode, purpose: AIModelPurpose) -> tuple[str, ...]:
        return tuple(role.model_name for role in self.roles_for(mode, purpose))


@dataclass(slots=True)
class _CatalogCache:
    snapshot: AICatalog = field(default_factory=AICatalog)


_cache = _CatalogCache()


def catalog() -> AICatalog:
    """The last loaded snapshot, for synchronous model building. Await ``get_catalog`` to refresh."""
    return _cache.snapshot


def mask_api_key(api_key: str) -> str:
    """Never render a key in full: an operator only needs to tell two keys apart."""
    if not api_key:
        return "unset"
    if len(api_key) <= 8:
        return "…"
    return f"{api_key[:3]}…{api_key[-4:]}"


async def _current_version(*, redis: Redis) -> str:
    version = await redis.get(_VERSION_KEY)
    if version is None:
        return ""
    return version.decode() if isinstance(version, bytes) else str(version)


async def bump_version(*, redis: Redis) -> None:
    """Invalidate every process's snapshot after a catalog mutation."""
    await redis.execute_command("INCR", _VERSION_KEY)


async def load_documents[DocumentT: Document](
    document_type: type[DocumentT], query: dict | None = None
) -> list[DocumentT]:
    """Load catalog rows, requiring each row to match the current schema."""
    collection = document_type.get_pymongo_collection()
    return [document_type.model_validate(raw_document) async for raw_document in collection.find(query or {})]


async def load_catalog(*, redis: Redis) -> AICatalog:
    # Read the version before fetching Mongo rows. A concurrent mutation
    # then invalidates this snapshot rather than tagging stale rows with its newer version.
    version = await _current_version(redis=redis)
    providers = {
        provider.name: CatalogProvider(
            name=provider.name,
            kind=provider.kind,
            base_url=provider.base_url,
            api_key=provider.api_key,
        )
        for provider in await load_documents(AICatalogProviderModel, {"enabled": True})
    }

    models: dict[str, CatalogModel] = {}
    candidates: dict[tuple[AIMode, AIModelPurpose], list[ResolvedRole]] = {}
    for stored_model in await load_documents(AICatalogModelModel, {"enabled": True}):
        provider = providers.get(stored_model.provider)
        if provider is None:
            raise ValueError(
                f"AI catalog model {stored_model.name!r} refers to missing or disabled provider "
                f"{stored_model.provider!r}"
            )

        models[stored_model.name] = CatalogModel(
            name=stored_model.name,
            provider=provider,
            api_name=stored_model.api_name or stored_model.name,
            supports_reasoning=stored_model.supports_reasoning,
            extra_params=stored_model.extra_params,
            supports_images=stored_model.supports_images,
            context_window_tokens=stored_model.context_window_tokens,
        )
        for role in stored_model.roles:
            key = (role.mode, role.purpose)
            role_candidates = candidates.setdefault(key, [])
            # A model listing the same (mode, purpose) twice would otherwise be tried twice in a row,
            # which is never what the second row meant.
            if any(existing.model_name == stored_model.name for existing in role_candidates):
                continue
            role_candidates.append(
                ResolvedRole(
                    model_name=stored_model.name,
                    service_tier=role.service_tier,
                    reasoning_effort=role.reasoning_effort,
                    supports_images=stored_model.supports_images,
                    priority=role.priority,
                    context_window_tokens=stored_model.context_window_tokens,
                )
            )

    # Sorted here rather than at resolution time: the order is a property of the snapshot, and every
    # request would otherwise re-sort the same list. The model name breaks priority ties so the same
    # catalog always yields the same order, whatever order Mongo returned the rows in.
    roles = {
        key: tuple(
            sorted(role_candidates, key=lambda role_candidate: (role_candidate.priority, role_candidate.model_name))
        )
        for key, role_candidates in candidates.items()
    }

    snapshot = AICatalog(
        version=version,
        providers=providers,
        models=models,
        roles=roles,
    )

    _cache.snapshot = snapshot
    log.info("AI catalog loaded", providers=len(providers), models=len(models), roles=len(roles))
    return snapshot


async def get_catalog(*, redis: Redis) -> AICatalog:
    with sentry_sdk.start_span(name="Look up AI catalog", attributes={"sentry.op": "ai.cache"}) as span:
        changed = _cache.snapshot.version != await _current_version(redis=redis)
        span.set_attribute("ai.cache.hit", not changed)
        current_catalog = await load_catalog(redis=redis) if changed else _cache.snapshot
        span.set_attribute("ai.catalog.provider_count", len(current_catalog.providers))
        span.set_attribute("ai.catalog.model_count", len(current_catalog.models))
        return current_catalog


async def get_openrouter_api_key(*, redis: Redis) -> str | None:
    provider = (await get_catalog(redis=redis)).providers.get("openrouter")
    return provider.api_key if provider and provider.kind is AIProviderKind.openrouter and provider.api_key else None


async def resolve_roles(mode: AIMode, purpose: AIModelPurpose, *, redis: Redis) -> tuple[ResolvedRole, ...]:
    """Every candidate serving a (mode, purpose), best first, or a crash when there are none.

    Resolution is exact: the mode's own roles or nothing. There is no any-mode wildcard and no
    support-tier fallback — an unconfigured combination is an operator mistake, and failing loudly
    beats silently serving a model the operator never chose for that mode.
    """
    candidates = (await get_catalog(redis=redis)).roles_for(mode, purpose)
    if not candidates:
        raise ValueError(f"No AI model in the catalog serves {mode.value}:{purpose.value}")
    return candidates


async def resolve_role(mode: AIMode, purpose: AIModelPurpose, *, redis: Redis) -> ResolvedRole:
    """The highest-priority role serving a (mode, purpose), or a crash."""
    return (await resolve_roles(mode, purpose, redis=redis))[0]


async def resolve_model_name(mode: AIMode, purpose: AIModelPurpose, *, redis: Redis) -> str:
    """The model name serving a (mode, purpose) (see ``resolve_role`` for the per-role settings)."""
    return (await resolve_role(mode, purpose, redis=redis)).model_name


async def resolve_native_model(
    mode: AIMode, purpose: AIModelPurpose, *, redis: Redis, provider_name: str | None = None
) -> CatalogModel:
    """Resolve one native endpoint from the same ordered roles the operator matrix displays.

    Native services keep their SDK retries and never fail over into a chat model or another
    classifier taxonomy. The highest-priority role is the operator's endpoint selection;
    a legacy per-chat provider pin restricts selection to that provider's catalog candidates.
    """
    current = await get_catalog(redis=redis)
    role = next(
        (
            candidate
            for candidate in current.roles_for(mode, purpose)
            if provider_name is None or current.models[candidate.model_name].provider.name == provider_name
        ),
        None,
    )
    if role is None:
        raise ValueError(
            f"No AI model in the catalog serves {mode.value}:{purpose.value}"
            + (f" on native provider {provider_name!r}" if provider_name is not None else "")
        )
    model = current.models[role.model_name]
    if model.provider.kind is not AIProviderKind.moderation or model.provider.name not in {"mistral", "openai"}:
        raise ValueError(f"AI catalog model {model.name!r} requires a native mistral or openai provider")
    return model
