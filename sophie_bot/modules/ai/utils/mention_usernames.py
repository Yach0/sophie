"""Resolve session first-name mentions in outgoing AI replies."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from re import Match
from types import MappingProxyType

# A one-character display name matches far too much prose to be worth resolving.
MIN_MENTION_NAME_LENGTH = 2

# Regions of the Markdown output where an ``@`` is never a mention: code (the model quotes command
# lines and JSON), link destinations, and bare URLs (``.../@handle`` paths, e-mail addresses).
# Order matters: fenced blocks are consumed whole before an inner backtick can start a span.
_PROTECTED_PATTERN = r"```.*?```|~~~.*?~~~|`[^`\n]*`|\]\([^)\n]*\)|https?://\S+"


class MentionPolicy(Enum):
    MODERN_FIRST_NAMES = "modern_first_names"
    OPAQUE = "opaque"


@dataclass(frozen=True)
class MentionCandidate:
    """One conversation participant: the names the model may have seen, and the real username."""

    display_names: tuple[str, ...]
    username: str


@dataclass(frozen=True)
class MentionIndex:
    """Resolved lookup table for one chat.

    ``usernames_by_name`` maps a normalised supplied name to its unambiguous username.
    Only known unresolved first names render as inert plain names in modern entertainment.
    """

    usernames_by_name: Mapping[str, str]
    pattern: re.Pattern[str] | None


def _normalize_name(name: str) -> str:
    """Fold a display name to its lookup key: case-insensitive, whitespace-insensitive."""
    return " ".join(name.split()).casefold()


def _is_resolvable_name(name: str) -> bool:
    return len(name) >= MIN_MENTION_NAME_LENGTH and any(char.isalnum() for char in name)


def _name_pattern(name: str) -> str:
    """Match a display name tolerantly: the model rarely reproduces spacing exactly."""
    return r"\s+".join(re.escape(token) for token in name.split())


def build_mention_index(
    candidates: Iterable[MentionCandidate],
) -> MentionIndex:
    """Turn participants into a lookup table, dropping every name that is not unambiguous."""
    usernames_by_name: dict[str, str] = {}
    ambiguous_names: set[str] = set()
    mention_names: set[str] = set()

    for candidate in candidates:
        username = candidate.username.lstrip("@")
        for display_name in candidate.display_names:
            normalized_name = _normalize_name(display_name)
            if not _is_resolvable_name(normalized_name):
                continue
            mention_names.add(normalized_name)
            if not username:
                # This participant occupies the name but cannot be mentioned. Do not
                # silently redirect their name to somebody else who has a username.
                ambiguous_names.add(normalized_name)
                continue
            existing_username = usernames_by_name.get(normalized_name)
            if existing_username is not None and existing_username.casefold() != username.casefold():
                ambiguous_names.add(normalized_name)
                continue
            usernames_by_name[normalized_name] = username

    resolved_names = {name: username for name, username in usernames_by_name.items() if name not in ambiguous_names}
    return MentionIndex(
        usernames_by_name=MappingProxyType(resolved_names),
        pattern=_build_pattern(mention_names),
    )


def _build_pattern(
    names: Iterable[str],
) -> re.Pattern[str] | None:
    # Include blocked names in modern matching, longest first, so a blocked multiword first
    # name cannot fall through to another participant's shorter, resolvable first name.
    ordered_names = sorted(names, key=len, reverse=True)
    patterns = [_name_pattern(name) for name in ordered_names]
    if not patterns:
        return None
    names_pattern = "|".join(patterns)
    return re.compile(
        rf"(?P<protected>{_PROTECTED_PATTERN})|(?<![\w@/])@(?P<name>{names_pattern})(?!\w)",
        re.DOTALL | re.IGNORECASE,
    )


def resolve_mentions(text: str, index: MentionIndex) -> str:
    """Resolve unambiguous first names and strip @ from known unresolved names."""
    if index.pattern is None or "@" not in text:
        return text

    def replace(match: Match[str]) -> str:
        if match.group("protected") is not None:
            return match.group(0)

        matched_name = match.group("name")
        normalized_name = _normalize_name(matched_name)
        username = index.usernames_by_name.get(normalized_name)
        if username is None:
            return matched_name
        return f"@{username}"

    return index.pattern.sub(replace, text)
