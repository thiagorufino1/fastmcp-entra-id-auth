from typing import Annotated, TypedDict

from fastmcp.tools import tool

from .common import AUTHORIZED, READ_ONLY


class SubtractResult(TypedDict):
    a: int
    b: int
    result: int


@tool(name="subtract", title="Subtraction", annotations=READ_ONLY, auth=AUTHORIZED)
def subtract(
    a: Annotated[int, "Number to subtract from."],
    b: Annotated[int, "Number to subtract."],
) -> SubtractResult:
    """Subtract b from a and return the operands and the difference."""
    return {"a": a, "b": b, "result": a - b}
