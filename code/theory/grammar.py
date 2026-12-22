"""FIRST, FOLLOW, LL(1) tables, and SLR / LALR / LR(1) tables for small grammars.

    python theory/grammar.py            # prints the guide's worked examples
"""
from __future__ import annotations

EPS, END = "eps", "$"


class Grammar:
    def __init__(self, text: str):
        """One rule per line: `A -> x B y | eps`. The first rule is the start."""
        self.rules: list[tuple] = []
        for line in text.strip().splitlines():
            head, _, bodies = line.partition("->")
            for body in bodies.split(" | "):
                symbols = tuple(s for s in body.split() if s != EPS)
                self.rules.append((head.strip(), symbols))
        self.start = self.rules[0][0]
        self.nonterminals = list(dict.fromkeys(h for h, _ in self.rules))
        self.terminals = list(dict.fromkeys(
            s for _, b in self.rules for s in b if s not in self.nonterminals))
        self.first, self.first_rounds = self._first()
        self.follow, self.follow_rounds = self._follow()

    def first_of(self, symbols, first=None) -> set:
        """FIRST of a whole sequence of symbols."""
        first = first or self.first
        out = set()
        for s in symbols:
            f = first[s] if s in self.nonterminals else {s}
            out |= f - {EPS}
            if EPS not in f:
                return out
        return out | {EPS}

    def _first(self):
        first = {n: set() for n in self.nonterminals}
        rounds = []
        while True:
            before = {n: set(s) for n, s in first.items()}
            for head, body in self.rules:
                first[head] |= self.first_of(body, first)
            if first == before:
                return first, rounds
            rounds.append({n: set(s) for n, s in first.items()})

    def _follow(self):
        follow = {n: set() for n in self.nonterminals}
        follow[self.start].add(END)
        rounds = []
        while True:
            before = {n: set(s) for n, s in follow.items()}
            for head, body in self.rules:
                for i, s in enumerate(body):
                    if s in self.nonterminals:
                        rest = self.first_of(body[i + 1:])
                        follow[s] |= rest - {EPS}
                        if EPS in rest:
                            follow[s] |= follow[head]
            if follow == before:
                return follow, rounds
            rounds.append({n: set(s) for n, s in follow.items()})

    def ll1(self) -> dict:
        """(nonterminal, lookahead) -> list of rule numbers; more than one is a conflict."""
        table: dict = {}
        for number, (head, body) in enumerate(self.rules):
            starts = self.first_of(body)
            for t in (starts - {EPS}) | (self.follow[head] if EPS in starts else set()):
                table.setdefault((head, t), []).append(number)
        return table


def ll1_parse(g: Grammar, tokens: list) -> list:
    """Table-driven top-down parse. Returns the rule numbers used, in order."""
    table, stack, used, tokens = g.ll1(), [END, g.start], [], tokens + [END]
    i = 0
    while stack:
        top = stack.pop()
        if top in g.nonterminals:
            rule = table.get((top, tokens[i]))
            if rule is None:
                raise SyntaxError(f"unexpected {tokens[i]} while parsing {top}")
            used.append(rule[0])
            stack.extend(reversed(g.rules[rule[0]][1]))
        elif top == tokens[i]:
            i += 1
        else:
            raise SyntaxError(f"expected {top}, found {tokens[i]}")
    return used


class LR:
    """kind is "slr", "lalr" or "lr1". Items are (rule, dot, lookahead or None)."""

    def __init__(self, g: Grammar, kind: str = "slr"):
        self.kind = kind
        # Rule 0 is the extra rule  S' -> start  that marks "all done".
        self.rules = [(g.start + "'", (g.start,))] + g.rules
        self.g = g
        self.states: list[frozenset] = []
        self.goto: dict = {}
        self.build_states()
        self.actions: dict = {}
        self.build_actions()
        self.conflicts = {k: v for k, v in self.actions.items() if len(v) > 1}

    def closure(self, items) -> frozenset:
        found, work = set(items), list(items)
        while work:
            rule, dot, look = work.pop()
            body = self.rules[rule][1]
            if dot == len(body) or body[dot] not in self.g.nonterminals:
                continue
            looks = {None}
            if look is not None:
                looks = self.g.first_of(body[dot + 1:]) - {EPS}
                if EPS in self.g.first_of(body[dot + 1:]):
                    looks.add(look)
            for number, (head, _) in enumerate(self.rules):
                if head == body[dot]:
                    for new in looks:
                        item = (number, 0, new)
                        if item not in found:
                            found.add(item)
                            work.append(item)
        return frozenset(found)

    def build_states(self):
        look = None if self.kind == "slr" else END
        self.states = [self.closure({(0, 0, look)})]
        i = 0
        while i < len(self.states):
            state = self.states[i]
            symbols = dict.fromkeys(self.rules[r][1][d] for r, d, _ in sorted(state, key=str)
                                    if d < len(self.rules[r][1]))
            for symbol in symbols:
                target = self.closure({(r, d + 1, a) for r, d, a in state
                                       if self.rules[r][1][d:d + 1] == (symbol,)})
                if target not in self.states:
                    self.states.append(target)
                self.goto[i, symbol] = self.states.index(target)
            i += 1
        if self.kind == "lalr":
            self.merge()

    def merge(self):
        """LALR: glue together LR(1) states that differ only in lookahead."""
        cores: dict = {}
        for i, state in enumerate(self.states):
            cores.setdefault(frozenset((r, d) for r, d, _ in state), []).append(i)
        number = {old: new for new, olds in enumerate(cores.values()) for old in olds}
        self.states = [frozenset().union(*(self.states[o] for o in olds))
                       for olds in cores.values()]
        self.goto = {(number[s], x): number[t] for (s, x), t in self.goto.items()}

    def build_actions(self):
        for (state, symbol), target in self.goto.items():
            if symbol in self.g.terminals:
                self.actions.setdefault((state, symbol), set()).add(f"s{target}")
        for i, state in enumerate(self.states):
            for rule, dot, look in state:
                head, body = self.rules[rule]
                if dot < len(body):
                    continue
                if rule == 0:
                    looks = {END}
                else:
                    looks = self.g.follow[head] if look is None else {look}
                for t in looks:
                    self.actions.setdefault((i, t), set()).add("acc" if rule == 0 else f"r{rule}")

    def items(self, i: int) -> list:
        out: dict = {}
        for r, d, look in self.states[i]:
            head, body = self.rules[r]
            text = f"{head} -> {' '.join(body[:d] + ('.',) + body[d:])}"
            out.setdefault((r, d, text), set()).add(look)
        return [t + ("" if looks == {None} else "   [" + " ".join(sorted(looks)) + "]")
                for (_, _, t), looks in sorted(out.items(), key=lambda kv: (-kv[0][1], kv[0][0]))]

    def table(self) -> str:
        ts, ns = self.g.terminals + [END], self.g.nonterminals
        lines = ["state " + "".join(f"{t:<6}" for t in ts) + "| " + "".join(f"{n:<4}" for n in ns)]
        for i in range(len(self.states)):
            lines.append(f"{i:<6}" + "".join(
                f"{'/'.join(sorted(self.actions.get((i, t), [])))or'.':<6}" for t in ts) + "| "
                + "".join(f"{self.goto.get((i, n), '.')!s:<4}" for n in ns).rstrip())
        return "\n".join(lines)

    def parse(self, tokens: list) -> list:
        """Returns a trace: (stack, remaining input, action)."""
        stack, tokens, trace = [0], tokens + [END], []
        symbols: list = []
        while True:
            act = self.actions.get((stack[-1], tokens[0]))
            if act is None:
                raise SyntaxError(f"unexpected {tokens[0]} in state {stack[-1]}")
            act = sorted(act)[0]
            shown = "0" + "".join(f" {s} {n}" for s, n in zip(symbols, stack[1:]))
            if act == "acc":
                trace.append((shown, " ".join(tokens), "accept"))
                return trace
            if act[0] == "s":
                trace.append((shown, " ".join(tokens), f"shift, go to {act[1:]}"))
                symbols.append(tokens.pop(0))
                stack.append(int(act[1:]))
            else:
                head, body = self.rules[int(act[1:])]
                trace.append((shown, " ".join(tokens), f"reduce {head} -> {' '.join(body)}"))
                if body:
                    del stack[-len(body):], symbols[-len(body):]
                symbols.append(head)
                stack.append(self.goto[stack[-1], head])


PIPE = """
Expr -> Atom Rest
Rest -> |> Atom Rest | eps
Atom -> num | id Args
Args -> ( List ) | eps
List -> Expr More | eps
More -> , Expr More | eps
"""
MINUS = """
E -> E - T | T
T -> n | ( E )
"""
AMBIGUOUS = """
E -> E - E | n
"""
# Unambiguous, but SLR's rough FOLLOW-based lookahead trips over it. LALR is fine.
NOT_SLR = """
S -> a X c | a Y d | b Y c
X -> n
Y -> n
"""


def show_sets(sets: dict, order: list) -> str:
    key = lambda s: (s in (EPS, END), s)
    return "\n".join(f"  {n:<5} {{ {'  '.join(sorted(sets[n], key=key))} }}" for n in order)


if __name__ == "__main__":
    g = Grammar(PIPE)
    for n, (h, b) in enumerate(g.rules):
        print(f"{n}: {h} -> {' '.join(b) or EPS}")
    for i, r in enumerate(g.first_rounds, 1):
        print(f"FIRST after round {i}\n{show_sets(r, g.nonterminals)}")
    for i, r in enumerate(g.follow_rounds, 1):
        print(f"FOLLOW after round {i}\n{show_sets(r, g.nonterminals)}")
    print("LL(1) table")
    columns = g.terminals + [END]
    print("      " + "".join(f"{c:<5}" for c in columns))
    for n in g.nonterminals:
        print(f"{n:<6}" + "".join(
            f"{'/'.join(map(str, g.ll1().get((n, c), []))) or '.':<5}" for c in columns))
    print("rules used for `num |> id ( num )`:", ll1_parse(g, "num |> id ( num )".split()))

    lr = LR(Grammar(MINUS))
    print("\nLR states for", MINUS)
    for i in range(len(lr.states)):
        print(f"state {i}: " + "\n         ".join(lr.items(i)))
    print(lr.table())
    for row in lr.parse("n - n - n".split()):
        print("{:<24}{:<16}{}".format(*row))
    bad = LR(Grammar(AMBIGUOUS))
    print("\nambiguous grammar conflicts:", bad.conflicts)
    print("\n".join(bad.items(next(iter(bad.conflicts))[0])))
    for kind in ("slr", "lalr", "lr1"):
        lr = LR(Grammar(NOT_SLR), kind)
        print(f"{kind:<5}{len(lr.states)} states, conflicts: {lr.conflicts or 'none'}")
