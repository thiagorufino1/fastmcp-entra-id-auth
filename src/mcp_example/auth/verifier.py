from contextlib import AsyncExitStack
from urllib.parse import urlsplit

from fastmcp.server.auth import RemoteAuthProvider
from fastmcp.server.auth.providers.azure import AzureJWTVerifier
from fastmcp.server.auth.providers.azure import AzureProvider as BaseAzureProvider
from pydantic import AnyHttpUrl

from ..config.settings import Settings
from ..observability.logging_config import get_logger
from ..observability.telemetry import ObservedStore, count, span
from ..storage.oauth import build_oauth_client_storage
from .policy import ALLOWED_ROLES, delegated_user, read_roles

_logger = get_logger("mcp_example.auth.verifier")

# Used when no explicit allowlist is set, which settings only permit on a loopback base URL.
_LOOPBACK_REDIRECTS = ("http://localhost:*", "http://127.0.0.1:*")
_CLIENT_REGISTRATION_TTL_SECONDS = 30 * 24 * 3600
_MIN_SIGNING_KEY_LENGTH = 32


class AzureProvider(BaseAzureProvider):
    def __init__(self, *, tenant_id: str, **kwargs):
        super().__init__(tenant_id=tenant_id, **kwargs)
        self.expected_tenant = tenant_id.lower()

    async def exchange_refresh_token(self, client, refresh_token, scopes):
        with span("mcp.oauth.refresh"):
            try:
                return await super().exchange_refresh_token(client, refresh_token, scopes)
            except Exception:
                count("mcp.oauth.refresh.failures", {"flow": "client"})
                _logger.warning("auth.oauth.refresh.failed")
                raise

    async def _try_transparent_refresh(self, upstream_token_set):
        with span("mcp.oauth.upstream_refresh"):
            try:
                return await super()._try_transparent_refresh(upstream_token_set)
            except Exception:
                count("mcp.oauth.refresh.failures", {"flow": "upstream"})
                _logger.warning("auth.oauth.upstream_refresh.failed")
                raise

    async def load_access_token(self, token: str):
        with span("mcp.auth.oauth"):
            verified = await super().load_access_token(token)
        if (
            verified is None
            or not delegated_user(verified.claims or {}, self.expected_tenant)
            or not ALLOWED_ROLES.intersection(read_roles(verified.claims or {}))
        ):
            _logger.warning(
                "auth.oauth.rejected",
                reason="invalid_token" if verified is None else "invalid_grant",
            )
            return None
        _logger.info("auth.oauth.accepted", subject=(verified.claims or {}).get("sub"))
        return verified


class RoleEnforcedJWTVerifier(AzureJWTVerifier):
    """Reject tokens that do not carry an allowed Entra ID role."""

    def __init__(self, *, allowed_roles: frozenset[str], **kwargs):
        super().__init__(**kwargs)
        self._allowed_roles = allowed_roles
        self.expected_tenant = kwargs["tenant_id"].lower()

    async def verify_token(self, token: str):
        with span("mcp.auth.jwt"):
            access_token = await super().verify_token(token)
        if access_token is None:
            _logger.warning("auth.token.invalid")
            return None

        claims = access_token.claims or {}
        if not delegated_user(claims, self.expected_tenant):
            _logger.warning("auth.token.rejected", reason="tenant_or_scope")
            return None
        token_roles = read_roles(claims)
        granted = token_roles.intersection(self._allowed_roles)
        subject = claims.get("sub") or claims.get("oid")

        if not granted:
            _logger.warning(
                "auth.token.rejected",
                reason="no_allowed_role",
                subject=subject,
                token_roles=sorted(token_roles),
            )
            return None

        _logger.info(
            "auth.token.accepted",
            subject=subject,
            granted_roles=sorted(granted),
        )
        return access_token


def _allowed_client_redirects(settings: Settings) -> list[str] | None:
    """The optional list restricts clients. Without it, a published server accepts any of them."""
    if settings.redirect_uris:
        return list(settings.redirect_uris)
    if urlsplit(settings.base_url).hostname in {"localhost", "127.0.0.1", "::1"}:
        return list(_LOOPBACK_REDIRECTS)
    return None


def build_auth_provider(
    settings: Settings, *, resources: AsyncExitStack | None = None
) -> RemoteAuthProvider | AzureProvider:
    if settings.auth_mode == "oauth":
        if not settings.client_secret:
            raise ValueError("AUTH_MODE=oauth requires AZURE_CLIENT_SECRET")
        if not settings.oauth_jwt_signing_key:
            raise ValueError("AUTH_MODE=oauth requires FASTMCP_JWT_SIGNING_KEY")
        if len(settings.oauth_jwt_signing_key) < _MIN_SIGNING_KEY_LENGTH:
            raise ValueError(
                f"FASTMCP_JWT_SIGNING_KEY needs at least {_MIN_SIGNING_KEY_LENGTH} characters"
            )
        if settings.oauth_jwt_signing_key == settings.oauth_storage_encryption_key:
            raise ValueError("Use independent signing and storage keys")
        if settings.oauth_storage_backend != "memory" and not settings.oauth_storage_encryption_key:
            raise ValueError("AUTH_MODE=oauth requires MCP_OAUTH_STORAGE_ENCRYPTION_KEY")
        return AzureProvider(
            client_id=settings.client_id,
            client_secret=settings.client_secret,
            tenant_id=settings.tenant_id,
            base_url=settings.base_url,
            required_scopes=["access_as_user"],
            additional_authorize_scopes=["openid", "profile", "email"],
            jwt_signing_key=settings.oauth_jwt_signing_key,
            allowed_client_redirect_uris=_allowed_client_redirects(settings),
            client_registration_ttl_seconds=_CLIENT_REGISTRATION_TTL_SECONDS,
            client_storage=ObservedStore(
                build_oauth_client_storage(
                    resources=resources,
                    backend=settings.oauth_storage_backend,
                    table=settings.dynamodb_table,
                    region=settings.aws_region,
                    storage_dir=settings.oauth_storage_dir,
                    encryption_key=settings.oauth_storage_encryption_key,
                ),
                settings.oauth_storage_backend,
            ),
        )

    verifier = RoleEnforcedJWTVerifier(
        allowed_roles=ALLOWED_ROLES,
        client_id=settings.client_id,
        tenant_id=settings.tenant_id,
        required_scopes=["access_as_user"],
    )
    return RemoteAuthProvider(
        token_verifier=verifier,
        authorization_servers=[
            AnyHttpUrl(f"https://login.microsoftonline.com/{settings.tenant_id}/v2.0")
        ],
        base_url=settings.base_url,
    )
