from typing import Annotated

from fastmcp.exceptions import ToolError
from fastmcp.tools import tool

# Pydantic rejects typing.TypedDict before Python 3.12.
from typing_extensions import TypedDict

from .common import AUTHORIZED, READ_ONLY


class DivideResult(TypedDict):
    a: int
    b: int
    result: float


@tool(name="divide", title="Division", annotations=READ_ONLY, auth=AUTHORIZED)
def divide(
    a: Annotated[int, "Dividend."],
    b: Annotated[int, "Divisor. Must not be zero."],
) -> DivideResult:
    """Divide a by b and return the operands and the quotient."""
    if b == 0:
        # ToolError messages reach the client; other exception details are masked.
        raise ToolError("divisor must be different from zero")
    return {"a": a, "b": b, "result": a / b}
