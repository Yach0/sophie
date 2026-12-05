import hashlib
import hmac
import json
from asyncio import Event, create_task, gather, sleep
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from http.cookies import SimpleCookie
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import jwt
import pytest
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import GetChatAdministrators
from aiogram.types import BotFullInfo, ChatMemberOwner, User
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from init_data_py import sign
from pymongo.errors import PyMongoError
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

from sophie_bot.constants import CACHE_ADMIN_TTL_SECONDS
from sophie_bot.db.cache.locale import LocaleStore
from sophie_bot.db.models.api_token import ApiTokenModel
from sophie_bot.db.models.chat import ChatModel, ChatType, UserInGroupModel
from sophie_bot.db.models.chat_admin import ChatAdminModel
from sophie_bot.db.models.disabling import DisablingModel
from sophie_bot.db.models.federations import Federation, FederationBan, FederationTask
from sophie_bot.db.models.federations_enums import FederationTaskType, TaskStatus
from sophie_bot.db.models.log import LogModel
from sophie_bot.db.models.refresh_token import RefreshTokenModel
from sophie_bot.db.models.warns import WarnModel
from sophie_bot.services.rest import create_app
from sophie_bot.utils.api.auth import create_access_token, hash_token
from sophie_bot.utils.cached import RedisCache
from src.shared.config import CONFIG
from src.shared.services.i18n import i18n
from src.shared.utils.feature_flags import delete_override, set_enabled
from src.telegram.modules import discover_modules
from src.telegram.modules.disabling.api import api_router as disabling_router
from src.telegram.modules.federations.api import api_router as federations_router
from src.telegram.modules.federations.schedules.process_bans import ProcessFederationBans
from src.telegram.modules.filters.api import api_router as filters_router
from src.telegram.modules.logging.api import api_router as logging_router
from src.telegram.modules.notes.api import notes_router
from src.telegram.modules.rest import api_router as rest_router
from src.telegram.modules.rest.api.auth import EMBED_COOKIE, WIDGET_NONCE_COOKIE, create_tokens
from src.telegram.modules.utils_.admin import REFRESH_LOCK_PREFIX
from src.telegram.modules.warns.api import api_router as warns_router
from src.telegram.runtime import RestModeRuntime
from src.telegram.shared.actions import ActionDefinition
from src.telegram.startup import initialize_rest_mode

CSRF = {"X-Requested-With": "SophieHub"}
STATIC_TOKEN = "rest-v1-integration"
pytestmark = pytest.mark.usefixtures("db_init")


async def make_chat(chat_tid: int, kind: ChatType = ChatType.private) -> ChatModel:
    chat = ChatModel(
        tid=chat_tid,
        type=kind,
        first_name_or_title="Test chat",
        username=None,
        is_bot=False,
        last_saw=datetime.now(UTC),
    )
    await chat.save()
    return chat


@pytest.fixture
async def rest_user() -> ChatModel:
    return await make_chat(uuid4().int % 10**12)


@pytest.fixture
def rest_app(test_redis: Redis, bot_full_info: BotFullInfo, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    monkeypatch.setattr(CONFIG, "api_operator_token", STATIC_TOKEN)
    monkeypatch.setattr(CONFIG, "api_jwt_secret", "rest-v1-integration-signing-key-only")
    monkeypatch.setattr(CONFIG, "api_cookie_secure", True)
    app = create_app()
    app.state.services = SimpleNamespace(
        redis=test_redis,
        locales=LocaleStore(RedisCache(test_redis), i18n, CONFIG.default_locale),
        config=CONFIG,
        bot=SimpleNamespace(
            get_me=AsyncMock(return_value=bot_full_info), get_chat_administrators=AsyncMock(return_value=[])
        ),
        modules=SimpleNamespace(
            actions={"example": ActionDefinition(name="example", icon="", title="Example")},
            action_handlers={},
            action_wizards={},
            disableable_commands={"notes", "rules"},
        ),
    )
    for router in (
        rest_router,
        notes_router,
        disabling_router,
        filters_router,
        warns_router,
        logging_router,
        federations_router,
    ):
        app.include_router(router, prefix="/v1")
    return app


@pytest.fixture
async def client(rest_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=rest_app), base_url="https://panel.test") as http:
        yield http


def operator_headers(user: ChatModel) -> dict[str, str]:
    token = create_access_token({"sub": str(user.iid), "scopes": ["operator"]})
    return {"Authorization": f"Bearer {token}"}


def widget_login_data(user: ChatModel) -> dict[str, str | int]:
    fields = {"id": user.tid, "first_name": user.first_name_or_title, "auth_date": int(datetime.now(UTC).timestamp())}
    message = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    signature = hmac.new(hashlib.sha256(CONFIG.token.encode()).digest(), message.encode(), hashlib.sha256).hexdigest()
    return {**fields, "hash": signature}


@pytest.mark.parametrize("nonce_case", ["valid", "missing", "tampered", "expired", "missing_csrf", "redis_unavailable"])
async def test_widget_nonce(
    client: AsyncClient, rest_user: ChatModel, test_redis: Redis, monkeypatch: pytest.MonkeyPatch, nonce_case: str
) -> None:
    if nonce_case == "expired":
        monkeypatch.setattr("src.telegram.modules.rest.api.auth.WIDGET_NONCE_TTL", -1)
    if nonce_case != "missing":
        issued = await client.post("/v1/auth/widget/nonce", headers=CSRF)
        assert issued.status_code == 204
        cookie = issued.headers["set-cookie"]
        assert all(attribute in cookie for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"))
        nonce = SimpleCookie(cookie)[WIDGET_NONCE_COOKIE].value
        if nonce_case != "expired":
            assert "Max-Age=300" in cookie
        if nonce_case == "tampered":
            client.cookies.set(WIDGET_NONCE_COOKIE, f"invalid{nonce}", domain="panel.test")
        if nonce_case == "expired":
            client.cookies.set(WIDGET_NONCE_COOKIE, nonce, domain="panel.test")
    if nonce_case == "redis_unavailable":
        monkeypatch.setattr(test_redis, "set", AsyncMock(side_effect=RedisConnectionError))
    data = widget_login_data(rest_user)
    login = await client.post(
        "/v1/auth/login/widget", json=data, headers={} if nonce_case == "missing_csrf" else CSRF
    )
    assert any(
        cookie.startswith(f"{WIDGET_NONCE_COOKIE}=") and "Max-Age=0" in cookie
        for cookie in login.headers.get_list("set-cookie")
    )
    if nonce_case not in {"valid", "redis_unavailable"}:
        assert login.status_code == 403
        return
    assert login.status_code == 200
    assert any("sophie_refresh=" in cookie and "SameSite=lax" in cookie for cookie in login.headers.get_list("set-cookie"))
    if nonce_case == "valid":
        replay = await client.post(
            "/v1/auth/login/widget", json=data, headers={**CSRF, "Cookie": f"{WIDGET_NONCE_COOKIE}={nonce}"}
        )
        assert replay.status_code == 403


async def test_widget_nonce_issuance_requires_csrf_and_is_rate_limited(client: AsyncClient) -> None:
    path = "/v1/auth/widget/nonce"
    assert (await client.post(path)).status_code == 403
    for _attempt in range(19):
        assert (await client.post(path, headers=CSRF)).status_code == 204
    assert (await client.post(path, headers=CSRF)).status_code == 429


@pytest.mark.parametrize("embedded_via", ["header", "cookie", "insecure"])
async def test_tma_cookie_attributes_survive_refresh(
    client: AsyncClient, rest_user: ChatModel, monkeypatch: pytest.MonkeyPatch, embedded_via: str
) -> None:
    secure = embedded_via != "insecure"
    monkeypatch.setattr(CONFIG, "api_cookie_secure", secure)
    init_data = sign({"user": json.dumps({"id": rest_user.tid, "first_name": "Test"})}, CONFIG.token)
    login = await client.post("/v1/auth/login/tma", json={"initData": init_data})
    assert login.status_code == 200
    headers = dict(CSRF)
    if embedded_via == "header":
        client.cookies.delete(EMBED_COOKIE)
        headers["X-Sophie-Embed"] = "tma"
    refreshed = await client.post("/v1/auth/refresh", headers=headers)
    assert refreshed.status_code == 200
    for response in (login, refreshed):
        cookies = response.headers.get_list("set-cookie")
        assert len(cookies) == (3 if secure else 2)
        for cookie in cookies:
            attributes = ("HttpOnly", "Secure", "SameSite=none", "Path=/", "Partitioned") if secure else ("SameSite=lax",)
            assert all(attribute in cookie for attribute in attributes)
        if secure:
            assert response.cookies[EMBED_COOKIE] == "tma"
    logout = await client.post("/v1/auth/logout", headers=CSRF)
    assert logout.status_code == 204
    if secure:
        assert any(
            cookie.startswith(f"{EMBED_COOKIE}=") and "Max-Age=0" in cookie and "Partitioned" in cookie
            for cookie in logout.headers.get_list("set-cookie")
        )


async def test_cookie_auth_config_and_logout(
    client: AsyncClient, rest_app: FastAPI, rest_user: ChatModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(CONFIG, "owner_id", rest_user.tid)
    config = await client.get("/v1/config")
    assert config.json() == {"telegram_bot_username": "sophie_test_bot", "environment": CONFIG.environment}
    assert (await client.get("/v1/config")).json() == config.json()
    rest_app.state.services.bot.get_me.assert_awaited_once()

    assert (await client.get("/v1/auth/me")).status_code == 401
    login = await client.post("/v1/auth/login/operator", json={"token": STATIC_TOKEN})
    assert login.status_code == 200
    assert login.headers["cache-control"] == "no-store"
    cookies = login.headers.get_list("set-cookie")
    assert len(cookies) == 2
    for cookie in cookies:
        assert all(attribute in cookie for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"))
    assert any("sophie_access=" in cookie and "Max-Age=900" in cookie for cookie in cookies)
    assert any("sophie_refresh=" in cookie and "Max-Age=604800" in cookie for cookie in cookies)

    me = await client.get("/v1/auth/me")
    assert me.json() == {
        "user_iid": str(rest_user.iid),
        "user_tid": rest_user.tid,
        "first_name": "Test chat",
        "last_name": None,
        "username": None,
        "is_operator": True,
        "scopes": ["operator"],
    }
    assert (await client.get("/v1/auth/me", headers={"Authorization": "Bearer invalid"})).status_code == 401

    for path in ("/v1/auth/refresh", "/v1/auth/logout", "/v1/auth/logout-all"):
        missing_csrf = await client.post(path)
        assert missing_csrf.status_code == 403
        assert missing_csrf.json() == {
            "detail": "Missing CSRF header",
            "code": "forbidden",
            "message": "Missing CSRF header",
        }
    for path in ("/v1/auth/refresh", "/v1/auth/logout"):
        assert (await client.post(path, headers={"Authorization": "Bearer unrelated"})).status_code == 403

    refreshed = await client.post("/v1/auth/refresh", headers=CSRF)
    assert refreshed.status_code == 200, refreshed.text

    logout = await client.post("/v1/auth/logout", headers=CSRF)
    assert logout.status_code == 204 and not logout.content
    assert all("Max-Age=0" in cookie for cookie in logout.headers.get_list("set-cookie"))
    assert (await client.get("/v1/auth/me")).status_code == 401
    for token in (login.json()["refresh_token"], refreshed.json()["refresh_token"]):
        assert (await client.post("/v1/auth/refresh", json={"refresh_token": token})).status_code == 401


async def test_rotation_claims_token_once_preserves_scope_and_revokes_replayed_family(
    client: AsyncClient, rest_user: ChatModel
) -> None:
    initial = await create_tokens(rest_user, ["operator", "example"], auth_source="static_operator", credential_id=hash_token(STATIC_TOKEN))
    unrelated = await create_tokens(rest_user, ["example"])
    body = {"refresh_token": initial.refresh_token}
    first, second = await gather(
        client.post("/v1/auth/refresh", json=body, headers=CSRF),
        client.post("/v1/auth/refresh", json=body, headers=CSRF),
    )
    assert sorted([first.status_code, second.status_code]) == [200, 409]
    rotated = (first if first.status_code == 200 else second).json()
    current_user = await client.get("/v1/auth/me", headers={"Authorization": f"Bearer {rotated['access_token']}"})
    assert current_user.json()["scopes"] == ["operator", "example"]

    original = await RefreshTokenModel.find_one(RefreshTokenModel.token_hash == hash_token(initial.refresh_token))
    assert original is not None
    assert original.replacement_token_hash == hash_token(rotated["refresh_token"])
    family_query = {"family_id": original.family_id}
    assert await RefreshTokenModel.find(family_query).count() == 2
    original.rotated_at = datetime.now(UTC) - timedelta(seconds=11)
    await original.save()

    replay = await client.post("/v1/auth/refresh", json=body, headers=CSRF)
    assert replay.status_code == 401
    assert await RefreshTokenModel.find(family_query).count() == 0
    assert (
        await client.post("/v1/auth/refresh", json={"refresh_token": unrelated.refresh_token}, headers=CSRF)
    ).status_code == 200


@pytest.mark.parametrize("revoke", ["rotate_static", "clear_static", "delete_api_token", "expire", "legacy"])
async def test_operator_refresh_checks_the_original_credential_and_session_cap(
    client: AsyncClient, rest_user: ChatModel, monkeypatch: pytest.MonkeyPatch, revoke: str
) -> None:
    monkeypatch.setattr(CONFIG, "owner_id", rest_user.tid)
    monkeypatch.setattr(CONFIG, "api_access_token_expire_minutes", 48 * 60)
    raw_credential = STATIC_TOKEN
    if revoke == "delete_api_token":
        raw_credential = "database-operator-token"
        api_token = await ApiTokenModel(token_hash=hash_token(raw_credential), label="integration", user=rest_user).insert()
    login = await client.post("/v1/auth/login/operator", json={"token": raw_credential})
    assert login.status_code == 200, login.text
    original = await RefreshTokenModel.find_one(
        RefreshTokenModel.token_hash == hash_token(login.json()["refresh_token"])
    )
    assert original is not None
    assert original.auth_source == ("api_token" if revoke == "delete_api_token" else "static_operator")
    assert original.credential_id == (str(api_token.id) if revoke == "delete_api_token" else hash_token(STATIC_TOKEN))
    assert original.session_expires_at is not None
    assert original.session_expires_at - original.created_at == timedelta(hours=24)
    rotated = await client.post("/v1/auth/refresh", headers=CSRF)
    assert rotated.status_code == 200, rotated.text
    successor = await RefreshTokenModel.find_one(
        RefreshTokenModel.token_hash == hash_token(rotated.json()["refresh_token"])
    )
    assert successor is not None
    assert successor.family_id == original.family_id
    assert successor.auth_source == original.auth_source
    assert successor.credential_id == original.credential_id
    assert successor.session_expires_at == original.session_expires_at
    claims = jwt.decode(rotated.json()["access_token"], CONFIG.api_jwt_secret, algorithms=["HS256"])
    assert claims["exp"] == int(original.session_expires_at.replace(tzinfo=UTC).timestamp())
    match revoke:
        case "rotate_static":
            monkeypatch.setattr(CONFIG, "api_operator_token", "new-static-token")
        case "clear_static":
            monkeypatch.setattr(CONFIG, "api_operator_token", None)
        case "delete_api_token":
            await api_token.delete()
        case "expire":
            successor.session_expires_at = datetime.now(UTC) - timedelta(seconds=1)
            await successor.save()
        case "legacy":
            await RefreshTokenModel.get_pymongo_collection().update_one(
                {"_id": successor.id}, {"$unset": {"auth_source": "", "credential_id": "", "session_expires_at": ""}}
            )
    assert (await client.post("/v1/auth/refresh", headers=CSRF)).status_code == 401
    assert not await RefreshTokenModel.find(RefreshTokenModel.family_id == original.family_id).exists()


async def test_refresh_can_retry_after_the_successor_insert_fails(client: AsyncClient, rest_user: ChatModel) -> None:
    original = await create_tokens(rest_user)
    body = {"refresh_token": original.refresh_token}
    with (
        patch.object(RefreshTokenModel, "insert", AsyncMock(side_effect=PyMongoError("test write failure"))),
        pytest.raises(PyMongoError, match="test write failure"),
    ):
        await client.post("/v1/auth/refresh", json=body)
    parent = await RefreshTokenModel.find_one(RefreshTokenModel.token_hash == hash_token(original.refresh_token))
    assert parent is not None and parent.rotated_at is None and parent.replacement_token_hash is None
    retry = await client.post("/v1/auth/refresh", json=body)
    assert retry.status_code == 200, retry.text


async def test_expired_refresh_returns_401(client: AsyncClient, rest_user: ChatModel) -> None:
    refresh = "expired-test-refresh"
    await RefreshTokenModel(
        token_hash=hash_token(refresh),
        user=rest_user,
        expires_at=datetime.now(UTC) - timedelta(minutes=5),
    ).insert()
    response = await client.post("/v1/auth/refresh", json={"refresh_token": refresh})
    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_filter_action_catalog_and_note_settings_routes(client: AsyncClient, rest_user: ChatModel) -> None:
    auth = operator_headers(rest_user)
    assert (await client.get("/v1/catalog/filter-actions", headers=auth)).status_code == 200
    assert (await client.get("/filters/actions", headers=auth)).status_code == 404

    chat = await make_chat(-941_011, ChatType.group)
    settings = await client.get(f"/v1/chats/{chat.iid}/notes/settings", headers=auth)
    assert settings.status_code == 200
    assert "enabled" in settings.json()


async def test_warn_endpoints_list_and_delete(client: AsyncClient, rest_user: ChatModel) -> None:
    auth = operator_headers(rest_user)
    chat = await make_chat(-941_021, ChatType.group)
    warn = await WarnModel(chat=chat, admin=rest_user, user=rest_user, reason="test warning").insert()

    list_path = f"/v1/chats/{chat.iid}/users/{rest_user.tid}/warns"
    assert [item["id"] for item in (await client.get(list_path, headers=auth)).json()] == [str(warn.id)]
    deleted = await client.delete(f"/v1/chats/{chat.iid}/warns/{warn.id}", headers=auth)
    assert deleted.status_code == 204 and not deleted.content
    assert (await client.get(list_path, headers=auth)).json() == []


async def test_logs_pagination(client: AsyncClient, rest_user: ChatModel) -> None:
    chat = await make_chat(-941_031, ChatType.group)
    removed_user = await make_chat(941_032)
    for index in range(3):
        await LogModel(
            chat=chat,
            user=rest_user if index < 2 else removed_user,
            event="test_event",
            timestamp=datetime.now(UTC) + timedelta(seconds=index),
            details={"index": index},
        ).insert()
    await removed_user.delete()
    path = f"/v1/chats/{chat.iid}/logs"
    auth = operator_headers(rest_user)
    first = (await client.get(path, params={"limit": 1, "offset": 1}, headers=auth)).json()
    assert first["total"] == 3 and first["has_more"]
    assert first["items"][0]["details"] == {"index": 1}
    last = (await client.get(path, params={"limit": 1, "offset": 2}, headers=auth)).json()
    assert last["limit"] == 1 and last["offset"] == 2 and not last["has_more"]
    assert last["items"][0]["user_id"] == rest_user.tid
    with patch.object(ChatModel, "find", wraps=ChatModel.find) as find_users:
        page = (await client.get(path, headers=auth)).json()
    find_users.assert_called_once()
    assert set(dict(find_users.call_args.args[0])["_id"]["$in"]) == {rest_user.iid, removed_user.iid}
    assert [item["user_id"] for item in page["items"]] == [0, rest_user.tid, rest_user.tid]
    assert page["items"][0]["user_name"] == "Unknown"
    assert any(list(index.document["key"].items()) == [("chat.$id", 1), ("timestamp", -1)] for index in LogModel.Settings.indexes)


async def test_federation_bans_pagination(client: AsyncClient, rest_user: ChatModel) -> None:
    moderator = await make_chat(941_041)
    chat = await make_chat(-941_042, ChatType.group)
    federation = await Federation(fed_id=str(uuid4()), fed_name="Test", creator=moderator).insert()
    for index in range(3):
        await FederationBan(
            fed_id=federation.fed_id,
            user_id=941_050 + index,
            banned_chats=[chat],
            by=moderator,
            time=datetime.now(UTC) + timedelta(seconds=index),
        ).insert()
    path = f"/v1/federations/{federation.fed_id}/bans"
    auth = operator_headers(rest_user)
    page = (await client.get(path, params={"limit": 1, "offset": 1}, headers=auth)).json()
    assert page["total"] == 3 and page["has_more"]
    assert page["items"][0]["user_id"] == 941_051
    assert page["items"][0]["by"] == moderator.tid
    assert page["items"][0]["banned_chats"] == [chat.tid]
    last = (await client.get(path, params={"limit": 1, "offset": 2}, headers=auth)).json()
    assert last["offset"] == 2 and not last["has_more"]


async def test_federation_log_channel_requires_admin_in_the_destination(
    client: AsyncClient, rest_user: ChatModel, rest_app: FastAPI
) -> None:
    destination = await make_chat(-941_043, ChatType.channel)
    federation = await Federation(fed_id=str(uuid4()), fed_name="Test", creator=rest_user).insert()
    path = f"/v1/federations/{federation.fed_id}/log-channel"
    owner_auth = {"Authorization": f"Bearer {create_access_token({'sub': str(rest_user.iid)})}"}
    private = await client.post(path, headers=operator_headers(rest_user), json={"chat_iid": str(rest_user.iid)})
    assert private.status_code == 400
    payload = {"chat_iid": str(destination.iid)}
    assert (await client.post(path, headers=owner_auth, json=payload)).status_code == 403
    member = ChatMemberOwner(user=User(id=rest_user.tid, is_bot=False, first_name="Admin"), is_anonymous=False)
    await ChatAdminModel(chat=destination, user=rest_user, member=member).insert()
    assert (await client.post(path, headers=owner_auth, json=payload)).status_code == 204
    assert (await client.delete(path, headers=owner_auth)).status_code == 204
    rest_app.state.services.bot.get_chat_administrators.reset_mock()
    assert (await client.post(path, headers=operator_headers(rest_user), json=payload)).status_code == 204
    rest_app.state.services.bot.get_chat_administrators.assert_not_awaited()


async def test_web_federation_ban_and_unban_propagate_in_telegram(
    client: AsyncClient, rest_user: ChatModel, rest_app: FastAPI
) -> None:
    target = await make_chat(941_044)
    chat = await make_chat(-941_045, ChatType.group)
    await UserInGroupModel(user=target, group=chat, last_saw=datetime.now(UTC)).insert()
    federation = await Federation(fed_id=str(uuid4()), fed_name="Test", creator=rest_user, chats=[chat]).insert()
    path = f"/v1/federations/{federation.fed_id}/bans"
    headers = operator_headers(rest_user)
    services = rest_app.state.services
    services.bot.ban_chat_member = AsyncMock(return_value=True)
    services.bot.unban_chat_member = AsyncMock(return_value=True)
    scheduler = ProcessFederationBans(services)

    created = await client.post(path, headers=headers, json={"user_id": target.tid, "reason": "Test"})
    assert created.status_code == 200, created.text
    await scheduler.handle()
    services.bot.ban_chat_member.assert_awaited_once_with(chat.tid, target.tid, until_date=None)
    assert (await client.get(path, headers=headers)).json()["items"][0]["banned_chats"] == [chat.tid]

    removed = await client.delete(f"{path}/{target.tid}", headers=headers)
    assert removed.status_code == 204
    assert (await client.get(path, headers=headers)).json()["items"] == []
    task = await FederationTask.find_one(
        FederationTask.fed_id == federation.fed_id, FederationTask.task_type == FederationTaskType.UNBAN
    )
    assert task is not None and task.unban_chat_iids == [chat.iid]
    await scheduler.handle()
    services.bot.unban_chat_member.assert_awaited_once_with(chat.tid, target.tid, only_if_banned=True)
    assert await FederationTask.find(
        FederationTask.fed_id == federation.fed_id, FederationTask.status == TaskStatus.COMPLETED
    ).count() == 2


async def test_logout_all_revokes_every_session_for_the_user(client: AsyncClient, rest_user: ChatModel) -> None:
    first = await create_tokens(rest_user)
    second = await create_tokens(rest_user)
    other_user = await make_chat(941_061)
    other = await create_tokens(other_user)
    auth = {"Authorization": f"Bearer {first.access_token}"}
    response = await client.post("/v1/auth/logout-all", headers=auth)
    assert response.status_code == 204 and not response.content
    assert len(response.headers.get_list("set-cookie")) == 2

    for token in (first, second):
        assert (await client.post("/v1/auth/refresh", json={"refresh_token": token.refresh_token})).status_code == 401
    assert (await client.post("/v1/auth/refresh", json={"refresh_token": other.refresh_token})).status_code == 200


async def test_admin_snapshot_refreshes_stale_access_and_chat_sync_is_guarded(
    client: AsyncClient, rest_user: ChatModel, rest_app: FastAPI
) -> None:
    chat = await make_chat(-941_071, ChatType.group)
    member = ChatMemberOwner(user=User(id=rest_user.tid, is_bot=False, first_name="Admin"), is_anonymous=False)
    admin = await ChatAdminModel(chat=chat, user=rest_user, member=member).insert()
    bot = rest_app.state.services.bot
    bot.get_chat_administrators.return_value = [member]
    auth = {"Authorization": f"Bearer {create_access_token({'sub': str(rest_user.iid)})}"}

    listing = await client.get("/v1/chats", headers=auth)
    assert listing.status_code == 200
    assert [entry["chat_iid"] for entry in listing.json()] == [str(chat.iid)]
    for _attempt in range(2):
        result = await client.post("/v1/chats/sync", headers=auth, json={"chat_iid": str(chat.iid)})
        assert result.status_code == 204

    bot.get_chat_administrators.assert_awaited_once_with(chat.tid)
    admin.last_updated = datetime.now(UTC) - timedelta(seconds=CACHE_ADMIN_TTL_SECONDS + 1)
    await admin.save()
    bot.get_chat_administrators.reset_mock(return_value=True)
    bot.get_chat_administrators.return_value = []
    rejected = await client.get(f"/v1/chats/{chat.iid}/notes/settings", headers=auth)
    assert rejected.status_code == 403
    bot.get_chat_administrators.assert_awaited_once_with(chat.tid)


@pytest.mark.parametrize("failure", ["redis", "telegram", "busy"])
async def test_stale_admin_permissions_fail_closed(
    client: AsyncClient, rest_user: ChatModel, rest_app: FastAPI, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    chat = await make_chat(-941_072, ChatType.group)
    member = ChatMemberOwner(user=User(id=rest_user.tid, is_bot=False, first_name="Admin"), is_anonymous=False)
    await ChatAdminModel(
        chat=chat, user=rest_user, member=member, last_updated=datetime.now(UTC) - timedelta(days=1)
    ).insert()
    services = rest_app.state.services
    if failure == "redis":
        monkeypatch.setattr(services.redis, "set", AsyncMock(side_effect=RedisConnectionError))
    elif failure == "telegram":
        services.bot.get_chat_administrators.side_effect = TelegramNetworkError(
            GetChatAdministrators(chat_id=chat.tid), "unavailable"
        )
    else:
        await services.redis.set(f"{REFRESH_LOCK_PREFIX}{chat.iid}", "other-request", ex=30)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': str(rest_user.iid)})}"}
    result = await client.get(f"/v1/chats/{chat.iid}/notes/settings", headers=headers)
    assert result.status_code == 503
    assert result.json()["message"] == "Could not verify chat admin permissions, please retry"
    if failure == "telegram":
        services.bot.get_chat_administrators.side_effect = None
        assert (await client.get(f"/v1/chats/{chat.iid}/notes/settings", headers=headers)).status_code == 403


async def test_concurrent_admin_guard_waits_for_the_snapshot(
    client: AsyncClient, rest_user: ChatModel, rest_app: FastAPI
) -> None:
    chat = await make_chat(-941_073, ChatType.group)
    member = ChatMemberOwner(user=User(id=rest_user.tid, is_bot=False, first_name="Admin"), is_anonymous=False)
    await ChatAdminModel(
        chat=chat, user=rest_user, member=member, last_updated=datetime.now(UTC) - timedelta(days=1)
    ).insert()
    entered, finish = Event(), Event()

    async def get_admins(_chat_tid: int) -> list[ChatMemberOwner]:
        entered.set()
        await finish.wait()
        return []

    bot = rest_app.state.services.bot
    bot.get_chat_administrators.side_effect = get_admins
    headers = {"Authorization": f"Bearer {create_access_token({'sub': str(rest_user.iid)})}"}
    url = f"/v1/chats/{chat.iid}/notes/settings"
    first = create_task(client.get(url, headers=headers))
    await entered.wait()
    second = create_task(client.get(url, headers=headers))
    await sleep(0.1)
    still_waiting = not second.done()
    finish.set()
    responses = await gather(first, second)
    assert still_waiting
    assert [response.status_code for response in responses] == [403, 403]
    bot.get_chat_administrators.assert_awaited_once_with(chat.tid)


def test_openapi_declares_refresh_conflict_and_binary_media(rest_app: FastAPI) -> None:
    paths = rest_app.openapi()["paths"]
    refresh = paths["/v1/auth/refresh"]["post"]["responses"]
    assert refresh["409"]["content"]["application/json"]["schema"]["$ref"].endswith("/ApiErrorResponse")
    media = paths["/v1/telegram/media/proxy/{file_id}"]["get"]["responses"]["200"]["content"]
    assert media == {
        media_type: {"schema": {"type": "string", "format": "binary"}}
        for media_type in ("application/octet-stream", "application/x-tgsticker", "image/webp", "video/webm")
    }


async def test_warn_settings_patch_updates_actions_and_can_clear_expiration(
    client: AsyncClient, rest_user: ChatModel
) -> None:
    chat = await make_chat(-941_081, ChatType.group)
    url = f"/v1/chats/{chat.iid}/warns/settings"
    auth = operator_headers(rest_user)
    action = {"name": "example", "data": {"mode": "test"}}
    payload = {
        "max_warns": 5,
        "expiration_seconds": 60,
        "on_each_warn_actions": [action],
        "on_max_warn_actions": [action],
    }
    updated = await client.patch(url, headers=auth, json=payload)
    assert updated.status_code == 200
    assert updated.json() == payload
    cleared = await client.patch(url, headers=auth, json={"expiration_seconds": None})
    assert cleared.status_code == 200
    assert cleared.json() == {**payload, "expiration_seconds": None}
    assert (await client.get(url, headers=auth)).json() == cleared.json()


async def test_duplicate_note_names_conflict_and_list_only_resolves_media_once(
    client: AsyncClient, rest_user: ChatModel
) -> None:
    chat = await make_chat(-941_091, ChatType.group)
    path = f"/v1/chats/{chat.iid}/notes"
    auth = operator_headers(rest_user)
    created = await client.post(path, headers=auth, json={"names": ["Example"], "text": "Test"})
    assert created.status_code == 201
    duplicate = await client.post(path, headers=auth, json={"names": ["example"], "text": "Duplicate"})
    assert duplicate.status_code == 409
    listed = (await client.get(path, headers=auth)).json()
    assert listed["resolved_media"] == {}
    assert len(listed["notes"]) == 1
    assert "resolved_media" not in listed["notes"][0]
    single = await client.get(f"{path}/{created.json()['id']}", headers=auth)
    assert single.status_code == 200
    assert single.json()["resolved_media"] == {}


@pytest.mark.parametrize("enabled", [True, False])
async def test_rest_rollout_controls_module_mounting(
    enabled: bool, test_redis: Redis, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("src.telegram.startup.init_database", AsyncMock())
    await set_enabled("rest_api_v1", enabled, redis=test_redis)
    services = SimpleNamespace(redis=test_redis, modules=discover_modules(["rest"]), db=object())
    app = create_app()
    try:
        await initialize_rest_mode(RestModeRuntime(config=CONFIG, services=services, app=app))
        paths = app.openapi()["paths"]
        assert ("/v1/config" in paths) is enabled
        assert "/health" in paths
    finally:
        await delete_override("rest_api_v1", redis=test_redis)


async def test_refresh_rotates_an_existing_session_without_rotation_fields(
    client: AsyncClient, rest_user: ChatModel
) -> None:
    initial = await create_tokens(rest_user)
    token_hash = hash_token(initial.refresh_token)
    await RefreshTokenModel.get_pymongo_collection().update_one(
        {"token_hash": token_hash},
        {"$unset": {"scopes": "", "family_id": "", "rotated_at": "", "replacement_token_hash": ""}},
    )
    body = {"refresh_token": initial.refresh_token}
    refresh = await client.post("/v1/auth/refresh", json=body)
    assert refresh.status_code == 200
    assert (await client.get("/v1/auth/me")).json()["scopes"] == []
    assert (await client.post("/v1/auth/logout", json=body)).status_code == 204
    assert (
        await client.post("/v1/auth/refresh", json={"refresh_token": refresh.json()["refresh_token"]})
    ).status_code == 401


async def test_disabling_preserves_stored_retired_commands_and_rejects_new_invalid(
    client: AsyncClient, rest_user: ChatModel
) -> None:
    group = await make_chat(-abs(uuid4().int % 10**12), ChatType.supergroup)
    await DisablingModel(chat=group, cmds=["retired_cmd"]).insert()
    headers = operator_headers(rest_user)

    preserved = await client.put(
        f"/v1/chats/{group.iid}/disabling",
        json={"disabled": ["retired_cmd", "notes", "notes"]},
        headers=headers,
    )
    assert preserved.status_code == 200
    assert preserved.json() == {"disabled": ["retired_cmd", "notes"]}

    rejected = await client.put(
        f"/v1/chats/{group.iid}/disabling",
        json={"disabled": ["retired_cmd", "never_existed"]},
        headers=headers,
    )
    assert rejected.status_code == 422
