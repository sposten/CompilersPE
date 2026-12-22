"""Run one program every way we know how, and compare."""
from __future__ import annotations

import io
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tansy import driver
from tansy.diagnostics import RuntimeTrap
from tansy.interp import Interpreter

# (name, use Tansy's optimizer?, clang level)
BUILDS = [("plain -O0", False, "-O0"), ("opt -O0", True, "-O0"), ("opt -O2", True, "-O2")]


def runtime_object() -> str:
    """Compile runtime.c once per session instead of once per program."""
    global _runtime
    if _runtime is None:
        _runtime = tempfile.TemporaryDirectory()
        subprocess.run(["clang", "-O2", "-c", str(driver.RUNTIME_C), "-o",
                        _runtime.name + "/runtime.o"], check=True)
    return _runtime.name + "/runtime.o"


_runtime = None


def interpret(source: str) -> tuple:
    out = io.StringIO()
    try:
        Interpreter(driver.front_end(source), out).run()
    except RuntimeTrap as trap:
        return out.getvalue(), 1, f"runtime error: {trap}\n"
    return out.getvalue(), 0, ""


def compile_and_run(source: str, optimized: bool, level: str) -> tuple:
    with tempfile.TemporaryDirectory() as tmp:
        exe = str(Path(tmp) / "program")
        driver.build(source, exe, optimized, level, runtime_object())
        done = subprocess.run([exe], capture_output=True, text=True, timeout=30)
        return done.stdout, done.returncode, done.stderr


def compare_all(source: str) -> tuple:
    """Return (problem or "", the interpreter's result)."""
    expected = interpret(source)
    for name, optimized, level in BUILDS:
        got = compile_and_run(source, optimized, level)
        if got != expected:
            return f"interpreter: {expected}\n{name}: {got}", expected
    return "", expected
