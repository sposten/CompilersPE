"""Optimization passes. Each takes an IRFunction and reports whether it changed it."""
from __future__ import annotations

from . import semantics
from .diagnostics import RuntimeTrap
from .ir import Const, Instr, IRFunction, Temp

COMMUTATIVE = {"+", "*", "==", "!="}
MAY_TRAP = {"/", "%", "**"}
EFFECTS = {"store", "call", "show", "br", "cbr", "ret"}


def fold(instr: Instr):
    """Return a simpler operand for this instruction, or None."""
    op, args = instr.op, instr.args
    if op in EFFECTS or op == "load":
        return None
    if all(isinstance(a, Const) for a in args):
        values = [a.value for a in args]
        try:
            if op == "cast":
                result = semantics.cast(values[0], args[0].type, instr.name)
            elif len(args) == 1:
                result = semantics.unary("-" if op == "neg" else "not", args[0].type, *values)
            else:
                result = semantics.binary(op, args[0].type, *values)
        except RuntimeTrap:
            return None                   # leave 1/0 alone: it must fail at run time
        return Const(result, instr.dst.type)
    if len(args) == 2 and instr.dst.type == "int":
        a, b = args                       # integers only: x * 0.0 isn't always 0.0
        zero, one = Const(0, "int"), Const(1, "int")
        if (op in ("+", "-") and b == zero) or (op in ("*", "/") and b == one):
            return a
        if (op == "+" and a == zero) or (op == "*" and a == one):
            return b
        if (op == "*" and zero in args) or (op == "-" and a == b):
            return zero
    return None


def local_values(fn: IRFunction) -> bool:
    """Constant folding, copy propagation and common subexpressions, per block."""
    changed = False
    replace: dict = {}                    # temp -> the operand that stands in for it
    for block in fn.blocks:
        slots: dict = {}                  # slot -> the value it's known to hold
        seen: dict = {}                   # expression -> the temp that computed it
        kept = []
        for instr in block.instrs:
            new_args = [replace.get(a, a) for a in instr.args]
            changed |= new_args != instr.args
            instr.args = new_args
            if instr.op == "store":
                slots[instr.name] = instr.args[0]
            elif instr.op == "load":
                if instr.name in slots:
                    replace[instr.dst] = slots[instr.name]
                    changed = True
                    continue
                slots[instr.name] = instr.dst
            elif instr.op not in EFFECTS:
                simpler = fold(instr)
                args = instr.args
                if instr.op in COMMUTATIVE:
                    args = sorted(args, key=str)
                key = (instr.op, instr.name, tuple((type(a), str(a), a.type) for a in args))
                simpler = simpler if simpler is not None else seen.get(key)
                if simpler is not None:
                    replace[instr.dst] = simpler
                    changed = True
                    continue
                seen[key] = instr.dst
            kept.append(instr)
        block.instrs = kept
    return changed


def simplify_cfg(fn: IRFunction) -> bool:
    """Settle known branches, drop unreachable blocks, merge straight lines."""
    changed = False
    for block in fn.blocks:
        # Anything after the first terminator can never run.
        for i, instr in enumerate(block.instrs):
            if instr.op in ("br", "cbr", "ret"):
                changed |= i + 1 < len(block.instrs)
                block.instrs = block.instrs[:i + 1]
                break
        last = block.instrs[-1]
        if last.op == "cbr" and isinstance(last.args[0], Const):
            target = last.labels[0 if last.args[0].value else 1]
            block.instrs[-1] = Instr("br", labels=(target,))
            changed = True

    by_label = {b.label: b for b in fn.blocks}
    reachable, work = set(), [fn.blocks[0].label]
    while work:
        label = work.pop()
        if label not in reachable:
            reachable.add(label)
            work.extend(by_label[label].successors)
    if len(reachable) < len(fn.blocks):
        fn.blocks = [b for b in fn.blocks if b.label in reachable]
        changed = True

    # If A only goes to B, and B is only reached from A, they're one block.
    merged = True
    while merged:
        merged = False
        preds: dict = {b.label: 0 for b in fn.blocks}
        for b in fn.blocks:
            for s in b.successors:
                preds[s] += 1
        for a in fn.blocks:
            if a.instrs[-1].op != "br":
                continue
            b = by_label[a.successors[0]]
            if b is not a and b is not fn.blocks[0] and preds[b.label] == 1:
                a.instrs = a.instrs[:-1] + b.instrs
                fn.blocks.remove(b)
                merged = changed = True
                break
    return changed


def liveness(fn: IRFunction) -> dict:
    """For each block, the slots whose values may still be read after it ends."""
    use, defined = {}, {}
    for block in fn.blocks:
        use[block.label], defined[block.label] = set(), set()
        for instr in block.instrs:
            if instr.op == "load" and instr.name not in defined[block.label]:
                use[block.label].add(instr.name)
            elif instr.op == "store":
                defined[block.label].add(instr.name)
    live_in = {b.label: set() for b in fn.blocks}
    live_out = {b.label: set() for b in fn.blocks}
    changed = True
    while changed:                        # repeat until nothing moves: a fixed point
        changed = False
        for block in reversed(fn.blocks):
            label = block.label
            out = set().union(*(live_in[s] for s in block.successors))
            into = use[label] | (out - defined[label])
            if out != live_out[label] or into != live_in[label]:
                live_out[label], live_in[label] = out, into
                changed = True
    return live_out


def remove_dead(fn: IRFunction) -> bool:
    """Delete stores nobody will read and pure instructions nobody uses."""
    changed = False
    live_out = liveness(fn)
    used = {a for b in fn.blocks for i in b.instrs for a in i.args if isinstance(a, Temp)}
    for block in fn.blocks:
        live = set(live_out[block.label])
        kept = []
        for instr in reversed(block.instrs):
            if instr.op == "store":
                if instr.name not in live:
                    changed = True
                    continue
                live.discard(instr.name)
            elif instr.op not in EFFECTS and instr.op not in MAY_TRAP and instr.dst not in used:
                changed = True
                continue
            if instr.op == "load":
                live.add(instr.name)
            kept.append(instr)
        block.instrs = kept[::-1]
    return changed


PASSES = (simplify_cfg, local_values, remove_dead)


def optimize(functions: list[IRFunction]) -> list[IRFunction]:
    for fn in functions:
        while any([run(fn) for run in PASSES]):    # a list, so every pass runs
            pass
        still_used = {i.name for b in fn.blocks for i in b.instrs if i.op in ("load", "store")}
        params = {name for name, _ in fn.params}
        fn.slots = {n: t for n, t in fn.slots.items() if n in still_used or n in params}
    return functions


def count_instructions(functions: list[IRFunction]) -> int:
    return sum(len(b.instrs) for fn in functions for b in fn.blocks)
