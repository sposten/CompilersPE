"""Test the tests: plant one bug at a time and see who notices.   python tests/mutants.py"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
MUTANTS = [
    ("`**` groups to the left", "parser.py", '"**": (101, 100)', '"**": (100, 101)'),
    ("folder treats x - y as y - x", "opt.py", '{"+", "*", "==", "!="}', '{"+", "-", "*", "==", "!="}'),
    ("floats compared at 10 digits", "ir.py", "return repr(self.value) if", "return '%.10g' % self.value if"),
    ("x * 0.0 folded to 0", "opt.py", 'instr.dst.type == "int":', 'instr.dst.type in ("int", "float"):\n'
     '        if op == "*" and any(isinstance(a, Const) and a.value == 0 for a in args):\n'
     '            return Const(0.0 if instr.dst.type == "float" else 0, instr.dst.type)'),
    ("dead stores ignore other blocks", "opt.py", "live = set(live_out[block.label])", "live = set()"),
    ("unused divisions deleted", "opt.py", 'MAY_TRAP = {"/", "%", "**"}', "MAY_TRAP = set()"),
    ("float != wrong for NaN", "llvm.py", "fcmp une", "fcmp one"),
    ("user names clash with ours", "llvm.py", "%v.", "%"),
    ("no guard on INT_MIN / -1", "llvm.py", "select i1 %minus{n}, i64 1,", "select i1 false, i64 1,"),
]


def passes(folder: str, *command) -> bool:
    try:
        return subprocess.run([sys.executable, *command], cwd=folder, timeout=300,
                              capture_output=True).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def main():
    rounds = os.environ.get("FUZZ", "60")
    print(f"{'planted bug':<34}{'hand-written tests':<21}fuzzer ({rounds} programs)")
    for name, file, old, new in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(CODE, tmp + "/code", ignore=shutil.ignore_patterns("__pycache__"))
            target = Path(tmp) / "code" / "tansy" / file
            text = target.read_text()
            assert old in text, name
            target.write_text(text.replace(old, new))
            tests = Path(tmp) / "code" / "tests" / "test_tansy.py"
            tests.write_text(tests.read_text().replace("range(40)", "range(0)"))
            hand = passes(tmp + "/code", "-m", "unittest", "tests/test_tansy.py")
            fuzz = passes(tmp + "/code", "tests/fuzz.py", rounds, "5000")
        print(f"{name:<34}{'missed' if hand else 'CAUGHT':<21}{'missed' if fuzz else 'CAUGHT'}",
              flush=True)


if __name__ == "__main__":
    main()
