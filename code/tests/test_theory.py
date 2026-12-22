"""Check every automaton, set and table that the guide works out by hand."""
import itertools
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "theory"))

import grammar
import infer
import regalloc
import ssa
from automata import NFA, minimize, to_dfa


class AutomataTests(unittest.TestCase):
    def test_against_python_re(self):
        for pattern in ("0|1(0|1)*", "(0|1)*1", "0+1?", "1(00)*1", "(01|10)*"):
            nfa = NFA(pattern)
            dfa, _ = to_dfa(nfa)
            small, _ = minimize(dfa)
            for n in range(8):
                for text in map("".join, itertools.product("01", repeat=n)):
                    want = re.fullmatch(pattern, text) is not None
                    self.assertEqual({nfa.matches(text), dfa.matches(text), small.matches(text)},
                                     {want}, (pattern, text))

    def test_guide_example(self):
        nfa = NFA("0|1(0|1)*")
        dfa, _ = to_dfa(nfa)
        small, _ = minimize(dfa)
        self.assertEqual((nfa.size, len(dfa.table), len(small.table)), (14, 5, 3))


class GrammarTests(unittest.TestCase):
    def test_first_and_follow(self):
        g = grammar.Grammar(grammar.PIPE)
        e = "eps"
        self.assertEqual(g.first, {
            "Expr": {"num", "id"}, "Rest": {"|>", e}, "Atom": {"num", "id"},
            "Args": {"(", e}, "List": {"num", "id", e}, "More": {",", e}})
        self.assertEqual(g.follow, {
            "Expr": {"$", ")", ","}, "Rest": {"$", ")", ","}, "Atom": {"$", ")", ",", "|>"},
            "Args": {"$", ")", ",", "|>"}, "List": {")"}, "More": {")"}})
        self.assertTrue(all(len(v) == 1 for v in g.ll1().values()))

    def test_lr_table(self):
        lr = grammar.LR(grammar.Grammar(grammar.MINUS))
        self.assertEqual((len(lr.states), lr.conflicts), (9, {}))
        self.assertEqual(lr.parse("n - n - n".split())[-1][2], "accept")
        with self.assertRaises(SyntaxError):
            lr.parse("n - -".split())

    def test_lookahead_matters(self):
        g = grammar.Grammar(grammar.NOT_SLR)
        self.assertTrue(grammar.LR(g, "slr").conflicts)
        self.assertFalse(grammar.LR(g, "lalr").conflicts)
        self.assertTrue(grammar.LR(grammar.Grammar(grammar.AMBIGUOUS), "lr1").conflicts)


class BackEndTests(unittest.TestCase):
    def test_phis(self):
        self.assertEqual(ssa.place_phis(ssa.EXAMPLE), {
            "entry": [], "test": ["i", "s"], "body": [], "add": [], "next": ["s"], "done": []})

    def test_coloring_is_legal(self):
        graph = regalloc.interference(regalloc.EXAMPLE)
        for k in (2, 3, 4):
            colors, spilled, _ = regalloc.color(graph, k)
            self.assertEqual(bool(spilled), k == 2)
            for a in colors:
                self.assertTrue(all(colors[a] != colors.get(b) for b in graph[a]))

    def test_inference(self):
        got = [infer.type_of(term) for _, term in infer.EXAMPLES]
        self.assertEqual(got[:5], ["int -> int", "a -> a", "(a -> b) -> (c -> a) -> c -> b",
                                   "bool", "bool"])
        self.assertTrue(all(g.startswith("type error") for g in got[5:]))


if __name__ == "__main__":
    unittest.main()
