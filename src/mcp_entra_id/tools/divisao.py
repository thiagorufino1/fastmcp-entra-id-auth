from fastmcp.exceptions import ToolError
from fastmcp.tools.base import Tool
from mcp.types import ToolAnnotations

from ..auth import require_roles
from ..auth.policy import ALLOWED_ROLES


def _divisao(a: int, b: int) -> dict:
    """Divide the first number by the second and return the result."""
    if b == 0:
        raise ToolError("divisor must be different from zero")
    return {"a": a, "b": b, "resultado": a / b}


divisao: Tool = Tool.from_function(
    _divisao,
    name="divisao",
    title="Division",
    description="Divide the first number by the second and return the operands plus the result.",
    annotations=ToolAnnotations(
        title="Division",
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
    output_schema={
        "type": "object",
        "properties": {
            "a": {"type": "integer"},
            "b": {"type": "integer"},
            "resultado": {"type": "number"},
        },
        "required": ["a", "b", "resultado"],
        "additionalProperties": False,
    },
    auth=require_roles(*ALLOWED_ROLES),
)
