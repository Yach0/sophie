from collections.abc import Awaitable, Callable
from ipaddress import ip_address, ip_network
from typing import cast

import structlog
from fastapi import HTTPException, Request, status
from redis.exceptions import RedisError

from sophie_bot.config import CONFIG
from src.telegram.services.application import ApplicationServices

log = structlog.get_logger(__name__)


def get_client_ip(request: Request) -> str:
    """Extract client IP, respecting reverse proxy headers only from trusted proxies."""
    direct_ip = request.client.host if request.client else None
    if direct_ip is None:
        return "unknown"
    try:
        address = ip_address(direct_ip)
    except ValueError:
        return direct_ip

    config = getattr(request.app.state, "config", CONFIG)
    trusted_networks = [ip_network(proxy, strict=False) for proxy in config.trusted_proxies]
    if not any(address in network for network in trusted_networks):
        return direct_ip

    if forwarded_for := request.headers.get("x-forwarded-for"):
        try:
            addresses = [ip_address(value.strip()) for value in forwarded_for.split(",")]
        except ValueError:
            return direct_ip
        for forwarded in reversed(addresses):
            if not any(forwarded in network for network in trusted_networks):
                return str(forwarded)
        return str(addresses[0])

    if real_ip := request.headers.get("x-real-ip"):
        try:
            return str(ip_address(real_ip.strip()))
        except ValueError:
            return direct_ip
    return direct_ip


def rate_limit(limit: int = 100, window: int = 60) -> Callable[[Request], Awaitable[None]]:
    async def _rate_limit(request: Request) -> None:
        redis = cast(ApplicationServices, request.app.state.services).redis
        client_ip = get_client_ip(request)
        route_path = getattr(request.scope.get("route"), "path", request.url.path)
        key = f"rate_limit:{route_path}:{client_ip}"

        try:
            async with redis.pipeline() as pipe:
                pipe.incr(key)
                # NX: only set the TTL when the counter has none, so a client that keeps
                # sending cannot push the window's expiry back and lock itself out forever.
                pipe.expire(key, window, nx=True)
                results = await pipe.execute()
        except RedisError:
            # If Redis is unavailable, allow the request through rather than
            # returning 500 errors. Consistent with global rate limiter fail-open
            # design: availability over strict rate enforcement.
            log.exception(
                "Per-endpoint rate limiter Redis error, allowing request through",
                path=request.url.path,
                client_ip=client_ip,
            )
            return

        current_count = results[0]
        if current_count > limit:
            try:
                ttl = await redis.ttl(key)
            except RedisError:
                log.exception(
                    "Per-endpoint rate limiter Redis error while reading TTL, allowing request through",
                    path=request.url.path,
                    client_ip=client_ip,
                )
                return
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests",
                headers={"Retry-After": str(max(ttl, 1))},
            )

    return _rate_limit
