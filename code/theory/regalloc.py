"""Liveness, interference and graph coloring for one straight-line block.

    python theory/regalloc.py
"""
from __future__ import annotations

# (target, operands, text). A made-up block, small enough to do by hand.
EXAMPLE = [
    ("a", [], "load x"),
    ("b", [], "load y"),
    ("c", ["a", "b"], "a + b"),
    ("d", ["a"], "a * 3"),
    ("e", ["c", "d"], "c - d"),
    ("f", ["b", "e"], "b * e"),
    ("g", ["e", "f"], "e + f"),
    ("", ["g"], "give g"),
]


def live_after(code: list) -> list:
    """Walk backward. live[i] is what's still needed after instruction i."""
    live, out = set(), []
    for target, operands, _ in reversed(code):
        out.append(set(live))
        live.discard(target)
        live |= set(operands)
    return out[::-1]


def interference(code: list) -> dict:
    """Two values interfere if one is written while the other is still needed."""
    graph = {t: set() for t, _, _ in code if t}
    for (target, _, _), live in zip(code, live_after(code)):
        for other in live - {target}:
            if target:
                graph[target].add(other)
                graph[other].add(target)
    return graph


def color(graph: dict, k: int) -> tuple:
    """Simplify, then select (Chaitin-Briggs). Returns (assignment, spilled, order)."""
    work = {n: set(e) for n, e in graph.items()}
    stack = []
    while work:
        easy = [n for n in work if len(work[n]) < k]
        # No easy node left? Push the busiest one and hope: "optimistic coloring".
        n = easy[0] if easy else max(work, key=lambda m: len(work[m]))
        stack.append(n)
        for other in work.pop(n):
            work[other].discard(n)
    assignment, spilled, order = {}, [], list(stack)
    while stack:
        n = stack.pop()
        taken = {assignment[m] for m in graph[n] if m in assignment}
        free = [r for r in range(1, k + 1) if r not in taken]
        if free:
            assignment[n] = free[0]
        else:
            spilled.append(n)
    return assignment, spilled, order


if __name__ == "__main__":
    print("instruction      live after")
    for (t, _, text), live in zip(EXAMPLE, live_after(EXAMPLE)):
        print(f"{(t + ' = ' if t else '') + text:<17}{' '.join(sorted(live)) or '-'}")
    graph = interference(EXAMPLE)
    print("\ninterference:")
    for n, others in graph.items():
        print(f"  {n}: {' '.join(sorted(others)) or '-'}")
    for k in (3, 2):
        assignment, spilled, order = color(graph, k)
        print(f"\nk = {k}: removed in order {' '.join(order)}")
        print("  " + "  ".join(f"{n}=r{assignment[n]}" for n in sorted(assignment))
              + (f"  SPILL: {' '.join(spilled)}" if spilled else "  no spills"))
    assignment, _, _ = color(graph, 3)
    print("\nwith registers:")
    for t, operands, text in EXAMPLE:
        words = [f"r{assignment[w]}" if w in assignment else w for w in text.split()]
        print("  " + (f"r{assignment[t]} = " if t else "") + " ".join(words))
