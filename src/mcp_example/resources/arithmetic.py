from fastmcp import FastMCP

from ..auth import require_roles
from ..auth.policy import ALLOWED_ROLES


def register(mcp: FastMCP) -> None:
    @mcp.resource(
        "reference://arithmetic/operations",
        name="arithmetic_operations",
        mime_type="text/plain",
        description="List the arithmetic tools and their inputs.",
        auth=require_roles(*ALLOWED_ROLES),
    )
    def arithmetic_operations() -> str:
        return (
            "Use integers a and b. add adds, subtract subtracts, "
            "multiply multiplies, and divide divides. For divide, b must be nonzero."
        )
