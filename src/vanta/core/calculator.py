from __future__ import annotations

import ast
import math
from operator import add, floordiv, mod, mul, neg, pos, pow, sub
from typing import TypeAlias

Number: TypeAlias = int | float

_BINARY_OPERATORS = {
    ast.Add: add,
    ast.Sub: sub,
    ast.Mult: mul,
    ast.Div: lambda left, right: left / right,
    ast.FloorDiv: floordiv,
    ast.Mod: mod,
    ast.Pow: pow,
}
_UNARY_OPERATORS = {
    ast.UAdd: pos,
    ast.USub: neg,
}
_MAX_EXPRESSION_LENGTH = 128
_MAX_NODES = 32
_MAX_INTEGER_BITS = 4096
_MAX_EXPONENT = 1000


class CalculationError(ValueError):
    """Raised when an expression is outside the calculator's safe subset."""


def _checked(value: Number) -> Number:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CalculationError("Only real numbers are supported.")
    if isinstance(value, float) and not math.isfinite(value):
        raise CalculationError("The result is not finite.")
    if isinstance(value, int) and value.bit_length() > _MAX_INTEGER_BITS:
        raise CalculationError("The result is too large.")
    return value


def _evaluate(node: ast.AST) -> Number:
    if isinstance(node, ast.Constant) and type(node.value) in {int, float}:
        return _checked(node.value)

    if isinstance(node, ast.BinOp):
        operator = _BINARY_OPERATORS.get(type(node.op))
        if operator is None:
            raise CalculationError("This operator is not supported.")
        left = _evaluate(node.left)
        right = _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise CalculationError("The exponent is too large.")
        try:
            return _checked(operator(left, right))
        except (ArithmeticError, OverflowError, ValueError) as exc:
            raise CalculationError("The expression cannot be evaluated.") from exc

    if isinstance(node, ast.UnaryOp):
        operator = _UNARY_OPERATORS.get(type(node.op))
        if operator is None:
            raise CalculationError("This unary operator is not supported.")
        try:
            return _checked(operator(_evaluate(node.operand)))
        except (ArithmeticError, OverflowError, ValueError) as exc:
            raise CalculationError("The expression cannot be evaluated.") from exc

    raise CalculationError("Only arithmetic expressions are supported.")


def evaluate_expression(expression: str) -> Number | None:
    """Evaluate a small arithmetic expression without executing arbitrary code.

    Returns None for incomplete, unsupported, or unsafe expressions.
    """
    if not isinstance(expression, str) or not expression.strip():
        return None
    expression = expression.strip()
    if len(expression) > _MAX_EXPRESSION_LENGTH:
        return None

    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, TypeError, MemoryError):
        return None

    nodes = list(ast.walk(tree))
    if len(nodes) > _MAX_NODES or not isinstance(tree.body, (ast.BinOp, ast.UnaryOp)):
        return None

    try:
        return _evaluate(tree.body)
    except CalculationError:
        return None


def format_result(value: Number) -> str:
    """Format calculator results without unnecessary trailing decimal places."""
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        if value.is_integer():
            return str(int(value))
        return format(value, ".12g")
    return str(value)
