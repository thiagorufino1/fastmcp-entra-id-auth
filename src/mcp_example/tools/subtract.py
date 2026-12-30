from typing import Annotated

from fastmcp.tools import tool

# Pydantic rejects typing.TypedDict before Python 3.12.
from typing_extensions import TypedDict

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
