from typing import Annotated, TypedDict

from fastmcp.exceptions import ToolError
from fastmcp.tools import tool

from .common import AUTHORIZED, READ_ONLY


class DivisaoResult(TypedDict):
    a: int
    b: int
    resultado: float


@tool(name="divisao", title="Division", annotations=READ_ONLY, auth=AUTHORIZED)
def divisao(
    a: Annotated[int, "Dividend."],
    b: Annotated[int, "Divisor. Must not be zero."],
) -> DivisaoResult:
    """Divide a by b and return the operands and the quotient."""
    if b == 0:
        # ToolError messages reach the client; other exception details are masked.
        raise ToolError("divisor must be different from zero")
    return {"a": a, "b": b, "resultado": a / b}
