from fastmcp import FastMCP

from ..auth import require_roles
from ..auth.policy import ALLOWED_ROLES


def register(mcp: FastMCP) -> None:
    @mcp.prompt(
        name="explain_calculation",
        description="Explain a worked addition example.",
        auth=require_roles(*ALLOWED_ROLES),
    )
    def explain_calculation() -> str:
        return "Use the add tool to add 6 and 2. Explain the result step by step."
