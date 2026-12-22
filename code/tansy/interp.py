"""A tree-walking interpreter: visit a node, do what it says."""
from __future__ import annotations

import sys

from . import semantics
from .diagnostics import RuntimeTrap
from .syntax import Program

MAX_DEPTH = 5000


class GiveSignal(Exception):
    """Carries a `give` value out through any number of nested blocks."""

    def __init__(self, value):
        self.value = value


class Interpreter:
    def __init__(self, program: Program, out=None):
        self.program = program
        self.functions = {f.name: f for f in program.functions}
        self.out = out if out is not None else sys.stdout
        self.scopes: list[dict] = []
        self.depth = 0

    def run(self):
        try:
            self.block(self.program.body)
        except GiveSignal:
            pass                          # a top-level `give;` ends the program

    # ---- environment ----
    def find(self, name: str) -> dict:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope
        raise AssertionError(f"checker let `{name}` through")

    def block(self, body: list, scope=None):
        self.scopes.append({} if scope is None else scope)
        try:
            for node in body:
                getattr(self, "exec_" + type(node).__name__.lower())(node)
        finally:
            self.scopes.pop()

    # ---- statements ----
    def exec_declare(self, node):
        self.scopes[-1][node.name] = self.eval(node.value)

    def exec_assign(self, node):
        value = self.eval(node.value)
        self.find(node.name)[node.name] = value

    def exec_if(self, node):
        self.block(node.then if self.eval(node.cond) else node.other)

    def exec_while(self, node):
        while self.eval(node.cond):
            self.block(node.body)

    def exec_each(self, node):
        start, stop = self.eval(node.start), self.eval(node.stop)
        for i in range(start, stop):
            self.block(node.body, {node.name: i})

    def exec_give(self, node):
        raise GiveSignal(self.eval(node.value) if node.value else None)

    def exec_show(self, node):
        parts = [p if isinstance(p, str) else semantics.format_value(self.eval(p))
                 for p in node.parts]
        self.out.write(" ".join(parts) + "\n")

    def exec_exprstmt(self, node):
        self.eval(node.expr)

    # ---- expressions ----
    def eval(self, node):
        return getattr(self, "eval_" + type(node).__name__.lower())(node)

    def eval_literal(self, node):
        return node.value

    def eval_name(self, node):
        return self.find(node.name)[node.name]

    def eval_unary(self, node):
        return semantics.unary(node.op, node.operand.type, self.eval(node.operand))

    def eval_binary(self, node):
        left = self.eval(node.left)
        right = self.eval(node.right)
        return semantics.binary(node.op, node.left.type, left, right)

    def eval_logic(self, node):
        left = self.eval(node.left)
        if node.op == "and":
            return self.eval(node.right) if left else False
        return True if left else self.eval(node.right)

    def eval_cast(self, node):
        return semantics.cast(self.eval(node.operand), node.operand.type, node.target)

    def eval_when(self, node):
        return self.eval(node.then if self.eval(node.cond) else node.other)

    def eval_call(self, node):
        function = self.functions[node.name]
        args = [self.eval(a) for a in node.args]
        if self.depth >= MAX_DEPTH:
            raise RuntimeTrap("call stack too deep")
        # A call gets a fresh stack of scopes: it can't see its caller's names.
        saved, self.scopes = self.scopes, []
        self.depth += 1
        try:
            self.block(function.body, {p.name: v for p, v in zip(function.params, args)})
        except GiveSignal as signal:
            return signal.value
        finally:
            self.depth -= 1
            self.scopes = saved
        return None
