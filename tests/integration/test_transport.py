import json
from unittest.mock import AsyncMock

import pytest
from fastmcp.server.auth.providers.jwt import JWTVerifier, RSAKeyPair
from starlette.testclient import TestClient

from mcp_example.config.settings import load_settings
from mcp_example.server import create_http_app
from mcp_example.tools import TOOLS


def test_http_protocol(azure_env, monkeypatch):
    keys = RSAKeyPair.generate()
    monkeypatch.setattr(
        JWTVerifier, "_get_verification_key", AsyncMock(return_value=keys.public_key)
    )
    cfg = load_settings()

    def issue(**overrides):
        claims = {
            "azp": "test-entra-app",
            "oid": "test-user-oid",
            "private": "sensitive-marker",
            "roles": ["mcp-trc-read"],
            "scp": "access_as_user",
            "tid": cfg.tenant_id,
        }
        claims.update(overrides)
        return keys.create_token(
            issuer=f"https://login.microsoftonline.com/{cfg.tenant_id}/v2.0",
            audience=cfg.client_id,
            additional_claims=claims,
        )

    with TestClient(create_http_app(), base_url=cfg.base_url) as client:
        response = client.post("/mcp")
        assert response.headers["x-request-id"]
        assert response.status_code == 401
        assert "resource_metadata" in response.headers["www-authenticate"]
        assert client.get("/.well-known/oauth-protected-resource/mcp").status_code == 200
        for header in ({"Origin": "https://external.example"}, {"Host": "other.example"}):
            assert client.post("/mcp", headers=header).status_code == 403
        for bad in (
            {"roles": []},
            {"idtyp": "app"},
            {"roles": [{}]},
            {"scp": "wrong"},
            {"aud": "other"},
            {"iss": "other"},
            {"tid": "other"},
            {"scope": "access_as_user", "scp": None},
            {"exp": 1},
        ):
            assert client.post(
                "/mcp", headers={"Authorization": f"Bearer {issue(**bad)}"}
            ).status_code in (401, 403)

        headers = {
            "Authorization": f"Bearer {issue()}",
            "Accept": "application/json, text/event-stream",
        }

        def rpc(method, params, number):
            body = {"jsonrpc": "2.0", "id": number, "method": method, "params": params}
            r = client.post("/mcp", json=body, headers=headers)
            assert r.status_code == 200, r.text
            if "mcp-session-id" in r.headers:
                headers["mcp-session-id"] = r.headers["mcp-session-id"]
            if r.headers["content-type"].startswith("application/json"):
                return r.json()["result"]
            data = next(line[6:] for line in r.text.splitlines() if line.startswith("data: {"))
            return json.loads(data)["result"]

        init = rpc(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "local", "version": "1"},
            },
            1,
        )
        headers["MCP-Protocol-Version"] = init["protocolVersion"]
        client.post(
            "/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=headers
        )
        tools = rpc("tools/list", {}, 2)["tools"]
        assert len(tools) == len(TOOLS)
        for i, (name, expected) in enumerate(
            {"add": 8, "subtract": 4, "multiply": 12, "divide": 3}.items(), 3
        ):
            result = rpc("tools/call", {"name": name, "arguments": {"a": 6, "b": 2}}, i)
            assert result["structuredContent"]["result"] == expected
        invalid = rpc("tools/call", {"name": "divide", "arguments": {"a": 6, "b": 0}}, 7)
        assert invalid["isError"] is True
        assert {"tools", "resources", "prompts"} <= init["capabilities"].keys()
        name = "explain_calculation"
        assert name in [p["name"] for p in rpc("prompts/list", {}, 8)["prompts"]]
        message = rpc("prompts/get", {"name": name}, 9)["messages"][0]
        assert message["role"] == "user"
        assert "add" in message["content"]["text"]
        uri = "reference://arithmetic/operations"
        assert uri in [r["uri"] for r in rpc("resources/list", {}, 10)["resources"]]
        content = rpc("resources/read", {"uri": uri}, 11)["contents"][0]
        assert content["mimeType"] == "text/plain"
        assert "divide" in content["text"]


def test_oauth_discovery(oauth_env, monkeypatch):
    monkeypatch.setenv("MCP_OAUTH_STORAGE_BACKEND", "memory")
    monkeypatch.delenv("MCP_OAUTH_STORAGE_ENCRYPTION_KEY")
    with TestClient(create_http_app(), base_url=load_settings().base_url) as client:
        metadata = client.get("/.well-known/oauth-authorization-server").json()
        assert "S256" in metadata["code_challenge_methods_supported"]
        assert client.post("/mcp").status_code == 401


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("MCP_BASE_URL", "http://external.example"),
        ("TRUST_PROXY_HEADERS", "true"),
        ("MCP_OAUTH_STORAGE_BACKEND", "unknown"),
    ],
)
def test_invalid_settings(oauth_env, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match="MCP_"):
        load_settings()


@pytest.mark.parametrize(("source", "expected"), [("192.0.2.5", 401), ("198.51.100.3", 403)])
def test_only_trusted_peer_can_report_tls(azure_env, monkeypatch, source, expected):
    monkeypatch.setenv("MCP_BASE_URL", "https://mcp.example.org")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    monkeypatch.setenv("MCP_TRUSTED_PROXIES", "192.0.2.5")
    with TestClient(
        create_http_app(), base_url="http://mcp.example.org", client=(source, 1234)
    ) as client:
        assert client.post("/mcp").status_code == 403
        assert client.post("/mcp", headers={"X-Forwarded-Proto": "https"}).status_code == expected


async def test_oauth_enforces_upstream_identity(oauth_env, monkeypatch):
    from types import SimpleNamespace

    from fastmcp.server.auth.providers.azure import AzureProvider

    from mcp_example.auth.verifier import build_auth_provider

    settings = load_settings()
    claims = {
        "tid": settings.tenant_id,
        "roles": ["mcp-trc-admin"],
        "scp": "access_as_user",
    }
    upstream = SimpleNamespace(claims=claims)
    monkeypatch.setattr(AzureProvider, "load_access_token", AsyncMock(return_value=upstream))
    provider = build_auth_provider(settings)
    assert await provider.load_access_token("example") is upstream
    for key, value in (
        ("idtyp", "app"),
        ("tid", "other"),
        ("roles", []),
        ("scp", "openid"),
    ):
        upstream.claims = {**claims, key: value}
        assert await provider.load_access_token("example") is None
