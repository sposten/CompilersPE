"""Regular expression -> NFA -> DFA -> smallest DFA, printing every step.

    python theory/automata.py '0|1(0|1)*'
Supports literals, |, *, +, ? and parentheses.
"""
from __future__ import annotations

import sys


class NFA:
    """Thompson's construction: every piece has one way in and one way out."""

    def __init__(self, pattern: str):
        self.edges: list[tuple] = []          # (from, symbol or None for epsilon, to)
        self.size = 0
        self.text, self.pos = pattern, 0
        self.start, self.accept = self.alternation()
        assert self.pos == len(pattern), f"stuck at {pattern[self.pos:]!r}"

    def state(self) -> int:
        self.size += 1
        return self.size - 1

    def peek(self) -> str:
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def alternation(self):
        a = self.sequence()
        while self.peek() == "|":
            self.pos += 1
            b = self.sequence()
            s, t = self.state(), self.state()
            self.edges += [(s, None, a[0]), (s, None, b[0]), (a[1], None, t), (b[1], None, t)]
            a = (s, t)
        return a

    def sequence(self):
        a = self.repeat()
        while self.peek() and self.peek() not in "|)":
            b = self.repeat()
            self.edges.append((a[1], None, b[0]))
            a = (a[0], b[1])
        return a

    def repeat(self):
        a = self.atom()
        while self.peek() and self.peek() in "*+?":
            op = self.text[self.pos]
            self.pos += 1
            s, t = self.state(), self.state()
            self.edges += [(s, None, a[0]), (a[1], None, t)]
            if op in "*?":
                self.edges.append((s, None, t))          # skip it
            if op in "*+":
                self.edges.append((a[1], None, a[0]))    # go again
            a = (s, t)
        return a

    def atom(self):
        ch = self.text[self.pos]
        self.pos += 1
        if ch == "(":
            a = self.alternation()
            assert self.peek() == ")", "missing )"
            self.pos += 1
            return a
        s, t = self.state(), self.state()
        self.edges.append((s, ch, t))
        return s, t

    def closure(self, states) -> frozenset:
        """Everything reachable without consuming a character."""
        found, work = set(states), list(states)
        while work:
            here = work.pop()
            for a, symbol, b in self.edges:
                if a == here and symbol is None and b not in found:
                    found.add(b)
                    work.append(b)
        return frozenset(found)

    def move(self, states, ch) -> set:
        return {b for a, symbol, b in self.edges if a in states and symbol == ch}

    def matches(self, text: str) -> bool:
        states = self.closure({self.start})
        for ch in text:
            states = self.closure(self.move(states, ch))
        return self.accept in states


class DFA:
    def __init__(self, table: dict, start, accepting: set, alphabet: list):
        self.table, self.start = table, start
        self.accepting, self.alphabet = accepting, alphabet

    def matches(self, text: str) -> bool:
        state = self.start
        for ch in text:
            state = self.table[state].get(ch)
            if state is None:
                return False
        return state in self.accepting


def to_dfa(nfa: NFA) -> tuple:
    """The subset construction. Returns the DFA and which NFA states each name means."""
    alphabet = sorted({s for _, s, _ in nfa.edges if s is not None})
    first = nfa.closure({nfa.start})
    names, work, table = {first: "A"}, [first], {}
    while work:
        subset = work.pop(0)
        row = table[names[subset]] = {}
        for ch in alphabet:
            target = nfa.closure(nfa.move(subset, ch))
            if not target:
                continue
            if target not in names:
                names[target] = chr(ord("A") + len(names))
                work.append(target)
            row[ch] = names[target]
    accepting = {n for subset, n in names.items() if nfa.accept in subset}
    return DFA(table, "A", accepting, alphabet), {n: sorted(s) for s, n in names.items()}


def minimize(dfa: DFA) -> tuple:
    """Split states into groups until no group can be told apart (Moore's algorithm)."""
    states = sorted(dfa.table)
    group = {s: int(s in dfa.accepting) for s in states}
    rounds = [dict(group)]
    while True:
        # Two states stay together if they're together now and go to the same groups.
        signature = {s: (group[s], tuple(group.get(dfa.table[s].get(ch), -1)
                                         for ch in dfa.alphabet)) for s in states}
        numbers = {sig: i for i, sig in enumerate(dict.fromkeys(signature[s] for s in states))}
        new = {s: numbers[signature[s]] for s in states}
        if len(set(new.values())) == len(set(group.values())):
            break
        group = new
        rounds.append(dict(group))
    name = {}
    for s in states:
        name.setdefault(group[s], []).append(s)
    label = {s: "".join(name[group[s]]) for s in states}
    table = {label[s]: {ch: label[t] for ch, t in dfa.table[s].items()} for s in states}
    return DFA(table, label["A"], {label[s] for s in dfa.accepting}, dfa.alphabet), rounds


def show(dfa: DFA) -> str:
    lines = ["state   " + "".join(f"{ch:<8}" for ch in dfa.alphabet) + "accepts?"]
    for s, row in dfa.table.items():
        lines.append(f"{s:<8}" + "".join(f"{row.get(ch, '-'):<8}" for ch in dfa.alphabet)
                     + ("yes" if s in dfa.accepting else "no"))
    return "\n".join(lines)


if __name__ == "__main__":
    pattern = sys.argv[1] if len(sys.argv) > 1 else "0|1(0|1)*"
    nfa = NFA(pattern)
    print(f"NFA for {pattern}: {nfa.size} states, start {nfa.start}, accept {nfa.accept}")
    for a, symbol, b in nfa.edges:
        print(f"  {a} --{symbol or 'eps'}--> {b}")
    dfa, meaning = to_dfa(nfa)
    print("\nSubset construction:")
    for n, states in meaning.items():
        print(f"  {n} = {{{', '.join(map(str, states))}}}")
    print(show(dfa))
    small, rounds = minimize(dfa)
    print("\nMinimization, round by round:")
    for r in rounds:
        groups: dict = {}
        for s, g in r.items():
            groups.setdefault(g, []).append(s)
        print("  " + "  ".join("{" + " ".join(g) + "}" for g in groups.values()))
    print(show(small))
