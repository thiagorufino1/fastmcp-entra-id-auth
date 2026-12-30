from typing import Annotated, TypedDict

from fastmcp.tools import tool

from .common import AUTHORIZED, READ_ONLY


class SomaResult(TypedDict):
    a: int
    b: int
    resultado: int


@tool(name="soma", title="Addition", annotations=READ_ONLY, auth=AUTHORIZED)
def soma(
    a: Annotated[int, "First addend."],
    b: Annotated[int, "Second addend."],
) -> SomaResult:
    """Add two integers and return the operands and the sum."""
    return {"a": a, "b": b, "resultado": a + b}
