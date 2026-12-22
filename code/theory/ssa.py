"""Dominators, dominance frontiers and SSA construction on a tiny CFG.

    python theory/ssa.py
"""
from __future__ import annotations

# block -> (instructions, successors). An instruction is (target, [operands], text).
EXAMPLE = {
    "entry": ([("i", [], "0"), ("s", [], "0")], ["test"]),
    "test": ([("", ["i", "n"], "if {0} < {1} goto body else done")], ["body", "done"]),
    "body": ([("", ["i"], "if odd({0}) goto add else next")], ["add", "next"]),
    "add": ([("s", ["s", "i"], "{0} + {1}")], ["next"]),
    "next": ([("i", ["i"], "{0} + 1")], ["test"]),
    "done": ([("", ["s"], "give {0}")], []),
}


def predecessors(cfg: dict) -> dict:
    preds = {b: [] for b in cfg}
    for b, (_, succs) in cfg.items():
        for s in succs:
            preds[s].append(b)
    return preds


def dominators(cfg: dict) -> dict:
    """dom[b] = every block you must pass through to reach b (including b)."""
    preds, entry = predecessors(cfg), next(iter(cfg))
    dom = {b: set(cfg) for b in cfg}
    dom[entry] = {entry}
    changed = True
    while changed:
        changed = False
        for b in cfg:
            if b == entry:
                continue
            new = {b} | set.intersection(*(dom[p] for p in preds[b]))
            if new != dom[b]:
                dom[b], changed = new, True
    return dom


def immediate_dominators(cfg: dict) -> dict:
    """The closest strict dominator: the one that all the other strict ones dominate."""
    dom = dominators(cfg)
    return {b: max(dom[b] - {b}, key=lambda d: len(dom[d]), default=None) for b in cfg}


def frontiers(cfg: dict) -> dict:
    """Where a block's control over what happens next runs out."""
    preds, idom = predecessors(cfg), immediate_dominators(cfg)
    df = {b: set() for b in cfg}
    for b in cfg:
        if len(preds[b]) > 1:
            for runner in preds[b]:
                while runner != idom[b]:
                    df[runner].add(b)
                    runner = idom[runner]
    return df


def place_phis(cfg: dict) -> dict:
    """block -> variables that need a phi there."""
    df, phis = frontiers(cfg), {b: [] for b in cfg}
    variables = dict.fromkeys(t for ins, _ in cfg.values() for t, _, _ in ins if t)
    for v in variables:
        work = [b for b, (ins, _) in cfg.items() if any(t == v for t, _, _ in ins)]
        while work:
            for f in sorted(df[work.pop()]):
                if v not in phis[f]:
                    phis[f].append(v)     # a phi is an assignment too, so keep going
                    work.append(f)
    return phis


def to_ssa(cfg: dict, prune: bool = True) -> dict:
    """Rename every assignment. Returns block -> list of printable lines."""
    phis, idom, preds = place_phis(cfg), immediate_dominators(cfg), predecessors(cfg)
    if prune:
        live = live_in(cfg)
        phis = {b: [v for v in vs if v in live[b]] for b, vs in phis.items()}
    counter, stacks = {}, {}
    phi_dst = {b: {} for b in cfg}
    phi_args = {b: {v: {} for v in phis[b]} for b in cfg}
    lines = {b: [] for b in cfg}

    def define(v):
        counter[v] = counter.get(v, 0) + 1
        stacks.setdefault(v, []).append(f"{v}{counter[v]}")
        return stacks[v][-1]

    def use(v):
        return stacks[v][-1] if stacks.get(v) else v      # parameters keep their name

    def visit(b):
        defined = []
        for v in phis[b]:
            phi_dst[b][v] = define(v)
            defined.append(v)
        for target, operands, text in cfg[b][0]:
            text = text.format(*(use(o) for o in operands))
            if target:
                text = f"{define(target)} = {text}"
                defined.append(target)
            lines[b].append(text)
        for s in cfg[b][1]:
            for v in phis[s]:
                phi_args[s][v][b] = use(v)
        for child in cfg:
            if idom[child] == b:
                visit(child)
        for v in defined:
            stacks[v].pop()

    visit(next(iter(cfg)))
    for b in cfg:
        head = [f"{phi_dst[b][v]} = phi(" + ", ".join(
            f"{phi_args[b][v][p]} from {p}" for p in preds[b]) + ")" for v in phis[b]]
        lines[b] = head + lines[b]
    return lines


def live_in(cfg: dict) -> dict:
    """Backward data-flow: which variables does someone still need at block entry?"""
    use, defined = {}, {}
    for b, (ins, _) in cfg.items():
        use[b], defined[b] = set(), set()
        for target, operands, _ in ins:
            use[b] |= set(operands) - defined[b]
            if target:
                defined[b].add(target)
    live = {b: set() for b in cfg}
    while True:
        new = {b: use[b] | (set().union(*(live[s] for s in cfg[b][1])) - defined[b])
               for b in cfg}
        if new == live:
            return live
        live = new


if __name__ == "__main__":
    print("block   idom    dominance frontier   phis needed     live in")
    idom, df = immediate_dominators(EXAMPLE), frontiers(EXAMPLE)
    phis, live = place_phis(EXAMPLE), live_in(EXAMPLE)
    for b in EXAMPLE:
        print(f"{b:<8}{idom[b] or '-':<8}{', '.join(sorted(df[b])) or '-':<21}"
              f"{', '.join(phis[b]) or '-':<16}{', '.join(sorted(live[b])) or '-'}")
    print()
    for b, lines in to_ssa(EXAMPLE).items():
        print(f"{b}:")
        for line in lines:
            print(f"    {line}")
