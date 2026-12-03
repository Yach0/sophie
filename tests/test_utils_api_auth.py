import hashlib
import hmac
import time
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from aiogram.enums import ChatMemberStatus
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pymongo.errors import PyMongoError

from sophie_bot.utils.api.auth import (
    AuthContext,
    create_access_token,
    generate_token,
    get_current_auth,
    get_current_operator,
    hash_token,
    rest_require_admin,
    verify_telegram_login_widget,
)


@pytest.fixture
def mock_config():
    with patch("sophie_bot.utils.api.auth.CONFIG") as mock:
        mock.api_jwt_secret = "test_secret_that_is_at_least_32_bytes_long"
        mock.token = "12345:TEST_TOKEN"
        mock.operators = [12345]
        mock.owner_id = 23456
        mock.api_access_token_expire_minutes = 15
        yield mock


def test_generate_token():
    token = generate_token(32)
    assert len(token) > 32  # token_urlsafe returns more than requested bytes as characters
    assert isinstance(token, str)


def test_hash_token():
    token = "test_token"
    expected_hash = hashlib.sha256(token.encode()).hexdigest()
    assert hash_token(token) == expected_hash


def test_create_access_token(mock_config):
    data = {"sub": "user_123"}
    token = create_access_token(data)
    decoded = jwt.decode(token, mock_config.api_jwt_secret, algorithms=["HS256"])
    assert decoded["sub"] == "user_123"
    assert "exp" in decoded


def test_create_access_token_with_delta(mock_config):
    data = {"sub": "user_123"}
    expires_delta = timedelta(hours=1)
    token = create_access_token(data, expires_delta=expires_delta)
    decoded = jwt.decode(token, mock_config.api_jwt_secret, algorithms=["HS256"])
    assert decoded["sub"] == "user_123"

    # Check expiration is roughly 1 hour from now
    expected_exp = int((datetime.now(UTC) + expires_delta).timestamp())
    assert abs(decoded["exp"] - expected_exp) < 5


def test_verify_telegram_login_widget_success(mock_config):
    auth_date = int(time.time())
    data = {"id": "12345", "first_name": "Test", "auth_date": str(auth_date)}
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret_key = hashlib.sha256(mock_config.token.encode()).digest()
    hash_value = hmac.HMAC(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    data_with_hash = data.copy()
    data_with_hash["hash"] = hash_value

    returned_data, returned_hash = verify_telegram_login_widget(data_with_hash)
    assert returned_data["id"] == "12345"
    assert returned_hash == hash_value


def test_verify_telegram_login_widget_missing_hash(mock_config):
    data = {"id": "12345"}
    with pytest.raises(HTTPException) as excinfo:
        verify_telegram_login_widget(data)
    assert excinfo.value.status_code == 400
    assert excinfo.value.detail == "Missing hash"


def test_verify_telegram_login_widget_with_none_values(mock_config):
    auth_date = int(time.time())
    data = {"id": "12345", "first_name": "Test", "last_name": None, "auth_date": str(auth_date)}
    # Hash should be calculated excluding None values
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()) if v is not None and k != "hash")
    secret_key = hashlib.sha256(mock_config.token.encode()).digest()
    hash_value = hmac.HMAC(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    data_with_hash = data.copy()
    data_with_hash["hash"] = hash_value

    returned_data, returned_hash = verify_telegram_login_widget(data_with_hash)
    assert returned_data["id"] == "12345"
    assert returned_data["last_name"] is None
    assert returned_hash == hash_value


@pytest.mark.asyncio
async def test_get_current_user_success(mock_config):
    user_id = "507f1f77bcf86cd799439011"
    token = jwt.encode({"sub": user_id, "exp": datetime.now(UTC) + timedelta(minutes=15)}, mock_config.api_jwt_secret)
    auth_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    mock_user = MagicMock()

    with patch("sophie_bot.utils.api.auth.ChatModel.get_by_iid", new_callable=AsyncMock) as mock_get_by_iid:
        mock_get_by_iid.return_value = mock_user
        auth = await get_current_auth(Request({"type": "http"}), auth_creds, None)
        user = auth.user
        assert user == mock_user
        mock_get_by_iid.assert_called_once()


@pytest.mark.asyncio
async def test_get_current_user_expired(mock_config):
    user_id = "507f1f77bcf86cd799439011"
    token = jwt.encode({"sub": user_id, "exp": datetime.now(UTC) - timedelta(minutes=15)}, mock_config.api_jwt_secret)
    auth_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as excinfo:
        await get_current_auth(Request({"type": "http"}), auth_creds, None)
    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "Token expired"


@pytest.mark.asyncio
async def test_get_current_user_invalid_token(mock_config):
    auth_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid_token")

    with pytest.raises(HTTPException) as excinfo:
        await get_current_auth(Request({"type": "http"}), auth_creds, None)
    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "Could not validate credentials"


@pytest.mark.asyncio
async def test_rest_require_admin_owner_allows_creator(mock_config):
    chat = MagicMock()
    user = MagicMock()
    user.tid = 555

    admin_member = MagicMock()
    admin_member.status = ChatMemberStatus.CREATOR
    admin_member.can_restrict_members = False

    admin_record = MagicMock()
    admin_record.member = admin_member

    dependency = rest_require_admin(permission="can_restrict_members", require_owner=True)

    with (
        patch(
            "sophie_bot.utils.api.auth.ensure_admin_snapshot",
            new=AsyncMock(),
        ),
        patch(
            "sophie_bot.utils.api.auth.get_admin_record",
            new=AsyncMock(return_value=admin_record),
        ),
    ):
        result = await dependency(chat, AuthContext(user), MagicMock())
        assert result == user


@pytest.mark.asyncio
async def test_rest_require_admin_owner_rejects_non_creator(mock_config):
    chat = MagicMock()
    user = MagicMock()
    user.tid = 777

    admin_member = MagicMock()
    admin_member.status = ChatMemberStatus.ADMINISTRATOR
    admin_member.can_restrict_members = True

    admin_record = MagicMock()
    admin_record.member = admin_member

    dependency = rest_require_admin(require_owner=True)

    with (
        patch(
            "sophie_bot.utils.api.auth.ensure_admin_snapshot",
            new=AsyncMock(),
        ),
        patch(
            "sophie_bot.utils.api.auth.get_admin_record",
            new=AsyncMock(return_value=admin_record),
        ),
        pytest.raises(HTTPException) as excinfo,
    ):
        await dependency(chat, AuthContext(user), MagicMock())

    assert excinfo.value.status_code == 403
    assert excinfo.value.detail == "You must be the chat owner to perform this action"


@pytest.mark.asyncio
async def test_rest_require_admin_owner_bypasses_permission_check(mock_config):
    chat = MagicMock()
    user = MagicMock()
    user.tid = 888

    admin_member = MagicMock()
    admin_member.status = ChatMemberStatus.CREATOR
    admin_member.can_restrict_members = False

    admin_record = MagicMock()
    admin_record.member = admin_member

    dependency = rest_require_admin(permission="can_restrict_members")

    with (
        patch(
            "sophie_bot.utils.api.auth.ensure_admin_snapshot",
            new=AsyncMock(),
        ),
        patch(
            "sophie_bot.utils.api.auth.get_admin_record",
            new=AsyncMock(return_value=admin_record),
        ),
    ):
        result = await dependency(chat, AuthContext(user), MagicMock())
        assert result == user


@pytest.mark.asyncio
async def test_get_current_user_not_found(mock_config):
    user_id = "507f1f77bcf86cd799439011"
    token = jwt.encode({"sub": user_id, "exp": datetime.now(UTC) + timedelta(minutes=15)}, mock_config.api_jwt_secret)
    auth_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with patch("sophie_bot.utils.api.auth.ChatModel.get_by_iid", new_callable=AsyncMock) as mock_get_by_iid:
        mock_get_by_iid.return_value = None
        with pytest.raises(HTTPException) as excinfo:
            await get_current_auth(Request({"type": "http"}), auth_creds, None)
        assert excinfo.value.status_code == 401
        assert excinfo.value.detail == "Could not validate credentials"


@pytest.mark.asyncio
async def test_get_current_user_no_sub(mock_config):
    token = jwt.encode({"exp": datetime.now(UTC) + timedelta(minutes=15)}, mock_config.api_jwt_secret)
    auth_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as excinfo:
        await get_current_auth(Request({"type": "http"}), auth_creds, None)
    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "Could not validate credentials"


@pytest.mark.asyncio
async def test_get_current_user_invalid_iid(mock_config):
    token = jwt.encode(
        {"sub": "invalid_iid", "exp": datetime.now(UTC) + timedelta(minutes=15)}, mock_config.api_jwt_secret
    )
    auth_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as excinfo:
        await get_current_auth(Request({"type": "http"}), auth_creds, None)
    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "Could not validate credentials"


@pytest.mark.asyncio
async def test_get_current_user_db_error(mock_config):
    user_id = "507f1f77bcf86cd799439011"
    token = jwt.encode({"sub": user_id, "exp": datetime.now(UTC) + timedelta(minutes=15)}, mock_config.api_jwt_secret)
    auth_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with patch("sophie_bot.utils.api.auth.ChatModel.get_by_iid", new_callable=AsyncMock) as mock_get_by_iid:
        mock_get_by_iid.side_effect = PyMongoError("DB Error")
        with pytest.raises(HTTPException) as excinfo:
            await get_current_auth(Request({"type": "http"}), auth_creds, None)
        assert excinfo.value.status_code == 401
        assert excinfo.value.detail == "Could not validate credentials"


@pytest.mark.asyncio
@pytest.mark.parametrize(("user_tid", "scopes"), [(12345, ()), (23456, ()), (99999, ("operator",))])
async def test_get_current_operator_allows_operator(
    mock_config: MagicMock, user_tid: int, scopes: tuple[str, ...]
) -> None:
    user = MagicMock(tid=user_tid)
    assert await get_current_operator(AuthContext(user, scopes)) is user


@pytest.mark.asyncio
async def test_get_current_operator_forbidden(mock_config: MagicMock) -> None:
    user = MagicMock(tid=99999)
    with pytest.raises(HTTPException) as excinfo:
        await get_current_operator(AuthContext(user, ("user",)))
    assert excinfo.value.status_code == 403
    assert excinfo.value.detail == "Not enough permissions"
