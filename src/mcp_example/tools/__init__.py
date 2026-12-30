from __future__ import annotations

from fastmcp import FastMCP

from ..observability.telemetry import allow_tool_label
from .add import add
from .divide import divide
from .multiply import multiply
from .subtract import subtract

__all__ = ["TOOLS", "add", "divide", "multiply", "register_tools", "subtract"]

# The explicit tool set. A tool is exposed only if it is listed here.
TOOLS = (add, subtract, multiply, divide)


def register_tools(mcp: FastMCP) -> None:
    """Register every tool in TOOLS and give each one its own metric label."""
    for function in TOOLS:
        allow_tool_label(mcp.add_tool(function).name)
