from typing import Annotated, TypedDict

from fastmcp.tools import tool

from .common import AUTHORIZED, READ_ONLY


class MultiplicacaoResult(TypedDict):
    a: int
    b: int
    resultado: int


@tool(name="multiplicacao", title="Multiplication", annotations=READ_ONLY, auth=AUTHORIZED)
def multiplicacao(
    a: Annotated[int, "First factor."],
    b: Annotated[int, "Second factor."],
) -> MultiplicacaoResult:
    """Multiply two integers and return the operands and the product."""
    return {"a": a, "b": b, "resultado": a * b}
