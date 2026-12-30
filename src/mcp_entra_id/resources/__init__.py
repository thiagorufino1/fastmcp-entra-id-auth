from fastmcp import FastMCP

from ..auth import require_roles


def register_resources(mcp: FastMCP) -> None:
    @mcp.resource(
        "reference://arithmetic/operations",
        name="arithmetic_operations",
        mime_type="text/plain",
        description="List the arithmetic tools and their inputs.",
        auth=require_roles("mcp-trc-read", "mcp-trc-admin"),
    )
    def arithmetic_operations() -> str:
        return (
            "Use integers a and b. soma adds, subtracao subtracts, "
            "multiplicacao multiplies, and divisao divides. For divisao, b must be nonzero."
        )
