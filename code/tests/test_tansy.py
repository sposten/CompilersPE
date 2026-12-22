"""Tests for the Tansy compiler.   python -m unittest discover -s tests"""
import random
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from fuzz import generate
from harness import compare_all, compile_and_run, interpret
from tansy import driver, semantics
from tansy.diagnostics import CompileError
from tansy.opt import count_instructions
from tansy.lexer import tokenize
from tansy.parser import Parser
from tansy.syntax import Binary, Call, Cast, Literal, Logic, Name, Unary

EXAMPLES = HERE.parent / "examples"


def kinds(source):
    return [t.kind for t in tokenize(source)][:-1]


def grouped(node):
    """Show an expression with every parenthesis written out."""
    if isinstance(node, Literal):
        return str(node.value)
    if isinstance(node, Name):
        return node.name
    if isinstance(node, Unary):
        return f"({node.op} {grouped(node.operand)})"
    if isinstance(node, (Binary, Logic)):
        return f"({grouped(node.left)} {node.op} {grouped(node.right)})"
    if isinstance(node, Cast):
        return f"({grouped(node.operand)} as {node.target})"
    assert isinstance(node, Call)
    return f"{node.name}({', '.join(map(grouped, node.args))})"


def group(source):
    return grouped(Parser(tokenize(source)).expression())


def errors(source):
    try:
        driver.front_end(source)
    except CompileError as error:
        return [d.message for d in error.diagnostics]
    return []


class LexerTests(unittest.TestCase):
    def test_longest_match(self):
        self.assertEqual(kinds("a**b*c"), ["name", "**", "name", "*", "name"])
        self.assertEqual(kinds("0..10"), ["int", "..", "int"])
        self.assertEqual(kinds("x|>f"), ["name", "|>", "name"])
        self.assertEqual(kinds("letter let"), ["name", "let"])

    def test_positions(self):
        token = tokenize("let a = 1;\n  show a;")[6]
        self.assertEqual((token.text, token.span.line, token.span.col), ("a", 2, 8))

    def test_bad_characters_are_all_reported(self):
        with self.assertRaises(CompileError) as caught:
            tokenize("let a = 1 ? 2 @ 3;")
        self.assertEqual(len(caught.exception.diagnostics), 2)


class ParserTests(unittest.TestCase):
    def test_precedence(self):
        for source, want in {
            "1 + 2 * 3": "(1 + (2 * 3))",
            "8 - 3 - 2": "((8 - 3) - 2)",
            "2 ** 3 ** 2": "(2 ** (3 ** 2))",
            "-2 ** 2": "(- (2 ** 2))",
            "2 ** -1": "(2 ** (- 1))",
            "not a == b and c": "((not (a == b)) and c)",
            "a or b and c": "(a or (b and c))",
            "-n as float * 2.0": "(((- n) as float) * 2.0)",
            "a + 1 |> f(2) |> g": "g(f((a + 1), 2))",
        }.items():
            with self.subTest(source):
                self.assertEqual(group(source), want)

    def test_recovery_finds_every_mistake(self):
        self.assertEqual(len(errors((EXAMPLES / "broken.tan").read_text())), 3)

    def test_chained_comparison(self):
        self.assertEqual(errors("show 1 < 2 < 3;"), ["comparisons can't be chained"])

    def test_junk_never_crashes_the_parser(self):
        words = "fun let var ( ) { } ; , = + ** |> x 1 2.5 if else while each in .. give show".split()
        rng = random.Random(7)
        for _ in range(3000):
            errors(" ".join(rng.choices(words, k=rng.randint(1, 25))))


class CheckerTests(unittest.TestCase):
    def test_messages(self):
        for source, want in {
            "show 1 + 2.0;": "`+` can't mix int and float",
            "show y;": "unknown name `y`",
            "let a = 1; a = 2;": "can't assign to `a`",
            "if 1 { }": "`if` needs a bool, but got int",
            "fun f() -> int { }": "`f` can reach its end without a `give`",
            "fun f() { } let x = f();":
                "this call gives nothing back, so it can't be used as a value",
            "fun f(a: int) { } f();": "`f` takes 1 argument(s), got 0",
            "show when true then 1 else 2.0;": "both arms must match: `then` is int, but got float",
            "let a = 1; let a = 2;": "`a` is already declared in this scope",
        }.items():
            with self.subTest(source):
                self.assertEqual(errors(source), [want])

    def test_one_mistake_gives_one_message(self):
        self.assertEqual(len(errors("let a = nope + 1; show a * 2 + a;")), 1)

    def test_shadowing_and_mutual_recursion_are_fine(self):
        self.assertEqual(errors("""
            fun even(n: int) -> bool { if n == 0 { give true; } give odd(n - 1); }
            fun odd(n: int) -> bool { if n == 0 { give false; } give even(n - 1); }
            let a = 1; if true { let a = 2.5; show a; } show a, even(10);"""), [])


class SemanticsTests(unittest.TestCase):
    def test_edges(self):
        low, high = semantics.INT_MIN, semantics.INT_MAX
        self.assertEqual(semantics.wrap(high + 1), low)
        self.assertEqual(semantics.int_div(-7, 2), -3)
        self.assertEqual(semantics.int_mod(-7, 2), -1)
        self.assertEqual(semantics.int_div(low, -1), low)
        self.assertEqual(semantics.int_mod(low, -1), 0)
        self.assertEqual(semantics.float_to_int(1e300), high)
        self.assertEqual(semantics.float_to_int(float("nan")), 0)


# name -> (program, stdout, exit status)
PROGRAMS = {
    "names that look like ours": (
        "let t1 = 1; let entry = 2; let then1 = 3; if t1 < 2 { show t1 + entry + then1; }",
        "6\n", 0),
    "nearly equal floats": (
        "let x = 1.0e15; show x * 0.1 == x * 0.1000000000001;", "false\n", 0),
    "swapped subtraction": (
        "fun f(a: int, b: int) -> int { give (a - b) * 10 + (b - a); } show f(5, 3);",
        "18\n", 0),
    "negative zero": ("let z = 0.0; show 1.0 / z, 1.0 / -z;", "inf -inf\n", 0),
    "short circuit": (
        "fun loud(b: bool) -> bool { show b; give b; }\n"
        "show loud(false) and loud(true); show loud(true) or loud(false);",
        "false\nfalse\ntrue\ntrue\n", 0),
    "trap keeps earlier output": (
        'show "before"; let z = 0; show 1 / z; show "after";', "before\n", 1),
    "unused trap still traps": ("let z = 0; let unused = 1 % z;", "", 1),
    "negative exponent": ("let n = -1; show 2 ** n;", "", 1),
    "smallest int": (
        "let low = -9223372036854775807 - 1; let m = -1; show low / m, low % m, -low;",
        "-9223372036854775808 0 -9223372036854775808\n", 0),
    "loop bounds run once": (
        "fun n() -> int { show \"asked\"; give 2; }\neach i in 0..n() { show i; }",
        "asked\n0\n1\n", 0),
    "text": ('show "tab\\ and 100% caf\u00e9", true;', "tab\\ and 100% caf\u00e9 true\n", 0),
}


class EndToEndTests(unittest.TestCase):
    def test_programs(self):
        for name, (source, stdout, status) in PROGRAMS.items():
            with self.subTest(name):
                self.assertEqual(interpret(source)[:2], (stdout, status))
                self.assertEqual(compare_all(source)[0], "")

    def test_examples_agree(self):
        for name in ("hello", "area", "primes", "pi"):
            with self.subTest(name):
                problem, result = compare_all((EXAMPLES / f"{name}.tan").read_text())
                self.assertEqual(problem, "")
                self.assertEqual(result[1], 0)

    def test_deep_recursion_compiles(self):
        source = "fun down(n: int) -> int { if n == 0 { give 0; } give 1 + down(n - 1); } show down(3000);"
        self.assertEqual(compile_and_run(source, True, "-O0")[0], "3000\n")

    def test_random_programs_agree(self):
        for seed in range(40):
            with self.subTest(seed=seed):
                self.assertEqual(compare_all(generate(seed))[0], "")


class OptimizerTests(unittest.TestCase):
    def test_area_shrinks(self):
        source = (EXAMPLES / "area.tan").read_text()
        before = count_instructions(driver.to_ir(source, optimized=False))
        after = count_instructions(driver.to_ir(source, optimized=True))
        self.assertEqual((before, after), (33, 11))

    def test_constants_fold_all_the_way(self):
        top = driver.to_ir("let a = 6; let b = a * 7; if b == 42 { show b; } else { show 0; }")[-1]
        self.assertEqual([str(i) for b in top.blocks for i in b.instrs], ["show 42", "give"])

    def test_float_times_zero_is_left_alone(self):
        ir = str(driver.to_ir("fun f(x: float) -> float { give x * 0.0; } show f(1.0);")[0])
        self.assertIn("* 0.0", ir)


if __name__ == "__main__":
    unittest.main()
