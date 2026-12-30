from __future__ import annotations

from fastmcp import FastMCP

from .add import add
from .divide import divide
from .multiply import multiply
from .subtract import subtract

__all__ = ["add", "divide", "multiply", "register_tools", "subtract"]


def register_tools(mcp: FastMCP) -> None:
    """Register the explicit production tool set."""
    mcp.add_tool(add)
    mcp.add_tool(subtract)
    mcp.add_tool(multiply)
    mcp.add_tool(divide)
