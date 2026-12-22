"""Compile a Tansy program in memory and call one of its functions. No clang, no files.

    uv run --no-project --with llvmlite python jit/jit_tansy.py
"""
import ctypes
import sys
import time
from pathlib import Path

import llvmlite.binding as llvm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tansy import driver

llvm.initialize_native_target()
llvm.initialize_native_asmprinter()

# The program must not need runtime.c: no `show`, no `**`, no unguarded division.
SOURCE = """
fun fib(n: int) -> int {
    if n < 2 { give n; }
    give fib(n - 1) + fib(n - 2);
}
"""

start = time.perf_counter()
module = llvm.parse_assembly(driver.to_llvm(SOURCE))
machine = llvm.Target.from_default_triple().create_target_machine(opt=2)
options = llvm.create_pipeline_tuning_options(speed_level=2)
builder = llvm.create_pass_builder(machine, options)
builder.getModulePassManager().run(module, builder)
engine = llvm.create_mcjit_compiler(module, machine)
engine.finalize_object()
address = engine.get_function_address("t_fib")        # a plain machine address
fib = ctypes.CFUNCTYPE(ctypes.c_int64, ctypes.c_int64)(address)
ready = time.perf_counter()
answer = fib(30)
done = time.perf_counter()
print(f"compiled in {(ready - start) * 1000:.1f} ms")
print(f"fib(30) = {answer} in {(done - ready) * 1000:.2f} ms")


def py_fib(n):
    return n if n < 2 else py_fib(n - 1) + py_fib(n - 2)


start = time.perf_counter()
assert py_fib(30) == answer
print(f"the same function in plain Python: {(time.perf_counter() - start) * 1000:.0f} ms")
