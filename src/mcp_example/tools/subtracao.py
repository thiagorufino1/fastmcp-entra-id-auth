from typing import Annotated, TypedDict

from fastmcp.tools import tool

from .common import AUTHORIZED, READ_ONLY


class SubtracaoResult(TypedDict):
    a: int
    b: int
    resultado: int


@tool(name="subtracao", title="Subtraction", annotations=READ_ONLY, auth=AUTHORIZED)
def subtracao(
    a: Annotated[int, "Number to subtract from."],
    b: Annotated[int, "Number to subtract."],
) -> SubtracaoResult:
    """Subtract b from a and return the operands and the difference."""
    return {"a": a, "b": b, "resultado": a - b}
