from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.types import Chat, Message, MessageEntity, User

from sophie_bot.db.models.antispam import AntispamMode, AntispamPolicy
from src.telegram.modules.antispam import service
from src.telegram.modules.antispam.provider import (
    ProtectionUnavailable,
    ProtectionVerdict,
    ProviderCapability,
    ProviderOrigin,
)


@pytest.mark.parametrize("exemption", ["admin", "whitelist", "excluded", "sender_chat", "bot_added_by_admin", None])
async def test_exemptions_skip_upstream_and_only_whitelist_is_audited(
    exemption: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    member = User(id=101, first_name="Member", is_bot=exemption == "bot_added_by_admin")
    sender = User(id=102, first_name="Sender", is_bot=False)
    group = Chat(id=-1001234, type="supergroup")
    message = Message(
        message_id=1,
        chat=group,
        date=datetime.now(UTC),
        from_user=sender,
        sender_chat=group if exemption == "sender_chat" else None,
    )
    chat = SimpleNamespace(iid="chat_iid", tid=group.id)
    services = SimpleNamespace(bot=SimpleNamespace(id=999), redis=object())
    is_admin = AsyncMock(
        side_effect=lambda _chat, user: (
            (exemption == "admin" and user == member.id) or (exemption == "bot_added_by_admin" and user == sender.id)
        ),
    )
    whitelist = AsyncMock(return_value=exemption == "whitelist")
    excluded = AsyncMock(return_value=exemption == "excluded")
    audit = AsyncMock()
    monkeypatch.setattr(service, "is_user_admin", is_admin)
    monkeypatch.setattr(service, "is_user_group_whitelisted", whitelist)
    monkeypatch.setattr(service, "log_group_whitelist_exemption", audit)
    monkeypatch.setattr(service.AntispamExclusionModel, "is_excluded", excluded)

    result = await service.exempt(chat, member, services, message=message, joining=True)
    assert result is (exemption is not None)
    if exemption == "whitelist":
        audit.assert_awaited_once_with(group.id, member.id, "antispam")
    else:
        audit.assert_not_awaited()
    if exemption in {"admin", "sender_chat", "bot_added_by_admin"}:
        whitelist.assert_not_awaited()
        excluded.assert_not_awaited()


async def test_evaluation_keeps_a_match_when_other_sources_are_clean_or_unavailable() -> None:
    outage = SimpleNamespace(
        origin=ProviderOrigin.THIRD_PARTY,
        capabilities=ProviderCapability.USER_LOOKUP,
        check_user=AsyncMock(side_effect=ProtectionUnavailable),
    )
    clean = SimpleNamespace(
        origin=ProviderOrigin.THIRD_PARTY,
        capabilities=ProviderCapability.USER_LOOKUP,
        check_user=AsyncMock(return_value=ProtectionVerdict("clean", False)),
    )
    matched = SimpleNamespace(
        origin=ProviderOrigin.THIRD_PARTY,
        capabilities=ProviderCapability.USER_LOOKUP,
        check_user=AsyncMock(return_value=ProtectionVerdict("matched", True)),
    )
    protection = service.AntispamService(
        SimpleNamespace(),
        SimpleNamespace(),
        AntispamPolicy(mode=AntispamMode.STRICT),
        (outage, clean, matched),
    )
    verdicts = await protection._evaluate(123, message=None, membership=None, joining=True, join_request=True)
    assert [match.verdict.source_id for match in verdicts] == ["matched"]
    for provider in (outage, clean, matched):
        provider.check_user.assert_awaited_once_with(123)


@pytest.mark.parametrize(
    ("age_days", "threshold_days", "expected"),
    [
        (31, 30, True),
        (3, 3, True),
        (2, 3, False),
        (365, None, False),
    ],
)
def test_trusted_member_age_threshold(age_days: int, threshold_days: int | None, expected: bool) -> None:
    membership = SimpleNamespace(first_saw=datetime.now(UTC) - timedelta(days=age_days, minutes=1))
    threshold_seconds = threshold_days * 86400 if threshold_days is not None else None
    assert service.is_trusted_member(membership, threshold_seconds) is expected


@pytest.mark.parametrize("caption", [False, True])
@pytest.mark.parametrize(("content", "should_evaluate"), [("123 🎉!", False), ("я界123 🎉!", False), ("я界é", True)])
async def test_protect_requires_three_unicode_letters(
    caption: bool,
    content: str,
    should_evaluate: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = User(id=123, first_name="Member", is_bot=False)
    message = Message(
        message_id=1,
        chat=Chat(id=-1001234, type="supergroup"),
        date=datetime.now(UTC),
        from_user=user,
        text=None if caption else content,
        caption=content if caption else None,
    )
    exempt = AsyncMock(return_value=False)
    evaluate = AsyncMock(return_value=[])
    monkeypatch.setattr(service, "exempt", exempt)
    monkeypatch.setattr(service.AntispamService, "_evaluate", evaluate)
    protection = service.AntispamService(
        SimpleNamespace(),
        SimpleNamespace(tid=message.chat.id),
        AntispamPolicy(mode=AntispamMode.NORMAL),
        (),
    )

    assert await protection.protect(user, message=message) is False

    if should_evaluate:
        exempt.assert_awaited_once()
        evaluate.assert_awaited_once_with(user.id, message=message, membership=None, joining=False, join_request=False)
    else:
        exempt.assert_not_awaited()
        evaluate.assert_not_awaited()


@pytest.mark.parametrize("caption", [False, True])
async def test_content_scan_receives_embedded_destinations(caption: bool) -> None:
    destination = "https://example.test/guide"
    entity = MessageEntity(type="text_link", offset=0, length=5, url=destination)
    message = Message(
        message_id=1,
        chat=Chat(id=-1001234, type="supergroup"),
        date=datetime.now(UTC),
        text=None if caption else "Guide",
        caption="Guide" if caption else None,
        entities=None if caption else [entity],
        caption_entities=[entity] if caption else None,
    )
    scanner = SimpleNamespace(
        origin=ProviderOrigin.BUILTIN,
        capabilities=ProviderCapability.CONTENT_SCAN,
        scan_content=AsyncMock(return_value=ProtectionVerdict("ussr", False)),
    )
    services = SimpleNamespace(antispam=SimpleNamespace(active=AsyncMock(return_value=(scanner,))))
    chat = SimpleNamespace(tid=message.chat.id)
    protection = service.AntispamService(services, chat, AntispamPolicy(mode=AntispamMode.NORMAL), (scanner,))

    await protection._evaluate(123, message=message, membership=None, joining=False, join_request=False)

    scanner.scan_content.assert_awaited_once_with("Guide", 123, chat_tid=message.chat.id, links=(destination,))
