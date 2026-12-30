from fastmcp.utilities.authorization import AuthCheck, AuthContext

from ..logging_config import get_logger
from ..telemetry import tool_label
from .policy import read_roles


def require_roles(*roles: str) -> AuthCheck:
    """AuthCheck que valida App Roles do Entra ID (claim 'roles').

    Passa se token tiver qualquer uma das roles especificadas (OR).
    Usado em auth= por tool para filtrar tools/list e bloquear execução.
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
