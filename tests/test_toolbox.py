"""tests/test_toolbox.py - unit tests for the deterministic (non-LLM) tools."""

from __future__ import annotations

from services.toolbox import _calculator, _safe_eval
import ast


def test_calculator_basic_arithmetic():
    assert _calculator("2 + 2") == "4"
    assert _calculator("(2 + 3) * 4") == "20"
    assert _calculator("10 / 4") == "2.5"
    assert _calculator("2 ** 10") == "1024"


def test_calculator_rejects_unsafe_expressions():
    result = _calculator("__import__('os').system('echo hi')")
    assert "Could not evaluate" in result


def test_calculator_handles_syntax_errors_gracefully():
    result = _calculator("2 + ")
    assert "Could not evaluate" in result


def test_safe_eval_matches_python_for_simple_expr():
    tree = ast.parse("3 * (4 + 5)", mode="eval")
    assert _safe_eval(tree) == 27
