import hmac
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import jwt
from beanie import PydanticObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from init_data_py import validate_by_hash
from init_data_py.errors import AuthenticityError, ExpiredError, ParseError
from pydantic import BaseModel
from pymongo.errors import PyMongoError
from redis.exceptions import RedisError

from sophie_bot.db.db_exceptions import DBNotFoundException
from sophie_bot.db.models.api_token import ApiTokenModel
from sophie_bot.db.models.chat import ChatModel
from sophie_bot.db.models.refresh_token import AuthSource, RefreshTokenModel
from sophie_bot.services.rest import ServicesDep
from sophie_bot.utils.api.auth import (
    CurrentAuth,
    create_access_token,
    generate_token,
    hash_token,
    is_operator_auth,
    require_csrf_header,
    verify_telegram_login_widget,
)
from sophie_bot.utils.api.errors import ApiErrorResponse
from sophie_bot.utils.api.rate_limiter import rate_limit
from src.shared.config import CONFIG
from src.shared.utils.logger import security_log

router = APIRouter(prefix="/auth", tags=["auth"])
REFRESH_TTL = timedelta(days=7)
OPERATOR_SESSION_TTL = timedelta(hours=24)
ROTATION_GRACE = timedelta(seconds=10)
LOGIN_LIMIT = Depends(rate_limit(limit=20, window=60))
WIDGET_NONCE_COOKIE = "sophie_widget_nonce"
WIDGET_NONCE_TTL = 300
EMBED_COOKIE = "sophie_embed"


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class CurrentUserResponse(BaseModel):
    user_iid: PydanticObjectId
    user_tid: int
    first_name: str
    last_name: str | None
    username: str | None
    is_operator: bool
    scopes: list[str]


class TMALoginRequest(BaseModel):
    initData: str


class TelegramLoginWidgetData(BaseModel):
    id: int
    first_name: str
    last_name: str | None = None
    username: str | None = None
    photo_url: str | None = None
    auth_date: int
    hash: str


class OperatorLoginRequest(BaseModel):
    token: str


def is_tma_request(request: Request) -> bool:
    return request.headers.get("x-sophie-embed") == "tma" or request.cookies.get(EMBED_COOKIE) == "tma"


def set_auth_cookies(response: Response, tokens: Token, *, embedded: bool = False) -> Token:
    response.headers["Cache-Control"] = "no-store"
    partitioned = embedded and CONFIG.secure_api_cookies
    cookies = (
        (CONFIG.api_access_cookie_name, tokens.access_token, CONFIG.api_access_token_expire_minutes * 60),
        (CONFIG.api_refresh_cookie_name, tokens.refresh_token, int(REFRESH_TTL.total_seconds())),
    )
    for name, value, max_age in cookies:
        response.set_cookie(
            name,
            value,
            max_age=max_age,
            httponly=True,
            secure=CONFIG.secure_api_cookies,
            samesite="none" if partitioned else "lax",
            partitioned=partitioned,
        )
    if partitioned:
        response.set_cookie(
            EMBED_COOKIE,
            "tma",
            max_age=int(REFRESH_TTL.total_seconds()),
            httponly=True,
            secure=True,
            samesite="none",
            partitioned=True,
        )
    return tokens


def clear_auth_cookies(response: Response, *, embedded: bool) -> None:
    response.headers["Cache-Control"] = "no-store"
    partitioned = embedded and CONFIG.secure_api_cookies
    for cookie in (CONFIG.api_access_cookie_name, CONFIG.api_refresh_cookie_name):
        response.delete_cookie(cookie, httponly=True, secure=CONFIG.secure_api_cookies)
    if partitioned:
        # Partitioned cookies have a separate cookie jar and need a matching deletion.
        for cookie in (CONFIG.api_access_cookie_name, CONFIG.api_refresh_cookie_name, EMBED_COOKIE):
            response.set_cookie(
                cookie,
                max_age=0,
                httponly=True,
                secure=True,
                samesite="none",
                partitioned=True,
            )


async def create_tokens(
    user: ChatModel,
    scopes: Sequence[str] = (),
    *,
    parent: RefreshTokenModel | None = None,
    replacement: str | None = None,
    auth_source: AuthSource = "user",
    credential_id: str | None = None,
) -> Token:
    now = datetime.now(UTC)
    session_expires_at = parent.session_expires_at if parent else None
    if parent is None and auth_source != "user":
        session_expires_at = now + OPERATOR_SESSION_TTL
    if session_expires_at is not None:
        session_expires_at = session_expires_at.replace(tzinfo=UTC)
    refresh_token_str = replacement or generate_token(64)
    token_hash = hash_token(refresh_token_str)
    token = RefreshTokenModel(
        token_hash=token_hash,
        user=user,
        expires_at=now + REFRESH_TTL,
        scopes=list(scopes),
        auth_source=parent.auth_source if parent else auth_source,
        credential_id=parent.credential_id if parent else credential_id,
        session_expires_at=session_expires_at,
        family_id=parent.family_id if parent else generate_token(),
        created_at=now,
    )
    try:
        await token.insert()
    except PyMongoError:
        if parent is not None:
            await parent.release_rotation()
        raise
    # Revocation can race with the successor insert. Recheck the claimed token
    # after the insert so a successor cannot survive deletion of its family.
    if parent is not None and await RefreshTokenModel.get(parent.id) is None:
        await token.revoke_family()
        raise HTTPException(status_code=401, detail="Refresh session revoked")

    return Token(
        access_token=create_access_token(
            data={"sub": str(user.iid), "scopes": list(scopes)},
            session_expires_at=session_expires_at,
        ),
        refresh_token=refresh_token_str,
        token_type="bearer",
    )


@router.post("/login/tma", response_model=Token, dependencies=[LOGIN_LIMIT])
async def login_tma(data: TMALoginRequest, response: Response) -> Token:
    try:
        init_data = validate_by_hash(data.initData, CONFIG.token, expires_in=timedelta(days=1))
    except ParseError:
        security_log.warning("auth.tma.invalid_init_data")
        raise HTTPException(status_code=400, detail="Invalid init data")
    except (AuthenticityError, ExpiredError):
        security_log.warning("auth.tma.validation_failed")
        raise HTTPException(status_code=401, detail="Invalid init data")

    if init_data.user is None:
        security_log.warning("auth.tma.missing_user")
        raise HTTPException(status_code=400, detail="Missing user in init data")

    if not (user := await ChatModel.get_by_tid(init_data.user.id)):
        security_log.warning("auth.tma.user_not_found", user_tid=init_data.user.id)
        raise HTTPException(status_code=403, detail="User not found in database")

    security_log.info("auth.tma.login_success", user_tid=user.tid)
    return set_auth_cookies(response, await create_tokens(user), embedded=True)


@router.post("/widget/nonce", status_code=204, dependencies=[LOGIN_LIMIT])
async def issue_widget_nonce(request: Request, response: Response) -> None:
    require_csrf_header(request)
    nonce = jwt.encode(
        {
            "jti": generate_token(),
            "exp": datetime.now(UTC) + timedelta(seconds=WIDGET_NONCE_TTL),
            "aud": WIDGET_NONCE_COOKIE,
        },
        CONFIG.api_jwt_secret,
        algorithm="HS256",
    )
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        WIDGET_NONCE_COOKIE,
        nonce,
        max_age=WIDGET_NONCE_TTL,
        httponly=True,
        secure=CONFIG.secure_api_cookies,
    )


async def consume_widget_nonce(request: Request, services: ServicesDep) -> None:
    require_csrf_header(request)
    try:
        payload = jwt.decode(
            request.cookies.get(WIDGET_NONCE_COOKIE, ""),
            CONFIG.api_jwt_secret,
            algorithms=["HS256"],
            audience=WIDGET_NONCE_COOKIE,
            options={"require": ["jti", "exp", "aud"]},
        )
    except jwt.InvalidTokenError as error:
        raise HTTPException(status_code=403, detail="Invalid widget login nonce") from error

    try:
        consumed = await services.redis.set(
            f"auth:widget:nonce:{hash_token(payload['jti'])}",
            "1",
            nx=True,
            ex=WIDGET_NONCE_TTL,
        )
    except RedisError:
        security_log.warning("auth.widget.nonce_replay_store_unavailable")
        return
    if not consumed:
        raise HTTPException(status_code=403, detail="Invalid widget login nonce")


@router.post("/login/widget", response_model=Token, dependencies=[LOGIN_LIMIT])
async def login_widget(
    data: TelegramLoginWidgetData, request: Request, response: Response, services: ServicesDep
) -> Token:
    response.delete_cookie(WIDGET_NONCE_COOKIE, httponly=True, secure=CONFIG.secure_api_cookies)
    try:
        await consume_widget_nonce(request, services)
        verify_telegram_login_widget(data.model_dump())
        if not (user := await ChatModel.get_by_tid(data.id)):
            security_log.warning("auth.widget.user_not_found", user_tid=data.id)
            raise HTTPException(status_code=403, detail="User not found in database")
    except HTTPException as error:
        error.headers = {
            **(error.headers or {}),
            "Set-Cookie": response.headers["set-cookie"],
            "Cache-Control": "no-store",
        }
        raise

    security_log.info("auth.widget.login_success", user_tid=user.tid)
    return set_auth_cookies(response, await create_tokens(user))


@router.post("/login/operator", response_model=Token, dependencies=[LOGIN_LIMIT])
async def login_operator(data: OperatorLoginRequest, response: Response) -> Token:
    if CONFIG.api_operator_token and hmac.compare_digest(data.token, CONFIG.api_operator_token):
        if CONFIG.owner_id:
            user = await ChatModel.get_by_tid(CONFIG.owner_id)
            if not user:
                security_log.error("auth.operator.owner_not_found", owner_tid=CONFIG.owner_id)
                raise HTTPException(status_code=500, detail="Owner not found in database")
            security_log.info("auth.operator.login_success", user_tid=user.tid, method="static_token")
            tokens = await create_tokens(
                user,
                scopes=["operator"],
                auth_source="static_operator",
                credential_id=hash_token(data.token),
            )
            return set_auth_cookies(response, tokens)
        security_log.error("auth.operator.owner_id_not_configured")
        raise HTTPException(status_code=500, detail="Owner ID not configured")

    hashed = hash_token(data.token)
    try:
        api_token = await ApiTokenModel.get_by_hash(hashed)
    except DBNotFoundException:
        security_log.warning("auth.operator.login_failed")
        raise HTTPException(status_code=401, detail="Invalid token")

    user = api_token.user
    if not isinstance(user, ChatModel):
        raise HTTPException(status_code=401, detail="Invalid token")
    security_log.info("auth.operator.login_success", user_tid=user.tid, method="api_token", label=api_token.label)
    tokens = await create_tokens(user, scopes=["operator"], auth_source="api_token", credential_id=str(api_token.id))
    return set_auth_cookies(response, tokens)


def refresh_credential(request: Request, data: RefreshRequest | None) -> str | None:
    if data and data.refresh_token:
        return data.refresh_token

    refresh_cookie = request.cookies.get(CONFIG.api_refresh_cookie_name)
    if refresh_cookie or request.cookies.get(CONFIG.api_access_cookie_name):
        require_csrf_header(request)
    return refresh_cookie


async def operator_credential_is_current(token: RefreshTokenModel) -> bool:
    if token.credential_id is None or token.session_expires_at is None:
        return False
    if token.auth_source == "static_operator":
        current = CONFIG.api_operator_token
        return bool(current and hmac.compare_digest(hash_token(current), token.credential_id))
    if token.auth_source == "api_token":
        try:
            credential_id = PydanticObjectId(token.credential_id)
        except InvalidId:
            return False
        return await ApiTokenModel.get(credential_id) is not None
    return False


@router.post(
    "/refresh",
    response_model=Token,
    dependencies=[Depends(rate_limit())],
    responses={409: {"model": ApiErrorResponse, "description": "Refresh token was already rotated"}},
)
async def refresh_token(
    request: Request,
    response: Response,
    data: RefreshRequest | None = None,
) -> Token:
    """Rotate a refresh token supplied in the request body or the refresh cookie."""
    credential = refresh_credential(request, data)
    if not credential:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    token_hash = hash_token(credential)
    now = datetime.now(UTC)
    replacement = generate_token(64)
    token = await RefreshTokenModel.claim_rotation(token_hash, hash_token(replacement), now)
    if token is None:
        existing = await RefreshTokenModel.find_one(RefreshTokenModel.token_hash == token_hash)
        if existing and existing.expires_at.replace(tzinfo=UTC) <= now:
            security_log.warning("auth.refresh.token_expired", token_iid=existing.id)
            raise HTTPException(status_code=401, detail="Refresh token expired")
        if existing and existing.rotated_at:
            if now - existing.rotated_at.replace(tzinfo=UTC) <= ROTATION_GRACE:
                raise HTTPException(status_code=409, detail="Refresh token was already rotated")
            await existing.revoke_family()
            security_log.warning("auth.refresh.reuse_detected", token_iid=existing.id)
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    if token.session_expires_at is not None and now >= token.session_expires_at.replace(tzinfo=UTC):
        await token.revoke_family()
        raise HTTPException(status_code=401, detail="Refresh session expired")

    try:
        credential_valid = "operator" not in token.scopes or await operator_credential_is_current(token)
        user = await ChatModel.get(token.user.to_ref().id) if credential_valid else None
    except PyMongoError:
        await token.release_rotation()
        raise
    if user is None:
        await token.revoke_family()
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    tokens = await create_tokens(user, token.scopes, parent=token, replacement=replacement)
    security_log.info("auth.refresh.success", user_iid=user.iid, user_tid=user.tid)
    return set_auth_cookies(response, tokens, embedded=is_tma_request(request))


@router.get("/me")
async def get_me(response: Response, auth: CurrentAuth) -> CurrentUserResponse:
    response.headers["Cache-Control"] = "no-store"
    user = auth.user
    return CurrentUserResponse(
        user_iid=user.iid,
        user_tid=user.tid,
        first_name=user.first_name_or_title,
        last_name=user.last_name,
        username=user.username,
        is_operator=is_operator_auth(user, auth.scopes),
        scopes=list(auth.scopes),
    )


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    data: RefreshRequest | None = None,
) -> None:
    credential = refresh_credential(request, data)
    if credential:
        token = await RefreshTokenModel.find_one(RefreshTokenModel.token_hash == hash_token(credential))
        if token:
            await token.revoke_family()
    clear_auth_cookies(response, embedded=is_tma_request(request))


@router.post("/logout-all", status_code=204)
async def logout_all(request: Request, response: Response, auth: CurrentAuth) -> None:
    await RefreshTokenModel.find(RefreshTokenModel.user.id == auth.user.iid).delete()
    clear_auth_cookies(response, embedded=is_tma_request(request))
