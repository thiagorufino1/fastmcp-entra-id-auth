from __future__ import annotations

import hashlib
import time
from typing import Any

import structlog
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext
from opentelemetry import trace

from ..observability import telemetry
from ..observability.logging_config import get_logger

_logger = get_logger("mcp_entra_id.middleware.audit")


def _claims_from_token() -> dict[str, Any]:
    try:
        token = get_access_token()
    except Exception:
        return {}
    if token is None:
        return {}
    claims = getattr(token, "claims", {}) or {}
    return claims


def _audited_identity() -> dict[str, Any]:
    claims = _claims_from_token()
    return {
        "subject": claims.get("sub") or claims.get("oid"),
        "oid": claims.get("oid"),
        "tid": claims.get("tid"),
        "entra_client_id": claims.get("azp") or claims.get("appid"),
        "scopes": str(claims.get("scp") or "").split(),
    }


def _roles_from_token() -> list[str]:
    claims = _claims_from_token()
    roles = claims.get("roles", [])
    return list(roles) if isinstance(roles, (list, tuple)) else []


def _client_session_from_context(context: MiddlewareContext) -> str | None:
    fastmcp_context = getattr(context, "fastmcp_context", None)
    session_id = getattr(fastmcp_context, "session_id", None) if fastmcp_context else None
    return hashlib.sha256(str(session_id).encode()).hexdigest()[:24] if session_id else None


def _client_metadata(context):
    # Client-declared values are not verified Entra identities.
    try:
        params = context.fastmcp_context.session.client_params
    except (AttributeError, RuntimeError, ValueError):
        params = None
    info = getattr(params, "client_info", None) or getattr(context.message, "client_info", None)
    return (
        {f"client_reported_{key}": str(getattr(info, key, ""))[:96] for key in ("name", "version")}
        if info
        else {}
    )


class AuditMiddleware(Middleware):
    """Emit structured audit events for tool, resource, prompt and client activity.

    Never logs tool arguments or return values to avoid PII leakage.
    """

    async def on_initialize(self, context: MiddlewareContext, call_next: CallNext) -> Any:
        identity = _audited_identity()
        identity.update(_client_metadata(context))
        identity["mcp.method.name"] = "initialize"
        telemetry.count("mcp.sessions.started")
        client_session = _client_session_from_context(context)
        bound = {"client_session": client_session} if client_session else {}
        with structlog.contextvars.bound_contextvars(**bound):
            _logger.info(
                "mcp.client.connected",
                **identity,
                client_session=client_session,
                roles=_roles_from_token(),
            )
            return await call_next(context)

    async def on_list_tools(self, context: MiddlewareContext, call_next: CallNext) -> Any:
        with telemetry.span("tools/list", {"mcp.method.name": "tools/list"}):
            result = await call_next(context)
            _logger.info(
                "mcp.tools.list",
                **{"mcp.method.name": "tools/list"},
                **_audited_identity(),
                **_client_metadata(context),
                client_session=_client_session_from_context(context),
            )
            return result

    async def on_read_resource(self, context: MiddlewareContext, call_next: CallNext) -> Any:
        uri = str(getattr(context.message, "uri", ""))[:256]
        return await self._access("mcp.resource.read", {"resource": uri}, context, call_next)

    async def on_get_prompt(self, context: MiddlewareContext, call_next: CallNext) -> Any:
        name = str(getattr(context.message, "name", ""))[:96]
        return await self._access("mcp.prompt.get", {"prompt": name}, context, call_next)

    async def _access(self, event, target, context, call_next):
        log = _logger.bind(
            **target,
            **_client_metadata(context),
            roles=_roles_from_token(),
            client_session=_client_session_from_context(context),
            **_audited_identity(),
        )
        try:
            result = await call_next(context)
        except Exception as exc:
            log.warning(f"{event}.error", error_type=type(exc).__name__)
            raise
        log.info(f"{event}.success")
        return result

    async def on_call_tool(self, context: MiddlewareContext, call_next: CallNext) -> Any:
        name = telemetry.tool_label(getattr(context.message, "name", ""))
        attrs = {"tool": name, "mcp.method.name": "tools/call"}
        with telemetry.span("tools/call " + name, attrs) as active:
            return await self._execute(context, call_next, attrs, active)

    async def _execute(self, context, call_next, attrs, active):
        tool_name = getattr(getattr(context, "message", None), "name", "<unknown>")
        identity = _audited_identity()
        roles = _roles_from_token()
        client_session = _client_session_from_context(context)
        start = time.perf_counter()

        log = _logger.bind(
            tool=str(tool_name)[:96],
            **{"mcp.method.name": "tools/call"},
            **_client_metadata(context),
            roles=roles,
            client_session=client_session,
            **identity,
        )
        telemetry.count("mcp.tool.calls", attrs)
        if (sdk := telemetry.current.get()) and client_session:
            sdk.touch(client_session)
        log.info("mcp.tool.call.start")

        try:
            result = await call_next(context)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000
            telemetry.count("mcp.tool.errors", attrs)
            log.warning(
                "mcp.tool.call.error",
                error_type=type(exc).__name__,
                duration_ms=round(elapsed_ms, 2),
            )
            raise
        else:
            elapsed_ms = (time.perf_counter() - start) * 1000
            failed = getattr(result, "is_error", False) is True
            if failed:
                telemetry.count("mcp.tool.errors", attrs)
                active.set_status(trace.StatusCode.ERROR)
            emit = log.warning if failed else log.info
            emit(
                "mcp.tool.call.error" if failed else "mcp.tool.call.success",
                duration_ms=round(elapsed_ms, 2),
            )
            return result
        finally:
            telemetry.duration("mcp.tool.duration", (time.perf_counter() - start) * 1000, attrs)
