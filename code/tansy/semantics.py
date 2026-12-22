"""What Tansy's operators mean. The interpreter and the constant folder share it."""
from __future__ import annotations

import math

from .diagnostics import RuntimeTrap

INT_MIN, INT_MAX = -2**63, 2**63 - 1


def wrap(n: int) -> int:
    """Python ints never overflow; Tansy ints wrap around at 64 bits."""
    return (n + 2**63) % 2**64 - 2**63


def int_div(a: int, b: int) -> int:
    if b == 0:
        raise RuntimeTrap("division by zero")
    q = abs(a) // abs(b)                  # round toward zero, like the hardware
    return wrap(q if (a < 0) == (b < 0) else -q)


def int_mod(a: int, b: int) -> int:
    if b == 0:
        raise RuntimeTrap("division by zero")
    r = abs(a) % abs(b)                   # the sign follows the left operand
    return -r if a < 0 else r


def int_pow(a: int, b: int) -> int:
    if b < 0:
        raise RuntimeTrap("negative exponent")
    return wrap(pow(a, b, 2**64))


def float_div(a: float, b: float) -> float:
    if b != 0.0:
        return a / b
    if a == 0.0 or math.isnan(a):
        return math.nan
    return math.copysign(math.inf, a) * math.copysign(1.0, b)


def float_mod(a: float, b: float) -> float:
    if b == 0.0 or math.isinf(a):
        return math.nan
    return math.fmod(a, b)


def float_to_int(x: float) -> int:
    """Out-of-range values clamp, and NaN becomes 0. No undefined behavior."""
    if math.isnan(x):
        return 0
    if math.isinf(x):
        return INT_MAX if x > 0 else INT_MIN
    return max(INT_MIN, min(INT_MAX, int(x)))


INT_OPS = {
    "+": lambda a, b: wrap(a + b),
    "-": lambda a, b: wrap(a - b),
    "*": lambda a, b: wrap(a * b),
    "/": int_div, "%": int_mod, "**": int_pow,
}
FLOAT_OPS = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": float_div, "%": float_mod,
}
COMPARE_OPS = {
    "==": lambda a, b: a == b, "!=": lambda a, b: a != b,
    "<": lambda a, b: a < b, "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
}


def binary(op: str, operand_type: str, a, b):
    if op in COMPARE_OPS:
        return COMPARE_OPS[op](a, b)
    return (INT_OPS if operand_type == "int" else FLOAT_OPS)[op](a, b)


def unary(op: str, operand_type: str, a):
    if op == "not":
        return not a
    return wrap(-a) if operand_type == "int" else -a


def cast(value, source: str, target: str):
    if source == target:
        return value
    return float(value) if target == "float" else float_to_int(value)


def format_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return "nan" if math.isnan(value) else "%.10g" % value
