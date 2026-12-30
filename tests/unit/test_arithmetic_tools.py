from __future__ import annotations

import pytest
from fastmcp.exceptions import ToolError

from mcp_example.tools.divisao import divisao
from mcp_example.tools.multiplicacao import multiplicacao
from mcp_example.tools.soma import soma
from mcp_example.tools.subtracao import subtracao


class TestArithmeticTools:
    def test_soma(self):
        assert soma(2, 3) == {"a": 2, "b": 3, "resultado": 5}

    def test_subtracao(self):
        assert subtracao(10, 4) == {"a": 10, "b": 4, "resultado": 6}

    def test_multiplicacao(self):
        assert multiplicacao(6, 7) == {"a": 6, "b": 7, "resultado": 42}

    def test_divisao(self):
        assert divisao(8, 2) == {"a": 8, "b": 2, "resultado": 4.0}

    def test_divisao_by_zero_raises(self):
        with pytest.raises(ToolError, match="divisor must be different from zero"):
            divisao(8, 0)
