from fastmcp import FastMCP

from ..auth import require_roles


def register_prompts(mcp: FastMCP) -> None:
    @mcp.prompt(
        name="explain_calculation",
        description="Explain a worked addition example.",
        auth=require_roles("mcp-trc-read", "mcp-trc-admin"),
    )
    def explain_calculation() -> str:
        return "Use soma to add 6 and 2. Explain the result step by step."
