# Copyright (C) 2018 - 2020 MrYacha. All rights reserved. Source code available under the AGPL.
# Copyright (C) 2019 Aiogram
#
# This file is part of SophieBot.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.

# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.

# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

import json
import logging
import re
from collections.abc import Callable, Sequence
from typing import Any

import sentry_sdk
from sentry_sdk.integrations import Integration
from sentry_sdk.integrations.aiohttp import AioHttpIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.pydantic_ai import PydanticAIIntegration
from sentry_sdk.integrations.pymongo import PyMongoIntegration
from sentry_sdk.integrations.redis import RedisIntegration
from sentry_sdk.types import Breadcrumb, BreadcrumbHint, Event, Hint, Log, SpanJSON

from sophie_bot.modes import SOPHIE_MODE
from sophie_bot.versions import SOPHIE_COMMIT, SOPHIE_VERSION
from src.shared.config import CONFIG
from src.shared.utils.logger import log

_BOT_TOKEN_RE = re.compile(r"(/bot)\d+:[A-Za-z0-9_-]+")
_MAX_STACK_VARIABLE_BYTES = 128 * 1024

# Placeholders written by versions.py (local runs) and build/runtime/Dockerfile (builds without a commit arg).
_UNKNOWN_COMMITS = frozenset({"No commit", "unknown"})


def _scrub_bot_token(value: str) -> str:
    return _BOT_TOKEN_RE.sub(r"\1[REDACTED]", value)


def _scrub_string_fields(fields: dict[str, Any]) -> None:
    for key, value in fields.items():
        if isinstance(value, str):
            fields[key] = _scrub_bot_token(value)


def _before_send_span(span: SpanJSON, _hint: dict[str, Any]) -> SpanJSON:
    """Redact Telegram bot tokens before Sentry serializes streamed spans."""
    span["name"] = _scrub_bot_token(span["name"])
    _scrub_string_fields(span.get("attributes") or {})
    return span


def _before_send_log(log_record: Log, _hint: Hint) -> Log:
    log_record["body"] = _scrub_bot_token(log_record["body"])
    _scrub_string_fields(log_record["attributes"])
    return log_record


def _before_breadcrumb(crumb: Breadcrumb, _hint: BreadcrumbHint) -> Breadcrumb:
    if isinstance(message := crumb.get("message"), str):
        crumb["message"] = _scrub_bot_token(message)
    data = crumb.get("data")
    if isinstance(data, dict):
        crumb["data"] = scrubbed_data = data.copy()
        _scrub_string_fields(scrubbed_data)
    return crumb


def _limit_stack_variables(event: Event) -> None:
    remaining = _MAX_STACK_VARIABLE_BYTES
    exceptions = event.get("exception", {}).get("values", [])
    for exception in reversed(exceptions):
        frames = exception.get("stacktrace", {}).get("frames", [])
        for frame in reversed(frames):
            variables = frame.pop("vars", {})
            _scrub_string_fields(variables)
            kept = {}
            for name, value in variables.items():
                size = len(json.dumps({name: value}, separators=(",", ":")))
                if size <= remaining:
                    kept[name] = value
                    remaining -= size
            if kept:
                frame["vars"] = kept


def build_release() -> str:
    """Build a per-build Sentry release identifier.

    The version alone is not unique per build: it only changes on a version bump, so every commit
    in between reports as the same release and Sentry cannot tell builds apart.
    """
    if SOPHIE_COMMIT in _UNKNOWN_COMMITS:
        return SOPHIE_VERSION
    return f"{SOPHIE_VERSION}+{SOPHIE_COMMIT}"


def init_sentry(
    *,
    event_filter: Callable[[Event, Hint], Event | None] | None = None,
    ignore_errors: Sequence[type[Exception]] = (),
) -> None:
    log.info("Starting sentry.io integraion...")

    integrations: list[Integration] = [
        RedisIntegration(),
        AioHttpIntegration(),
        PyMongoIntegration(),
    ]

    if event_filter is not None:
        integrations.append(PydanticAIIntegration(handled_tool_call_exceptions=False))

    def before_send(event: Event, hint: Hint) -> Event | None:
        request = event.get("request")
        if request is not None and isinstance(url := request.get("url"), str):
            request["url"] = _scrub_bot_token(url)
        filtered = event_filter(event, hint) if event_filter is not None else event
        if filtered is not None:
            _limit_stack_variables(filtered)
        return filtered

    if CONFIG.sentry_enable_logs:
        integrations.append(
            LoggingIntegration(
                level=logging.INFO,
                event_level=logging.ERROR,
            )
        )

    sentry_sdk.init(
        str(CONFIG.sentry_url),
        integrations=integrations,
        environment=f"{CONFIG.environment}_{SOPHIE_MODE}",
        release=build_release(),
        ignore_errors=list(ignore_errors),
        default_integrations=False,
        # Preserve the sanitized message-only AI failure events.
        attach_stacktrace=False,
        max_value_length=4096,
        traces_sample_rate=CONFIG.sentry_traces_sample_rate,
        profile_session_sample_rate=CONFIG.sentry_profile_session_sample_rate,
        profile_lifecycle="trace",
        data_collection={
            "gen_ai": {"inputs": True, "outputs": True},
            "stack_frame_variables": {"mode": "denylist", "terms": ["api_key"]},
        },
        before_breadcrumb=_before_breadcrumb,
        before_send_log=_before_send_log,
        before_send_span=_before_send_span,
        before_send=before_send,
    )
