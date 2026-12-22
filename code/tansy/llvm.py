"""IR in, textual LLVM IR out. clang takes it from there."""
from __future__ import annotations

import struct

from .ir import Const, Instr, IRFunction

LL_TYPE = {"int": "i64", "float": "double", "bool": "i1", "none": "void"}
ARITH = {
    "int": {"+": "add", "-": "sub", "*": "mul"},
    "float": {"+": "fadd", "-": "fsub", "*": "fmul", "/": "fdiv", "%": "frem"},
}
COMPARE = {
    "int": {"==": "icmp eq", "!=": "icmp ne", "<": "icmp slt",
            "<=": "icmp sle", ">": "icmp sgt", ">=": "icmp sge"},
    "float": {"==": "fcmp oeq", "!=": "fcmp une", "<": "fcmp olt",
              "<=": "fcmp ole", ">": "fcmp ogt", ">=": "fcmp oge"},
}
COMPARE["bool"] = COMPARE["int"]

RUNTIME = """\
declare void @tansy_show_int(i64)
declare void @tansy_show_float(double)
declare void @tansy_show_bool(i1 zeroext)
declare void @tansy_show_text(ptr)
declare i64 @tansy_pow(i64, i64)
declare void @tansy_div_zero() noreturn
declare i64 @llvm.fptosi.sat.i64.f64(double)
"""


def value(operand) -> str:
    if not isinstance(operand, Const):
        return f"%t{operand.number}"
    if operand.type == "bool":
        return "true" if operand.value else "false"
    if operand.type == "float":           # exact bits, so nothing is lost in text
        return "0x" + struct.pack(">d", operand.value).hex().upper()
    return str(operand.value)


def typed(operand) -> str:
    return f"{LL_TYPE[operand.type]} {value(operand)}"


class Emitter:
    def __init__(self):
        self.lines: list[str] = []
        self.strings: dict[str, str] = {}
        self.extra = 0

    def text(self, s: str) -> str:
        """Pool string constants; return the global's name."""
        if s not in self.strings:
            self.strings[s] = f"@.str{len(self.strings)}"
        return self.strings[s]

    def fresh(self, hint: str) -> str:
        self.extra += 1
        return f"{hint}{self.extra}"

    def line(self, s: str):
        self.lines.append("  " + s)

    def function(self, fn: IRFunction):
        is_top = fn.name == "(top)"
        params = ", ".join(f"{LL_TYPE[t]} %in.{n}" for n, t in fn.params)
        head = "i32 @main" if is_top else f"{LL_TYPE[fn.result]} @t_{fn.name}"
        self.lines.append(f"define {head}({params}) {{")
        for index, block in enumerate(fn.blocks):
            self.lines.append(f"{block.label}:")
            if index == 0:                # every slot becomes one stack cell; the "v."
                                          # keeps user names away from our own %t1, %ok1...
                for name, type_ in fn.slots.items():
                    self.line(f"%v.{name} = alloca {LL_TYPE[type_]}")
                for name, type_ in fn.params:
                    self.line(f"store {LL_TYPE[type_]} %in.{name}, ptr %v.{name}")
            for instr in block.instrs:
                if instr.op == "ret" and is_top:
                    self.line("ret i32 0")
                else:
                    self.instruction(instr)
                if instr.op in ("br", "cbr", "ret"):
                    break                 # LLVM allows one terminator per block
        self.lines += ["}", ""]

    def instruction(self, i: Instr):
        dst = f"%t{i.dst.number}" if i.dst else ""
        if i.op == "load":
            self.line(f"{dst} = load {LL_TYPE[i.dst.type]}, ptr %v.{i.name}")
        elif i.op == "store":
            self.line(f"store {typed(i.args[0])}, ptr %v.{i.name}")
        elif i.op == "br":
            self.line(f"br label %{i.labels[0]}")
        elif i.op == "cbr":
            self.line(f"br {typed(i.args[0])}, label %{i.labels[0]}, label %{i.labels[1]}")
        elif i.op == "ret":
            self.line("ret " + (typed(i.args[0]) if i.args else "void"))
        elif i.op == "call":
            result = LL_TYPE[i.dst.type] if i.dst else "void"
            call = f"call {result} @t_{i.name}({', '.join(map(typed, i.args))})"
            self.line(f"{dst} = {call}" if i.dst else call)
        elif i.op == "show":
            self.show(i)
        elif i.op == "neg":
            a = i.args[0]
            self.line(f"{dst} = fneg {typed(a)}" if a.type == "float"
                      else f"{dst} = sub i64 0, {value(a)}")
        elif i.op == "not":
            self.line(f"{dst} = xor {typed(i.args[0])}, true")
        elif i.op == "cast":
            a = i.args[0]
            self.line(f"{dst} = sitofp {typed(a)} to double" if i.name == "float"
                      else f"{dst} = call i64 @llvm.fptosi.sat.i64.f64({typed(a)})")
        elif i.op == "**":
            self.line(f"{dst} = call i64 @tansy_pow({', '.join(map(typed, i.args))})")
        else:
            self.binary(dst, i)

    def binary(self, dst: str, i: Instr):
        a, b = i.args
        if i.op in COMPARE["int"]:
            self.line(f"{dst} = {COMPARE[a.type][i.op]} {typed(a)}, {value(b)}")
        elif i.op in ARITH[a.type]:
            self.line(f"{dst} = {ARITH[a.type][i.op]} {typed(a)}, {value(b)}")
        else:
            self.int_division(dst, "sdiv" if i.op == "/" else "srem", a, b)

    def int_division(self, dst: str, op: str, a, b):
        """In LLVM, x / 0 and INT_MIN / -1 are undefined behavior. In Tansy they aren't."""
        if isinstance(b, Const) and b.value not in (0, -1):
            self.line(f"{dst} = {op} {typed(a)}, {value(b)}")
            return
        n = self.fresh("")
        self.line(f"%zero{n} = icmp eq {typed(b)}, 0")
        self.line(f"br i1 %zero{n}, label %trap{n}, label %ok{n}")
        self.lines.append(f"trap{n}:")
        self.line("call void @tansy_div_zero()")
        self.line("unreachable")
        self.lines.append(f"ok{n}:")
        self.line(f"%minus{n} = icmp eq {typed(b)}, -1")
        self.line(f"%safe{n} = select i1 %minus{n}, i64 1, {typed(b)}")
        self.line(f"%raw{n} = {op} {typed(a)}, %safe{n}")
        # Dividing by -1 is negation, which wraps; the remainder is always 0.
        special = f"%neg{n}" if op == "sdiv" else "0"
        if op == "sdiv":
            self.line(f"%neg{n} = sub i64 0, {value(a)}")
        self.line(f"{dst} = select i1 %minus{n}, i64 {special}, i64 %raw{n}")

    def show(self, i: Instr):
        values = iter(i.args)
        for index, part in enumerate(i.parts):
            if index:
                self.line(f"call void @tansy_show_text(ptr {self.text(' ')})")
            if part is None:
                a = next(values)
                self.line(f"call void @tansy_show_{a.type}({typed(a)})")
            else:
                self.line(f"call void @tansy_show_text(ptr {self.text(part)})")
        self.line(f"call void @tansy_show_text(ptr {self.text(chr(10))})")


def emit(functions: list[IRFunction]) -> str:
    emitter = Emitter()
    for fn in functions:
        emitter.function(fn)
    strings = []
    for s, name in emitter.strings.items():
        data = s.encode("utf-8") + b"\0"
        body = "".join(chr(b) if 32 <= b < 127 and b not in (34, 92) else f"\\{b:02X}"
                       for b in data)
        strings.append(f'{name} = private unnamed_addr constant [{len(data)} x i8] c"{body}"')
    return "\n".join([RUNTIME] + strings + [""] + emitter.lines)
