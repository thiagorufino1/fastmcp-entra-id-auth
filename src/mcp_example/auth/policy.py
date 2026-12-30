"""Entra delegated access. Entra assigns roles through security groups."""

ALLOWED_ROLES = frozenset({"mcp-trc-read", "mcp-trc-admin"})


def read_roles(claims: dict) -> set[str]:
    roles = claims.get("roles")
    if not isinstance(roles, list) or not all(isinstance(v, str) for v in roles):
        return set()
    return set(roles)


def delegated_user(claims: dict, tenant: str) -> bool:
    scope = claims.get("scp")
    return (
        claims.get("idtyp") != "app"
        and claims.get("tid") == tenant
        and isinstance(scope, str)
        and "access_as_user" in scope.split()
    )
