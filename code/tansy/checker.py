"""Name resolution and type checking. Annotates the tree or reports errors."""
from __future__ import annotations

import difflib
from dataclasses import dataclass

from .diagnostics import CompileError, Diagnostic, Span
from .syntax import (Assign, Binary, Call, Declare, Each, ExprStmt, Function, Give,
                     If, Literal, Program, Show, While)

NUMERIC = ("int", "float")


@dataclass
class Variable:
    type: str
    mutable: bool


class Checker:
    def __init__(self, program: Program):
        self.program = program
        self.functions: dict[str, Function] = {}
        self.scopes: list[dict[str, Variable]] = []
        self.result = "none"
        self.problems: list[Diagnostic] = []

    def report(self, message: str, span: Span, help: str = ""):
        self.problems.append(Diagnostic(message, span, help))

    # ---- scopes: a stack of dictionaries ----
    def declare(self, name: str, variable: Variable, span: Span):
        if name in self.scopes[-1]:
            self.report(f"`{name}` is already declared in this scope", span)
        self.scopes[-1][name] = variable

    def lookup(self, name: str):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def suggest(self, name: str, options) -> str:
        close = difflib.get_close_matches(name, list(options), n=1)
        return f"did you mean `{close[0]}`?" if close else ""

    # ---- the walk ----
    def check(self) -> Program:
        # Pass 1: collect signatures, so functions can call each other in any order.
        for function in self.program.functions:
            if function.name in self.functions:
                self.report(f"function `{function.name}` is defined twice", function.span)
            self.functions[function.name] = function
        # Pass 2: check bodies.
        for function in self.program.functions:
            self.result = function.result
            self.scopes = [{}]
            for p in function.params:
                self.declare(p.name, Variable(p.type, False), p.span)
            self.block(function.body)
            if function.result != "none" and not always_gives(function.body):
                self.report(f"`{function.name}` can reach its end without a `give`",
                            function.span, f"it promises to give back {function.result}")
        self.result = "none"
        self.scopes = []
        self.block(self.program.body)
        if self.problems:
            raise CompileError(self.problems)
        return self.program

    def block(self, body: list):
        self.scopes.append({})
        for statement in body:
            self.statement(statement)
        self.scopes.pop()

    def statement(self, node):
        if isinstance(node, Declare):
            type_ = self.value(node.value)
            self.declare(node.name, Variable(type_, node.mutable), node.span)
        elif isinstance(node, Assign):
            type_ = self.value(node.value)
            variable = self.lookup(node.name)
            if variable is None:
                self.unknown_name(node.name, node.span)
            elif not variable.mutable:
                self.report(f"can't assign to `{node.name}`", node.span,
                            "declare it with `var` if it needs to change")
            else:
                self.require(type_, variable.type, node.value.span,
                             f"`{node.name}` holds {variable.type}")
        elif isinstance(node, If):
            self.require(self.value(node.cond), "bool", node.cond.span, "`if` needs a bool")
            self.block(node.then)
            self.block(node.other)
        elif isinstance(node, While):
            self.require(self.value(node.cond), "bool", node.cond.span, "`while` needs a bool")
            self.block(node.body)
        elif isinstance(node, Each):
            for bound in (node.start, node.stop):
                self.require(self.value(bound), "int", bound.span, "loop bounds must be int")
            self.scopes.append({node.name: Variable("int", False)})
            self.block(node.body)
            self.scopes.pop()
        elif isinstance(node, Give):
            got = self.value(node.value) if node.value else "none"
            span = node.value.span if node.value else node.span
            self.require(got, self.result, span, f"this must give back {self.result}")
        elif isinstance(node, Show):
            for part in node.parts:
                if not isinstance(part, str):
                    self.value(part)
        elif isinstance(node, ExprStmt):
            self.expression(node.expr)

    def require(self, got: str, want: str, span: Span, why: str):
        if got != want and "error" not in (got, want):
            self.report(f"{why}, but got {got}", span)

    def unknown_name(self, name: str, span: Span):
        visible = {n for scope in self.scopes for n in scope}
        self.report(f"unknown name `{name}`", span, self.suggest(name, visible))

    # ---- expressions: compute a type, store it on the node, return it ----
    def value(self, node) -> str:
        """Like expression(), but a function that gives nothing isn't a value."""
        type_ = self.expression(node)
        if type_ == "none":
            self.report("this call gives nothing back, so it can't be used as a value",
                        node.span)
            return "error"
        return type_

    def expression(self, node) -> str:
        node.type = getattr(self, "check_" + type(node).__name__.lower())(node)
        return node.type

    def check_literal(self, node: Literal) -> str:
        return {bool: "bool", int: "int", float: "float"}[type(node.value)]

    def check_name(self, node) -> str:
        variable = self.lookup(node.name)
        if variable is None:
            self.unknown_name(node.name, node.span)
            return "error"                # poison: stops one mistake becoming ten
        return variable.type

    def check_unary(self, node) -> str:
        got = self.value(node.operand)
        if got == "error":
            return got
        if (node.op == "not" and got == "bool") or (node.op == "-" and got in NUMERIC):
            return got
        self.report(f"`{node.op}` doesn't work on {got}", node.span)
        return "error"

    def check_binary(self, node: Binary) -> str:
        left, right = self.value(node.left), self.value(node.right)
        is_comparison = node.op in ("==", "!=", "<", "<=", ">", ">=")
        if "error" in (left, right):
            return "bool" if is_comparison else "error"
        if left != right:
            mixed = {left, right} == {"int", "float"}
            self.report(f"`{node.op}` can't mix {left} and {right}", node.span,
                        "convert one side with `as float` or `as int`" if mixed else "")
            return "bool" if is_comparison else "error"
        if node.op in ("==", "!="):
            return "bool"
        allowed = ("int",) if node.op == "**" else NUMERIC
        if left not in allowed:
            self.report(f"`{node.op}` doesn't work on {left}", node.span)
            return "bool" if is_comparison else "error"
        return "bool" if is_comparison else left

    def check_logic(self, node) -> str:
        for side in (node.left, node.right):
            self.require(self.value(side), "bool", side.span, f"`{node.op}` needs bools")
        return "bool"

    def check_cast(self, node) -> str:
        got = self.value(node.operand)
        if got == "error" or got == node.target or {got, node.target} == {"int", "float"}:
            return node.target
        self.report(f"can't convert {got} to {node.target}", node.span)
        return "error"

    def check_when(self, node) -> str:
        self.require(self.value(node.cond), "bool", node.cond.span, "`when` needs a bool")
        then, other = self.value(node.then), self.value(node.other)
        self.require(other, then, node.other.span, f"both arms must match: `then` is {then}")
        return then

    def check_call(self, node: Call) -> str:
        args = [self.value(a) for a in node.args]
        function = self.functions.get(node.name)
        if function is None:
            self.report(f"unknown function `{node.name}`", node.span,
                        self.suggest(node.name, self.functions))
            return "error"
        if len(args) != len(function.params):
            self.report(f"`{node.name}` takes {len(function.params)} argument(s), "
                        f"got {len(args)}", node.span)
            return function.result
        for got, param, arg in zip(args, function.params, node.args):
            self.require(got, param.type, arg.span, f"`{param.name}` is {param.type}")
        return function.result


def always_gives(body: list) -> bool:
    """Does every path through these statements reach a `give`? (Conservative.)"""
    for node in body:
        if isinstance(node, Give):
            return True
        if isinstance(node, If) and always_gives(node.then) and always_gives(node.other):
            return True
    return False


def check(program: Program) -> Program:
    return Checker(program).check()
