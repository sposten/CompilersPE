"""Time the example programs three ways.   python bench.py"""
import io
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from tansy import driver
from tansy.interp import Interpreter

HERE = Path(__file__).resolve().parent


# (program, text to replace, replacement): bigger inputs, so there's something to time
WORK = [("collatz", "", ""), ("fib", "fib(25)", "fib(30)"),
        ("primes", "20000", "100000"), ("pi", "300000", "3000000")]


def best(action, repeats):
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        action()
        times.append(time.perf_counter() - start)
    return min(times)


def main():
    print(f"{'program':<9}{'interpreter':>13}{'native -O0':>13}{'opt + -O0':>13}"
          f"{'opt + -O2':>13}{'compile':>10}")
    with tempfile.TemporaryDirectory() as tmp:
        empty = tmp + "/empty"
        driver.build("", empty)
        launch = lambda exe: best(lambda: subprocess.run([exe], stdout=subprocess.DEVNULL), 20)
        base = launch(empty)              # what it costs just to start a process
        for name, old, new in WORK:
            source = (HERE / "examples" / f"{name}.tan").read_text()
            source = source.replace(old, new) if old else source
            tree = driver.front_end(source)
            slow = best(lambda: Interpreter(tree, io.StringIO()).run(), 2)
            row = [slow]
            for optimized, level in ((False, "-O0"), (True, "-O0"), (True, "-O2")):
                exe = f"{tmp}/{name}"
                compile_time = best(lambda: driver.build(source, exe, optimized, level), 1)
                row.append(max(0.0, launch(exe) - base))
            print(f"{name:<9}" + "".join(f"{t * 1000:>10.2f} ms" for t in row)
                  + f"{compile_time * 1000:>7.0f} ms")
        print(f"(process start-up, already subtracted: {base * 1000:.2f} ms)")


if __name__ == "__main__":
    main()
