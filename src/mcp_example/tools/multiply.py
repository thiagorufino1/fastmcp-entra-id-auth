from typing import Annotated, TypedDict

from fastmcp.tools import tool

from .common import AUTHORIZED, READ_ONLY


class MultiplyResult(TypedDict):
    a: int
    b: int
    result: int


@tool(name="multiply", title="Multiplication", annotations=READ_ONLY, auth=AUTHORIZED)
def multiply(
    a: Annotated[int, "First factor."],
    b: Annotated[int, "Second factor."],
) -> MultiplyResult:
    """Multiply two integers and return the operands and the product."""
    return {"a": a, "b": b, "result": a * b}
