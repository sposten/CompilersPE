"""Generate random, well-typed Tansy programs that always finish.

Run it directly for a longer session:  python tests/fuzz.py 500 [first_seed]
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

INTS = ["0", "1", "2", "3", "7", "10", "64", "255", "4294967296", "9223372036854775807",
        "(-1)", "(-2)", "(-7)", "(-9223372036854775807 - 1)"]
FLOATS = ["0.0", "1.0", "0.5", "3.25", "0.1", "0.10000000000001", "1.0e10", "1.0e300",
          "(-1.0)", "(-0.0)"]


class Generator:
    def __init__(self, seed: int):
        self.r = random.Random(seed)
        self.functions: list[tuple] = []      # (name, param types, result type)
        self.count = 0

    def fresh(self) -> str:
        self.count += 1
        return f"v{self.count}"

    def expr(self, want: str, scope: list, depth: int) -> str:
        r = self.r
        names = [n for n, t, _ in scope if t == want]
        if depth <= 0 or r.random() < 0.15:
            if names and r.random() < 0.75:
                return r.choice(names)
            return {"int": r.choice(INTS), "float": r.choice(FLOATS),
                    "bool": r.choice(["true", "false"])}[want]
        sub = lambda t: self.expr(t, scope, depth - 1)
        choice = r.random()
        if choice < 0.10:
            return f"(when {sub('bool')} then {sub(want)} else {sub(want)})"
        calls = [f for f in self.functions if f[2] == want]
        if calls and choice < 0.22:
            name, params, _ = r.choice(calls)
            return f"{name}({', '.join(sub(p) for p in params)})"
        if want == "bool":
            if choice < 0.45:
                return f"({sub('bool')} {r.choice(['and', 'or', '==', '!='])} {sub('bool')})"
            if choice < 0.55:
                return f"(not {sub('bool')})"
            t = r.choice(["int", "float"])
            return f"({sub(t)} {r.choice(['==', '!=', '<', '<=', '>', '>='])} {sub(t)})"
        if choice < 0.30:
            return f"(-{sub(want)})"
        if choice < 0.40:
            return f"({sub('float' if want == 'int' else 'int')} as {want})"
        if want == "int" and choice < 0.46:
            return f"({sub('int')} ** {r.randint(0, 5)})"
        if choice < 0.60:
            # Near-duplicates, like (a - b) next to (b - a), to tempt the optimizer
            # into merging two things that aren't the same.
            pool = [self.expr(want, scope, 0), self.expr(want, scope, 0)]
            pool += ["0.1", "0.10000000000001"] if want == "float" else []
            op = r.choice("+-*")
            a, b, c, d = (r.choice(pool) for _ in range(4))
            if r.random() < 0.5:
                c, d = b, a
            return f"(({a} {op} {b}) {r.choice('+-*')} ({c} {op} {d}))"
        op = r.choice(["+", "-", "*", "+", "-", "*", "/", "%"])
        right = sub(want)
        if want == "int" and op in "/%" and r.random() < 0.95:
            # An odd number is never 0, so most programs get past their divisions.
            right = f"({right} * 2 + 1)" if r.random() < 0.6 else r.choice(INTS[1:])
        return f"({sub(want)} {op} {right})"

    def statements(self, scope: list, depth: int, pad: str, n: int) -> list:
        r, out = self.r, []
        scope = list(scope)
        for _ in range(n):
            t = r.choice(["int", "int", "float", "bool"])
            kind = r.random()
            mutable = [(n_, t_) for n_, t_, m in scope if m]
            if kind < 0.35:
                name, is_var = self.fresh(), r.random() < 0.6
                out.append(f"{pad}{'var' if is_var else 'let'} {name} = {self.expr(t, scope, 3)};")
                scope.append((name, t, is_var))
            elif kind < 0.60 and mutable:
                name, t = r.choice(mutable)
                out.append(f"{pad}{name} = {self.expr(t, scope, 3)};")
            elif kind < 0.75 and depth > 0:
                out.append(f"{pad}if {self.expr('bool', scope, 2)} {{")
                out += self.statements(scope, depth - 1, pad + "    ", r.randint(1, 3))
                if r.random() < 0.5:
                    out.append(f"{pad}}} else {{")
                    out += self.statements(scope, depth - 1, pad + "    ", r.randint(1, 3))
                out.append(f"{pad}}}")
            elif kind < 0.85 and depth > 0:
                name = self.fresh()
                out.append(f"{pad}each {name} in {r.randint(-2, 1)}..{r.randint(0, 5)} {{")
                out += self.statements(scope + [(name, "int", False)], depth - 1,
                                       pad + "    ", r.randint(1, 3))
                out.append(f"{pad}}}")
            else:
                out.append(f"{pad}show {self.expr(t, scope, 3)};")
        return out

    def program(self) -> str:
        r, out = self.r, []
        for i in range(r.randint(1, 3)):
            params = [(self.fresh(), r.choice(["int", "float", "bool"]), False)
                      for _ in range(r.randint(0, 3))]
            result = r.choice(["int", "float", "bool"])
            out.append(f"fun f{i}({', '.join(f'{n}: {t}' for n, t, _ in params)}) -> {result} {{")
            out += self.statements(params, 2, "    ", r.randint(1, 4))
            out.append(f"    give {self.expr(result, params, 3)};\n}}")
            self.functions.append((f"f{i}", [t for _, t, _ in params], result))
        out += self.statements([], 2, "", r.randint(4, 9))
        return "\n".join(out) + "\n"


def generate(seed: int) -> str:
    return Generator(seed).program()


if __name__ == "__main__":
    from harness import compare_all
    total = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    traps = 0
    for seed in range(first, first + total):
        source = generate(seed)
        problem, (_, status, _) = compare_all(source)
        traps += status != 0
        if problem:
            print(f"seed {seed}: MISMATCH\n{problem}\n--- program ---\n{source}")
            sys.exit(1)
    print(f"{total} programs, 0 mismatches ({traps} ended in a runtime error, identically)")
