from __future__ import annotations

from types import SimpleNamespace

from fastmcp import FastMCP
from fastmcp.tools import tool as tool_decorator

from mcp_example import tools
from mcp_example.observability.telemetry import tool_label
from mcp_example.server import create_mcp


class _FakeMcp:
    def __init__(self) -> None:
        self.added: list = []

    def add_tool(self, function) -> SimpleNamespace:
        self.added.append(function)
        return SimpleNamespace(name=function.__name__)


def test_register_tools_adds_exactly_the_listed_set():
    mcp = _FakeMcp()
    tools.register_tools(mcp)
    assert mcp.added == list(tools.TOOLS)


async def test_every_tool_is_protected_and_self_describing(azure_env):
    """Guards any new tool: it must declare a permission policy and document itself."""
    registered = await create_mcp()._list_tools()
    assert len(registered) == len(tools.TOOLS)
    for tool in registered:
        assert tool.auth, f"{tool.name} has no permission policy"
        described = tool.to_mcp_tool()
        assert described.title
        assert described.annotations.read_only_hint is not None
        assert all(p.get("description") for p in described.input_schema["properties"].values())
        assert described.output_schema


def test_new_tool_gets_its_own_metric_label(monkeypatch):
    @tool_decorator(name="echo")
    def echo(value: str) -> str:
        return value

    monkeypatch.setattr(tools, "TOOLS", (*tools.TOOLS, echo))
    tools.register_tools(FastMCP("test"))

    assert tool_label("echo") == "echo"
    assert tool_label("made-up-by-a-client") == "unknown"
