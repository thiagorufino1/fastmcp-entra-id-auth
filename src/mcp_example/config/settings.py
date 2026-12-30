import os
from dataclasses import dataclass
from functools import lru_cache
from ipaddress import ip_network
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from platformdirs import user_data_dir

DEFAULT_BASE_URL = "http://localhost:8000"
DEFAULT_AUTH_MODE = "oauth"
DEFAULT_OAUTH_BACKEND = "memory"
DEFAULT_OAUTH_STORAGE_DIR = str(Path(user_data_dir("mcp-example")) / "oauth")


@dataclass(frozen=True, slots=True)
class Settings:
    tenant_id: str
    client_id: str
    client_secret: str = ""
    base_url: str = DEFAULT_BASE_URL
    auth_mode: str = DEFAULT_AUTH_MODE
    trust_proxy_headers: bool = False
    trusted_proxies: tuple[str, ...] = ()
    oauth_storage_backend: str = DEFAULT_OAUTH_BACKEND
    dynamodb_table: str = ""
    aws_region: str = ""
    redirect_uris: tuple[str, ...] = ()
    oauth_jwt_signing_key: str = ""
    oauth_storage_dir: str = DEFAULT_OAUTH_STORAGE_DIR
    oauth_storage_encryption_key: str = ""
    register_limit_per_ip: int = 10
    register_limit_total: int = 60


def _env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value")


def _env_limit(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    if not raw.isdecimal() or int(raw) < 1:
        raise ValueError(f"{name} must be a positive integer")
    return int(raw)


def _guid(name: str, value: str) -> str:
    """Entra puts GUIDs in `tid`, `iss` and `aud`; domain names would reject every token."""
    try:
        canonical = str(UUID(value))
    except ValueError:
        canonical = ""
    if canonical != value.lower():
        raise ValueError(f"{name} must be a GUID")
    return canonical


@lru_cache(maxsize=1)
def load_settings() -> Settings:
    auth_mode = os.getenv("AUTH_MODE", DEFAULT_AUTH_MODE).strip().lower()
    if auth_mode not in {"jwt", "oauth"}:
        raise ValueError("AUTH_MODE must be either 'jwt' or 'oauth'")

    port = os.getenv("MCP_PORT", "").strip() or "8000"
    base_url = os.getenv("MCP_BASE_URL", "").strip() or f"http://localhost:{port}"

    url = urlsplit(base_url)
    local = url.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
        or (url.scheme != "https" and not (local and url.scheme == "http"))
    ):
        raise ValueError("MCP_BASE_URL requires HTTPS except on loopback")
    trust = _env_bool("TRUST_PROXY_HEADERS", False)
    proxies = tuple(v.strip() for v in os.getenv("MCP_TRUSTED_PROXIES", "").split(",") if v.strip())
    if trust and (not proxies or any(ip_network(v).prefixlen == 0 for v in proxies)):
        raise ValueError("MCP_TRUSTED_PROXIES requires specific proxy IPs or networks")
    backend = os.getenv("MCP_OAUTH_STORAGE_BACKEND", DEFAULT_OAUTH_BACKEND).strip().lower()
    table = region = ""
    redirects = tuple(
        v.strip() for v in os.getenv("MCP_OAUTH_REDIRECT_URIS", "").split(",") if v.strip()
    )
    if auth_mode == "oauth":
        if backend not in {"file", "memory", "dynamodb"}:
            raise ValueError("Invalid MCP_OAUTH_STORAGE_BACKEND")
        if backend == "dynamodb":
            table = _env("MCP_OAUTH_DYNAMODB_TABLE")
            region = _env("AWS_REGION")
        if (not local and not redirects) or any("*" in v for v in redirects):
            raise ValueError("Set exact MCP_OAUTH_REDIRECT_URIS for public OAuth")

    tenant = _env("AZURE_TENANT_ID")
    client_id = _env("AZURE_CLIENT_ID")
    return Settings(
        tenant_id=_guid("AZURE_TENANT_ID", tenant),
        client_id=_guid("AZURE_CLIENT_ID", client_id),
        client_secret=os.getenv("AZURE_CLIENT_SECRET", "").strip(),
        base_url=base_url,
        auth_mode=auth_mode,
        trust_proxy_headers=trust,
        trusted_proxies=proxies,
        oauth_storage_backend=backend,
        dynamodb_table=table,
        aws_region=region,
        redirect_uris=redirects,
        oauth_jwt_signing_key=os.getenv("FASTMCP_JWT_SIGNING_KEY", "").strip(),
        oauth_storage_dir=os.getenv("MCP_OAUTH_STORAGE_DIR", DEFAULT_OAUTH_STORAGE_DIR).strip()
        or DEFAULT_OAUTH_STORAGE_DIR,
        register_limit_per_ip=_env_limit("MCP_REGISTER_LIMIT_PER_IP", 10),
        register_limit_total=_env_limit("MCP_REGISTER_LIMIT_TOTAL", 60),
        oauth_storage_encryption_key=os.getenv("MCP_OAUTH_STORAGE_ENCRYPTION_KEY", "").strip(),
    )
