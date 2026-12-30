"""Error branches that must fail closed and leave a trace."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from cryptography.fernet import Fernet
from fastmcp.server.auth.providers.azure import AzureProvider as LibraryProvider
from structlog.testing import capture_logs

from mcp_example.auth.verifier import build_auth_provider
from mcp_example.config.settings import load_settings
from mcp_example.middleware import audit
from mcp_example.observability.telemetry import configure
from mcp_example.storage.oauth import build_oauth_client_storage


@pytest.mark.parametrize(
    ("method", "arguments", "event"),
    [
        ("exchange_refresh_token", (None, None, []), "auth.oauth.refresh.failed"),
        ("_try_transparent_refresh", (None,), "auth.oauth.upstream_refresh.failed"),
    ],
)
async def test_failed_refresh_is_logged_and_propagated(
    oauth_env, monkeypatch, method, arguments, event
):
    provider = build_auth_provider(load_settings())
    monkeypatch.setattr(LibraryProvider, method, AsyncMock(side_effect=RuntimeError("denied")))
    with capture_logs() as events, pytest.raises(RuntimeError, match="denied"):
        await getattr(provider, method)(*arguments)
    assert [e["event"] for e in events] == [event]


def test_storage_key_must_differ_and_exist(oauth_env, monkeypatch):
    monkeypatch.setenv("MCP_OAUTH_STORAGE_BACKEND", "file")
    monkeypatch.setenv("MCP_OAUTH_STORAGE_ENCRYPTION_KEY", oauth_env["FASTMCP_JWT_SIGNING_KEY"])
    with pytest.raises(ValueError, match="independent"):
        build_auth_provider(load_settings())
    load_settings.cache_clear()
    monkeypatch.delenv("MCP_OAUTH_STORAGE_ENCRYPTION_KEY")
    with pytest.raises(ValueError, match="MCP_OAUTH_STORAGE_ENCRYPTION_KEY"):
        build_auth_provider(load_settings())


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"AUTH_MODE": "basic"}, "AUTH_MODE"),
        ({"TRUST_PROXY_HEADERS": "maybe"}, "TRUST_PROXY_HEADERS"),
        ({"MCP_OAUTH_STORAGE_BACKEND": "dynamodb"}, "MCP_OAUTH_DYNAMODB_TABLE"),
        ({"MCP_BASE_URL": "https://mcp.example.org"}, "MCP_OAUTH_REDIRECT_URIS"),
    ],
)
def test_incomplete_settings_fail(oauth_env, monkeypatch, values, message):
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=message):
        load_settings()


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"backend": "dynamodb"}, "table and region"),
        ({"backend": "dynamodb", "table": "t", "region": "us-east-1"}, "lifecycle"),
        ({"backend": "redis"}, "Unknown"),
    ],
)
def test_invalid_storage_requests(tmp_path, arguments, message):
    if arguments["backend"] == "dynamodb":
        pytest.importorskip("aiobotocore")
    # The DynamoDB adapter warns that its API is unstable before our checks run.
    expected_warning = (
        pytest.warns(UserWarning, match="unstable") if "table" in arguments else nullcontext()
    )
    with expected_warning, pytest.raises(ValueError, match=message):
        build_oauth_client_storage(
            storage_dir=tmp_path, encryption_key=Fernet.generate_key().decode(), **arguments
        )


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"OTEL_ENABLED": "sometimes"}, "OTEL_ENABLED"),
        ({"OTEL_ENABLED": "true", "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc"}, "http/protobuf"),
    ],
)
def test_invalid_telemetry_settings(monkeypatch, values, message):
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=message):
        configure()


def test_missing_telemetry_extra_is_explained(monkeypatch):
    monkeypatch.setenv("OTEL_ENABLED", "true")
    monkeypatch.setitem(__import__("sys").modules, "mcp_example.observability.otel_sdk", None)
    with pytest.raises(RuntimeError, match="telemetry extra"):
        configure()


@pytest.mark.parametrize(
    ("hook", "message", "event"),
    [
        ("on_read_resource", SimpleNamespace(uri="reference://x"), "mcp.resource.read.error"),
        ("on_get_prompt", SimpleNamespace(name="x"), "mcp.prompt.get.error"),
    ],
)
async def test_denied_access_is_audited(monkeypatch, hook, message, event):
    monkeypatch.setattr(audit, "get_access_token", lambda: None)
    context = SimpleNamespace(message=message, fastmcp_context=None)
    with capture_logs() as events, pytest.raises(PermissionError):
        await getattr(audit.AuditMiddleware(), hook)(
            context, AsyncMock(side_effect=PermissionError)
        )
    assert events[-1]["event"] == event
    assert events[-1]["error_type"] == "PermissionError"


async def test_tool_error_result_is_audited_as_failure(monkeypatch):
    monkeypatch.setattr(audit, "get_access_token", lambda: None)
    context = SimpleNamespace(message=SimpleNamespace(name="divide"), fastmcp_context=None)
    with capture_logs() as events:
        await audit.AuditMiddleware().on_call_tool(
            context, AsyncMock(return_value=SimpleNamespace(is_error=True))
        )
    assert events[-1]["event"] == "mcp.tool.call.error"


def test_local_base_url_follows_the_configured_port(azure_env, monkeypatch):
    monkeypatch.delenv("MCP_BASE_URL")
    monkeypatch.setenv("MCP_PORT", "9000")
    assert load_settings().base_url == "http://localhost:9000"
