from fastmcp.utilities.authorization import AuthCheck, AuthContext

from ..observability.logging_config import get_logger
from ..observability.telemetry import tool_label
from .policy import read_roles


def require_roles(*roles: str) -> AuthCheck:
    """Allow access when the Entra token carries any of the specified App Roles.

    FastMCP applies this check to component discovery and access.
    """
    required = set(roles)

    def check(ctx: AuthContext) -> bool:
        claims = (ctx.token.claims or {}) if ctx.token else {}
        allowed = bool(read_roles(claims).intersection(required))
        component = getattr(ctx, "component", None)
        get_logger("mcp_entra_id.auth.checks").info(
            "auth.role.check",
            component=getattr(component, "name", "")
            if getattr(component, "name", "") in ("arithmetic_operations", "explain_calculation")
            else tool_label(getattr(component, "name", "")),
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
