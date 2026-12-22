"""Command line:  python -m tansy <command> file.tan [options]"""
from __future__ import annotations

import argparse
import sys
import threading
from pathlib import Path

from . import driver
from .diagnostics import CompileError, RuntimeTrap
from .interp import Interpreter
from .lexer import tokenize
from .parser import parse
from .syntax import dump


def main() -> int:
    cli = argparse.ArgumentParser(prog="tansy")
    cli.add_argument("command", choices=["run", "tokens", "ast", "check", "ir", "llvm", "build"])
    cli.add_argument("file")
    cli.add_argument("--no-opt", action="store_true", help="skip Tansy's own optimizer")
    cli.add_argument("-O", dest="level", default="2", help="clang's optimization level")
    cli.add_argument("-o", dest="output", help="name of the program to build")
    args = cli.parse_args()
    source = Path(args.file).read_text(encoding="utf-8")
    try:
        if args.command == "tokens":
            for t in tokenize(source):
                print(f"{t.span.line}:{t.span.col}\t{t.kind}\t{t.text}")
        elif args.command == "ast":
            print(dump(parse(tokenize(source))))
        elif args.command == "check":
            driver.front_end(source)
            print("ok")
        elif args.command == "ir":
            print("\n\n".join(map(str, driver.to_ir(source, not args.no_opt))))
        elif args.command == "llvm":
            print(driver.to_llvm(source, not args.no_opt))
        elif args.command == "build":
            output = args.output or str(Path(args.file).with_suffix(""))
            driver.build(source, output, not args.no_opt, "-O" + args.level)
        else:
            Interpreter(driver.front_end(source)).run()
    except CompileError as error:
        print("\n\n".join(d.render(source, args.file) for d in error.diagnostics),
              file=sys.stderr)
        return 1
    except RuntimeTrap as trap:
        sys.stdout.flush()
        print(f"runtime error: {trap}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Deep recursion in a Tansy program is deep recursion here too, so give
    # ourselves a big stack: a thread's size can be chosen, the main one can't.
    sys.setrecursionlimit(200_000)
    threading.stack_size(512 * 1024 * 1024)
    status = []
    worker = threading.Thread(target=lambda: status.append(main()))
    worker.start()
    worker.join()
    sys.stdout.flush()
    sys.exit(status[0] if status else 2)
