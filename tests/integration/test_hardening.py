"""Security properties that must hold for a production deployment."""

import json
import os
import subprocess
import sys
from unittest.mock import AsyncMock

import pytest
from fastmcp.server.auth.providers.jwt import JWTVerifier, RSAKeyPair
from starlette.testclient import TestClient
from structlog.testing import capture_logs

from mcp_example.config.settings import load_settings
from mcp_example.server import create_http_app, create_mcp
from mcp_example.storage.oauth import build_oauth_client_storage


def _register(client, redirect_uri):
    return client.post(
        "/register",
        json={"redirect_uris": [redirect_uri], "token_endpoint_auth_method": "none"},
    )


def test_local_oauth_only_registers_loopback_redirects(oauth_env):
    with TestClient(create_http_app(), base_url=load_settings().base_url) as client:
        assert _register(client, "https://attacker.example/cb").status_code == 400
        assert _register(client, "http://127.0.0.1:53111/cb").status_code == 201
        assert _register(client, "http://localhost:53111/cb").status_code == 201


@pytest.mark.parametrize(
    ("listed", "other_client"), [("", 201), ("https://vscode.dev/redirect", 400)]
)
def test_published_redirect_list_is_optional(oauth_env, monkeypatch, listed, other_client):
    monkeypatch.setenv("MCP_BASE_URL", "https://mcp.example.org")
    monkeypatch.setenv("MCP_OAUTH_REDIRECT_URIS", listed)
    with TestClient(create_http_app(), base_url=load_settings().base_url) as client:
        assert _register(client, "https://vscode.dev/redirect").status_code == 201
        assert _register(client, "https://client.example.com/cb").status_code == other_client


def test_dynamic_client_registrations_expire(oauth_env):
    assert create_mcp().auth._client_registration_ttl_seconds == 30 * 24 * 3600


async def test_memory_storage_is_bounded():
    store = build_oauth_client_storage(backend="memory", storage_dir="", encryption_key="")
    for number in range(10_050):
        await store.put(key=str(number), value={"n": number}, collection="clients")
    assert await store.get(key="0", collection="clients") is None


@pytest.mark.parametrize("key", ["AZURE_TENANT_ID", "AZURE_CLIENT_ID"])
def test_entra_identifiers_must_be_guids(azure_env, monkeypatch, key):
    monkeypatch.setenv(key, "contoso.onmicrosoft.com")
    with pytest.raises(ValueError, match=key):
        load_settings()


def test_short_signing_key_is_rejected(oauth_env, monkeypatch):
    monkeypatch.setenv("FASTMCP_JWT_SIGNING_KEY", "x")
    with pytest.raises(ValueError, match="FASTMCP_JWT_SIGNING_KEY"):
        create_mcp()


def test_health_probe_needs_no_token_or_public_host(azure_env, monkeypatch):
    monkeypatch.setenv("MCP_BASE_URL", "https://mcp.example.org")
    with TestClient(create_http_app(), base_url="http://10.0.0.7:8000") as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        assert client.post("/health").status_code == 403


def test_resource_reads_and_prompts_are_audited(azure_env, monkeypatch):
    keys = RSAKeyPair.generate()
    monkeypatch.setattr(
        JWTVerifier, "_get_verification_key", AsyncMock(return_value=keys.public_key)
    )
    cfg = load_settings()
    token = keys.create_token(
        issuer=f"https://login.microsoftonline.com/{cfg.tenant_id}/v2.0",
        audience=cfg.client_id,
        additional_claims={
            "oid": "audit-user",
            "roles": ["mcp-trc-read"],
            "scp": "access_as_user",
            "tid": cfg.tenant_id,
        },
    )
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
    }
    with TestClient(create_http_app(), base_url=cfg.base_url) as client:

        def rpc(method, params):
            body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
            response = client.post("/mcp", json=body, headers=headers)
            assert response.status_code == 200, response.text
            if "mcp-session-id" in response.headers:
                headers["mcp-session-id"] = response.headers["mcp-session-id"]

        rpc(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "local", "version": "1"},
            },
        )
        client.post(
            "/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=headers
        )
        with capture_logs() as events:
            rpc("resources/read", {"uri": "reference://arithmetic/operations"})
            rpc("prompts/get", {"name": "explain_calculation"})

    by_name = {event["event"]: event for event in events}
    assert by_name["mcp.resource.read.success"]["resource"] == "reference://arithmetic/operations"
    assert by_name["mcp.resource.read.success"]["oid"] == "audit-user"
    assert by_name["mcp.prompt.get.success"]["prompt"] == "explain_calculation"
    assert by_name["mcp.prompt.get.success"]["oid"] == "audit-user"


def test_unexpected_tool_errors_do_not_leak_details(azure_env):
    assert create_mcp()._mask_error_details is True


def test_bad_startup_configuration_stops_the_process():
    """The real entry point must exit, not serve a half-started application."""
    env = {
        **os.environ,
        "AZURE_TENANT_ID": "00000000-0000-0000-0000-000000000001",
        "AZURE_CLIENT_ID": "00000000-0000-0000-0000-000000000002",
        "AUTH_MODE": "jwt",
        "OTEL_ENABLED": "not-a-boolean",
        "MCP_PORT": "0",
    }
    result = subprocess.run(
        [sys.executable, "-m", "mcp_example"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0


def test_server_logs_are_json_and_hide_session_ids():
    script = (
        "import logging\n"
        "from mcp_example.observability.logging_config import configure_logging\n"
        "configure_logging()\n"
        "logging.getLogger('fastmcp.server.auth').warning('library warning')\n"
        "logging.getLogger('mcp.server.streamable_http_manager').info("
        "'Created new transport with session ID: deadbeef')\n"
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", "import fastmcp\n" + script],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    output = (result.stdout + result.stderr).strip().splitlines()
    assert "deadbeef" not in result.stdout + result.stderr
    assert [json.loads(line)["event"] for line in output] == ["library warning"]


@pytest.mark.parametrize("chunked", [False, True])
def test_oversized_client_registration_is_rejected(oauth_env, chunked):
    """/register is unauthenticated and stored in memory, so its size is capped."""

    def body(name_length):
        return json.dumps(
            {
                "client_name": "a" * name_length,
                "redirect_uris": ["http://localhost:1234/callback"],
                "token_endpoint_auth_method": "none",
            }
        ).encode()

    def post(client, content):
        # A generator is sent without Content-Length.
        payload = iter([content[:100], content[100:]]) if chunked else content
        headers = {"Content-Type": "application/json"}
        return client.post("/register", content=payload, headers=headers)

    with TestClient(create_http_app(), base_url=load_settings().base_url) as client:
        assert post(client, body(100)).status_code == 201
        assert post(client, body(20_000)).status_code == 413
