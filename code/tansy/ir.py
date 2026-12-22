"""The intermediate representation: basic blocks of three-address instructions.

Temporaries (%1, %2, ...) are assigned exactly once. Named variables live in
slots that `load` and `store` touch, so `var` can change without breaking that.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Union

from .semantics import format_value
from .syntax import Program


@dataclass(frozen=True)
class Const:
    value: object
    type: str

    def __str__(self):
        # repr() keeps every bit of a float; the optimizer compares these strings.
        return repr(self.value) if self.type == "float" else format_value(self.value)


@dataclass(frozen=True)
class Temp:
    number: int
    type: str

    def __str__(self):
        return f"%{self.number}"


Operand = Union[Const, Temp]


@dataclass
class Instr:
    op: str                          # "+", "neg", "load", "call", "br", ...
    args: list = field(default_factory=list)
    dst: Optional[Temp] = None
    name: str = ""                   # variable, function, or cast target
    labels: tuple = ()               # branch targets
    parts: tuple = ()                # for show: a string, or None for "next arg"

    def __str__(self):
        a = [str(x) for x in self.args]
        if self.op == "store":
            return f"{self.name} = {a[0]}"
        if self.op == "br":
            return f"goto {self.labels[0]}"
        if self.op == "cbr":
            return f"if {a[0]} goto {self.labels[0]} else {self.labels[1]}"
        if self.op == "ret":
            return " ".join(["give"] + a)
        if self.op == "show":
            values = iter(a)
            return "show " + ", ".join(repr(p) if p is not None else next(values)
                                       for p in self.parts)
        if self.op == "load":
            body = self.name
        elif self.op == "call":
            body = f"call {self.name}({', '.join(a)})"
        elif self.op == "cast":
            body = f"{a[0]} as {self.name}"
        elif len(a) == 1:
            body = f"{self.op} {a[0]}"
        else:
            body = f"{a[0]} {self.op} {a[1]}"
        return f"{self.dst} = {body}" if self.dst else body


@dataclass
class Block:
    label: str
    instrs: list = field(default_factory=list)

    @property
    def successors(self) -> tuple:
        return self.instrs[-1].labels


@dataclass
class IRFunction:
    name: str
    params: list                     # (slot, type) pairs
    result: str
    blocks: list = field(default_factory=list)
    slots: dict = field(default_factory=dict)      # slot name -> type

    def __str__(self):
        params = ", ".join(f"{n}: {t}" for n, t in self.params)
        lines = [f"fun {self.name}({params}) -> {self.result}"]
        for block in self.blocks:
            lines.append(f"{block.label}:")
            lines += [f"    {i}" for i in block.instrs]
        return "\n".join(lines)


class Lowerer:
    """Turns one checked function into an IRFunction."""

    def __init__(self, name: str, params: list, result: str):
        self.fn = IRFunction(name, [], result)
        self.temps = 0
        self.labels = 0
        self.scopes = [{}]
        self.current = self.new_block("entry")
        for p in params:
            self.fn.params.append((self.new_slot(p.name, p.type), p.type))

    # ---- building blocks ----
    def new_label(self, hint: str) -> str:
        self.labels += 1
        return f"{hint}{self.labels}"

    def new_block(self, label: str) -> Block:
        block = Block(label)
        self.fn.blocks.append(block)
        return block

    def new_slot(self, name: str, type_: str) -> str:
        """Every declaration gets its own slot, so shadowing needs no more thought."""
        slot, n = name, 1
        while slot in self.fn.slots:
            n += 1
            slot = f"{name}.{n}"
        self.fn.slots[slot] = type_
        self.scopes[-1][name] = slot
        return slot

    def slot(self, name: str) -> str:
        return next(s[name] for s in reversed(self.scopes) if name in s)

    def emit(self, op: str, args=(), type_: str = "", **extra) -> Optional[Temp]:
        dst = None
        if type_ and type_ != "none":
            self.temps += 1
            dst = Temp(self.temps, type_)
        self.current.instrs.append(Instr(op, list(args), dst, **extra))
        return dst

    def load(self, slot: str) -> Temp:
        return self.emit("load", type_=self.fn.slots[slot], name=slot)

    def store(self, slot: str, value: Operand):
        self.emit("store", [value], name=slot)

    def jump(self, label: str):
        self.emit("br", labels=(label,))

    def branch(self, cond: Operand, yes: str, no: str):
        self.emit("cbr", [cond], labels=(yes, no))

    # ---- statements ----
    def body(self, statements: list):
        self.scopes.append({})
        for node in statements:
            getattr(self, "lower_" + type(node).__name__.lower())(node)
        self.scopes.pop()

    def finish(self) -> IRFunction:
        # Only reachable in "none" functions; the checker proved the others give.
        self.emit("ret", [] if self.fn.result == "none" else [zero(self.fn.result)])
        return self.fn

    def lower_declare(self, node):
        value = self.expr(node.value)
        self.store(self.new_slot(node.name, node.value.type), value)

    def lower_assign(self, node):
        self.store(self.slot(node.name), self.expr(node.value))

    def lower_if(self, node):
        then, other, done = (self.new_label(h) for h in ("then", "else", "done"))
        self.branch(self.expr(node.cond), then, other if node.other else done)
        self.current = self.new_block(then)
        self.body(node.then)
        self.jump(done)
        if node.other:
            self.current = self.new_block(other)
            self.body(node.other)
            self.jump(done)
        self.current = self.new_block(done)

    def lower_while(self, node):
        test, body, done = (self.new_label(h) for h in ("test", "body", "done"))
        self.jump(test)
        self.current = self.new_block(test)
        self.branch(self.expr(node.cond), body, done)
        self.current = self.new_block(body)
        self.body(node.body)
        self.jump(test)
        self.current = self.new_block(done)

    def lower_each(self, node):
        # each i in a..b { body }  becomes a while loop over a hidden counter.
        start, stop = self.expr(node.start), self.expr(node.stop)
        self.scopes.append({})
        counter = self.new_slot(node.name, "int")
        self.store(counter, start)
        test, body, done = (self.new_label(h) for h in ("test", "body", "done"))
        self.jump(test)
        self.current = self.new_block(test)
        self.branch(self.emit("<", [self.load(counter), stop], "bool"), body, done)
        self.current = self.new_block(body)
        self.body(node.body)
        self.store(counter, self.emit("+", [self.load(counter), Const(1, "int")], "int"))
        self.jump(test)
        self.scopes.pop()
        self.current = self.new_block(done)

    def lower_give(self, node):
        self.emit("ret", [self.expr(node.value)] if node.value else [])
        self.current = self.new_block(self.new_label("dead"))

    def lower_show(self, node):
        args = [self.expr(p) for p in node.parts if not isinstance(p, str)]
        parts = tuple(p if isinstance(p, str) else None for p in node.parts)
        self.emit("show", args, parts=parts)

    def lower_exprstmt(self, node):
        self.expr(node.expr)

    # ---- expressions: emit code, return where the answer is ----
    def expr(self, node) -> Operand:
        return getattr(self, "expr_" + type(node).__name__.lower())(node)

    def expr_literal(self, node):
        return Const(node.value, node.type)

    def expr_name(self, node):
        return self.load(self.slot(node.name))

    def expr_unary(self, node):
        op = "neg" if node.op == "-" else "not"
        return self.emit(op, [self.expr(node.operand)], node.type)

    def expr_binary(self, node):
        left = self.expr(node.left)
        right = self.expr(node.right)
        return self.emit(node.op, [left, right], node.type)

    def expr_cast(self, node):
        value = self.expr(node.operand)
        if node.operand.type == node.target:
            return value
        return self.emit("cast", [value], node.target, name=node.target)

    def expr_call(self, node):
        args = [self.expr(a) for a in node.args]
        return self.emit("call", args, node.type, name=node.name)

    def expr_logic(self, node):
        # a and b  ==>  when a then b else false      a or b  ==>  when a then true else b
        if node.op == "and":
            arms = (lambda: self.expr(node.right), lambda: Const(False, "bool"))
        else:
            arms = (lambda: Const(True, "bool"), lambda: self.expr(node.right))
        return self.choose(node.left, *arms, "bool")

    def expr_when(self, node):
        return self.choose(node.cond, lambda: self.expr(node.then),
                           lambda: self.expr(node.other), node.type)

    def choose(self, cond, then, other, type_: str) -> Temp:
        """Run exactly one arm and leave its value in a hidden slot."""
        self.scopes.append({})
        slot = self.new_slot("pick", type_)
        self.scopes.pop()
        yes, no, done = (self.new_label(h) for h in ("yes", "no", "done"))
        self.branch(self.expr(cond), yes, no)
        for label, arm in ((yes, then), (no, other)):
            self.current = self.new_block(label)
            self.store(slot, arm())
            self.jump(done)
        self.current = self.new_block(done)
        return self.load(slot)


def zero(type_: str) -> Const:
    return Const({"int": 0, "float": 0.0, "bool": False}[type_], type_)


def lower(program: Program) -> list[IRFunction]:
    functions = []
    for f in program.functions:
        lowerer = Lowerer(f.name, f.params, f.result)
        lowerer.body(f.body)
        functions.append(lowerer.finish())
    top = Lowerer("(top)", [], "none")
    top.body(program.body)
    functions.append(top.finish())
    return functions
