import pytest

from vanta.core.calculator import evaluate_expression, format_result


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + 2", 4),
        ("(10 - 4) * 3", 18),
        ("10 / 4", 2.5),
        ("10 // 3", 3),
        ("10 % 3", 1),
        ("2 ** 8", 256),
        ("-5 + +2", -3),
        ("0.1 + 0.2", pytest.approx(0.3)),
    ],
)
def test_arithmetic_expressions(expression, expected):
    assert evaluate_expression(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        "",
        "   ",
        "Firefox",
        "1",
        "1 / 0",
        "2 ** 1001",
        "2 ** 10000",
        "__import__('os').system('id')",
        "open('/etc/passwd').read()",
        "1 < 2",
        "[1, 2, 3]",
        "1 +",
        "x + 1",
    ],
)
def test_invalid_or_unsafe_expressions_are_rejected(expression):
    assert evaluate_expression(expression) is None


def test_expression_length_is_bounded():
    assert evaluate_expression("1 + " + "1" * 130) is None


def test_result_formatting():
    assert format_result(4.0) == "4"
    assert format_result(2.5) == "2.5"
    assert format_result(12) == "12"
