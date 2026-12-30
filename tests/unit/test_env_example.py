"""`.env.example` is the configuration reference, so it must stay complete and usable."""

import re
from pathlib import Path

from dotenv import dotenv_values

from mcp_example.config.settings import load_settings

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / ".env.example"
_READS = re.compile(r'(?:getenv|_env|_env_bool|_env_limit)\(\s*"([A-Z][A-Z0-9_]+)"')


def test_every_variable_read_by_the_server_is_documented():
    used = {
        name
        for source in (ROOT / "src").rglob("*.py")
        for name in _READS.findall(source.read_text(encoding="utf-8"))
    }
    documented = set(re.findall(r"^#? ?([A-Z][A-Z0-9_]+)=", EXAMPLE.read_text("utf-8"), re.M))
    assert used - documented == set()


def test_copying_the_example_only_requires_filling_the_identifiers(monkeypatch):
    values = dotenv_values(EXAMPLE)
    # Settings with a different value inside the container must not be pinned by --env-file.
    assert not {"MCP_HOST", "MCP_OAUTH_STORAGE_DIR"} & values.keys()
    for name, value in values.items():
        monkeypatch.setenv(name, value or "")
    monkeypatch.setenv("AZURE_TENANT_ID", "00000000-0000-0000-0000-000000000001")
    monkeypatch.setenv("AZURE_CLIENT_ID", "00000000-0000-0000-0000-000000000002")
    settings = load_settings()
    assert settings.auth_mode == "oauth"
    assert settings.oauth_storage_backend == "memory"
