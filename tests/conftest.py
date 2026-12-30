from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from mcp_example.config.settings import load_settings


@pytest.fixture(autouse=True)
def _reset_settings_cache():
    load_settings.cache_clear()
    yield
    load_settings.cache_clear()


@pytest.fixture
def azure_env(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    env = {
        "AZURE_TENANT_ID": "00000000-0000-0000-0000-000000000001",
        "AZURE_CLIENT_ID": "00000000-0000-0000-0000-000000000002",
        "AZURE_CLIENT_SECRET": "test-secret",
        "MCP_BASE_URL": "http://localhost:8000",
        "AUTH_MODE": "jwt",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return env


@pytest.fixture
def oauth_env(tmp_path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    env = {
        "AZURE_TENANT_ID": "00000000-0000-0000-0000-000000000001",
        "AZURE_CLIENT_ID": "00000000-0000-0000-0000-000000000002",
        "AZURE_CLIENT_SECRET": "test-secret",
        "MCP_BASE_URL": "http://localhost:8000",
        "AUTH_MODE": "oauth",
        "FASTMCP_JWT_SIGNING_KEY": "0123456789abcdef0123456789abcdef",
        "MCP_OAUTH_STORAGE_DIR": str(tmp_path / "oauth"),
        "MCP_OAUTH_STORAGE_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return env
