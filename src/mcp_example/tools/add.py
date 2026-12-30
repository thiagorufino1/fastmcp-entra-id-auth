from typing import Annotated

from fastmcp.tools import tool

# Pydantic rejects typing.TypedDict before Python 3.12.
from typing_extensions import TypedDict

from .common import AUTHORIZED, READ_ONLY


class AddResult(TypedDict):
    a: int
    b: int
    result: int


@tool(name="add", title="Addition", annotations=READ_ONLY, auth=AUTHORIZED)
def add(
    a: Annotated[int, "First addend."],
    b: Annotated[int, "Second addend."],
) -> AddResult:
    """Add two integers and return the operands and the sum."""
    return {"a": a, "b": b, "result": a + b}
