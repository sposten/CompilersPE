"""Hindley-Milner type inference for a tiny functional language.

    python theory/infer.py
Terms: "x", 3, True, ("fn", x, body), ("call", f, arg), ("let", x, value, body).
Types: a string is a constructor ("int"), an int is an unknown, a tuple is ("->", a, b).
"""
from __future__ import annotations


class Inference:
    def __init__(self):
        self.bound: dict = {}             # what we've learned about each unknown
        self.count = 0

    def fresh(self) -> int:
        self.count += 1
        return self.count

    def resolve(self, t):
        while isinstance(t, int) and t in self.bound:
            t = self.bound[t]
        return ("->", self.resolve(t[1]), self.resolve(t[2])) if isinstance(t, tuple) else t

    def unify(self, a, b):
        """Make two types equal by filling in unknowns, or fail."""
        a, b = self.resolve(a), self.resolve(b)
        if a == b:
            return
        if isinstance(a, int):
            if a in unknowns(b):
                raise TypeError(f"infinite type: {show(a)} = {show(b)}")
            self.bound[a] = b
        elif isinstance(b, int):
            self.unify(b, a)
        elif isinstance(a, tuple) and isinstance(b, tuple):
            self.unify(a[1], b[1])
            self.unify(a[2], b[2])
        else:
            raise TypeError(f"can't match {show(a)} with {show(b)}")

    def infer(self, term, env: dict):
        """env maps a name to (type, set of its generic unknowns)."""
        if isinstance(term, bool):
            return "bool"
        if isinstance(term, int):
            return "int"
        if isinstance(term, str):
            type_, generic = env[term]
            return self.copy(type_, {g: self.fresh() for g in generic})
        if term[0] == "fn":
            _, name, body = term
            param = self.fresh()
            result = self.infer(body, {**env, name: (param, set())})
            return ("->", param, result)
        if term[0] == "call":
            _, function, arg = term
            f, a, result = self.infer(function, env), self.infer(arg, env), self.fresh()
            self.unify(f, ("->", a, result))
            return result
        _, name, value, body = term       # let: the one place types become generic
        type_ = self.resolve(self.infer(value, env))
        in_env = set().union(*(unknowns(self.resolve(t)) - g for t, g in env.values()))
        return self.infer(body, {**env, name: (type_, unknowns(type_) - in_env)})

    def copy(self, t, mapping: dict):
        t = self.resolve(t)
        if isinstance(t, tuple):
            return ("->", self.copy(t[1], mapping), self.copy(t[2], mapping))
        return mapping.get(t, t)


def unknowns(t) -> set:
    if isinstance(t, tuple):
        return unknowns(t[1]) | unknowns(t[2])
    return {t} if isinstance(t, int) else set()


def show(t, names=None) -> str:
    names = {} if names is None else names
    if isinstance(t, tuple):
        left = show(t[1], names)
        return f"{'(' + left + ')' if isinstance(t[1], tuple) else left} -> {show(t[2], names)}"
    if isinstance(t, int):
        return names.setdefault(t, chr(ord("a") + len(names)))
    return t


BUILTINS = {
    "add": (("->", "int", ("->", "int", "int")), set()),
    "is_zero": (("->", "int", "bool"), set()),
}


def type_of(term) -> str:
    inference = Inference()
    try:
        return show(inference.resolve(inference.infer(term, BUILTINS)))
    except TypeError as error:
        return f"type error: {error}"


IDENTITY = ("fn", "x", "x")
EXAMPLES = [
    ("fn x. add x 1", ("fn", "x", ("call", ("call", "add", "x"), 1))),
    ("fn x. x", IDENTITY),
    ("fn f. fn g. fn x. f (g x)",
     ("fn", "f", ("fn", "g", ("fn", "x", ("call", "f", ("call", "g", "x")))))),
    ("let id = fn x. x in is_zero (id (id 3))",
     ("let", "id", IDENTITY, ("call", "is_zero", ("call", "id", ("call", "id", 3))))),
    ("let id = fn x. x in (id is_zero) (id 3)",
     ("let", "id", IDENTITY, ("call", ("call", "id", "is_zero"), ("call", "id", 3)))),
    ("add true 1", ("call", ("call", "add", True), 1)),
    ("fn x. x x", ("fn", "x", ("call", "x", "x"))),
]

if __name__ == "__main__":
    for text, term in EXAMPLES:
        print(f"{text:<42}: {type_of(term)}")
