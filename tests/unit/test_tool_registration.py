from __future__ import annotations

from mcp_example.server import create_mcp
from mcp_example.tools import divisao, multiplicacao, register_tools, soma, subtracao


class _FakeMcp:
    def __init__(self) -> None:
        self.added: list = []

    def add_tool(self, tool) -> None:
        self.added.append(tool)


class TestToolRegistration:
    def test_exports_expected_tools(self):
        assert callable(soma)
        assert callable(subtracao)
        assert callable(multiplicacao)
        assert callable(divisao)

    def test_register_tools_is_explicit(self):
        mcp = _FakeMcp()
        register_tools(mcp)
        assert [tool.__name__ for tool in mcp.added] == [
            "soma",
            "subtracao",
            "multiplicacao",
            "divisao",
        ]

    def test_register_tools_only_adds_known_tools(self):
        mcp = _FakeMcp()
        register_tools(mcp)
        assert {tool.__name__ for tool in mcp.added} == {
            "soma",
            "subtracao",
            "multiplicacao",
            "divisao",
        }


async def test_tools_are_self_describing(azure_env):
    """As a reference example, every tool documents its inputs and outputs."""
    tools = [tool.to_mcp_tool() for tool in await create_mcp()._list_tools()]
    assert len(tools) == 4
    for tool in tools:
        assert tool.title
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.open_world_hint is False
        for name in ("a", "b"):
            assert tool.input_schema["properties"][name]["description"]
        assert set(tool.output_schema["required"]) == {"a", "b", "resultado"}
