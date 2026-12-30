from collections.abc import Sequence
from contextlib import AsyncExitStack, asynccontextmanager
from typing import cast

from fastmcp import FastMCP
from starlette.middleware import Middleware
from starlette.types import ASGIApp
from uvicorn._types import ASGI3Application
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from .auth import build_auth_provider
from .config.settings import load_settings
from .middleware import AuditMiddleware, CorrelationMiddleware
from .middleware.endpoint import PublicEndpoint, RegistrationLimit
from .prompts import register_prompts
from .resources import register_resources
from .tools import register_tools


def create_mcp() -> FastMCP:
    settings = load_settings()
    resources = AsyncExitStack()

    @asynccontextmanager
    async def lifespan(_server):
        async with resources:
            yield {}

    mcp = FastMCP(
        "mcp-example",
        auth=build_auth_provider(settings, resources=resources),
        lifespan=lifespan,
        mask_error_details=True,
    )
    mcp.add_middleware(AuditMiddleware())
    register_tools(mcp)
    register_prompts(mcp)
    register_resources(mcp)
    return mcp


def create_http_app(extra_middleware: Sequence[Middleware] | None = None) -> ASGIApp:
    """Return the ASGI app with Starlette middleware wired in.

    CorrelationMiddleware is always included first so every downstream
    component (audit logs, tool call events) inherits request_id.
    Pass extra_middleware to inject additional layers (e.g. in tests).
    """
    settings = load_settings()
    mcp = create_mcp()
    middleware: list[Middleware] = [
        Middleware(PublicEndpoint, base_url=settings.base_url),
        Middleware(
            RegistrationLimit,
            per_address=settings.register_limit_per_ip,
            total=settings.register_limit_total,
        ),
    ]
    if extra_middleware:
        middleware.extend(extra_middleware)
    app = CorrelationMiddleware(mcp.http_app(middleware=middleware), auth_mode=settings.auth_mode)
    if settings.trust_proxy_headers:
        return cast(
            ASGIApp,
            ProxyHeadersMiddleware(
                cast(ASGI3Application, app), trusted_hosts=list(settings.trusted_proxies)
            ),
        )
    return app
