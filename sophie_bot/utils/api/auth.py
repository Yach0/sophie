import hashlib
import hmac
import secrets
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import jwt
import structlog
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from beanie import PydanticObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import (
    APIKeyCookie,
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from pydantic_core import ValidationError
from pymongo.errors import PyMongoError
from redis.exceptions import RedisError

from sophie_bot.db.models.chat import ChatModel, ChatType
from sophie_bot.services.rest import ServicesDep
from src.shared.config import CONFIG
from src.telegram.modules.utils_.admin import AdminSnapshotBusyError, ensure_admin_snapshot, get_admin_record
from src.telegram.services.application import ApplicationServices

bearer_scheme = HTTPBearer(auto_error=False)
cookie_scheme = APIKeyCookie(name=CONFIG.api_access_cookie_name, auto_error=False)
BearerAuth = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
AccessCookie = Annotated[str | None, Depends(cookie_scheme)]
logger = structlog.get_logger(__name__)


def create_access_token(
    data: dict[str, str | list[str]],
    expires_delta: timedelta | None = None,
    *,
    session_expires_at: datetime | None = None,
) -> str:
    ttl = expires_delta if expires_delta is not None else timedelta(minutes=CONFIG.api_access_token_expire_minutes)
    expires_at = datetime.now(UTC) + ttl
    if session_expires_at is not None:
        expires_at = min(expires_at, session_expires_at)
    to_encode = {**data, "exp": expires_at}
    return jwt.encode(to_encode, CONFIG.api_jwt_secret, algorithm="HS256")


def generate_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _verify_telegram_data(data: dict[str, Any], hash_value: str, secret_key: bytes) -> None:
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()) if v is not None)
    calculated_hash = hmac.HMAC(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, hash_value):
        raise HTTPException(status_code=403, detail="Invalid hash")

    # Check auth_date
    auth_date = int(data.get("auth_date", 0))
    now = time.time()
    if auth_date > now + 60:  # Allow 1 minute clock drift
        raise HTTPException(status_code=403, detail="Data is from the future")
    if now - auth_date > 86400:  # 1 day expiration
        raise HTTPException(status_code=403, detail="Data is outdated")


def verify_telegram_login_widget(data: dict[str, Any]) -> tuple[dict[str, Any], str]:
    if "hash" not in data:
        raise HTTPException(status_code=400, detail="Missing hash")

    hash_value = data.pop("hash")
    secret_key = hashlib.sha256(CONFIG.token.encode()).digest()
    _verify_telegram_data(data, hash_value, secret_key)

    return data, hash_value


def require_csrf_header(request: Request) -> None:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.headers.get("x-requested-with") != "SophieHub":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing CSRF header")


@dataclass(frozen=True, slots=True)
class AuthContext:
    user: ChatModel
    scopes: tuple[str, ...] = ()


async def get_current_auth(request: Request, bearer: BearerAuth, cookie: AccessCookie) -> AuthContext:
    token = bearer.credentials if bearer else cookie
    if bearer is None and cookie:
        require_csrf_header(request)
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception

    try:
        payload = jwt.decode(token, CONFIG.api_jwt_secret, algorithms=["HS256"], options={"require": ["sub", "exp"]})
        user_id = payload["sub"]
        scopes = payload.get("scopes", [])
        if not isinstance(scopes, list) or not all(isinstance(scope, str) for scope in scopes):
            raise credentials_exception
    except jwt.ExpiredSignatureError:
        logger.warning("JWT token expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        logger.warning("Invalid JWT token")
        raise credentials_exception

    try:
        user = await ChatModel.get_by_iid(PydanticObjectId(user_id))
    except (InvalidId, TypeError, ValueError, ValidationError, PyMongoError):
        logger.error("Failed to fetch user by iid from JWT", user_id=user_id)
        raise credentials_exception

    if user is None:
        logger.warning("User not found in database", user_id=user_id)
        raise credentials_exception

    return AuthContext(user=user, scopes=tuple(scopes))


CurrentAuth = Annotated[AuthContext, Depends(get_current_auth)]


async def get_current_user(auth: CurrentAuth) -> ChatModel:
    return auth.user


def is_operator_auth(user: ChatModel, scopes: Sequence[str]) -> bool:
    return user.tid in CONFIG.operators or user.tid == CONFIG.owner_id or "operator" in scopes


async def get_current_operator(auth: CurrentAuth) -> ChatModel:
    user = auth.user
    if is_operator_auth(user, auth.scopes):
        return user

    logger.warning("Unauthorized operator access attempt", user_id=user.tid)
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Not enough permissions",
    )


CurrentOperator = Annotated[ChatModel, Depends(get_current_operator)]


async def get_chat_or_404(chat_iid: PydanticObjectId) -> ChatModel:
    chat = await ChatModel.get_by_iid(chat_iid)
    if chat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
    return chat


async def verify_admin_snapshot(chat: ChatModel, services: ApplicationServices, *, force: bool = False) -> None:
    try:
        if force:
            await ensure_admin_snapshot(chat, bot=services.bot, redis=services.redis, force=True)
        else:
            await ensure_admin_snapshot(chat, bot=services.bot, redis=services.redis)
    except (AdminSnapshotBusyError, PyMongoError, RedisError, TelegramAPIError, TimeoutError) as error:
        logger.warning("Could not verify admin snapshot", chat_tid=chat.tid)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not verify chat admin permissions, please retry",
        ) from error


def rest_require_admin(
    permission: str | None = None, require_owner: bool = False
) -> Callable[[ChatModel, AuthContext, ApplicationServices], Awaitable[ChatModel]]:
    async def dependency(
        chat: Annotated[ChatModel, Depends(get_chat_or_404)],
        auth: CurrentAuth,
        services: ServicesDep,
    ) -> ChatModel:
        user = auth.user
        if is_operator_auth(user, auth.scopes):
            return user

        if chat.type != ChatType.private:
            await verify_admin_snapshot(chat, services)
        admin = await get_admin_record(chat, user)
        if not admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not an admin in this chat",
            )
        if require_owner:
            if admin.member.status != ChatMemberStatus.CREATOR:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You must be the chat owner to perform this action",
                )
            return user
        if admin.member.status == ChatMemberStatus.CREATOR:
            return user
        if permission and not getattr(admin.member, permission, False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You don't have the '{permission}' permission",
            )
        return user

    return dependency
