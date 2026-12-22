#!/usr/bin/env python3
"""Rebuild every SVG figure in The "Pro Enough" Guide to Compiler Design.

Run from the repo root:
  uv run --no-project --with matplotlib python figures/make_figures.py
The benchmark chart reads code/bench_results.txt (the saved output of code/bench.py).
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent
CODE = HERE.parent / "code"
sys.path[:0] = [str(CODE), str(CODE / "theory")]
import regalloc
from automata import NFA, minimize, to_dfa

BLUE, ORANGE, INK, GRAY = "#2563eb", "#ea580c", "#0f172a", "#64748b"
PALE_BLUE, PALE_ORANGE, PALE = "#dbeafe", "#ffedd5", "#f1f5f9"
plt.rcParams.update({
    "svg.fonttype": "path", "font.size": 11, "axes.edgecolor": INK, "axes.labelcolor": INK,
    "text.color": INK, "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "figure.facecolor": "white", "legend.frameon": False,
    "svg.hashsalt": "pe",
})
MONO = {"family": "DejaVu Sans Mono"}


def save(fig, name):
    fig.savefig(HERE / f"{name}.svg", format="svg", bbox_inches="tight", pad_inches=0.06,
                metadata={"Date": None})
    plt.close(fig)
    print("wrote", name)


def canvas(w, h, xmax, ymax):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, xmax); ax.set_ylim(0, ymax)
    ax.set_aspect("equal"); ax.axis("off")
    return fig, ax


def node(ax, x, y, text, r=0.32, accept=False, fill="white", edge=INK, size=11, hatch=None):
    ax.add_patch(Circle((x, y), r, fc=fill, ec=edge, lw=1.5, zorder=3, hatch=hatch))
    if accept:
        ax.add_patch(Circle((x, y), r * 0.8, fc="none", ec=edge, lw=1.2, zorder=4))
    ax.text(x, y, text, ha="center", va="center", fontsize=size, zorder=5)


def arrow(ax, a, b, label="", rad=0.0, r=0.32, dash=False, color=INK, dy=0.0, dx=0.0, size=11):
    # Start and stop on the circles' edges, leaning toward the side the arc bends to.
    angle, lean = np.arctan2(b[1] - a[1], b[0] - a[0]), np.arctan(rad)
    start = (a[0] + r * np.cos(angle - lean), a[1] + r * np.sin(angle - lean))
    stop = (b[0] - (r + 0.03) * np.cos(angle + lean), b[1] - (r + 0.03) * np.sin(angle + lean))
    ax.add_patch(FancyArrowPatch(start, stop, connectionstyle=f"arc3,rad={rad}",
                                 arrowstyle="-|>", mutation_scale=12, lw=1.3, color=color,
                                 zorder=2, ls="--" if dash else "-", shrinkA=0, shrinkB=0))
    if label:
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        ex, ey = b[0] - a[0], b[1] - a[1]
        ax.text(mx + rad * ey / 2 + dx, my - rad * ex / 2 + dy, label, ha="center", va="center",
                fontsize=size, color=color, zorder=6,
                bbox=dict(fc="white", ec="none", pad=0.8))


def loop(ax, x, y, label, r=0.32, below=False):
    s = -1 if below else 1
    ax.add_patch(FancyArrowPatch((x - 0.18, y + s * r * 0.85), (x + 0.18, y + s * r * 0.85),
                                 connectionstyle=f"arc3,rad={-s * 2.2}", arrowstyle="-|>",
                                 mutation_scale=11, lw=1.3, color=INK, zorder=2))
    ax.text(x, y + s * (r + 0.62), label, ha="center", va="center")


# 1. One line of source in five forms --------------------------------------
def fig_forms():
    fig, ax = plt.subplots(figsize=(6.5, 4.1))
    ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.axis("off")
    rows = [
        ("Source text", "area = w * 2 + 1;", "characters"),
        ("Tokens", "name  =  name  *  int  +  int  ;", "words"),
        ("Tree (AST)", "Assign area (+ (* w 2) 1)", "meaning"),
        ("IR", "%1 = w   %2 = %1 * 2   %3 = %2 + 1   area = %3", "steps"),
        ("Machine code", "lsl x8, x0, #1      add x0, x8, #1", "instructions"),
    ]
    for i, (name, text, kind) in enumerate(rows):
        y = 8.9 - i * 2.05
        ax.add_patch(FancyBboxPatch((2.35, y - 0.5), 7.5, 1.05, boxstyle="round,pad=0.05",
                                    fc=PALE if i % 2 else PALE_BLUE, ec=INK, lw=1))
        ax.text(2.1, y + 0.18, name, ha="right", va="center", weight="bold")
        ax.text(2.1, y - 0.38, kind, ha="right", va="center", color=GRAY, fontsize=10)
        ax.text(6.1, y, text, ha="center", va="center", fontsize=9 if name == "IR" else 10, **MONO)
        if i < 4:
            ax.annotate("", (6.1, y - 1.48), (6.1, y - 0.6),
                        arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.4))
            ax.text(6.4, y - 1.03, ["lexer", "parser", "lowering", "code generator"][i],
                    va="center", color=ORANGE, fontsize=10)
    save(fig, "five_forms")


# 2. Thompson NFA ------------------------------------------------------------
def fig_nfa():
    nfa = NFA("0|1(0|1)*")
    at = {12: (0.5, 2.2), 0: (1.7, 3.6), 1: (3.1, 3.6), 2: (1.7, 1.5), 3: (3.1, 1.5),
          10: (4.4, 1.5), 8: (5.6, 1.5), 4: (6.8, 2.4), 5: (8.1, 2.4), 6: (6.8, 0.6),
          7: (8.1, 0.6), 9: (9.3, 1.5), 11: (10.5, 1.5), 13: (11.7, 2.2)}
    fig, ax = canvas(7.2, 3.0, 12.3, 5.0)
    bends = {(9, 8): 0.0, (10, 11): 0.62}
    for a, symbol, b in nfa.edges:
        rad = bends.get((a, b), 0.0)
        eps = symbol is None
        arrow(ax, at[a], at[b], "ε" if eps else symbol, rad=rad, dash=eps,
              color=GRAY if eps else BLUE, size=11 if eps else 13)
    for s, (x, y) in at.items():
        node(ax, x, y, str(s), accept=s == nfa.accept,
             fill=PALE_BLUE if s == nfa.start else "white")
    ax.annotate("", (0.18, 2.2), (-0.45, 2.2), arrowprops=dict(arrowstyle="-|>", color=INK), annotation_clip=False)
    ax.set_xlim(-0.5, 12.3); ax.set_ylim(-1.2, 4.2)
    save(fig, "nfa")


# 3. DFA and its minimized form ----------------------------------------------
def fig_dfa():
    dfa, _ = to_dfa(NFA("0|1(0|1)*"))
    small, _ = minimize(dfa)
    assert dfa.table == {"A": {"0": "B", "1": "C"}, "B": {}, "C": {"0": "D", "1": "E"},
                         "D": {"0": "D", "1": "E"}, "E": {"0": "D", "1": "E"}}
    assert set(small.table) == {"A", "B", "CDE"}
    fig, ax = canvas(7.0, 3.3, 12.4, 5.6)
    at = {"A": (0.9, 2.6), "B": (2.5, 4.2), "C": (2.5, 1.4), "D": (4.6, 2.4), "E": (4.6, 0.4)}
    r = 0.42
    arrow(ax, at["A"], at["B"], "0", r=r); arrow(ax, at["A"], at["C"], "1", r=r)
    arrow(ax, at["C"], at["D"], "0", r=r); arrow(ax, at["C"], at["E"], "1", r=r)
    arrow(ax, at["D"], at["E"], "1", rad=-0.3, r=r); arrow(ax, at["E"], at["D"], "0", rad=-0.3, r=r)
    loop(ax, *at["D"], "0", r=r); loop(ax, *at["E"], "1", r=r, below=True)
    for s, (x, y) in at.items():
        node(ax, x, y, s, r=r, accept=s in dfa.accepting,
             fill=PALE_ORANGE if s in "CDE" else (PALE_BLUE if s == "A" else "white"))
    ax.annotate("", (0.45, 2.6), (-0.2, 2.6), arrowprops=dict(arrowstyle="-|>", color=INK), annotation_clip=False)
    ax.annotate("", (7.6, 2.6), (6.2, 2.6), arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=2))
    ax.text(6.9, 3.1, "merge\nC, D, E", ha="center", va="bottom", color=ORANGE)
    bt = {"A": (8.7, 2.6), "B": (10.8, 4.0), "CDE": (10.8, 1.4)}
    arrow(ax, bt["A"], bt["B"], "0", r=r); arrow(ax, bt["A"], bt["CDE"], "1", r=0.5)
    loop(ax, *bt["CDE"], "0, 1", r=0.52, below=True)
    node(ax, *bt["A"], "A", r=r, fill=PALE_BLUE)
    node(ax, *bt["B"], "B", r=r, accept=True)
    node(ax, *bt["CDE"], "CDE", r=0.52, accept=True, fill=PALE_ORANGE, size=10)
    ax.annotate("", (8.25, 2.6), (7.8, 2.6), arrowprops=dict(arrowstyle="-|>", color=INK))
    ax.set_xlim(-0.3, 12.0); ax.set_ylim(-1.1, 4.9)
    save(fig, "dfa")


# 4. Two trees for one string ---------------------------------------------------
def fig_trees():
    fig, ax = canvas(6.5, 2.7, 12, 4.9)
    def tree(x, top, left, right, note, color, deep_left):
        root = (x, 3.6)
        inner = (x - 1.1, 2.2) if deep_left else (x + 1.1, 2.2)
        leaf = (x + 1.1, 2.2) if deep_left else (x - 1.1, 2.2)
        a, b = (inner[0] - 0.8, 0.8), (inner[0] + 0.8, 0.8)
        for p, q in ((root, inner), (root, leaf), (inner, a), (inner, b)):
            ax.plot(*zip(p, q), color=INK, lw=1.4, zorder=1)
        node(ax, *root, top, r=0.4, fill=PALE_BLUE); node(ax, *inner, top, r=0.4, fill=PALE_BLUE)
        labels = [left[0], left[1], right] if deep_left else [right[0], right[1], left]
        node(ax, *a, labels[0], r=0.4); node(ax, *b, labels[1], r=0.4); node(ax, *leaf, labels[2], r=0.4)
        ax.text(x, 4.45, note, ha="center", va="center", color=color, weight="bold")
    tree(3.0, "−", ("8", "3"), "2", "(8 − 3) − 2 = 3", BLUE, True)
    tree(9.0, "−", "8", ("3", "2"), "8 − (3 − 2) = 7", ORANGE, False)
    ax.text(6.0, 2.2, "vs.", ha="center", color=GRAY)
    ax.set_ylim(0.3, 4.8)
    save(fig, "two_trees")


# 5. Binding powers ---------------------------------------------------------------
def fig_binding():
    fig, ax = plt.subplots(figsize=(6.5, 2.6))
    ax.set_xlim(0, 10.4); ax.set_ylim(0, 125); ax.set_yticks([0, 50, 100])
    ax.set_ylabel("binding power"); ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    operands = {0.8: "a", 3.6: "b", 6.4: "c", 9.2: "d"}
    for x, (op, left, right) in {2.2: ("−", 60, 61), 5.0: ("*", 70, 71), 7.8: ("**", 101, 100)}.items():
        ax.bar(x - 0.42, left, 0.62, color=PALE_BLUE, edgecolor=BLUE, lw=1.3)
        ax.bar(x + 0.42, right, 0.62, color=PALE_ORANGE, edgecolor=ORANGE, lw=1.3, hatch="//")
        ax.text(x - 0.42, left + 3, str(left), ha="center"); ax.text(x + 0.42, right + 3, str(right), ha="center")
        ax.text(x, -16, op, ha="center", fontsize=15, **MONO)
    for x, name in operands.items():
        ax.text(x, -16, name, ha="center", fontsize=15, **MONO)
    ax.text(0.1, 112, "plain = pull to the left", color=BLUE, fontsize=10)
    ax.text(0.1, 97, "hatched = pull to the right", color=ORANGE, fontsize=10)
    save(fig, "binding_power")


# 6. Dominator tree --------------------------------------------------------------
def fig_dominators():
    import ssa
    idom, df = ssa.immediate_dominators(ssa.EXAMPLE), ssa.frontiers(ssa.EXAMPLE)
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.4))
    at = {"entry": (2, 5), "test": (2, 4), "body": (1.1, 3), "add": (0.35, 2), "next": (1.1, 1), "done": (3.4, 3)}
    tree = {"entry": (2, 5), "test": (2, 3.9), "body": (1.1, 2.8), "done": (3.1, 2.8), "add": (0.4, 1.7), "next": (1.9, 1.7)}
    def box(ax, x, y, s, note="", side=1):
        ax.add_patch(FancyBboxPatch((x - 0.42, y - 0.2), 0.84, 0.4, boxstyle="round,pad=0.04", fc=PALE_BLUE, ec=INK, zorder=3))
        ax.text(x, y, s, ha="center", va="center", zorder=4, fontsize=10)
        if note:
            ax.text(x + side * 0.55, y, note, ha="left" if side > 0 else "right", va="center",
                    color=ORANGE, fontsize=9)
    for ax, title in zip(axes, ("Control-flow graph", "Dominator tree")):
        ax.set_xlim(-1.3, 4.4); ax.set_ylim(0.3, 5.6); ax.axis("off"); ax.set_title(title, fontsize=11)
    def link(ax, p, q, rad=0.0):
        ax.add_patch(FancyArrowPatch(p, q, connectionstyle=f"arc3,rad={rad}", arrowstyle="-|>", mutation_scale=11,
                                     color=INK, lw=1.2, shrinkA=9, shrinkB=11, zorder=2))
    for b, (_, succs) in ssa.EXAMPLE.items():
        for s in succs:
            if (b, s) == ("next", "test"):
                axes[0].plot([1.55, 4.1, 4.1], [1.0, 1.0, 4.0], color=INK, lw=1.2)
                link(axes[0], (4.25, 4.0), (2.3, 4.0))
            else:
                link(axes[0], at[b], at[s])
    for b, p in idom.items():
        if p:
            link(axes[1], tree[p], tree[b])
    for b in ssa.EXAMPLE:
        box(axes[0], *at[b], b)
        box(axes[1], *tree[b], b, f"DF: {', '.join(sorted(df[b]))}" if df[b] else "",
            side=-1 if b in ("body", "add") else 1)
    save(fig, "dominators")


# 7. Live ranges and the interference graph ---------------------------------------
def fig_registers():
    code = regalloc.EXAMPLE
    graph = regalloc.interference(code)
    colors, spilled, _ = regalloc.color(graph, 3)
    assert not spilled
    style = {1: (PALE_BLUE, BLUE, ""), 2: (PALE_ORANGE, ORANGE, "//"), 3: ("white", INK, "...")}
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.0, 3.4), gridspec_kw={"width_ratios": [1.15, 1]})
    names = list(graph)
    after = regalloc.live_after(code)
    for col, n in enumerate(names):
        start = next(i for i, (t, _, _) in enumerate(code) if t == n)
        end = max(i for i, (_, ops, _) in enumerate(code) if n in ops)
        fill, edge, hatch = style[colors[n]]
        ax.add_patch(Rectangle((col - 0.33, start + 0.5), 0.66, end - start, fc=fill, ec=edge, lw=1.4, hatch=hatch))
        ax.text(col, start + 0.28, n, ha="center", va="center", weight="bold")
    ax.set_xlim(-0.6, 6.6); ax.set_ylim(8, -0.3); ax.set_xticks([])
    ax.set_yticks([i + 0.5 for i in range(8)])
    ax.set_yticklabels([(t + " = " if t else "") + s for t, _, s in code], fontsize=10, **MONO)
    ax.tick_params(length=0); ax.set_title("Live ranges", fontsize=11)
    for s in ax.spines.values():
        s.set_visible(False)
    at = {"a": (0.6, 3.2), "b": (2.2, 3.2), "c": (0.6, 1.6), "d": (2.2, 1.6), "e": (3.6, 3.2), "f": (3.6, 1.6), "g": (4.6, 0.6)}
    for n, others in graph.items():
        for m in others:
            bx.plot(*zip(at[n], at[m]), color=INK, lw=1.4, zorder=1)
    for n, (x, y) in at.items():
        fill, edge, hatch = style[colors[n]]
        bx.add_patch(Circle((x, y), 0.44, fc=fill, ec=edge, lw=1.6, hatch=hatch, zorder=3))
        bx.text(x, y, f"{n}\nr{colors[n]}", ha="center", va="center", zorder=4, fontsize=10,
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.85))
    bx.set_xlim(-0.1, 5.3); bx.set_ylim(-0.1, 4); bx.set_aspect("equal"); bx.axis("off")
    bx.set_title("Interference graph, 3 registers", fontsize=11)
    fig.tight_layout()
    save(fig, "registers")


# 8. A stack frame --------------------------------------------------------------------
def fig_stack():
    fig, ax = plt.subplots(figsize=(6.3, 3.3))
    ax.set_xlim(0, 10); ax.set_ylim(0, 9); ax.axis("off")
    rows = [("locals of main", PALE, ""), ("saved x29 (frame), x30 (return)", "white", ""),
            ("callee-saved registers fib uses", PALE_BLUE, "fib(3)"), ("locals and spilled values", PALE_BLUE, ""),
            ("saved x29, x30", "white", ""), ("callee-saved registers fib uses", PALE_ORANGE, "fib(2)"), ("locals and spilled values", PALE_ORANGE, "")]
    y = 8.0
    for text, fill, _ in rows:
        ax.add_patch(Rectangle((2.2, y - 0.95), 6.0, 0.95, fc=fill, ec=INK, lw=1.2, hatch="" if fill != PALE_ORANGE else ".."))
        ax.text(5.2, y - 0.48, text, ha="center", va="center", fontsize=10, bbox=dict(fc="white" if fill == PALE_ORANGE else "none", ec="none", pad=1))
        y -= 0.95
    ax.text(1.95, 7.5, "main", ha="right", va="center", weight="bold")
    ax.text(1.95, 5.6, "fib(3)", ha="right", va="center", weight="bold", color=BLUE)
    ax.text(1.95, 2.8, "fib(2)", ha="right", va="center", weight="bold", color=ORANGE)
    ax.text(5.2, 8.45, "higher addresses", ha="center", color=GRAY, fontsize=10)
    ax.annotate("stack\ngrows\ndown", (9.1, 1.6), (9.1, 7.2), ha="center", arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.5))
    ax.text(8.3, 1.35, "◀ sp", va="center", fontsize=10)
    save(fig, "stack_frame")


# 9. Benchmark --------------------------------------------------------------------------
def fig_bench():
    rows = [l.split() for l in (CODE / "bench_results.txt").read_text().splitlines()[1:5]]
    names = [r[0] for r in rows]
    data = np.array([[float(r[i]) for i in (1, 3, 5, 7)] for r in rows])
    fig, ax = plt.subplots(figsize=(6.5, 3.5))
    labels = ["interpreter", "native -O0", "our passes + -O0", "our passes + -O2"]
    looks = [(INK, INK, ""), ("white", BLUE, ""), (PALE_BLUE, BLUE, "//"), (ORANGE, ORANGE, "")]
    y = np.arange(len(names))
    for i, (label, (fill, edge, hatch)) in enumerate(zip(labels, looks)):
        bars = ax.barh(y + i * 0.2, data[:, i], 0.18, color=fill, edgecolor=edge, hatch=hatch, label=label)
        for b, v in zip(bars, data[:, i]):
            ax.text(v * 1.12, b.get_y() + 0.09, f"{v:,.0f}" if v >= 100 else f"{v:.1f}", va="center", fontsize=8.5)
    ax.set_xscale("log"); ax.set_xlim(0.5, data.max() * 40); ax.set_yticks(y + 0.3); ax.set_yticklabels(names)
    ax.invert_yaxis(); ax.set_xlabel("milliseconds (log scale: each gridline is 10×)")
    ax.grid(axis="x", color="#e2e8f0"); ax.set_axisbelow(True)
    ax.legend(fontsize=9, loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=2)
    save(fig, "benchmark")


# 10. Why JITs have tiers (made-up costs) -----------------------------------------------
def fig_tiers():
    calls = np.linspace(0, 1000, 400)
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    interp, base, opt = 10 * calls, 800 + 4 * calls, 3200 + calls
    ax.plot(calls, interp, color=GRAY, ls=":", lw=2); ax.plot(calls, base, color=BLUE, ls="--", lw=2)
    ax.plot(calls, opt, color=ORANGE, lw=2)
    ax.text(560, 6500, "interpreter: starts now,\nslow per call", color=GRAY, ha="right", fontsize=10)
    ax.text(1010, 4800, "baseline JIT", color=BLUE, va="center", fontsize=10)
    ax.text(1010, 4100, "optimizing JIT", color=ORANGE, va="center", fontsize=10)
    for x, y in ((800 / 6, 8000 / 6), (800, 4000)):
        ax.plot(x, y, "o", mfc="white", mec=INK, ms=8)
    ax.annotate("worth a quick compile", (133, 1333), (190, 450), fontsize=10, arrowprops=dict(arrowstyle="-", color=INK))
    ax.annotate("worth a slow, clever one", (800, 4000), (600, 2300), fontsize=10, arrowprops=dict(arrowstyle="-", color=INK))
    ax.set_xlim(0, 1000); ax.set_ylim(0, 8000); ax.set_xlabel("times the function is called")
    ax.set_ylabel("total time (compile + run)"); ax.set_yticks([])
    save(fig, "tiers")


if __name__ == "__main__":
    for make in (fig_forms, fig_nfa, fig_dfa, fig_trees, fig_binding, fig_dominators,
                 fig_registers, fig_stack, fig_bench, fig_tiers):
        if make is fig_bench and not (CODE / "bench_results.txt").exists():
            print("skipped benchmark: run code/bench.py first")
            continue
        make()
