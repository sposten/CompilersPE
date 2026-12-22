"""The abstract syntax tree (AST): one small class per construct."""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Optional

from .diagnostics import Span


@dataclass
class Node:
    span: Span


# ---- Expressions. The checker fills in `type` ("int", "float", "bool"). ----
@dataclass
class Expr(Node):
    type: str = field(default="", init=False)


@dataclass
class Literal(Expr):
    value: object


@dataclass
class Name(Expr):
    name: str


@dataclass
class Unary(Expr):
    op: str
    operand: Expr


@dataclass
class Binary(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class Logic(Expr):          # `and` / `or`: the right side may never run
    op: str
    left: Expr
    right: Expr


@dataclass
class Cast(Expr):
    operand: Expr
    target: str


@dataclass
class When(Expr):           # when c then a else b
    cond: Expr
    then: Expr
    other: Expr


@dataclass
class Call(Expr):
    name: str
    args: list


# ---- Statements ----
@dataclass
class Declare(Node):        # let / var
    name: str
    value: Expr
    mutable: bool


@dataclass
class Assign(Node):
    name: str
    value: Expr


@dataclass
class If(Node):
    cond: Expr
    then: list
    other: list


@dataclass
class While(Node):
    cond: Expr
    body: list


@dataclass
class Each(Node):           # each i in a..b { }   (b is not included)
    name: str
    start: Expr
    stop: Expr
    body: list


@dataclass
class Give(Node):
    value: Optional[Expr]


@dataclass
class Show(Node):
    parts: list             # each part is a str or an Expr


@dataclass
class ExprStmt(Node):
    expr: Expr


# ---- Top level ----
@dataclass
class Param(Node):
    name: str
    type: str


@dataclass
class Function(Node):
    name: str
    params: list
    result: str             # "none" when the function gives nothing back
    body: list


@dataclass
class Program:
    functions: list
    body: list              # the statements outside any function


def dump(node, indent: int = 0) -> str:
    """A readable outline of a tree, for debugging and for golden tests."""
    pad = "  " * indent
    if isinstance(node, list):
        return "\n".join(dump(item, indent) for item in node)
    if not isinstance(node, (Node, Program)):
        return f"{pad}{node!r}"
    simple, children = [], []
    for f in fields(node):
        value = getattr(node, f.name)
        if f.name == "span" or (f.name == "type" and not value):
            continue
        if isinstance(value, (Node, list)):
            children.append(value)
        else:
            simple.append(str(value) if f.name in ("op", "name") else f"{f.name}={value}")
    head = pad + " ".join([type(node).__name__] + simple)
    return "\n".join([head] + [dump(c, indent + 1) for c in children if c != []])
