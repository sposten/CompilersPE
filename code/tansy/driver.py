"""Glues the phases together."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from .checker import check
from .ir import lower
from .lexer import tokenize
from .llvm import emit
from .opt import optimize
from .parser import parse

RUNTIME_C = Path(__file__).with_name("runtime.c")


def front_end(source: str):
    return check(parse(tokenize(source)))


def to_ir(source: str, optimized: bool = True):
    functions = lower(front_end(source))
    return optimize(functions) if optimized else functions


def to_llvm(source: str, optimized: bool = True) -> str:
    return emit(to_ir(source, optimized))


def build(source: str, output: str, optimized: bool = True, level: str = "-O2",
          runtime=RUNTIME_C):
    """Compile to a native executable with clang."""
    clang = os.environ.get("CLANG", "clang")
    with tempfile.TemporaryDirectory() as tmp:
        ll = Path(tmp) / "program.ll"
        ll.write_text(to_llvm(source, optimized), encoding="utf-8")
        subprocess.run([clang, level, "-Wno-override-module", str(ll), str(runtime),
                        "-lm", "-o", output], check=True)
