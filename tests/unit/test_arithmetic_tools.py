from __future__ import annotations

import pytest
from fastmcp.exceptions import ToolError

from mcp_example.tools.add import add
from mcp_example.tools.divide import divide
from mcp_example.tools.multiply import multiply
from mcp_example.tools.subtract import subtract


class TestArithmeticTools:
    def test_add(self):
        assert add(2, 3) == {"a": 2, "b": 3, "result": 5}

    def test_subtract(self):
        assert subtract(10, 4) == {"a": 10, "b": 4, "result": 6}

    def test_multiply(self):
        assert multiply(6, 7) == {"a": 6, "b": 7, "result": 42}

    def test_divide(self):
        assert divide(8, 2) == {"a": 8, "b": 2, "result": 4.0}

    def test_divide_by_zero_raises(self):
        with pytest.raises(ToolError, match="divisor must be different from zero"):
            divide(8, 0)
