# eeagentforge/tools/builtin/calculator.py
"""Built-in calculator tool — evaluates basic arithmetic expressions safely via AST.

Security: Uses ast.parse() with a restricted node visitor instead of eval().
This is safe by construction — non-arithmetic operations (imports, calls to
arbitrary functions) are rejected at the AST level, not via string sanitization.

Supported operations: +, -, *, /, **, unary minus, integer literals, float literals.
"""
from __future__ import annotations

import ast
import operator
from typing import Union

from langchain_core.tools import tool


# Allowed AST node types — whitelist, not blacklist
_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Constant,
    # Operators
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.USub,
    ast.UAdd,
)

_BINOP_MAP = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARYOP_MAP = {
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_node(node: ast.AST) -> Union[int, float]:
    """Recursively evaluate an AST node, raising ValueError for disallowed nodes."""
    if not isinstance(node, _ALLOWED_NODES):
        raise ValueError(f"Disallowed expression node: {type(node).__name__}")

    if isinstance(node, ast.Expression):
        return _eval_node(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"Non-numeric constant: {node.value!r}")

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        op_fn = _BINOP_MAP.get(type(node.op))
        if op_fn is None:
            raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
        return op_fn(left, right)

    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand)
        op_fn = _UNARYOP_MAP.get(type(node.op))
        if op_fn is None:
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
        return op_fn(operand)

    raise ValueError(f"Unhandled node type: {type(node).__name__}")


def _safe_eval(expression: str) -> str:
    """Parse and evaluate an arithmetic expression string. Returns result as string."""
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        result = _eval_node(tree)
        # Return as int string if result is a whole number, else float string
        if isinstance(result, float) and result == int(result):
            return str(int(result))
        return str(result)
    except (ValueError, ZeroDivisionError, SyntaxError, TypeError) as exc:
        return f"error: {exc}"


@tool
async def calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression and return the result as a string.

    Supports: +, -, *, /, //, %, ** and parentheses.
    Does NOT support: function calls, imports, string literals, or any non-arithmetic syntax.
    Returns 'error: ...' for invalid or unsafe expressions instead of raising.

    Examples:
        "2 + 2" -> "4"
        "10 * 3 - 5" -> "25"
        "7 / 2" -> "3.5"
    """
    return _safe_eval(expression)
