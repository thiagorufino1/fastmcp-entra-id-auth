from __future__ import annotations

import asyncio
import time
import uuid
from http import HTTPStatus
from typing import Any

import structlog
from opentelemetry import trace
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ..observability import telemetry
from ..observability.logging_config import get_logger

_logger = get_logger("mcp_entra_id.middleware.correlation")

_REQUEST_ID_HEADER = "x-request-id"


def _generate_request_id() -> str:
    return str(uuid.uuid4())


def _extract_client_ip(scope: Scope) -> str | None:
    client = scope.get("client")
    if isinstance(client, tuple) and client:
        host = client[0]
        if isinstance(host, str) and host.strip():
            return host.strip()
    return None


class CorrelationMiddleware:
    """Starlette ASGI middleware that tags every HTTP request with a
    correlation ID and propagates it via structlog context variables.

    - Generates a fresh ``request_id`` server-side for every request.
    - Binds ``request_id`` and ``client_ip`` into structlog's contextvars
      so every log line emitted during the request carries them.
    - Appends ``X-Request-ID`` to the response headers.
    - Clears the contextvars after the response is fully sent.
    """

    def __init__(self, app: ASGIApp, *, auth_mode: str = "jwt") -> None:
        self.app = app
        self.auth_mode = auth_mode
        self.sdk: Any = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            self.sdk = telemetry.configure()
            try:
                await self.app(scope, receive, send)
            finally:
                if self.sdk is not None:
                    await asyncio.to_thread(self.sdk.close)
                    self.sdk = None
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        await self._request(scope, receive, send)

    async def _request(self, scope, receive, send):
        request_id = _generate_request_id()
        client_ip = _extract_client_ip(scope)

        start = time.perf_counter()
        status = 500
        method = scope.get("method", "")
        if method not in {"GET", "POST", "DELETE", "OPTIONS"}:
            method = "other"
        route = "mcp" if scope.get("path", "").rstrip("/") == "/mcp" else "other"
        attrs = {"http.request.method": method, "endpoint": route}

        async def send_with_header(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = list(message.get("headers", []))
                headers.append((_REQUEST_ID_HEADER.encode(), request_id.encode()))
                message = {**message, "headers": headers}
            await send(message)

        token = telemetry.current.set(self.sdk)
        try:
            with (
                structlog.contextvars.bound_contextvars(
                    request_id=request_id, client_ip=client_ip, auth_mode=self.auth_mode
                ),
                telemetry.span("HTTP " + method, attrs, kind=trace.SpanKind.SERVER) as active,
            ):
                telemetry.count("mcp.http.active")
                try:
                    await self.app(scope, receive, send_with_header)
                finally:
                    ms = (time.perf_counter() - start) * 1000
                    labels = {**attrs, "http.response.status_code": status}
                    active.set_attribute("http.response.status_code", status)
                    telemetry.count("mcp.http.active", amount=-1)
                    telemetry.count("mcp.http.requests", labels)
                    telemetry.duration("mcp.http.duration", ms, labels)
                    if status in {401, 403}:
                        metric = (
                            "mcp.auth.failures"
                            if status == HTTPStatus.UNAUTHORIZED
                            else "mcp.auth.denied"
                        )
                        telemetry.count(metric, {"endpoint": route})
                    if status >= HTTPStatus.BAD_REQUEST:
                        active.set_status(trace.StatusCode.ERROR)
                    log = _logger.warning if status >= HTTPStatus.BAD_REQUEST else _logger.info
                    if scope.get("path") == "/health" and status == HTTPStatus.OK:
                        log = _logger.debug
                    log(
                        "mcp.http.completed",
                        status=status,
                        method=method,
                        endpoint=route,
                        duration_ms=round(ms, 2),
                    )
        finally:
            telemetry.current.reset(token)
