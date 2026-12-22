# CompilersPE — The "Pro Enough" Guide to Compiler Design

A friendly, practical guide to how compilers work, for students and working programmers: worked-by-hand theory, then a complete small language (Tansy) that you build from lexer to native executable.

## Files in This Repository

- **[`pro-enough-compilers-guide.md`](pro-enough-compilers-guide.md)** — Full Markdown source.
- **[`pro-enough-compilers-guide.html`](pro-enough-compilers-guide.html)** — Standalone, offline, print-ready HTML handout.
- **[`pro-enough-compilers-guide.pdf`](pro-enough-compilers-guide.pdf)** — Ready-to-share PDF version.
- **[`code/tansy/`](code/tansy/)** — The Tansy compiler and interpreter (Python standard library only, plus `clang` for native builds).
- **[`code/examples/`](code/examples/)** — Tansy programs, including two that show off the error messages.
- **[`code/theory/`](code/theory/)** — Programs that check the guide's automata, FIRST/FOLLOW sets, parse tables, SSA, register allocation and type inference.
- **[`code/tests/`](code/tests/)** — The test suite, the differential fuzzer and the mutation tester.
- **`code/bison_calc/`, `code/c/`, `code/jit/`** — Side examples for Bison, undefined behavior and loops, and a JIT.
- **[`figures/`](figures/)** — SVG figures and `make_figures.py`, the script that regenerates them.

## What's Inside

1. **Part 1: The Big Picture** — Why learn compilers (and a 90-second history), the pipeline in one line of code, interpreters, compilers, transpilers and JITs, a compiler lab, and how to read the Dragon Book alongside this guide.
2. **Part 2: The Front End: From Text to Meaning** — Tokens, regular expressions and automata, grammars, FIRST and FOLLOW, recursive descent, Pratt parsing, LR tables, parser generators, scope, type checking, type inference and error messages.
3. **Part 3: The Middle: IR and Optimization** — Control-flow graphs, SSA, data-flow analysis, the classic optimizations, LLVM IR and MLIR, and undefined behavior.
4. **Part 4: Build a Language: Tansy, End to End** — Lexer, parser, checker, interpreter, IR, LLVM output, three optimization passes, then tests, fuzzing and a speed comparison.
5. **Part 5: The Back End and the Real World** — Instruction selection, register allocation, calling conventions, linkers and garbage collectors, JITs, language servers, trusting your compiler, machine-learning compilers, and a debugging playbook.
6. **Appendix A:** The "Pro Enough" Compiler Design Cheat Sheet.
7. **Appendix B:** A–Z Glossary.
8. **Appendix C:** Where to Learn More.
9. **Appendix D:** Answers to the Try It Yourself Problems.

## Try Tansy

```bash
cd code
python3 -m tansy run examples/hello.tan
python3 -m tansy build examples/collatz.tan -o collatz && ./collatz
python3 -m unittest discover -s tests
```

Needs Python 3.9 or later and `clang`.

## Build

```bash
~/Claude/pe-guides-kit/.venv/bin/python ~/Claude/pe-guides-kit/build_guide.py pro-enough-compilers-guide.md
```

Regenerate the figures with `uv run --no-project --with matplotlib python figures/make_figures.py`.

## Read It Online

The latest edition of every guide in the series is at **[proenough.com/guides](https://proenough.com/guides/)**.

## Suggest a Change

Corrections and improvements are welcome. [Open an issue](../../issues/new/choose) to flag a mistake, or send a pull request that edits `pro-enough-compilers-guide.md` (the HTML and PDF are rebuilt after merging). See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the details.

## License

© 2026 Sam Posten, ProEnough LLC. Licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (see [`LICENSE`](LICENSE)). You're free to read, print, share, and adapt it, including for classes and workshops, as long as you credit "Sam Posten, ProEnough LLC (proenough.com)" and share adapted versions under the same license.
