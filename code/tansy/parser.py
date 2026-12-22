"""Tokens in, tree out: recursive descent for statements, Pratt for expressions."""
from __future__ import annotations

from .diagnostics import CompileError, Diagnostic, Span
from .lexer import Token
from .syntax import (Assign, Binary, Call, Cast, Declare, Each, ExprStmt, Function,
                     Give, If, Literal, Logic, Name, Param, Program, Show, Unary,
                     When, While)

TYPES = ("int", "float", "bool")
INT_MAX = 2**63 - 1

# operator -> (left binding power, right binding power)
# right > left means left-associative; right < left means right-associative.
INFIX = {
    "|>": (10, 11),
    "or": (20, 21),
    "and": (30, 31),
    "==": (50, 51), "!=": (50, 51),
    "<": (50, 51), "<=": (50, 51), ">": (50, 51), ">=": (50, 51),
    "+": (60, 61), "-": (60, 61),
    "*": (70, 71), "/": (70, 71), "%": (70, 71),
    "as": (80, 81),
    "**": (101, 100),
}
PREFIX = {"not": 40, "-": 90}
COMPARISONS = ("==", "!=", "<", "<=", ">", ">=")


class ParseFailure(Exception):
    """Internal: unwinds to the nearest statement so the parser can resync."""


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.problems: list[Diagnostic] = []

    # ---- helpers ----
    @property
    def current(self) -> Token:
        return self.tokens[self.pos]

    def advance(self) -> Token:
        token = self.current
        if token.kind != "eof":
            self.pos += 1
        return token

    def accept(self, kind: str) -> bool:
        if self.current.kind == kind:
            self.advance()
            return True
        return False

    def fail(self, message: str, span: Span, help: str = ""):
        self.problems.append(Diagnostic(message, span, help))
        raise ParseFailure()

    def expect(self, kind: str, where: str) -> Token:
        if self.current.kind == kind:
            return self.advance()
        found = "end of file" if self.current.kind == "eof" else f"`{self.current.text}`"
        want = kind if kind in ("name", "int") else f"`{kind}`"
        if kind in (";", ")", "}") and self.pos > 0:
            # Point just after the previous token: that's where the fix goes.
            prev = self.tokens[self.pos - 1].span
            self.fail(f"expected {want} {where}, found {found}",
                      Span(prev.line, prev.col + prev.length))
        self.fail(f"expected {want} {where}, found {found}", self.current.span)

    def synchronize(self):
        """Skip to a place where a new statement plausibly starts."""
        depth = 0
        while self.current.kind != "eof":
            kind = self.current.kind
            if depth == 0 and kind in ("}", "fun", "let", "var", "if", "while",
                                       "each", "give", "show"):
                return
            self.advance()
            if kind == "{":
                depth += 1
            elif kind == "}":
                depth -= 1
            elif kind == ";" and depth == 0:
                return

    # ---- statements: one method per grammar rule ----
    def program(self) -> Program:
        functions, body = [], []
        while self.current.kind != "eof":
            before = self.pos
            try:
                if self.current.kind == "fun":
                    functions.append(self.function())
                else:
                    body.append(self.statement())
            except ParseFailure:
                self.synchronize()
                if self.pos == before or self.current.kind == "}":
                    self.advance()        # always make progress
        if self.problems:
            raise CompileError(self.problems)
        return Program(functions, body)

    def type_name(self) -> str:
        token = self.expect("name", "naming a type")
        if token.text not in TYPES:
            self.fail(f"unknown type `{token.text}`", token.span,
                      "the types are int, float and bool")
        return token.text

    def function(self) -> Function:
        self.expect("fun", "")
        name = self.expect("name", "after `fun`")
        self.expect("(", "after the function name")
        params = []
        while self.current.kind != ")":
            param = self.expect("name", "as a parameter")
            self.expect(":", "after the parameter name")
            params.append(Param(param.span, param.text, self.type_name()))
            if not self.accept(","):
                break
        self.expect(")", "after the parameters")
        result = self.type_name() if self.accept("->") else "none"
        return Function(name.span, name.text, params, result, self.block())

    def block(self) -> list:
        self.expect("{", "to open a block")
        body = []
        while self.current.kind not in ("}", "eof"):
            before = self.pos
            try:
                body.append(self.statement())
            except ParseFailure:
                self.synchronize()
                if self.pos == before:
                    self.advance()        # always make progress
        self.expect("}", "to close the block")
        return body

    def statement(self):
        token = self.current
        if token.kind in ("let", "var"):
            self.advance()
            name = self.expect("name", f"after `{token.kind}`")
            self.expect("=", "after the variable name")
            value = self.expression()
            self.expect(";", "after the value")
            return Declare(name.span, name.text, value, token.kind == "var")
        if token.kind == "if":
            return self.if_statement()
        if token.kind == "while":
            self.advance()
            cond = self.expression()
            return While(token.span, cond, self.block())
        if token.kind == "each":
            self.advance()
            name = self.expect("name", "after `each`")
            self.expect("in", "after the loop variable")
            start = self.expression()
            self.expect("..", "between the loop bounds")
            stop = self.expression()
            return Each(name.span, name.text, start, stop, self.block())
        if token.kind == "give":
            self.advance()
            value = None if self.current.kind == ";" else self.expression()
            self.expect(";", "after `give`")
            return Give(token.span, value)
        if token.kind == "show":
            self.advance()
            parts = [self.show_part()]
            while self.accept(","):
                parts.append(self.show_part())
            self.expect(";", "after `show`")
            return Show(token.span, parts)
        if token.kind == "fun":
            self.fail("functions can't be nested", token.span)
        if token.kind == "name" and self.tokens[self.pos + 1].kind == "=":
            self.advance()
            self.advance()
            value = self.expression()
            self.expect(";", "after the value")
            return Assign(token.span, token.text, value)
        expr = self.expression()
        self.expect(";", "after the expression")
        return ExprStmt(token.span, expr)

    def if_statement(self) -> If:
        token = self.expect("if", "")
        cond = self.expression()
        then = self.block()
        other = []
        if self.accept("else"):
            other = [self.if_statement()] if self.current.kind == "if" else self.block()
        return If(token.span, cond, then, other)

    def show_part(self):
        if self.current.kind == "string":
            return self.advance().text[1:-1]
        return self.expression()

    # ---- expressions: Pratt parsing ----
    def expression(self, min_power: int = 0):
        left = self.prefix()
        while self.current.kind in INFIX:
            token = self.current
            left_power, right_power = INFIX[token.kind]
            if left_power < min_power:
                break                     # someone further out binds tighter
            self.advance()
            left = self.infix(token, left, right_power)
            if token.kind in COMPARISONS and self.current.kind in COMPARISONS:
                self.fail("comparisons can't be chained", self.current.span,
                          "write `a < b and b < c`")
        return left

    def prefix(self):
        token = self.advance()
        if token.kind == "int":
            value = int(token.text)
            if value > INT_MAX:
                self.fail("integer literal doesn't fit in 64 bits", token.span)
            return Literal(token.span, value)
        if token.kind == "float":
            return Literal(token.span, float(token.text))
        if token.kind in ("true", "false"):
            return Literal(token.span, token.kind == "true")
        if token.kind == "name":
            if self.current.kind == "(":
                return Call(token.span, token.text, self.arguments())
            return Name(token.span, token.text)
        if token.kind == "(":
            inner = self.expression()
            self.expect(")", "to close the parenthesis")
            return inner
        if token.kind in PREFIX:
            return Unary(token.span, token.kind, self.expression(PREFIX[token.kind]))
        if token.kind == "when":
            cond = self.expression()
            self.expect("then", "after the condition")
            then = self.expression()
            self.expect("else", "in a `when` expression")
            return When(token.span, cond, then, self.expression())
        if token.kind != "eof":
            self.pos -= 1                 # leave it for synchronize() to look at
        found = "end of file" if token.kind == "eof" else f"`{token.text}`"
        self.fail(f"expected an expression, found {found}", token.span)

    def infix(self, token: Token, left, right_power: int):
        if token.kind == "as":
            return Cast(token.span, left, self.type_name())
        if token.kind == "|>":            # sugar: x |> f(y) means f(x, y)
            name = self.expect("name", "after `|>`")
            args = self.arguments() if self.current.kind == "(" else []
            return Call(name.span, name.text, [left] + args)
        right = self.expression(right_power)
        node = Logic if token.kind in ("and", "or") else Binary
        return node(token.span, token.kind, left, right)

    def arguments(self) -> list:
        self.expect("(", "")
        args = []
        while self.current.kind != ")":
            args.append(self.expression())
            if not self.accept(","):
                break
        self.expect(")", "after the arguments")
        return args


def parse(tokens: list[Token]) -> Program:
    return Parser(tokens).program()
