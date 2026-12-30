from fastmcp.utilities.authorization import AuthCheck, AuthContext

from ..logging_config import get_logger
from ..telemetry import tool_label
from .policy import read_roles


def require_roles(*roles: str) -> AuthCheck:
    """Allow access when the Entra token carries any of the specified App Roles.

    FastMCP applies this check to both tools/list and tools/call.
    """
    required = set(roles)

    def check(ctx: AuthContext) -> bool:
        claims = (ctx.token.claims or {}) if ctx.token else {}
        allowed = bool(read_roles(claims).intersection(required))
        component = getattr(ctx, "component", None)
        get_logger("app.auth.checks").info(
            "auth.role.check",
            tool=tool_label(getattr(component, "name", "")),
            subject=claims.get("sub") or claims.get("oid"),
            tid=claims.get("tid"),
            decision="allow" if allowed else "deny",
            reason="role_matched"
            if allowed
            else "missing_role"
            if ctx.token
            else "unauthenticated",
        )
        return allowed

    return check
