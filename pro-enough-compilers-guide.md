# The "Pro Enough" Guide to Compiler Design

**By Sam Posten, ProEnough LLC** · [proenough.com](https://proenough.com) · Edition 1.0 (December 2026) · Free under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

Welcome! You've run a compiler thousands of times. You typed a command, text went in, a program came out, and somewhere in between was a box that everyone agreed was brilliant and nobody at the table could explain. This guide opens the box.

It's for students and working programmers who can already write a bit of Python and have seen some C. You don't need a theory course first. When a piece of theory earns its place (regular expressions as machines, grammars, graphs), we build it here, work it by hand once, and then check the hand work with code.

**Pro enough here means** you can explain what each stage of a compiler does and why it exists, read the intermediate code and assembly a real compiler prints, build a small language that actually runs, and debug it when it's wrong. It doesn't mean you'll out-optimize LLVM. Almost nobody does that alone, and you don't have to.

**How the guide is laid out.** Part 1 is the big picture and your lab setup. Part 2 is the *front end*: turning text into a checked tree. Part 3 is the *middle*: intermediate representations and optimization. Part 4 is the running project: you build **Tansy**, a small original language, from an empty folder to a native program, with an interpreter, an optimizer and a test suite that makes them argue with each other. Part 5 is the back end and the real world: registers, linkers, garbage collectors, JITs, editors, testing, machine-learning compilers, and a playbook for when your compiler is wrong. The appendices are a cheat sheet, a glossary, a reading list, and answers to the exercises.

Many people's first contact with this subject is a famous textbook with a dragon on the cover. If that's you, Section 5 maps this guide onto it chapter by chapter.

**Helpful companions:** *The "Pro Enough" Guide to Python* and *The "Pro Enough" Guide to C* for the two languages we use, and *The "Pro Enough" Guide to Discrete Math* for sets, graphs and automata. None is required.

*Last updated: December 2026. The ideas here are decades old and stable. Tool versions, LLVM's textual IR and the state of the various JITs move every few months, so double-check those.*

---

## Part 1: The Big Picture

<style>p:has(> img) { break-after: avoid; page-break-after: avoid; }</style>

### 1. Why Learn Compilers? (And the 90-Second History Lesson)

#### Why You'll Actually Use It

Most people who learn this never work on a C++ compiler. They use it anyway:

- **Small languages are everywhere.** Config files, query filters, template engines, spreadsheet formulas, game scripts, feature-flag rules. Sooner or later someone on your team parses one with a pile of string splits. You'll be the one who does it properly in an afternoon.
- **Tools are compilers in disguise.** Linters, formatters, bundlers, code search, autocomplete and refactoring all start by building a syntax tree.
- **You'll stop fearing the layer below.** Once you've seen how `a[i]` becomes instructions, performance advice stops being folklore.
- **You'll read error messages differently,** because you'll know which stage is talking.
- **It's the best tour of computer science there is.** Automata, graphs, hashing, recursion, fixed points and hardware, all pulling on one rope.

#### The 90-Second Origin Story

1. **1951–1952, "automatic programming."** Grace Hopper's A-0 system for the UNIVAC took a list of subroutine codes, fetched the routines and stitched them into a program. By today's words it was closer to a linker and loader than a compiler, and historians argue about who was first, but it put the word and the idea on the map: let the machine do the clerical work of programming.
2. **1957, FORTRAN.** John Backus's team at IBM shipped a compiler for the IBM 704. Programmers assumed that machine-written code would be too slow to bother with, so the team made it *optimize*, and it got close enough to handwritten assembly to win the argument. Compilers have been judged on speed ever since.
3. **The 1960s and 1970s, theory shows up.** Chomsky's grammars from linguistics turned out to describe programming languages neatly. Donald Knuth worked out LR parsing in 1965. At Bell Labs, `lex` and Stephen C. Johnson's `yacc` turned that theory into tools anyone could use. Frances Allen's work at IBM laid out how to analyze and optimize whole programs; she received the 2006 Turing Award.
4. **1987, GCC.** Richard Stallman released the GNU C Compiler, a free compiler that grew to support many languages and many processors.
5. **2000 onward, LLVM.** Chris Lattner and Vikram Adve started LLVM at the University of Illinois as a set of reusable compiler *libraries* built around one well-defined intermediate language. Clang, Swift, Rust and Julia use it, and so will we.
6. **2020, the authors get their due.** Alfred Aho and Jeffrey Ullman, whose textbook taught several generations, shared the Turing Award for this field's foundations.

The shape of the story: people didn't trust compilers, then compilers got good, and then compilers became *kits* you can build on. That last step is why this guide can end with native code instead of a promise.

> **Try It Yourself (5 mins):** List every program you used today that must turn structured text into something else: your browser, a shell, a spreadsheet, a JSON reader, a search box with `from:` filters. Pick one and write down what its "tokens" might be.

### 2. The Pipeline: One Line, Five Forms

Why not go straight from text to machine code in one leap? Because the gap is too wide. A compiler crosses it the way you'd cross a river on stones: each stage does one kind of thinking and hands the next stage something easier to think about.

![One assignment statement shown as source text, tokens, a tree, intermediate code and machine code, with the stage that converts each form to the next](figures/five_forms.svg)

*Figure 1. The same line at five stages. Every arrow is a phase with one job.*

| Phase | Takes | Produces | The question it answers |
| :--- | :--- | :--- | :--- |
| **Lexer** (scanner) | Characters | Tokens | What are the words? |
| **Parser** | Tokens | Syntax tree (AST) | How do the words group? |
| **Checker** (semantic analysis) | Tree | Tree with types, or errors | Does this mean anything? |
| **Lowering** | Checked tree | Intermediate representation (IR) | What are the steps? |
| **Optimizer** | IR | Better IR | Can we do less work? |
| **Code generator** | IR | Assembly or machine code | How does *this* chip do it? |

People group these into three ends (yes, three). The **front end** knows about the language. The **back end** knows about the processor. The **middle end** knows about neither, and that's its superpower.

```mermaid
flowchart LR
    C["C front end"] --> IR["Shared IR + optimizer"]
    R["Rust front end"] --> IR
    T["Your language"] --> IR
    IR --> X["x86-64 back end"]
    IR --> A["ARM64 back end"]
    IR --> W["WebAssembly back end"]
```

Without a shared middle, *m* languages on *n* chips would need *m × n* compilers. With it you write *m + n* pieces. In Part 4 you'll write one front end and inherit LLVM's whole right-hand side of that picture.

#### Things the Diagram Hides

- **There's a driver on top.** When you type `clang main.c`, a small program runs the real compiler, maybe an assembler, and then a linker. `clang -### main.c` prints the commands without running them.
- **Real phases overlap.** C's grammar is infamous for needing to know whether a name is a type before it can parse a line, so C parsers consult the symbol table as they go.
- **Order isn't sacred.** Optimizers run dozens of passes, some of them several times.

> **Try It Yourself (5 mins):** Write a file `sq.c` containing `int sq(int x) { return x * x; }`, then look at it at three stages:
> ```bash
> clang -fsyntax-only -Xclang -ast-dump sq.c | tail -8
> clang -O1 -S -emit-llvm -o - sq.c
> clang -O1 -S -o - sq.c
> ```
> Find the multiplication in each one. What is it called at each stage?

### 3. Interpreters, Compilers, Transpilers and JITs

"Is Python compiled or interpreted?" is a trick question, because those words describe *implementations*, not languages. Think of a recipe written in French. You can have a friend read it aloud and translate each step while you cook (interpreter), get the whole thing translated and printed before you start (compiler), have it translated into Spanish because your cook reads Spanish (transpiler), or start with the friend and have them write down the steps you keep repeating (JIT).

| Kind | What it does | Example | Good at | Pays for it with |
| :--- | :--- | :--- | :--- | :--- |
| **Tree-walking interpreter** | Visits the syntax tree and does what each node says | Many small config and script languages | Simplicity | Speed |
| **Bytecode interpreter** | Compiles to compact instructions for an imaginary machine, then loops over them | CPython, Lua | Portability, quick start | Still a dispatch step per instruction |
| **Ahead-of-time (AOT) compiler** | Translates everything before you run | Clang, `rustc`, Go | Speed of the result | A build step |
| **Transpiler** | Source to source, at a similar level | TypeScript to JavaScript | Reusing someone else's platform | Debugging two languages |
| **Just-in-time (JIT) compiler** | Watches the program run and compiles the hot parts | V8, the JVM, LuaJIT | Speed plus flexibility | Memory, warm-up, complexity |

So: CPython *compiles* your file to bytecode and then *interprets* the bytecode. Recent versions also contain an experimental JIT, off by default as of Python 3.15. All three words apply.

You can see that hidden compile step right now:

```bash
python3 -c "import dis; dis.dis(compile('area = w * 2 + 1', 'demo', 'exec'))"
```

You'll get a list of small steps: load `w`, load 2, multiply, load 1, add, store `area`. That's the "IR" row of Figure 1, wearing Python's clothes.

> [!NOTE]
> **A useful test:** ask what's left when the program runs. If the language's own implementation has to be present to execute your code, you're using an interpreter or a JIT. If you can copy the output file to a similar machine and run it alone, you had an AOT compiler (perhaps with a runtime library baked in, Section 35).

> **Try It Yourself (5 mins):** Sort these into the table: a regular-expression library, a Java program, a Rust program, a spreadsheet's formula engine, a Sass-to-CSS tool. One of them could honestly go in more than one row. Which one, and why?

### 4. Setting Up Your Compiler Lab

You need two things: Python 3.9 or newer and `clang`. Tansy, the project in Part 4, uses only Python's standard library, and `clang` turns its output into a native program.

| System | How to get clang |
| :--- | :--- |
| macOS | `xcode-select --install` |
| Debian/Ubuntu | `sudo apt install clang` |
| Fedora | `sudo dnf install clang` |
| Windows | Use WSL with Ubuntu and follow the Ubuntu line |

Check both, then get the guide's code:

```bash
python3 --version
clang --version
git clone https://github.com/sposten/CompilersPE.git
cd CompilersPE/code
python3 -m tansy run examples/hello.tan
```

Any `clang` from the last few years works, as long as it's based on LLVM 15 or later (that's when the `ptr` type we use became standard). For this edition everything ran on an Apple silicon Mac with Apple's clang 21, and the examples using the separate `opt` tool used Homebrew's LLVM 23.1. LLVM ships a major version about every six months; 23.1 is the current series in December 2026. The project hasn't been run on Linux or Windows for this edition. It avoids Mac-only features, but please open an issue if something trips.

#### Three Tools to Keep Open

- **Compiler Explorer** (`godbolt.org`): type code on the left, see assembly from hundreds of compilers on the right, color-matched line by line. It's the best teacher in this field, and it's free.
- **`-S` and `-emit-llvm`:** the same trick offline. `clang -O2 -S file.c` writes assembly; add `-emit-llvm` for LLVM's IR.
- **A notebook and pencil.** Really. The algorithms in Parts 2 and 3 click when you push the tokens and states around by hand once. After that, let the computer do it.

#### What's in the Repository

| Folder | What's there |
| :--- | :--- |
| `code/tansy/` | The finished language: lexer, parser, checker, interpreter, IR, optimizer, LLVM emitter, runtime |
| `code/theory/` | Small programs that check every automaton, set and table in Parts 2, 3 and 5 |
| `code/tests/` | The test suite, the fuzzer, and a script that plants bugs to test the tests |
| `code/bison_calc/`, `code/c/`, `code/jit/` | Side examples for Sections 13, 23 and 36 |

> **Try It Yourself (10 mins):** Run the test suite with `python3 -m unittest discover -s tests` from the `code` folder. While it runs (it compiles a couple of hundred small programs), open Compiler Explorer, paste `int f(int x) { return x / 8; }`, and compare `-O0` with `-O2`. Why isn't there a divide instruction at `-O2`, and why is there more than just a shift?

### 5. Reading the Dragon Book Alongside This Guide

**Compilers: Principles, Techniques, and Tools** is by Alfred Aho, Monica Lam, Ravi Sethi and Jeffrey Ullman. Everyone calls it the **Dragon Book**, after the cover, where a knight takes on a beast labeled with the complexity of compiler design. The second edition came out in 2006. If you bought it, got to the chapter on parsing, and quietly put it on a shelf, you're in very good company.

#### What It's Great At

- **Completeness with precision.** Every algorithm is stated exactly, with its conditions. When you need to know *why* a construction works, or the edge case a blog post skipped, it's there.
- **Lexing and parsing theory.** Chapters 3 and 4 are still the reference treatment.
- **Data-flow analysis.** Chapter 9 gives you one framework that covers a whole family of analyses, and it's worth the climb.
- **The deep end.** Chapters 10 to 12, on parallelism, locality and whole-program analysis, cover ground most introductions skip.

#### Where This Guide Goes a Different Way

The book is organized for a course, and it takes theory first. It spends a lot of its early energy on parser *generators*. This guide gets to a running program sooner, teaches the hand-written parsing technique (Pratt) that many modern compilers use, puts SSA form near the center because today's compilers do, uses LLVM as a back end, and treats testing and error messages as first-class topics. In return, we skip proofs and give outlines where the book gives full chapters. Neither order is wrong. They answer different questions.

#### The Map

| Dragon Book (2nd ed.) | Topic | Here | Suggested way to read it |
| :--- | :--- | :--- | :--- |
| Ch. 1 Introduction | The structure of a compiler | §1–3 | Skim |
| Ch. 2 A Simple Syntax-Directed Translator | A tiny compiler end to end | §24–29 | Read it before or right after Part 4 and compare designs |
| Ch. 3 Lexical Analysis | Tokens, automata | §6–7 | Read after §7 for the proofs and the lexer-generator design |
| Ch. 4 Syntax Analysis | Grammars, LL, LR, yacc | §8–13 | The big one. Do §9 and §12 here by hand first, then go in |
| Ch. 5 Syntax-Directed Translation | Attaching meaning to grammar rules | §14 | Skim unless you use a parser generator heavily |
| Ch. 6 Intermediate-Code Generation | Three-address code, types | §15, §18, §28 | Read; it pairs well with our lowering code |
| Ch. 7 Run-Time Environments | Stacks, heaps, garbage collection | §34–35 | Read for garbage collection |
| Ch. 8 Code Generation | Instruction selection, registers | §32–33 | Read after §33 |
| Ch. 9 Machine-Independent Optimizations | Data-flow analysis, loops | §20–21 | The most rewarding chapter once you've done §20 |
| Ch. 10 Instruction-Level Parallelism | Scheduling | §32 (outline) | When you need it |
| Ch. 11 Optimizing for Parallelism and Locality | Loop transformations | §39 (pointer) | Advanced; useful for machine-learning compilers |
| Ch. 12 Interprocedural Analysis | Whole-program and pointer analysis | §21 (pointer) | Advanced |

#### The Other Classics

- **Crafting Interpreters** by Robert Nystrom builds one language twice, first as a tree-walker in Java and then as a bytecode virtual machine in C. The friendliest book in the field, and free to read online. If you read one book after this guide and want to *build*, make it this one.
- **Engineering a Compiler** by Keith Cooper and Linda Torczon (third edition, 2022) is the modern course text with the strongest coverage of optimization, SSA and register allocation. A great second textbook.
- **Modern Compiler Implementation** by Andrew Appel comes in ML, C and Java versions that share one plan: a complete compiler for a small language, chapter by chapter. The ML version is the one people get misty-eyed about.

> [!TIP]
> **Stuck in Chapter 4 of the Dragon Book?** Don't push through on willpower. Build Part 4 of this guide first. LR parsing is much easier to care about once you've written a parser and know what problem it solves.

> **Try It Yourself (5 mins):** If you own one of these books, look up "dominator" in its index and count the pages. Then decide which *one* chapter you'll read after finishing this guide, and write it on a sticky note. Reading a 1,000-page textbook cover to cover is a hobby; reading one chapter with a question in mind is a plan.

## Part 2: The Front End: From Text to Meaning

### 6. Tokens: Cutting Text into Words

A parser that worked on raw characters would spend its life worrying about spaces and comments. So the first phase, the **lexer** (also called a scanner or tokenizer), groups characters into **tokens**: the words and punctuation of the language. After it runs, `count = count + 1;  # tick` is six tokens, and nobody downstream ever thinks about whitespace again.

Each token carries three things:

- its **kind** (`name`, `int`, `+`, `while`),
- its **text** (sometimes called the *lexeme*), like `count`,
- its **position** in the source. Do this from day one. Error messages without line numbers are how compilers get a bad name.

#### Maximal Munch

How should `a**b` split? As `*` then `*`, or as one `**`? The near-universal rule is **maximal munch**: at each point, take the *longest* token that fits. It's why `whiled` is one name instead of the keyword `while` followed by `d`, and why `<=` isn't a less-than sign that wandered into an equals sign.

A second rule breaks ties. `while` matches both "keyword" and "name" at the same length, so keywords win. The common trick is to read a name first and then look it up in a set of reserved words, and that's what Tansy does.

Maximal munch is greedy, and greed has consequences. For years, C++ programmers had to write `vector<vector<int> >` with a space, because `>>` was munched as the right-shift operator. The language rules were changed in C++11 to let the parser sort it out. In C, `a---b` always means `a-- - b`, because the lexer takes `--` first and never looks back.

#### A Lexer in Twenty Lines

Python's `re` module can do the matching if you give each kind of token a named group:

```python
import re

TOKEN = re.compile(r"""
    (?P<skip>  \s+ | \#[^\n]* )
  | (?P<num>   [0-9]+ )
  | (?P<name>  [A-Za-z_][A-Za-z_0-9]* )
  | (?P<op>    \*\* | <= | [-+*/<=();] )
""", re.VERBOSE)

def lex(text):
    pos = 0
    while pos < len(text):
        match = TOKEN.match(text, pos)
        if match is None:
            raise SyntaxError(f"unexpected {text[pos]!r} at {pos}")
        if match.lastgroup != "skip":
            yield match.lastgroup, match.group()
        pos = match.end()

print(list(lex("size**2 <= 9  # fits?")))
```

```text
[('name', 'size'), ('op', '**'), ('num', '2'), ('op', '<='), ('num', '9')]
```

> [!CAUTION]
> **Python's `|` isn't maximal munch.** It takes the *first* alternative that matches, not the longest. That's why `\*\*` is listed before the single-character group. Swap them and `**` silently becomes two tokens. Tools like `flex` really do pick the longest match.

#### The Awkward Corners

Real languages have tokens that don't fit a clean pattern: nested comments, strings with `{expressions}` inside, Python's indentation (its lexer emits invisible INDENT and DEDENT tokens by keeping a stack of widths), and JavaScript's `/`, which starts either a division or a regular expression depending on what came before. Hand-written lexers handle these with a few extra variables, and that's one reason so many production lexers are hand-written.

> **Try It Yourself (10 mins):** (a) By hand, tokenize `x<=y**2` using maximal munch. (b) Predict what the lexer above does with `3abc`. Is that what you'd want? (c) Add support for decimal numbers like `2.5` without breaking `9`, and check that `2.5` is one token.

### 7. Regular Expressions Are Machines

You've used regular expressions for searching. Here they're a *specification*: a short, exact description of which strings count as an integer or a name. This section shows how a description turns into a machine that reads each character once and never backs up. It's the most satisfying bit of theory in the subject, because every step is mechanical. *(The Pro Enough Guide to Discrete Math introduces automata from the theory side.)*

#### Two Kinds of Machine

A **finite automaton** is a board game. You stand on a state, read a character, follow the arrow with that label, and repeat. If you're on an accepting state (drawn with a double circle) when the text runs out, the string matches.

- An **NFA** (nondeterministic) may have several arrows for one character, and free moves labeled ε ("epsilon") that consume nothing. Imagine being on several squares at once.
- A **DFA** (deterministic) has at most one arrow per character. One finger, one square. That's fast: a table lookup per character.

NFAs are easy to build from a regular expression. DFAs are easy to run. So we build the first and convert it to the second.

#### Worked Example: Binary Numbers Without Extra Zeros

Our pattern is `0|1(0|1)*`: either a lone `0`, or a `1` followed by any mix of digits. It accepts `0`, `1` and `1010`, and rejects `007`-style things like `01`.

**Step 1: Regex to NFA.** Ken Thompson's construction gives each piece one entrance and one exit, then glues pieces together with ε arrows: end-to-end for a sequence, a fork and a join for `|`, a loop and a bypass for `*`.

![NFA with 14 states: a top path for the lone 0 and a lower path for 1 followed by a loop over 0 and 1, joined by dashed epsilon arrows](figures/nfa.svg)

*Figure 2. The NFA for `0|1(0|1)*`. Dashed gray arrows are free ε moves; solid blue arrows read a character. The numbers come from the order in which the code creates states.*

It's bulky (14 states for a 9-character pattern) but no thought was required, which is the point.

**Step 2: NFA to DFA, by the subset construction.** The idea: *each DFA state stands for the set of NFA states you could be in.* Start with everything reachable from state 12 for free. That's called the **ε-closure**:

- **A** = closure of {12} = {0, 2, 12}.
- From A on `0`, only state 0 has a `0` arrow, to 1. The closure of {1} is {1, 13}. Call that **B**. It contains 13, the accepting state, so B accepts.
- From A on `1`: state 2 goes to 3, and the closure of {3} is {3, 4, 6, 8, 10, 11, 13}. Call that **C**. It accepts too.
- From B, nothing has an outgoing character arrow. Dead end: that's why `01` is rejected.
- From C on `0`: 4 goes to 5, and the closure is {4, 5, 6, 8, 9, 11, 13}, **D**. On `1`: 6 goes to 7, giving {4, 6, 7, 8, 9, 11, 13}, **E**.
- From D and from E, `0` leads to D and `1` leads to E. No new sets appear, so we're done.

| State | On `0` | On `1` | Accepts? |
| :--- | :--- | :--- | :--- |
| A (start) | B | C | no |
| B | – | – | yes |
| C | D | E | yes |
| D | D | E | yes |
| E | D | E | yes |

**Step 3: Shrink it.** C, D and E look suspiciously alike. **Minimization** starts by assuming that states are the same unless proven different, and splits groups only when forced:

1. Split by acceptance: {A} and {B, C, D, E}.
2. Within the second group, B has no way out on `0`, while C, D and E all stay in the group. So split: {A} {B} {C, D, E}.
3. C, D and E now go to the same groups on every character. No more splits. Done.

![The five-state DFA on the left, with states C, D and E marked for merging, and the three-state minimized DFA on the right](figures/dfa.svg)

*Figure 3. Five states become three. Once you've seen a 1, all that matters is that digits keep coming.*

The three states have plain-English meanings: "nothing yet," "just a zero," and "a number starting with 1." A minimal DFA often reads like that, and it's a good sanity check.

#### Letting the Computer Do It

The repository's `theory/automata.py` does all three steps for any small pattern. The heart of it is the subset construction, and it's as short as the explanation:

```python
def to_dfa(nfa: NFA) -> tuple:
    """The subset construction. Returns the DFA and which NFA states each name means."""
    alphabet = sorted({s for _, s, _ in nfa.edges if s is not None})
    first = nfa.closure({nfa.start})
    names, work, table = {first: "A"}, [first], {}
    while work:
        subset = work.pop(0)
        row = table[names[subset]] = {}
        for ch in alphabet:
            target = nfa.closure(nfa.move(subset, ch))
            if not target:
                continue
            if target not in names:
                names[target] = chr(ord("A") + len(names))
                work.append(target)
            row[ch] = names[target]
    accepting = {n for subset, n in names.items() if nfa.accept in subset}
    return DFA(table, "A", accepting, alphabet), {n: sorted(s) for s, n in names.items()}
```

Run `python3 theory/automata.py '0|1(0|1)*'` to print every set and table above. The tests also check the NFA, the DFA and the minimized DFA against Python's own `re` module on every binary string up to seven characters long.

#### What Regular Expressions Can't Do

A finite automaton has a fixed number of states and no other memory, so it can't count without limit. No true regular expression matches "any number of `(` followed by the same number of `)`." That's the exact spot where lexing stops and parsing starts. (Many regex *libraries* add features like backreferences that go beyond this, and they pay with worst-case behavior that a DFA never has.)

> **Try It Yourself (15 mins):** (a) By hand, build the DFA for `(0|1)*1` (binary strings ending in 1). You should need only two states after minimizing. (b) Check with `python3 theory/automata.py '(0|1)*1'`. (c) What do your two states mean in English?

### 8. Grammars, Ambiguity and Precedence

Tokens tell you the words. A **context-free grammar** tells you which sentences are legal and, more usefully, how they nest. It's a list of rewrite rules:

```text
Expr -> Expr + Expr
      | Expr * Expr
      | ( Expr )
      | num
```

Read `->` as "can be" and `|` as "or." Names like `Expr` that can be rewritten are **nonterminals**. Tokens like `+` and `num` are **terminals**: the end of the line. Because `Expr` appears inside itself, the rules can describe endlessly nested things, which regular expressions couldn't.

A **derivation** starts from `Expr` and applies rules until only tokens are left. Draw it as a tree and you have a **parse tree**. The tree is what we're after, because its shape decides what the program *means*.

#### One String, Two Trees

The grammar above has a flaw. Take subtraction, where it hurts the most:

![Two parse trees for 8 minus 3 minus 2: the left-leaning tree gives 3 and the right-leaning tree gives 7](figures/two_trees.svg)

*Figure 4. Same tokens, two trees, two answers. A grammar that allows both is ambiguous.*

A grammar is **ambiguous** if some string has more than one tree. For a programming language that's a bug in the spec. Two properties settle it:

- **Precedence:** which operator grabs harder. `*` beats `+`, so `1 + 2 * 3` is 7.
- **Associativity:** which way equals group. `-` groups to the left, so `8 - 3 - 2` is 3. Exponentiation usually groups to the right, so `2 ** 3 ** 2` is 2⁹ = 512.

#### Baking the Answer into the Grammar

The classic fix is one nonterminal per precedence level. Loose operators live near the top, tight ones near the bottom:

```text
Expr   -> Expr + Term | Expr - Term | Term        (left recursion: groups left)
Term   -> Term * Power | Term / Power | Power
Power  -> Atom ** Power | Atom                    (right recursion: groups right)
Atom   -> num | ( Expr )
```

To get a `+` underneath a `*`, you must go through the parentheses in `Atom`. That's exactly what we wanted. The recursion's side sets the associativity: `Expr` on the left of `-` lets the left side grow.

The other common approach is to leave the grammar short and ambiguous and state the precedence separately. `yacc` does it with `%left` lines (Section 13), and Pratt parsers do it with a table of numbers (Section 11). Same information, different place.

#### The Dangling Else

The other famous ambiguity: in `if a then if b then x else y`, which `if` owns the `else`? C says the nearest one, whatever your indentation claims. Tansy and many newer languages sidestep it by requiring braces around every body. Often the best fix for an ambiguity is a small change to the *syntax*, before anyone has written code in it.

> **Try It Yourself (10 mins):** Using the layered grammar, draw the parse tree for `2 * 3 - 4 - 1`. Then change one rule so that `-` groups to the right. What does the expression equal under each version?

### 9. FIRST and FOLLOW, Step by Step

You're standing at a fork in the grammar with one token in your hand. Which rule do you take? Two sets answer that, and they're the engine inside most table-driven parsers. Students meet them as an incantation. They're really just bookkeeping for two plain questions:

- **FIRST(X):** which tokens can an X *start* with? (And can X be empty? If so, put ε in the set.)
- **FOLLOW(X):** which tokens can come *right after* an X? (You need it when X might be empty: seeing a FOLLOW token is the hint that nothing is there.)

#### Our Example Grammar

This is a small slice of the Tansy syntax you'll meet in Part 4, with pipelines like `3 |> scale(2)` and function calls. ε means "nothing."

```text
0: Expr -> Atom Rest
1: Rest -> |> Atom Rest
2: Rest -> ε
3: Atom -> num
4: Atom -> id Args
5: Args -> ( List )
6: Args -> ε
7: List -> Expr More
8: List -> ε
9: More -> , Expr More
10: More -> ε
```

#### Computing FIRST

The rules: a terminal's FIRST is itself. For a rule `X -> A B C`, add FIRST(A) without ε. If A can be empty, also add FIRST(B), and so on. If they can *all* be empty, add ε. Keep going around until nothing changes.

- **Easy ones first.** Atom starts with `num` or `id`. Rest starts with `|>` or is empty. Args starts with `(` or is empty. More starts with `,` or is empty.
- **Expr** starts with an Atom, and an Atom is never empty, so FIRST(Expr) = {num, id}.
- **List** is an Expr followed by More, or nothing: {num, id, ε}.

The program walks the rules top to bottom, so it needs a second lap: on the first, `Expr` looked at `Atom` before `Atom` had been filled in. "Loop until nothing changes" is called iterating to a **fixed point**, and you'll meet it again in Section 20.

#### Computing FOLLOW

Start by putting the end-of-input marker `$` in FOLLOW of the start symbol. Then for every place a nonterminal X appears in the body of a rule `H -> ... X rest`:

1. Add FIRST(rest) without ε to FOLLOW(X).
2. If *rest* can be empty (or there isn't any), whatever follows H can follow X too, so add FOLLOW(H).

Walk through it:

- **Expr** is the start symbol: `$`. In rule 7, `List -> Expr More`: More can start with `,`, so add `,`. More can be empty, so add FOLLOW(List).
- **List** appears in `( List )`, so FOLLOW(List) = {`)`}. That gives Expr a `)`. So FOLLOW(Expr) = {`$`, `)`, `,`}.
- **Rest** ends rule 0, so FOLLOW(Rest) ⊇ FOLLOW(Expr) = {`$`, `)`, `,`}.
- **Atom** is followed by Rest: add `|>`. Rest can be empty: add FOLLOW(Expr) too. FOLLOW(Atom) = {`|>`, `$`, `)`, `,`}.
- **Args** ends rule 4, so it gets FOLLOW(Atom).
- **More** ends rule 7, so it gets FOLLOW(List) = {`)`}.

| Nonterminal | FIRST | FOLLOW |
| :--- | :--- | :--- |
| Expr | num, id | `$` `)` `,` |
| Rest | `\|>`, ε | `$` `)` `,` |
| Atom | num, id | `$` `)` `,` `\|>` |
| Args | `(`, ε | `$` `)` `,` `\|>` |
| List | num, id, ε | `)` |
| More | `,`, ε | `)` |

#### Turning Sets into a Parser

Now fill in a table: for nonterminal X and next token *t*, use rule `X -> body` if *t* is in FIRST(body), or if the body can be empty and *t* is in FOLLOW(X). This is real output from `python3 theory/grammar.py`; the numbers are rules and dots are syntax errors:

```text
      |>   num  id   (    )    ,    $
Expr  .    0    0    .    .    .    .
Rest  1    .    .    .    2    2    2
Atom  .    3    4    .    .    .    .
Args  6    .    .    5    6    6    6
List  .    7    7    .    8    .    .
More  .    .    .    .    10   9    .
```

Every box holds at most one rule, so a parser can always decide with one token of lookahead and never needs to back up. A grammar like that is called **LL(1)**: read **L**eft to right, build the **L**eftmost derivation, look **1** token ahead.

Try it on `num |> id ( num )`. Expr with `num`: rule 0. Atom with `num`: rule 3. Rest with `|>`: rule 1. Atom with `id`: rule 4. Args with `(`: rule 5, and so on until everything matches. The full sequence is 0, 3, 1, 4, 5, 7, 0, 3, 2, 10, 2.

> **Try It Yourself (15 mins):** Add a rule so lists can be written in brackets: `Atom -> [ List ]`. By hand, update FIRST and FOLLOW for every nonterminal. Is the grammar still LL(1)? Check yourself by editing `PIPE` in `theory/grammar.py`.

### 10. Recursive Descent: Parsers You Can Write by Hand

**Recursive descent** is the technique to know first. The whole idea fits in one sentence: *write one function per grammar rule, and let the call stack do the remembering.* Where the rule says a terminal, check for that token. Where it says a nonterminal, call that function. Where it offers a choice, look at the next token.

Here's the grammar of Section 9 as code. It returns nested tuples as a tree:

```python
def parse(tokens):
    tokens, pos = tokens + ["$"], 0

    def peek():
        return tokens[pos]

    def eat(expected):
        nonlocal pos
        if tokens[pos] != expected:
            raise SyntaxError(f"expected {expected}, found {tokens[pos]}")
        pos += 1

    def expr():                         # Expr -> Atom Rest
        left = atom()
        while peek() == "|>":           # Rest, written as a loop
            eat("|>")
            left = ("pipe", left, atom())
        return left

    def atom():                         # Atom -> num | id Args
        nonlocal pos
        word = peek()
        if word in ("|>", "(", ")", ",", "$"):
            raise SyntaxError(f"expected a value, found {word}")
        pos += 1
        if peek() == "(" and not word.isdigit():
            return ("call", word, *args())
        return word

    def args():                         # Args -> ( List )
        eat("(")
        items = []
        while peek() != ")":
            items.append(expr())
            if peek() != ",":
                break
            eat(",")
        eat(")")
        return items

    tree = expr()
    eat("$")
    return tree

print(parse("3 |> scale ( 2 , 5 ) |> show".split()))
```

```text
('pipe', ('pipe', '3', ('call', 'scale', '2', '5')), 'show')
```

Notice how the theory shows through. The `while` loop in `args` is a decision based on FOLLOW(List). The loop in `expr` is a decision based on FIRST(Rest). You'll rarely compute the sets on paper for a parser like this, but when it takes a wrong turn, asking "what can start this, and what can come after it?" finds the bug.

#### The Left-Recursion Trap

Try to transcribe `Expr -> Expr - Term` directly and you get a function whose first act is to call itself. It never reads a token and never returns. That's **left recursion**, and top-down parsers can't do it. Two cures:

- **Use a loop,** as `expr` does above: parse one item, then keep folding while you see the operator. The accumulated tree goes on the left, so you still get left associativity.
- **Rewrite the grammar** as `Expr -> Term Rest` and `Rest -> - Term Rest | ε`. This is the textbook transformation, and it's what the loop is doing in disguise. Beware: read naively, the rewritten tree leans right, so people who follow it literally get `8 - 3 - 2 = 7`.

#### When One Token Isn't Enough

Sometimes two choices start the same way: `name = value;` and `name(args);` both start with a name. You can peek at a second token (Tansy does that, once), parse the shared part first and then decide, or save your position and backtrack. Unlimited backtracking can be slow and gives vague errors, so keep it as a last resort.

> **Try It Yourself (15 mins):** (a) Paste the parser into a file and feed it `f ( 1 , ` (with the space-separated tokens). Is the error helpful? (b) Add the bracketed lists from the last exercise. (c) The loop in `args` accepts a trailing comma, as in `f ( 1 , )`, but the grammar in Section 9 doesn't. Find the reason, and decide which one you'd rather have.

### 11. Pratt Parsing: Precedence Without the Pain

Recursive descent has one annoyance. With ten precedence levels you write ten nearly identical functions, and parsing the number `7` calls all ten of them. In 1973 Vaughan Pratt published a tidier way, and it's now a favorite in hand-written parsers. If you take one parsing technique away from this guide, take this one.

#### Binding Power

Give each operator a number on each side saying how hard it pulls. An operand caught between two operators goes to whichever side pulls harder.

![Bar chart of binding powers around the operators minus, star and double star, with a pair of bars for each operator's left and right pull](figures/binding_power.svg)

*Figure 5. In `a - b * c ** d`, operand `b` is pulled with 61 from the left and 70 from the right, so it joins the `*`. Then `c` feels 71 against 101 and joins the `**`.*

Associativity comes for free. For left-associative `-`, the right side pulls slightly harder (60, 61). In `8 - 3 - 2`, the `3` feels 61 from its left and 60 from its right, so it goes left: `(8 - 3) - 2`. Flip the pair, as in (101, 100), and the operator groups to the right.

#### The Whole Algorithm

```python
POWER = {"+": (60, 61), "-": (60, 61), "*": (70, 71), "/": (70, 71), "**": (101, 100)}
NEGATE = 90

def parse(tokens, minimum=0):
    token = tokens.pop(0)                       # 1. something that starts an expression
    if token == "-":
        left = ("neg", parse(tokens, NEGATE))
    elif token == "(":
        left = parse(tokens, 0)
        tokens.pop(0)                           # the matching ")"
    else:
        left = token
    while tokens and tokens[0] in POWER:        # 2. keep absorbing operators...
        left_power, right_power = POWER[tokens[0]]
        if left_power < minimum:                # ...until one is too weak for us
            break
        operator = tokens.pop(0)
        left = (operator, left, parse(tokens, right_power))
    return left

for text in ("1 + 2 * 3", "8 - 3 - 2", "2 ** 3 ** 2", "- 2 ** 2", "( 1 + 2 ) * 3"):
    print(f"{text:<15}", parse(text.split()))
```

```text
1 + 2 * 3       ('+', '1', ('*', '2', '3'))
8 - 3 - 2       ('-', ('-', '8', '3'), '2')
2 ** 3 ** 2     ('**', '2', ('**', '3', '2'))
- 2 ** 2        ('neg', ('**', '2', '2'))
( 1 + 2 ) * 3   ('*', ('+', '1', '2'), '3')
```

`minimum` means "whoever called me is holding on to my left edge with this much force." Trace `8 - 3 - 2` once:

1. `parse(0)` reads `8`, sees `-` with left power 60. Since 60 ≥ 0, take it and call `parse(61)`.
2. `parse(61)` reads `3`, sees `-` with left power 60. Since 60 < 61, stop and return `3`.
3. Back in the first call, `left` is now `(8 - 3)`. The loop sees the second `-`, takes it, calls `parse(61)`, which reads `2`. Result: `((8 - 3) - 2)`.

#### Why People Love It

- **New operators are table rows.** Function calls, indexing and `?:` fit in too: a call is just an "operator" `(` with a very high left power.
- **Prefix and infix versions of one symbol** live in separate places, so unary and binary minus don't fight.
- **It mixes freely with recursive descent.** Use plain functions for statements and Pratt for expressions. That's Tansy, and it's a common shape in production.

You'll also see the name **precedence climbing**. It's the same algorithm in a slightly different outfit.

> **Try It Yourself (15 mins):** (a) Trace `2 ** 3 ** 2` the way we traced subtraction. Which comparison makes it group to the right? (b) Add `%` at the same level as `*`, and `<` at a level looser than `+`. (c) Someone sets `NEGATE = 110`. What does `- 2 ** 2` parse as now, and what would it equal?

### 12. LR Parsing: One Small Table, Worked by Hand

Top-down parsers guess a rule and check it. **LR parsers** work the other way: they read tokens onto a stack and wait until the top of the stack is unmistakably the complete right side of a rule, then swap it for the left side. (**L**eft to right, building a **R**ightmost derivation in reverse.) You'll probably never write one by hand. You should do one tiny example anyway, because this is what's inside `yacc`, `bison` and many tools you'll use, and because "shift/reduce conflict" is an error message you'll meet in the wild.

#### Four Moves

- **Shift:** push the next token.
- **Reduce:** the top of the stack matches a rule's body. Pop it and push the rule's head.
- **Accept:** the input is a complete sentence.
- **Error:** no entry in the table.

#### The Grammar and Its States

Left recursion is welcome here, which is a nice change:

```text
r1: E -> E - T
r2: E -> T
r3: T -> n
r4: T -> ( E )
```

How does the parser know when to reduce? It tracks its progress through every rule it might be in the middle of. An **item** is a rule with a dot marking how far we've got: `E -> E - . T` means "I've seen an E and a minus, and I'm hoping for a T." A **state** is a set of items that are all still possible.

To build the states, start from the item `E' -> . E` (an extra rule that means "the whole program") and repeat two steps:

- **Closure:** if the dot is in front of a nonterminal, add all of that nonterminal's rules with the dot at the start.
- **Goto:** for each symbol after a dot, move the dot across it. The resulting set is a new state, unless you've already seen it.

It's the subset construction from Section 7 again, with items in place of NFA states. Here's what falls out:

```text
state 0: E' -> . E
         E -> . E - T
         E -> . T
         T -> . n
         T -> . ( E )
state 1: E' -> E .
         E -> E . - T
state 2: E -> T .
state 3: T -> n .
state 4: T -> ( . E )
         E -> . E - T
         E -> . T
         T -> . n
         T -> . ( E )
state 5: E -> E - . T
         T -> . n
         T -> . ( E )
state 6: T -> ( E . )
         E -> E . - T
state 7: E -> E - T .
state 8: T -> ( E ) .
```

#### The Table

Now read off the actions. If the dot is before a terminal, **shift** and go to the state across that arrow. If the dot is at the end of a rule, **reduce** by it, but only when the next token is in FOLLOW of the rule's head. Here FOLLOW(E) and FOLLOW(T) are both {`-`, `)`, `$`}. (`s3` = shift and go to state 3, `r3` = reduce by rule 3; the columns after the bar say where to go after a reduction.)

```text
state -     n     (     )     $     | E   T
0     .     s3    s4    .     .     | 1   2
1     s5    .     .     .     acc   | .   .
2     r2    .     .     r2    r2    | .   .
3     r3    .     .     r3    r3    | .   .
4     .     s3    s4    .     .     | 6   2
5     .     s3    s4    .     .     | .   7
6     s5    .     .     s8    .     | .   .
7     r1    .     .     r1    r1    | .   .
8     r4    .     .     r4    r4    | .   .
```

#### Running It

Parsing `n - n - n`. The stack shows states with the symbols between them:

```text
0                       n - n - n $     shift, go to 3
0 n 3                   - n - n $       reduce T -> n
0 T 2                   - n - n $       reduce E -> T
0 E 1                   - n - n $       shift, go to 5
0 E 1 - 5               n - n $         shift, go to 3
0 E 1 - 5 n 3           - n $           reduce T -> n
0 E 1 - 5 T 7           - n $           reduce E -> E - T
0 E 1                   - n $           shift, go to 5
0 E 1 - 5               n $             shift, go to 3
0 E 1 - 5 n 3           $               reduce T -> n
0 E 1 - 5 T 7           $               reduce E -> E - T
0 E 1                   $               accept
```

Look at the seventh line. The stack holds `E - T` and the next token is another `-`. The table says *reduce now*, so the first subtraction is finished before the second begins. That's left associativity, decided by a table.

#### SLR, LALR, LR(1): Same Machine, Better Lookahead

These differ only in how carefully they decide when a reduction is allowed.

| Flavor | Reduce when the next token is... | States | Used by |
| :--- | :--- | :--- | :--- |
| **SLR** | in FOLLOW(head), anywhere in the grammar | Few | Teaching, and the table above |
| **LALR(1)** | a token that can follow *in this context*, with similar states merged | Same number as SLR | `yacc`, `bison` by default |
| **LR(1)** | exactly right for this precise context | Can be many more | Optional in `bison` (canonical and compressed forms) |

The repository has a three-line grammar (`NOT_SLR` in `theory/grammar.py`) that breaks SLR but not LALR, if you'd like to see the difference happen.

#### Conflicts

Feed the ambiguous `E -> E - E | n` to the table builder and one box gets two entries. In that state the items are `E -> E - E .` (reduce!) and `E -> E . - E` (shift!), with a `-` coming next. That's a **shift/reduce conflict**, and it's the two trees of Figure 4 showing up as a table with a crowded box. **Reduce/reduce** conflicts, where two different rules are both complete, usually mean that the grammar has a real design problem.

> [!TIP]
> **When a parser generator reports a conflict, don't ask "how do I silence it?"** Ask "what are the two ways to read this input?" `bison -Wcounterexamples` (Bison 3.7 and later) prints an example string with both readings.

> **Try It Yourself (15 mins):** (a) Using the table, trace `( n )` by hand. How many reductions are there? (b) Trace `n - )` and find where it fails. (c) Run `python3 theory/grammar.py` and compare.

### 13. Parser Generators, and Why So Many Compilers Skip Them

A **parser generator** reads a grammar and writes the parser for you. The pitch is great: a grammar is short, precise and checked for ambiguity. Here's a complete calculator, tested with the ancient Bison 2.3 that ships with macOS, so it should work with whatever you have.

The lexer rules, for `flex`:

```text
%{
#include <stdlib.h>
#define YYSTYPE double      /* must match calc.y */
#include "calc.tab.h"
%}
%option noyywrap nounput noinput
%%
[0-9]+(\.[0-9]+)?   { yylval = atof(yytext); return NUMBER; }
[ \t]+              { /* skip */ }
\n                  { return '\n'; }
.                   { return yytext[0]; }
%%
```

The grammar, for `bison`:

```text
%{
#include <math.h>
#include <stdio.h>
#define YYSTYPE double
int yylex(void);
void yyerror(const char *message) { fprintf(stderr, "calc: %s\n", message); }
%}

%token NUMBER
%left '-' '+'          /* lowest precedence first */
%left '*' '/'
%right NEG             /* unary minus: a name, not a real token */
%right '^'             /* binds tightest */

%%
input : /* nothing */
      | input line
      ;
line  : '\n'
      | expr '\n'      { printf("= %g\n", $1); }
      | error '\n'     { yyerrok; }
      ;
expr  : NUMBER
      | expr '+' expr  { $$ = $1 + $3; }
      | expr '-' expr  { $$ = $1 - $3; }
      | expr '*' expr  { $$ = $1 * $3; }
      | expr '/' expr  { $$ = $1 / $3; }
      | '-' expr %prec NEG { $$ = -$2; }
      | expr '^' expr  { $$ = pow($1, $3); }
      | '(' expr ')'   { $$ = $2; }
      ;
%%
int main(void) { return yyparse(); }
```

`$1` and `$3` are the values of the first and third symbols, and `$$` is the result. The `%left` and `%right` lines settle precedence, lowest first. Build it with `make` in `code/bison_calc` and try a few lines:

```text
calc: syntax error
= 3
= -4
= 512
= 12
```

(The two output streams are buffered separately, so the error for the fourth line may print out of order.) Delete the precedence lines and Bison reports 30 shift/reduce conflicts.

#### The Tools You'll Meet

| Tool | Method | Notes |
| :--- | :--- | :--- |
| **Bison** | LALR(1) by default; also LR(1) and GLR | The GNU version of `yacc`; 3.8.2 is the latest release |
| **flex** | DFA lexer | The usual partner for Bison |
| **ANTLR 4** | Adaptive LL(*) | One grammar, parsers in Java, Python, C#, JavaScript, C++, Go and more; friendly tooling |
| **tree-sitter** | Incremental GLR | Made for editors: updates the tree as you type and copes with broken code |
| **Lark**, **pest**, **Menhir** | Various | Popular choices in Python, Rust and OCaml |
| **PEG generators** | Ordered choice with memoization | No ambiguity by design: the first match wins, which can hide mistakes |

#### So Why Do Big Compilers Hand-Write Theirs?

GCC dropped its Bison C++ parser in version 3.4 and its C parser in 4.1, both in favor of hand-written recursive descent. Clang was hand-written from the start and says so proudly. Go and Rust use hand-written parsers, and Ruby's newer default parser, Prism, is hand-written with Pratt parsing at its core. The reasons repeat:

- **Error messages.** You know exactly what you were trying to parse when it failed, so you can say something useful.
- **Awkward grammars.** Real languages need context, and code handles special cases gracefully.
- **Recovery and tooling.** Editors need a tree even from broken code.
- **Speed and debugging.** It's plain code. You can step through it and profile it.

There are good counterexamples. CPython's parser has been *generated* from a PEG grammar since Python 3.9.

```mermaid
flowchart TD
    Q1("Is the format already standard (JSON, YAML, SQL)?") -- yes --> LIB["Use an existing library"]
    Q1 -- no --> Q2("Mostly for an editor or highlighter?")
    Q2 -- yes --> TS["tree-sitter"]
    Q2 -- no --> Q3("Grammar still changing a lot, or shared across languages?")
    Q3 -- yes --> GEN["Generator: ANTLR, Lark, Bison"]
    Q3 -- no --> Q4("Do error messages matter?")
    Q4 -- yes --> HAND["Hand-write: recursive descent + Pratt"]
    Q4 -- not much --> GEN
```

> [!NOTE]
> **Write the grammar down even if you hand-write the parser.** It's the spec, it's what your users will ask for, and running it through a generator once is a cheap way to find ambiguities you didn't know you had.

> **Try It Yourself (15 mins):** In `calc.y`, add a `%` operator (use `fmod`) at the same level as `*`. Which of these need a change: the lexer, the precedence list, the rules? Now swap the `%left '-' '+'` and `%left '*' '/'` lines and predict `1 + 2 * 3` before you run it.

### 14. Trees, Names and Scope

#### Parse Tree vs. Abstract Syntax Tree

A parse tree records every grammar step, including parentheses, semicolons and chains like Expr → Term → Power → Atom → 7. An **abstract syntax tree (AST)** keeps only what matters. The parentheses in `(1 + 2) * 3` leave no node behind; they already did their job by shaping the tree. Tools that must reproduce your source exactly, such as formatters, keep a **concrete syntax tree** with every comment and space.

Design the AST for the phases that will read it:

- **One node type per idea,** with named fields. `Binary(op, left, right)` beats a generic `Node(kind, children)` you have to index by number.
- **Put a source position on every node.** Every later error message depends on it.
- **Remove sugar early.** Tansy's pipe `x |> f(y)` is turned into the call `f(x, y)` right in the parser, so no later phase has heard of pipes. That's called **desugaring**.

Then every later phase is a **tree walk**: a function that handles one node by handling its children. You'll write three in Part 4 (the checker, the interpreter and the lowering), and they'll look like siblings.

#### Symbol Tables

The parser is happy with `retrun = totl + 1`. Something has to notice that neither name exists. That's **name resolution**, and its tool is the **symbol table**: a map from each name to what we know about it (type, mutable or not, where it was declared).

One flat dictionary isn't enough, because names have **scope**, the region where they're visible. The standard solution is a *stack* of dictionaries:

- entering a block pushes an empty dictionary,
- declaring a name writes to the top one,
- looking up a name searches from the top down,
- leaving the block pops, and its names vanish.

```python
scopes = [{"x": "int"}]              # outer block
scopes.append({"x": "float"})        # inner block declares its own x

def lookup(name):
    for scope in reversed(scopes):
        if name in scope:
            return scope[name]
    return None

print(lookup("x"))                   # the inner x hides the outer one
scopes.pop()
print(lookup("x"))
```

```text
float
int
```

An inner declaration hiding an outer one is **shadowing**. Some languages encourage it (Rust), some forbid parts of it (Java, for locals). Whatever you choose, choose on purpose.

This scheme is **lexical** (static) scoping: you can work out what a name means by reading the text around it. The alternative, **dynamic scoping**, searches the *callers* at run time. It was common in early Lisps, it still lives in Bash's `local`, and it makes programs hard to reason about.

#### Questions Your Language Must Answer

1. Can functions be used before they're defined? If yes, collect all the signatures in one pass and check the bodies in a second. Tansy does.
2. Can a function see variables outside it? If inner functions can escape with those variables, you need **closures**, and suddenly some locals must outlive the call that made them.
3. Is a name visible in its own initializer? (`let x = x + 1;`: the old `x`, or an error?)

> **Try It Yourself (10 mins):** Predict what this prints under lexical scoping and under dynamic scoping: `x = 1; def show(): print(x); def test(): x = 2; show(); test()`. Run it in Python (on separate lines) to see which kind Python has. Then try the same idea in Bash with `local x=2`.

### 15. Type Checking

A **type** is a promise about a value: what it is and what you may do with it. A **type checker** verifies the promises before the program runs. It's the cheapest bug-finder ever invented, and it feeds the back end too, since adding two integers and adding two floats are different instructions.

#### The Vocabulary

| Word | Meaning | Example |
| :--- | :--- | :--- |
| **Static** typing | Checked before running | C, Rust, Tansy |
| **Dynamic** typing | Checked while running; values carry their types | Python, JavaScript |
| **Sound** | If it passes, certain errors *can't* happen | The goal for many type systems |
| **Coercion** | A conversion the language does silently | `1 + 2.5` in C |
| **Nominal** | Types match by name | Java classes |
| **Structural** | Types match by shape | TypeScript, Go interfaces |

"Strong" and "weak" typing have no agreed meaning. If someone uses them, ask which of the rows above they have in mind.

#### Types Flow Up the Tree

Checking an expression is one recursive function. The leaves know their types; each parent combines its children's and either computes its own type or complains:

```python
RULES = {
    ("+", "int", "int"): "int", ("+", "float", "float"): "float",
    ("<", "int", "int"): "bool", ("<", "float", "float"): "bool",
}

def type_of(node, names):
    if isinstance(node, bool):  return "bool"        # before int: True is an int in Python
    if isinstance(node, int):   return "int"
    if isinstance(node, float): return "float"
    if isinstance(node, str):   return names[node]
    op, left, right = node
    key = (op, type_of(left, names), type_of(right, names))
    if key not in RULES:
        raise TypeError(f"can't use `{key[0]}` on {key[1]} and {key[2]}")
    return RULES[key]

print(type_of(("<", ("+", "n", 1), 10), {"n": "int"}))
try:
    type_of(("+", "n", 2.5), {"n": "int"})
except TypeError as error:
    print(error)
```

```text
bool
can't use `+` on int and float
```

Theory books write the same thing as inference rules. $\Gamma$ is the symbol table, and the line reads "if everything above holds, so does everything below":

$$\frac{\Gamma \vdash a : \text{int} \qquad \Gamma \vdash b : \text{int}}{\Gamma \vdash a + b : \text{int}}$$

That's one row of `RULES`. Don't let the Greek scare you off a good paper.

#### Statements Have Rules Too

- The condition of an `if` must be a bool. (C says any number will do, and `if (x = 5)` has been burning people ever since.)
- An assignment must match the variable's type, and the variable must be assignable.
- A function that promises a value must return one on *every* path. In general no compiler can decide this exactly, because it depends on what the program does. So checkers use a simple conservative rule, and sometimes reject a function you know is fine.

#### Stop the Cascade

If `totl` is misspelled, then `totl + 1` has no type, and neither does anything built on it. A naive checker reports every one. The fix is a special **error type** that agrees with everything: report the first problem, return "error," and let that value pass through every later rule in silence. One mistake, one message.

> **Try It Yourself (10 mins):** Extend `RULES` so `*` works like `+`, and `==` works on two values of any one type. Then decide: should `int + float` be allowed, giving `float`? Write down one argument on each side. (Hint: what is $2^{53} + 1$ as a double?)

### 16. Type Inference: How the Compiler Fills In the Blanks

In Tansy, `let n = 3;` needs no annotation: the checker computes the right side's type and gives it to `n`. That's **local inference**, and most modern languages have it. The deeper version, from the ML family of languages, can work out the types of whole *functions* with no annotations at all. It's called **Hindley–Milner**, and in outline it's a neat puzzle-solver.

#### The Detective's Method

1. **Give every unknown a name.** For `fn x. add x 1`, call the type of `x` *a*.
2. **Collect equations from how things are used.** `add` takes an int, and we passed it `x`, so *a* = int.
3. **Solve them by unification.** Match two types piece by piece. If one side is an unknown, fill it in. If both are concrete and different, that's a type error.
4. **Whatever is still unknown is generic.** For `fn x. x` there are no equations at all, so the type is *a → a*: it works for every type.

Unification is the heart of it. To unify `a -> int` with `bool -> b`, match the left sides (*a* = bool), then the right sides (*b* = int).

The repository's `theory/infer.py` is a complete version in about 100 lines. Here's what it works out, with no annotations anywhere:

```text
fn x. add x 1                             : int -> int
fn x. x                                   : a -> a
fn f. fn g. fn x. f (g x)                 : (a -> b) -> (c -> a) -> c -> b
let id = fn x. x in is_zero (id (id 3))   : bool
let id = fn x. x in (id is_zero) (id 3)   : bool
add true 1                                : type error: can't match int with bool
fn x. x x                                 : type error: infinite type: a = a -> b
```

Look at the third line. That function takes two functions and an input and applies one after the other. The computer deduced its full generic type just from how `f`, `g` and `x` are used.

Two lines deserve a comment:

- **`let` is where types become generic.** In the fifth example `id` is used once on a function and once on a number. That's allowed because each use of a `let`-bound name gets a fresh copy of its unknowns.
- **`fn x. x x` fails the occurs check.** It needs a type *a* that equals *a → b*, which would be infinitely long. The solver refuses rather than looping forever.

#### Why Doesn't Every Language Do This?

Because it gets along poorly with other things people like. Subtyping, overloading and implicit conversions all turn neat equations into harder constraints. Errors can surface far from the actual mistake, since the solver only notices when two distant facts collide. So Rust, Swift and others choose a middle path: annotate function signatures, infer inside the bodies. Signatures are documentation anyway.

> **Try It Yourself (10 mins):** By hand, infer the type of `fn f. fn x. f (f x)`. Start with *f* : *a*, *x* : *b*. What does the inner call tell you, and what does the outer one add? Check your answer by adding it to `EXAMPLES` in `theory/infer.py`.

### 17. Error Messages People Can Use

Most of the time, the compiler's user is someone whose program is *wrong*. For them, the error message is the product. Compilers have become much better at this in the past fifteen years, with Clang, Elm and Rust pushing everyone along, and it's one area where a tiny compiler can be just as good as a big one.

#### Anatomy of a Good One

This is real output from Tansy:

```text
error: `/` can't mix int and float
 --> examples/oops.tan:2:12
  |
2 |     give n / 2.0;
  |            ^
  = help: convert one side with `as float` or `as int`

error: can't assign to `width`
 --> examples/oops.tan:6:1
  |
6 | width = 12;
  | ^^^^^
  = help: declare it with `var` if it needs to change

error: unknown name `widht`
 --> examples/oops.tan:7:11
  |
7 | show half(widht);
  |           ^^^^^
  = help: did you mean `width`?
```

1. **What's wrong, in the user's words.** "Can't mix int and float," not "type mismatch in BinaryExpr."
2. **Where,** with the source line and a marker under the exact spot.
3. **What to do about it,** when you can be reasonably sure. A wrong suggestion is worse than none.

For misspelled names, suggest the closest match. It's three lines with Python's `difflib`, and it feels like magic to users.

#### Pointing at the Right Place

If a semicolon is missing at the end of line 1, the parser doesn't notice until it reads the first token of line 2. Pointing there is technically correct and maddening. Tansy's `expect` method knows this: when a closing token is missing, it points just past the *previous* token.

#### Recovering, So You Can Report More Than One

Stopping at the first error is honest but slow for the user. **Panic-mode recovery** is the simple, sturdy way to continue: when a statement fails to parse, throw away tokens until you reach something that plausibly starts afresh (a `;`, a `}`, a keyword like `let`), then carry on. The three mistakes in `examples/broken.tan`, one per line, are all found in a single run:

```text
error: expected `;` after the value, found `let`
 --> examples/broken.tan:1:10
  |
1 | let a = 1
  |          ^

error: expected `)` to close the parenthesis, found `;`
 --> examples/broken.tan:2:15
  |
2 | let b = (a + 2;
  |               ^

error: expected an expression, found `;`
 --> examples/broken.tan:3:10
  |
3 | show a * ;
  |          ^
```

The danger is **cascading errors**, where bad recovery reports nonsense that the user didn't cause. When in doubt, say less. Two more habits help: don't run the type checker on a tree that didn't parse, and use the error type from Section 15.

> [!WARNING]
> **Recovery loops must always move forward.** If recovery stops at a token without consuming it, and the statement parser then fails on that same token, you've built an infinite loop. An early version of Tansy's parser had exactly this bug: a stray `fun` inside a block hung it forever. A test that feeds it random junk tokens found it (Section 31).

> **Try It Yourself (10 mins):** Make a list of five mistakes in `examples/hello.tan` (drop a brace, misspell a name, swap a type, leave out an argument, forget `then`), try each one, and grade the message from 1 to 5. Pick the worst and improve it in `parser.py` or `checker.py`.

## Part 3: The Middle: IR and Optimization

### 18. Intermediate Code and Control-Flow Graphs

A syntax tree is a great shape for asking "what does this mean?" and a poor one for asking "can we do this faster?" Trees have dozens of node types, and the order in which things happen is implied rather than stated. So compilers translate the tree into an **intermediate representation (IR)**: a small, boring, explicit language that nobody would want to write by hand and every analysis loves to read.

#### Three-Address Code

The most common IR style is **three-address code (TAC)**. Each instruction does one thing, and names at most two inputs and one output. Nested expressions are flattened by inventing **temporaries**:

```text
give (a + b) * (a - 2);          %1 = a + b
                                 %2 = a - 2
                                 %3 = %1 * %2
                                 give %3
```

Structured control flow disappears as well. `if` and `while` become labels and jumps, which is all the hardware has anyway. Here's a loop from Tansy's own compiler:

```text
fun total(n: int) -> int
entry:
    s = 0
    %1 = n
    i = 0
    goto test1
test1:
    %2 = i
    %3 = %2 < %1
    if %3 goto body2 else done3
body2:
    %4 = i
    %5 = %4 % 2
    %6 = %5 == 1
    if %6 goto then4 else done6
then4:
    %7 = s
    %8 = i
    %9 = %7 + %8
    s = %9
    goto done6
done6:
    %10 = i
    %11 = %10 + 1
    i = %11
    goto test1
done3:
    %12 = s
    give %12
```

(Tansy writes a jump as `goto`, a two-way branch as `if ... goto ... else ...`, and a return as `give`.)

#### Basic Blocks

A **basic block** is a run of instructions with one way in (the top) and one way out (the bottom). If the first instruction runs, they all do. That makes life easy inside a block: no surprises, just a list. The listing above has six blocks, each starting with a label.

If you're handed a flat list of instructions, you find the blocks by marking **leaders**: the first instruction, every jump target, and every instruction right after a jump. Each block runs from one leader up to the next.

#### The Control-Flow Graph

Draw an arrow from each block to the blocks that might run next and you have the **control-flow graph (CFG)**. Nearly everything in Part 3 is a question about this graph.

```mermaid
flowchart TD
    E["entry: s = 0, i = 0"] --> T{"test: i < n ?"}
    T -- yes --> B{"body: i odd ?"}
    T -- no --> D["done: give s"]
    B -- yes --> A["then: s = s + i"]
    B -- no --> N["next: i = i + 1"]
    A --> N
    N --> T
```

The arrow from the bottom back up to the test is a **back edge**, and that's how a compiler recognizes a loop: `while`, `for` and a hand-made `goto` loop all look the same here. That's the payoff of a good IR. One loop optimization covers every kind of loop.

#### How Low Should You Go?

Big compilers use a *staircase* of IRs. Rust goes from its AST to HIR, then to MIR (where the borrow checker works), then to LLVM IR. Swift has SIL. High-level IRs know about types and ownership; low-level ones know about registers. Each fact is used at the level where it's still visible, and then dropped.

> **Try It Yourself (10 mins):** By hand, turn this into three-address code with labels, then draw its CFG: `while a > 0 and b > 0 { if a > b { a = a - b; } else { b = b - a; } }`. Remember that `and` must not evaluate its right side when the left is false. Check with `python3 -m tansy ir --no-opt`.

### 19. SSA: Every Name Assigned Once

Here's a question that takes real work on ordinary code: at this use of `x`, which assignment produced the value? In a long function `x` may have been set in six places. **Static single assignment (SSA)** form removes the question by giving every assignment its own name:

```text
x = 5              x1 = 5
x = x + 1          x2 = x1 + 1
y = x * 2          y1 = x2 * 2
```

Now `x2` means one thing, forever. "Where did this come from?" is a lookup, and most optimizations get shorter and faster. GCC, LLVM, Go, V8 and the JVM's optimizing compilers all use SSA or a close cousin.

#### The Problem with Joins, and the Phi

What if two paths meet?

```text
if c { x1 = 1 } else { x2 = 2 }
show x?
```

SSA's answer is the **phi function**, a pretend instruction at the top of the join block: `x3 = phi(x1 from then, x2 from else)`. It means "pick the value belonging to the road you arrived by." No chip has a phi instruction. The back end replaces it with copies at the ends of the incoming blocks, or, more often, puts all three in one register so no copy is needed.

#### Where Do Phis Go?

You could put a phi for every variable in every join block. It works, and it's wasteful. The precise answer uses two ideas:

- Block A **dominates** block B if every path from the entry to B goes through A. Link each block to its *closest* dominator (its **immediate dominator**) and you get the **dominator tree**.
- A's **dominance frontier** is where that control runs out: the blocks A doesn't strictly dominate, but that have a predecessor A does dominate. In plain words, it's *the first place where a value from A can meet a value from somewhere else.*

The rule: if a block assigns `x`, put a phi for `x` in each block of its dominance frontier. A phi is itself an assignment, so repeat for the blocks that just got one.

#### Worked Example: The Odd-Sum Loop

We'll use the graph from Section 18: add up the odd numbers below `n`.

![Left: the control-flow graph of the loop. Right: its dominator tree, with each block's dominance frontier written beside it](figures/dominators.svg)

*Figure 6. The CFG and its dominator tree. "DF" is the dominance frontier. `entry` and `done` have empty ones.*

Check a few by hand:

- **`add`** dominates only itself. Its successor `next` can also be reached straight from `body`, so DF(add) = {next}.
- **`next`** jumps to `test`, which it doesn't dominate (you can reach `test` from `entry`). DF(next) = {test}.
- **`test`** dominates everything in the loop, and an arrow from the loop comes back to `test` itself. A block doesn't *strictly* dominate itself, so DF(test) = {test}. A loop header in its own frontier is normal.

Now place phis:

- `i` is assigned in `entry` and `next`. DF(next) = {test}, so `test` needs a phi for `i`.
- `s` is assigned in `entry` and `add`. DF(add) = {next}, so `next` needs a phi for `s`. That phi is a new assignment in `next`, and DF(next) = {test}, so `test` needs one too.

Finally, walk down the dominator tree and give each assignment a fresh number, replacing each use by the newest name in scope. The result, from `python3 theory/ssa.py`:

```text
entry:
    i1 = 0
    s1 = 0
test:
    i2 = phi(i1 from entry, i3 from next)
    s2 = phi(s1 from entry, s4 from next)
    if i2 < n goto body else done
body:
    if odd(i2) goto add else next
add:
    s3 = s2 + i2
next:
    s4 = phi(s2 from body, s3 from add)
    i3 = i2 + 1
done:
    give s2
```

Read `test` aloud: "`i2` is 0 the first time around, and `i3` after that." A loop variable is just a phi with one arrow from outside the loop and one from inside.

#### You Don't Have to Do This Yourself

There's a well-known shortcut that LLVM front ends (Clang, Rust and Tansy among them) use: put every variable in a stack slot, emit plain loads and stores, and let LLVM's `mem2reg` pass build the SSA form. Section 29 does it.

> **Try It Yourself (15 mins):** Convert to SSA by hand: `x = 1; while x < n { x = x * 2; } y = x + 1;`. How many phis do you need, and in which block? Check by adding your graph to `theory/ssa.py`.

### 20. Data-Flow Analysis: Facts That Travel

"Will anyone read `x` again?" "Is `n` always 4 here?" "Has `a + b` already been computed on every path to this point?" Each is a question about *all possible paths* through a graph, which may have loops, and so infinitely many paths. **Data-flow analysis** answers them all with one method. Picture rumors spreading through a town: each block hears facts from its neighbors, adds some, squashes some, and passes the rest along. Keep going until nobody learns anything new.

#### Worked Example: Liveness

A variable is **live** at a point if its current value might still be read later. Liveness tells you which stores are pointless and which values need a register at the same time.

It flows *backward*, since the question is about the future. For each block:

- **use** = variables read before being written in the block,
- **def** = variables written in the block,

$$\text{out}(B) = \bigcup_{S \,\in\, \text{succ}(B)} \text{in}(S) \qquad\qquad \text{in}(B) = \text{use}(B) \cup (\text{out}(B) - \text{def}(B))$$

In English: something is live on the way out if any next block needs it. It's live on the way in if this block reads it, or if it's needed later and this block doesn't overwrite it.

Start with every set empty and sweep from the bottom up. For the odd-sum loop (updating `out`, then `in`, in the order shown):

| Block | use | def | in, after sweep 1 | in, after sweep 2 |
| :--- | :--- | :--- | :--- | :--- |
| done | s | – | s | s |
| next | i | i | i | i, n, s |
| add | s, i | s | i, s | i, n, s |
| body | i | – | i, s | i, n, s |
| test | i, n | – | i, n, s | i, n, s |
| entry | – | i, s | n | n |

After the first sweep, `next` believes only `i` matters, because it hadn't yet heard from `test`, further up the page. The back edge carries the news around in sweep two. A third sweep changes nothing, so we stop. That's a **fixed point**, and it's guaranteed to arrive: sets only grow, and there are only so many variables.

Only `n` is live into `entry`. Good: `n` is the parameter. If a local variable shows up there, some path reads it before it's set. Compilers use exactly this to warn about uninitialized variables.

#### One Framework, Many Analyses

Change the direction and how facts combine at joins, and you get a different analysis:

| Analysis | Direction | At a join | Used for |
| :--- | :--- | :--- | :--- |
| **Liveness** | Backward | Union (any path) | Dead stores, register allocation |
| **Reaching definitions** | Forward | Union | "Which assignments could this use see?" |
| **Available expressions** | Forward | Intersection (all paths) | Reusing earlier results |
| **Constant propagation** | Forward | Agree, or give up | Folding constants across blocks |
| **Very busy expressions** | Backward | Intersection | Moving code earlier |

"May" analyses use union and start from nothing. "Must" analyses use intersection and start from everything.

#### Always Err on the Safe Side

An analysis can't know which way a branch will really go, so it approximates. The rule is to be wrong only in the harmless direction. Calling a dead variable live costs you an optimization. Calling a live variable dead deletes someone's data. When you design an analysis, first write down which mistake is safe.

> **Try It Yourself (15 mins):** Compute live-in sets for the loop `entry: a = 0; b = 1` → `test: if a < n` → `body: t = a + b; a = b; b = t` → back to `test`, with `done: give a`. How many sweeps does it take, and is `t` live anywhere at a block boundary?

### 21. The Optimizer's Greatest Hits

Optimizations sound like magic one at a time and look like housekeeping in a group. Each does one small, provable cleanup, and each leaves a mess that another can tidy. That's why compilers run them in rounds.

The golden rule is called **as-if**: the compiler may do anything it likes, provided that the program's *observable* behavior (output, exit code, volatile accesses) is as if it hadn't.

#### The Local Ones

| Name | Before | After | Watch out for |
| :--- | :--- | :--- | :--- |
| **Constant folding** | `x = 60 * 60 * 24` | `x = 86400` | Must match run-time arithmetic exactly |
| **Constant propagation** | `n = 4; y = n + 1` | `y = 4 + 1` | Then fold again |
| **Copy propagation** | `b = a; c = b + 1` | `c = a + 1` | Leaves `b` unused |
| **Algebraic identities** | `y = x * 1 + 0` | `y = x` | `x * 0.0` isn't always 0.0 for floats |
| **Common subexpressions (CSE)** | `p = a*b + 1; q = a*b + 2` | `t = a*b; p = t+1; q = t+2` | `a` and `b` must not change in between |
| **Dead code elimination (DCE)** | `t = a * b;` never used | nothing | Keep anything with side effects |
| **Strength reduction** | `x * 8` | `x << 3` | Negative numbers in division |

#### Chain Reactions

Watch what Tansy's three passes do to this function from `examples/area.tan`:

```text
fun area(w: int, h: int) -> int {
    let border = 2 * 3;
    let debug = false;
    if debug {
        show "w is", w;
    }
    let inner = (w - border) * (h - border);
    let again = (w - border) * (h - border);
    give (inner + again) / 2;
}

show area(20, 10);
```

Before:

```text
fun area(w: int, h: int) -> int
entry:
    %1 = 2 * 3
    border = %1
    debug = false
    %2 = debug
    if %2 goto then1 else done3
then1:
    %3 = w
    show 'w is', %3
    goto done3
done3:
    %4 = w
    %5 = border
    %6 = %4 - %5
    %7 = h
    %8 = border
    %9 = %7 - %8
    %10 = %6 * %9
    inner = %10
    %11 = w
    %12 = border
    %13 = %11 - %12
    %14 = h
    %15 = border
    %16 = %14 - %15
    %17 = %13 * %16
    again = %17
    %18 = inner
    %19 = again
    %20 = %18 + %19
    %21 = %20 / 2
    give %21
```

After:

```text
fun area(w: int, h: int) -> int
entry:
    %4 = w
    %6 = %4 - 6
    %7 = h
    %9 = %7 - 6
    %10 = %6 * %9
    %20 = %10 + %10
    %21 = %20 / 2
    give %21
```

Folding turned `2 * 3` into 6. Propagation carried 6 and `false` forward. The branch on `false` became a plain jump, so the debugging block was unreachable and vanished. That let the blocks merge into one, and CSE noticed that `inner` and `again` were the same. No single pass did that. Counting the small top-level program too, 33 instructions became 11.

#### Loops: Where the Time Goes

Programs spend most of their time in loops, so one instruction saved there is worth thousands elsewhere.

**Loop-invariant code motion (LICM)** moves work that gives the same answer every time out of the loop. In `code/c/loops.c`:

```c
for (long i = 0; i < n; i++)
    total += a[i] * (k * k + 7);     /* k*k+7 never changes in the loop */
```

Here's the ARM64 code from clang at `-O1`, tidied, with comments added:

```text
    cmp   x1, #1
    b.lt  LBB0_4             ; skip everything if n < 1
    mov   x8, #0             ; total = 0
    mov   x9, #7
    madd  x9, x2, x2, x9     ; x9 = k*k + 7, once, BEFORE the loop
LBB0_2:
    ldr   x10, [x0], #8      ; load a[i], then step the pointer 8 bytes
    madd  x8, x10, x9, x8    ; total += a[i] * x9
    subs  x1, x1, #1         ; count down n
    b.ne  LBB0_2
```

Three hits in one picture. `k*k + 7` moved out (LICM). The address calculation `a + i*8` turned into adding 8 each time (**strength reduction**). And `i` itself disappeared, replaced by counting `n` down to zero (**induction-variable elimination**).

Others worth knowing by name: **unrolling** (do several iterations per jump), **vectorization** (use SIMD instructions to process several elements at once), and **loop interchange and tiling** (reorder loops so memory is visited in cache order).

#### Inlining: The Gateway

**Inlining** replaces a call with the function's body. Skipping the call saves a little. The real win is that the body now sits next to its arguments, so everything above gets another go. `square(4)` becomes `4 * 4`, becomes 16. The price is code size, so compilers decide with a cost estimate.

#### What Optimizers Can't Do

They won't change your algorithm. A quadratic loop stays quadratic. They also struggle when two pointers might refer to the same memory (**aliasing**), and across separately compiled files unless you turn on link-time optimization (`-flto`), which lets the whole-program analyses of Dragon Book Chapter 12 do their job.

> **Try It Yourself (10 mins):** Optimize by hand until nothing changes, naming each step: `a = 8; b = a / 2; c = x * b; d = x * 4; e = c + d; f = e * 0; give e;` (`x` is an int parameter). Then wrap it in a Tansy function and compare with `python3 -m tansy ir`.

### 22. LLVM IR and MLIR: Reading the Real Thing

LLVM IR is the intermediate language that the most widely used compiler toolkit speaks. Being able to read it is like being able to read a circuit diagram: suddenly a lot of other people's work is open to you.

#### A Guided Tour

This is what Tansy produces for a function `area(w, h)`, before LLVM has touched it:

```text
define i64 @t_area(i64 %in.w, i64 %in.h) {
entry:
  %v.w = alloca i64
  %v.h = alloca i64
  store i64 %in.w, ptr %v.w
  store i64 %in.h, ptr %v.h
  %t4 = load i64, ptr %v.w
  %t6 = sub i64 %t4, 6
  %t7 = load i64, ptr %v.h
  %t9 = sub i64 %t7, 6
  %t10 = mul i64 %t6, %t9
  %t20 = add i64 %t10, %t10
  %t21 = sdiv i64 %t20, 2
  ret i64 %t21
}
```

- **`define i64 @t_area(...)`**: a function. Global names start with `@`, local ones with `%`.
- **Types are explicit everywhere:** `i64`, `i1` (a bool), `double`, `ptr` (a pointer to anything).
- **`alloca`** reserves a stack slot. `load` and `store` are the only ways to touch memory.
- **It's SSA:** each `%t` name is assigned once. Memory slots are the loophole that lets variables change.
- **Labels start blocks,** and every block must end with exactly one terminator (`ret`, `br`, `switch`, `unreachable`...).

Signedness lives on the operation, not on the type. There's no "unsigned i64," only `sdiv` and `udiv`, or `icmp slt` and `icmp ult`.

#### Watch a Pass Work

If you have LLVM's `opt` tool (it comes with full LLVM packages, not with Apple's clang), run one pass at a time. `mem2reg` removes the stack slots. This is `steps` from the Collatz example after it:

```text
define i64 @t_steps(i64 %in.start) {
entry:
  br label %test1

test1:
  %v.count.0 = phi i64 [ 0, %entry ], [ %t14, %done6 ]
  %v.n.0 = phi i64 [ %in.start, %entry ], [ %v.pick.0, %done6 ]
  %t3 = icmp ne i64 %v.n.0, 1
  br i1 %t3, label %body2, label %done3

body2:
  %t5 = srem i64 %v.n.0, 2
  %t6 = icmp eq i64 %t5, 0
  br i1 %t6, label %yes4, label %no5

yes4:
  %t8 = sdiv i64 %v.n.0, 2
  br label %done6

no5:
  %t10 = mul i64 3, %v.n.0
  %t11 = add i64 %t10, 1
  br label %done6

done6:
  %v.pick.0 = phi i64 [ %t8, %yes4 ], [ %t11, %no5 ]
  %t14 = add i64 %v.count.0, 1
  br label %test1

done3:
  ret i64 %v.count.0
}
```

There are your phis from Section 19: two for the loop header and one for the `when` expression. If you don't have `opt`, choose it in Compiler Explorer's list of tools.

Other handy commands: `opt -passes=instcombine,simplifycfg,gvn`, `opt -passes='default<O2>'` for the whole standard pipeline, and `clang -mllvm -print-after-all` to print the IR after every pass (it's a flood; send it to a file).

#### Poison and Undef: The Fine Print

LLVM gives some instructions a promise flag. `add nsw` says "this signed add never wraps." If it does wrap, the result is **poison**, a value that taints whatever uses it, and branching on it is undefined behavior. The flags are how C's rules about overflow reach the optimizer. Tansy defines overflow as wrapping, so it leaves them off.

#### MLIR: A Kit for Making IRs

One fixed IR isn't ideal for everything. By the time a matrix multiply has become LLVM IR, it's an anonymous nest of loops. **MLIR** (Multi-Level Intermediate Representation), part of the LLVM project, lets you define your own operations and types in **dialects**, mix dialects in one file, and lower step by step from one to the next:

```mermaid
flowchart LR
    H["Tensor operations"] --> L["Loops over memory"] --> V["Vector operations"] --> LL["LLVM dialect"] --> M["Machine code"]
```

It's popular for machine learning and hardware design (Section 39). For a small general-purpose language, plain LLVM IR is the simpler start.

> [!CAUTION]
> **Textual LLVM IR isn't a stable format.** LLVM promises that newer versions can read older *bitcode* files, but the text form changes. Projects that must last either pin an LLVM version or go through its C API.

> **Try It Yourself (10 mins):** Compile `int max(int a, int b) { return a > b ? a : b; }` with `clang -O0 -S -emit-llvm` and again with `-O2`. How many blocks does each version have? What does the `-O2` version use instead of a branch?

### 23. Undefined Behavior: The Contract You Didn't Know You Signed

Here's a C program (`code/c/overflow.c`):

```c
#include <limits.h>
#include <stdio.h>

int half_of_double(int a) { return (a + a) / 2; }
int grows(int x)          { return x + 1 > x; }

int main(void) {
    volatile int big = INT_MAX;     /* volatile: hide the value from the optimizer */
    printf("half_of_double: %d\n", half_of_double(big));
    printf("grows:          %d\n", grows(big));
    return 0;
}
```

And here's the same file at two optimization levels:

```text
clang -O0
half_of_double: -1
grows:          0
clang -O2
half_of_double: 2147483647
grows:          1
```

Neither run is a compiler bug. In C, signed overflow is **undefined behavior (UB)**: the standard says nothing at all about what happens. So the optimizer reasons like a lawyer: "Overflow can't happen in a valid program. If `x + 1` doesn't overflow, it's always greater than `x`. Return 1." And `(a + a) / 2` is simply `a`.

#### Why Would Anyone Design It That Way?

UB is a promise *from the programmer to the compiler*, and it buys real speed:

- With no overflow, a loop `for (int i = 0; i < n; i++)` runs a predictable number of times, and `i` can live in a 64-bit register without being re-wrapped on every step.
- With no invalid pointers, no check is needed on each access.
- When C was standardized, different machines handled overflow differently, and a single rule would have been slow on some of them.

The price is that a mistake doesn't just give a wrong number. It can delete your safety check. The classic is testing for overflow *after* it has happened: `if (x + 1 < x) error();` compiles to nothing.

#### Three Words That Aren't the Same

| Term | Meaning | Example in C |
| :--- | :--- | :--- |
| **Implementation-defined** | The compiler picks, and must document it | The size of `long` |
| **Unspecified** | One of several outcomes, no documentation needed | The order in which arguments are evaluated |
| **Undefined** | Anything at all | Signed overflow, reading out of bounds |

#### As a C or C++ User

Turn on the sanitizer: `clang -fsanitize=undefined` reports each case as it happens, with the line number. On the program above it prints *signed integer overflow: 2147483647 + 2147483647 cannot be represented in type 'int'*. The `-fwrapv` flag makes signed overflow wrap, and with it the `-O2` output matches `-O0`. *(The Pro Enough Guide to C has a whole section on UB.)*

#### As a Language Designer

You get to choose, and "we never thought about it" is the worst choice. The options: define it (wrap, like Java), stop the program (Swift, and Rust in debug builds), or make it undefined. Tansy defines everything:

- Integer math wraps at 64 bits.
- Dividing by zero stops the program with an error message.
- Converting a too-large float to an int gives the nearest int, and NaN gives 0.

There's a catch, and it's the reason this section comes before Part 4: **your back end has UB of its own.** In LLVM, `sdiv` by zero is undefined, and so is the smallest integer divided by −1 (the answer doesn't fit). If you define those cases in your language, you must emit code that keeps them away from the raw instruction.

> **Try It Yourself (10 mins):** Build `c/overflow.c` with `-fsanitize=undefined` and run it. Then rewrite `grows` so that it correctly answers "can I add 1 to `x` without overflow?" with no UB at any level. (Hint: compare with `INT_MAX` *before* adding.)

## Part 4: Build a Language: Tansy, End to End

### 24. The Plan: Meet Tansy

Time to build. **Tansy** is a small language made up for this guide. It has integers, floats, bools, functions, loops, and one bit of flair (a pipe operator). It's small enough to read in one sitting, about 1,800 lines with the runtime, and real enough that it runs as native code.

```text
# hello.tan: a quick tour
fun gcd(a: int, b: int) -> int {
    var x = a;
    var y = b;
    while y != 0 {
        let r = x % y;
        x = y;
        y = r;
    }
    give x;
}

fun square(n: int) -> int { give n * n; }

show "hello from Tansy";
show "gcd:", gcd(1071, 462);
show "piped:", 1071 |> gcd(462) |> square;

each i in 1..4 {
    show i, i ** 2, i as float / 2.0;
}
let big = 9223372036854775807;
show "wraps:", big + 1;
```

A few choices to notice:

- **`let`** makes a name that can't change; **`var`** makes one that can.
- **`give`** returns a value, and **`show`** prints.
- **`a |> f(b)`** means `f(a, b)`, so data reads from left to right.
- **`each i in 1..4`** counts 1, 2, 3. The end isn't included.
- **`when c then a else b`** is an `if` that produces a value.
- **No silent conversions.** `i / 2.0` is an error; `i as float / 2.0` is fine.

#### The Architecture

There are two ways to run a program, and they share everything up to the checked tree. That's not a luxury. It's our best testing tool: two independent implementations that must agree.

```mermaid
flowchart LR
    SRC["hello.tan"] --> FE["lexer.py, parser.py, checker.py"]
    FE --> INT["interp.py"] --> O1["output"]
    FE --> IR["ir.py, opt.py, llvm.py"] --> CL["clang + runtime.c"] --> O2["output"]
    O1 -. "must match" .- O2
```

| File | Lines (about) | Job |
| :--- | :--- | :--- |
| `diagnostics.py` | 50 | Positions and error messages |
| `lexer.py`, `parser.py`, `syntax.py` | 490 | Text to tree |
| `checker.py` | 220 | Names and types |
| `semantics.py` | 100 | What each operator means, in one place |
| `interp.py` | 125 | Run the tree |
| `ir.py`, `opt.py`, `llvm.py` | 660 | Tree to IR to better IR to LLVM |
| `runtime.c` | 30 | Printing, powers, runtime errors |

The sections below show the parts worth talking about. The complete files are in `code/tansy/`, and every excerpt here is copied from them.

#### Decide the Semantics First

Before writing code, write down the answers to the annoying questions. What does `-7 / 2` give? (−3: we round toward zero, like the hardware.) What's `-7 % 2`? (−1, to match.) What about overflow? (Wraps.) Are arguments evaluated left to right? (Yes.) The answers live in `semantics.py`, and both the interpreter and the optimizer use that one file:

```python
def wrap(n: int) -> int:
    """Python ints never overflow; Tansy ints wrap around at 64 bits."""
    return (n + 2**63) % 2**64 - 2**63

def int_div(a: int, b: int) -> int:
    if b == 0:
        raise RuntimeTrap("division by zero")
    q = abs(a) // abs(b)                  # round toward zero, like the hardware
    return wrap(q if (a < 0) == (b < 0) else -q)

def float_to_int(x: float) -> int:
    """Out-of-range values clamp, and NaN becomes 0. No undefined behavior."""
    if math.isnan(x):
        return 0
    if math.isinf(x):
        return INT_MAX if x > 0 else INT_MIN
    return max(INT_MIN, min(INT_MAX, int(x)))
```

Python's own `//` rounds *down* (`-7 // 2` is −4) and its integers never overflow. If the interpreter had simply borrowed Python's operators, Tansy would have two different meanings depending on how you ran it.

> **Try It Yourself (10 mins):** Run `examples/hello.tan` with `run`, then `build` it and run the result. Then write a Tansy program that prints the first 15 Fibonacci numbers using a loop. What do `-7 / 2` and `-7 % 2` print?

### 25. The Lexer and the Parser

#### The Lexer

It's the design from Section 6 with positions added. One regular expression has a named group per token kind, with longer operators listed first:

```python
TOKEN_RE = re.compile(r"""
    (?P<space>   [ \t\r\n]+ | \#[^\n]* )
  | (?P<float>   [0-9]+ \. [0-9]+ (?: [eE] [+-]? [0-9]+ )? )
  | (?P<int>     [0-9]+ )
  | (?P<name>    [A-Za-z_] [A-Za-z_0-9]* )
  | (?P<string>  " [^"\n]* " )
  | (?P<op>      \|> | -> | \*\* | \.\. | == | != | <= | >= | [-+*/%<>=(){},:;] )
""", re.VERBOSE)
```

Keywords and operators use their own text as their kind (`"while"`, `"+"`), and names, numbers and strings use a category. That keeps the parser readable: `self.accept("else")` instead of `self.accept(TokenType.ELSE)`.

When the lexer meets a character it doesn't know, it records a problem, skips the character and carries on, so three stray `?`s are reported at once.

#### The Tree

`syntax.py` has one small dataclass for each construct, for example:

```python
@dataclass
class Binary(Expr):
    op: str
    left: Expr
    right: Expr

@dataclass
class Each(Node):           # each i in a..b { }   (b is not included)
    name: str
    start: Expr
    stop: Expr
    body: list
```

Each node has a `span` (where it came from), and each expression has a `type` slot that the checker fills in later.

#### Statements: Recursive Descent

One function per rule, just as in Section 10. Each statement starts with a different token, so one peek nearly always decides:

```python
def if_statement(self) -> If:
    token = self.expect("if", "")
    cond = self.expression()
    then = self.block()
    other = []
    if self.accept("else"):
        other = [self.if_statement()] if self.current.kind == "if" else self.block()
    return If(token.span, cond, then, other)
```

The exception is a statement that starts with a name. `total = 5;` is an assignment and `greet(3);` is a call, so the parser checks whether the *second* token is `=`.

#### Expressions: Pratt

The table comes first. Compare it with Section 11; it has grown, but the shape is the same:

```python
INFIX = {
    "|>": (10, 11),
    "or": (20, 21),
    "and": (30, 31),
    "==": (50, 51), "!=": (50, 51),
    "<": (50, 51), "<=": (50, 51), ">": (50, 51), ">=": (50, 51),
    "+": (60, 61), "-": (60, 61),
    "*": (70, 71), "/": (70, 71), "%": (70, 71),
    "as": (80, 81),
    "**": (101, 100),
}

PREFIX = {"not": 40, "-": 90}
```

And the loop:

```python
def expression(self, min_power: int = 0):
    left = self.prefix()
    while self.current.kind in INFIX:
        token = self.current
        left_power, right_power = INFIX[token.kind]
        if left_power < min_power:
            break                     # someone further out binds tighter
        self.advance()
        left = self.infix(token, left, right_power)
        if token.kind in COMPARISONS and self.current.kind in COMPARISONS:
            self.fail("comparisons can't be chained", self.current.span,
                      "write `a < b and b < c`")
    return left
```

Two details are worth stealing:

- **Chained comparisons get their own error.** `1 < x < 10` would parse as `(1 < x) < 10`, then fail in the checker with a puzzling message about bools. Catching it here means that we can say what to write instead.
- **`|>` never becomes a node.** `infix` rewrites it into a plain call on the spot, so the pipe costs a few lines in the parser and nothing anywhere else.

You can look at the tree for any file. For a file with the single line `show 1 + 2 * 3 |> double;`:

```text
Program
  Show
    Call double
      Binary +
        Literal value=1
        Binary *
          Literal value=2
          Literal value=3
```

> **Try It Yourself (15 mins):** Add an operator `//` meaning "divide, rounding down," at the same level as `/`. For now, do only the lexer and the parser, and check with the `ast` command. (Why must `//` come before `/` in the regular expression?) You'll finish the job in Section 30's exercise.

### 26. The Checker

The checker walks the tree once to collect function signatures and once more to check the bodies. It uses the stack-of-dictionaries symbol table from Section 14:

```python
def declare(self, name: str, variable: Variable, span: Span):
    if name in self.scopes[-1]:
        self.report(f"`{name}` is already declared in this scope", span)
    self.scopes[-1][name] = variable

def lookup(self, name: str):
    for scope in reversed(self.scopes):
        if name in scope:
            return scope[name]
    return None
```

Every expression method returns a type. Here's the one for binary operators, with the "error" type from Section 15 doing its quiet work at the top:

```python
def check_binary(self, node: Binary) -> str:
    left, right = self.value(node.left), self.value(node.right)
    is_comparison = node.op in ("==", "!=", "<", "<=", ">", ">=")
    if "error" in (left, right):
        return "bool" if is_comparison else "error"
    if left != right:
        mixed = {left, right} == {"int", "float"}
        self.report(f"`{node.op}` can't mix {left} and {right}", node.span,
                    "convert one side with `as float` or `as int`" if mixed else "")
        return "bool" if is_comparison else "error"
    if node.op in ("==", "!="):
        return "bool"
    allowed = ("int",) if node.op == "**" else NUMERIC
    if left not in allowed:
        self.report(f"`{node.op}` doesn't work on {left}", node.span)
        return "bool" if is_comparison else "error"
    return "bool" if is_comparison else left
```

If either side already failed, we say nothing new. Comparisons still answer `bool` even then, because whatever the operands were meant to be, a comparison would have been a bool. The better your guess, the fewer follow-up errors.

#### Does Every Path Give a Value?

```python
def always_gives(body: list) -> bool:
    """Does every path through these statements reach a `give`? (Conservative.)"""
    for node in body:
        if isinstance(node, Give):
            return True
        if isinstance(node, If) and always_gives(node.then) and always_gives(node.other):
            return True
    return False
```

It's conservative in the sense of Section 20. A function that ends with `while true { give 1; }` is fine in practice, but Tansy rejects it, since it doesn't try to reason about loops. The fix for the user is easy, and the compiler never lets a bad function through.

#### What Checking Buys Us

After this phase, the interpreter and the code generator don't have to defend themselves. Every name exists, every operand has the right type, every call has the right number of arguments. If the later code hits something impossible, that's a bug in *our* program, and an `AssertionError` is the right response.

> **Try It Yourself (15 mins):** Add a warning for variables that are declared and never used. Where will you record that a name was read? Should a function's parameters count? Run it over the files in `examples/`.

### 27. The Interpreter

The quickest route from a checked tree to a running program is to walk the tree and do what it says. Each node type gets a method, found by name:

```python
def eval(self, node):
    return getattr(self, "eval_" + type(node).__name__.lower())(node)

def eval_binary(self, node):
    left = self.eval(node.left)
    right = self.eval(node.right)
    return semantics.binary(node.op, node.left.type, left, right)

def eval_logic(self, node):
    left = self.eval(node.left)
    if node.op == "and":
        return self.eval(node.right) if left else False
    return True if left else self.eval(node.right)

def exec_while(self, node):
    while self.eval(node.cond):
        self.block(node.body)
```

Look at the difference between `eval_binary` and `eval_logic`. A binary operator evaluates both sides. `and` and `or` look at the left side first and may never touch the right. That's **short-circuit evaluation**, and it's why they have their own node type.

#### Function Calls

```python
def eval_call(self, node):
    function = self.functions[node.name]
    args = [self.eval(a) for a in node.args]
    if self.depth >= MAX_DEPTH:
        raise RuntimeTrap("call stack too deep")
    # A call gets a fresh stack of scopes: it can't see its caller's names.
    saved, self.scopes = self.scopes, []
    self.depth += 1
    try:
        self.block(function.body, {p.name: v for p, v in zip(function.params, args)})
    except GiveSignal as signal:
        return signal.value
    finally:
        self.depth -= 1
        self.scopes = saved
    return None
```

Three ideas in twenty lines:

1. **A fresh set of scopes per call.** The function sees its parameters and nothing of its caller's variables. That's lexical scope.
2. **`give` is an exception.** It might be buried inside three loops and an `if`, and an exception climbs out of all of them at once. It isn't the fastest way, but it's hard to get wrong.
3. **Our recursion rides on Python's.** A Tansy call becomes a stack of Python calls. So there's a depth limit, and we report it politely instead of crashing.

#### Why Bother, If We're Going to Compile Anyway?

- It works the same day the checker does, so you can play with the language before you commit to it.
- It's short enough to read and believe, which makes it a **reference implementation**: when the compiled program disagrees with it, you have a place to stand.
- For small jobs it's *faster*. It starts at once, while the compiler has to run clang first.

> **Try It Yourself (20 mins):** Add a call counter to the interpreter, and use it to print how many times `fib` is called for `fib(20)`. Then cache results for functions whose arguments you've seen before. Why is that safe for `fib`, and when would it be wrong?

### 28. Lowering: From Tree to Intermediate Code

Now the compiler half. `ir.py` turns the tree into the basic blocks of Section 18. The method for expressions has a simple contract: *emit whatever instructions are needed, and return where the answer is* (a temporary or a constant).

```python
def expr_binary(self, node):
    left = self.expr(node.left)
    right = self.expr(node.right)
    return self.emit(node.op, [left, right], node.type)

def emit(self, op: str, args=(), type_: str = "", **extra) -> Optional[Temp]:
    dst = None
    if type_ and type_ != "none":
        self.temps += 1
        dst = Temp(self.temps, type_)
    self.current.instrs.append(Instr(op, list(args), dst, **extra))
    return dst
```

Statements create blocks and connect them. This is `while`:

```python
def lower_while(self, node):
    test, body, done = (self.new_label(h) for h in ("test", "body", "done"))
    self.jump(test)
    self.current = self.new_block(test)
    self.branch(self.expr(node.cond), body, done)
    self.current = self.new_block(body)
    self.body(node.body)
    self.jump(test)
    self.current = self.new_block(done)
```

Read it next to a picture of the loop: jump to the test, branch to the body or the exit, and jump from the body back to the test. All of the structured control flow in Tansy is a variation on those ten lines.

#### Two Design Choices

**Temporaries are assigned once; variables live in slots.** `%1`, `%2` and friends follow the SSA rule. Named variables are different, because `var` can change. Each gets a named slot that we `load` from and `store` to. It's the shortcut from Section 19.

**Shadowing is solved by renaming.** If an inner block declares another `x`, its slot is called `x.2`. After lowering, no later phase needs to know that scopes ever existed.

#### Control Flow Hiding in Expressions

`a and b` must not evaluate `b` when `a` is false, so it can't be a single instruction. It needs a branch. So does `when`. Both use the same helper, which runs exactly one side and leaves its value in a hidden slot:

```python
def expr_logic(self, node):
    # a and b  ==>  when a then b else false      a or b  ==>  when a then true else b
    if node.op == "and":
        arms = (lambda: self.expr(node.right), lambda: Const(False, "bool"))
    else:
        arms = (lambda: Const(True, "bool"), lambda: self.expr(node.right))
    return self.choose(node.left, *arms, "bool")

def choose(self, cond, then, other, type_: str) -> Temp:
    """Run exactly one arm and leave its value in a hidden slot."""
    self.scopes.append({})
    slot = self.new_slot("pick", type_)
    self.scopes.pop()
    yes, no, done = (self.new_label(h) for h in ("yes", "no", "done"))
    self.branch(self.expr(cond), yes, no)
    for label, arm in ((yes, then), (no, other)):
        self.current = self.new_block(label)
        self.store(slot, arm())
        self.jump(done)
    self.current = self.new_block(done)
    return self.load(slot)
```

The hidden slot is a phi node in working clothes. Once LLVM removes the slots, a phi is exactly what it becomes (you saw it as `%v.pick.0` in Section 22).

> [!NOTE]
> **Code after `give` goes into a block that nothing jumps to.** The lowering doesn't try to be clever about it. It starts a new block labeled `dead` and carries on, and the optimizer deletes it later. Simple phases that each do one job beat one clever phase that does three.

> **Try It Yourself (20 mins):** Give Tansy a `repeat { ... } until condition;` loop, where the test comes at the end. You'll need a keyword or two, an AST node, a parser rule, a checker rule, an interpreter method and a lowering. Draw the blocks before you write the lowering.

### 29. Emitting LLVM IR and Going Native

We don't generate machine code ourselves. We print LLVM IR as text and hand the file to `clang`, which treats a `.ll` file as just another kind of source. No library, no bindings, just strings.

Most instructions translate one for one:

```python
def binary(self, dst: str, i: Instr):
    a, b = i.args
    if i.op in COMPARE["int"]:
        self.line(f"{dst} = {COMPARE[a.type][i.op]} {typed(a)}, {value(b)}")
    elif i.op in ARITH[a.type]:
        self.line(f"{dst} = {ARITH[a.type][i.op]} {typed(a)}, {value(b)}")
    else:
        self.int_division(dst, "sdiv" if i.op == "/" else "srem", a, b)
```

At the top of each function, every slot becomes an `alloca`. LLVM's `mem2reg` pass will turn most of them into registers.

#### The Instruction That Isn't One for One

Division is where Section 23 comes due. Tansy promises an error message for `x / 0`, and a wrapped answer for the smallest integer divided by −1. LLVM promises nothing in either case. So the emitter surrounds the raw instruction with guards:

```python
def int_division(self, dst: str, op: str, a, b):
    """In LLVM, x / 0 and INT_MIN / -1 are undefined behavior. In Tansy they aren't."""
    if isinstance(b, Const) and b.value not in (0, -1):
        self.line(f"{dst} = {op} {typed(a)}, {value(b)}")
        return
    n = self.fresh("")
    self.line(f"%zero{n} = icmp eq {typed(b)}, 0")
    self.line(f"br i1 %zero{n}, label %trap{n}, label %ok{n}")
    self.lines.append(f"trap{n}:")
    self.line("call void @tansy_div_zero()")
    self.line("unreachable")
    self.lines.append(f"ok{n}:")
    self.line(f"%minus{n} = icmp eq {typed(b)}, -1")
    self.line(f"%safe{n} = select i1 %minus{n}, i64 1, {typed(b)}")
    self.line(f"%raw{n} = {op} {typed(a)}, %safe{n}")
    # Dividing by -1 is negation, which wraps; the remainder is always 0.
    special = f"%neg{n}" if op == "sdiv" else "0"
    if op == "sdiv":
        self.line(f"%neg{n} = sub i64 0, {value(a)}")
    self.line(f"{dst} = select i1 %minus{n}, i64 {special}, i64 %raw{n}")
```

The early return at the top is a small optimization that matters: when the divisor is a constant other than 0 or −1, no guard is needed. Division by a constant is the common case.

Notice the `select` in place of a second branch: if the divisor is −1, divide by 1 instead and then use the negated value. No path ever executes the undefined case.

> [!CAUTION]
> **"It works on my machine" proves nothing about UB.** On ARM64, the hardware's divide instruction happens to give the wrapped answer for that −1 case. On x86-64 the same instruction raises a fault that kills the program. A missing guard can pass every test on one laptop and crash on another.

#### Names That Can't Collide

The emitter prefixes user variables with `v.` and user functions with `t_`. Without that, a Tansy variable called `t1` would land on our own temporary `%t1`, and a function called `main` would fight with the real `main`. Whenever you generate code, give user names and compiler names separate neighborhoods.

#### The Runtime

A few jobs are easier in C than in IR: printing, integer powers, and stopping with an error. They live in `runtime.c`, compiled and linked with every program:

```c
_Noreturn void tansy_div_zero(void)   { trap("division by zero"); }

int64_t tansy_pow(int64_t base, int64_t exponent) {
    if (exponent < 0) trap("negative exponent");
    uint64_t result = 1, b = (uint64_t)base;   /* unsigned: overflow is defined */
    for (uint64_t e = (uint64_t)exponent; e; e >>= 1) {
        if (e & 1) result *= b;
        b *= b;
    }
    return (int64_t)result;
}
```

Every real language has something like this. C has `libgcc` or `compiler-rt` plus its startup code. Go's includes a scheduler and a garbage collector.

#### It's Alive

```bash
python3 -m tansy build examples/collatz.tan -o collatz
./collatz
```

```text
longest chain below 30000 starts at 26623 with 307 steps
```

A language you can read from end to end just produced a native executable. Take a moment. That's a good day's work.

> **Try It Yourself (10 mins):** Run `python3 -m tansy llvm` on `collatz.tan` and find the `srem`. Is it guarded? Why not? Then change the program to divide by a variable and look again.

### 30. Three Optimization Passes

LLVM will optimize our output anyway. So why write passes? Because you'll understand them for good, and because a front end often knows things LLVM can't. The passes live in `opt.py`, and each one takes a function and reports whether it changed anything.

#### Pass 1: `simplify_cfg`

Turns a branch on a known constant into a plain jump, deletes unreachable blocks (by walking from the entry and keeping what it finds), and merges a block into its only predecessor when that's a straight line.

#### Pass 2: `local_values`

This one does constant folding, copy propagation and common subexpressions together, in a single walk down each block. It keeps two dictionaries: what value each slot is known to hold, and which temporary already holds each expression.

```python
def local_values(fn: IRFunction) -> bool:
    """Constant folding, copy propagation and common subexpressions, per block."""
    changed = False
    replace: dict = {}                    # temp -> the operand that stands in for it
    for block in fn.blocks:
        slots: dict = {}                  # slot -> the value it's known to hold
        seen: dict = {}                   # expression -> the temp that computed it
        kept = []
        for instr in block.instrs:
            new_args = [replace.get(a, a) for a in instr.args]
            changed |= new_args != instr.args
            instr.args = new_args
            if instr.op == "store":
                slots[instr.name] = instr.args[0]
            elif instr.op == "load":
                if instr.name in slots:
                    replace[instr.dst] = slots[instr.name]
                    changed = True
                    continue
                slots[instr.name] = instr.dst
            elif instr.op not in EFFECTS:
                simpler = fold(instr)
                args = instr.args
                if instr.op in COMMUTATIVE:
                    args = sorted(args, key=str)
                key = (instr.op, instr.name, tuple((type(a), str(a), a.type) for a in args))
                simpler = simpler if simpler is not None else seen.get(key)
                if simpler is not None:
                    replace[instr.dst] = simpler
                    changed = True
                    continue
                seen[key] = instr.dst
            kept.append(instr)
        block.instrs = kept
    return changed
```

`fold` computes constants with the same `semantics.py` as the interpreter, so folding can't invent its own arithmetic. If folding would trap (`1 / 0`), it leaves the instruction alone, because the program must fail when it *runs*, after printing whatever comes first. And its identities apply only to integers. For floats, `x * 0.0` isn't 0.0 when `x` is negative, infinite or NaN.

#### Pass 3: `remove_dead`

Liveness from Section 20, used to delete stores that nobody will read and pure instructions whose results are never used:

```python
def remove_dead(fn: IRFunction) -> bool:
    """Delete stores nobody will read and pure instructions nobody uses."""
    changed = False
    live_out = liveness(fn)
    used = {a for b in fn.blocks for i in b.instrs for a in i.args if isinstance(a, Temp)}
    for block in fn.blocks:
        live = set(live_out[block.label])
        kept = []
        for instr in reversed(block.instrs):
            if instr.op == "store":
                if instr.name not in live:
                    changed = True
                    continue
                live.discard(instr.name)
            elif instr.op not in EFFECTS and instr.op not in MAY_TRAP and instr.dst not in used:
                changed = True
                continue
            if instr.op == "load":
                live.add(instr.name)
            kept.append(instr)
        block.instrs = kept[::-1]
    return changed
```

Division stays even when its result is unused, because it might trap, and stopping with an error is observable behavior. This is the as-if rule in code.

#### Running Them

```python
def optimize(functions: list[IRFunction]) -> list[IRFunction]:
    for fn in functions:
        while any([run(fn) for run in PASSES]):    # a list, so every pass runs
            pass
        still_used = {i.name for b in fn.blocks for i in b.instrs if i.op in ("load", "store")}
        params = {name for name, _ in fn.params}
        fn.slots = {n: t for n, t in fn.slots.items() if n in still_used or n in params}
    return functions
```

Repeat until no pass changes anything. The square brackets matter: `any(...)` over a *generator* would stop at the first pass that reports a change, and skip the others for that round.

On the example programs, this is the number of IR instructions before and after:

```text
program    before   after
hello      52       40
area       33       11
collatz    56       54
primes     46       42
fib        18       15
pi         27       25
```

`area` was built to show off. The others are more typical: a modest trim. Our common-subexpression pass stops at block boundaries, and doing better means global analysis on SSA form, which is LLVM's home turf.

> **Try It Yourself (30 mins):** (a) Finish the `//` operator from Section 25: the checker, `semantics.py`, and the LLVM emitter (compute the truncated quotient, then subtract 1 if the remainder isn't zero and the signs differ). Add it to the fuzzer's operator list. (b) Add an identity to `fold`: `x % 1` is 0. Is it also safe to say `x / x` is 1?

### 31. Making Them Argue: Tests, Fuzzing and a Race

#### Golden Rule: Two Implementations, One Answer

We have an interpreter and a compiler for one language, so we can run a program both ways and compare. That's **differential testing**. The harness runs every program four ways and compares the printed output, the exit code *and* the error text:

```python
BUILDS = [("plain -O0", False, "-O0"), ("opt -O0", True, "-O0"), ("opt -O2", True, "-O2")]

def compare_all(source: str) -> tuple:
    """Return (problem or "", the interpreter's result)."""
    expected = interpret(source)
    for name, optimized, level in BUILDS:
        got = compile_and_run(source, optimized, level)
        if got != expected:
            return f"interpreter: {expected}\n{name}: {got}", expected
    return "", expected
```

If "plain -O0" disagrees with the interpreter, suspect the lowering or the emitter. If only the "opt" builds disagree, suspect our passes. If only `-O2` disagrees, suspect that we've handed LLVM some undefined behavior. The *pattern* of failures is a diagnosis.

#### The Suite

```text
----------------------------------------------------------------------
Ran 26 tests in (time)

OK
```

Those 26 tests cover the lexer, precedence, error messages, tricky arithmetic, the optimizer, the example programs, every hand-worked table in this guide, and 40 random programs.

#### The Fuzzer

`tests/fuzz.py` writes random Tansy programs that are always well-typed and always finish: it only generates counted loops, and functions may call only earlier functions. It leans toward nasty numbers like the smallest integer, −0.0 and 1.0e300.

```text
300 programs, 0 mismatches (15 ended in a runtime error, identically)
```

#### Testing the Tests

A passing test suite proves less than you'd think. Would it notice a bug? One way to find out is to plant some. `tests/mutants.py` breaks the compiler in nine different ways, one at a time, and reports who noticed. This is called **mutation testing**.

| Planted bug | Hand-written tests | Fuzzer (100 programs) |
| :--- | :--- | :--- |
| `**` groups to the left | ■ caught | ✕ missed |
| folder treats x - y as y - x | ■ caught | ■ caught |
| floats compared at 10 digits | ■ caught | ✕ missed |
| x * 0.0 folded to 0 | ■ caught | ■ caught |
| dead stores ignore other blocks | ■ caught | ■ caught |
| unused divisions deleted | ■ caught | ✕ missed |
| float != wrong for NaN | ✕ missed | ■ caught |
| user names clash with ours | ■ caught | ✕ missed |
| no guard on INT_MIN / -1 | ✕ missed | ✕ missed |

Three lessons from that table, and they generalize:

- **Neither column is enough.** A wrong associativity fools the fuzzer completely, because both halves share one parser and so they agree on the wrong answer. Only a hand-written expectation catches it. The NaN bug is the mirror image: nobody had thought to write that test, and the fuzzer stumbled on it. Differential testing is blind to anything the two sides have in common.
- **The table improved the tests.** On its first run, nobody caught the swapped subtraction. The fuzzer almost never wrote `a - b` near `b - a` in one block. It now makes such near-duplicates on purpose, and there's a hand-written test as well.
- **The missing −1 guard goes unnoticed here.** This table was made on an ARM64 Mac, where the hardware happens to do what Tansy wants. The bug is real and the tests can't see it. You need review, a second architecture, or a tool that knows LLVM's rules.

#### The Race

Now the fun part. `bench.py` runs four programs in the interpreter and as three native builds. Measured on an Apple M5 Max with Python 3.14 and Apple clang 21, best of several runs, with process start-up subtracted:

```text
program    interpreter   native -O0    opt + -O0    opt + -O2   compile
collatz     8402.28 ms     11.66 ms     11.34 ms      4.00 ms     90 ms
fib         6146.54 ms      2.38 ms      2.53 ms      1.83 ms     63 ms
primes      7131.06 ms      3.35 ms      3.17 ms      2.38 ms     63 ms
pi          6659.58 ms     10.19 ms      6.82 ms      2.48 ms     63 ms
(process start-up, already subtracted: 2.07 ms)
```

![Bar chart on a logarithmic scale comparing run times of four programs in the interpreter and in three native builds](figures/benchmark.svg)

*Figure 7. Run time on a log scale. Each gridline is ten times the one before, so the interpreter's bars stand for times hundreds to thousands of times longer.*

What to take from it:

- **Compiling wins by a factor of about 650 to 2,600 before LLVM's optimizer even starts,** and by up to about 3,400 with it. A tree-walker written in Python is about the slowest design there is, though, so don't quote this as "compilers versus interpreters" in general. A bytecode interpreter written in C would close much of that gap.
- **Our own passes barely show up** except on `pi`. Most of the remaining cost at `-O0` is loads and stores to the stack, and our passes don't remove those across blocks. LLVM's do.
- **Compiling costs roughly 60 to 90 milliseconds,** so a script that finishes faster than that in the interpreter shouldn't be compiled at all. Keep that number in mind for Section 36.

> **Try It Yourself (20 mins):** Run `python3 tests/fuzz.py 200 90000` to try 200 programs nobody has run before. Then plant your own bug in `opt.py` or `llvm.py`, something subtle, and see whether the fuzzer finds it. How many programs did it take? Finally, write the missing hand-written test for NaN: `x != x` should be `true` when `x` is `0.0 / 0.0`.

## Part 5: The Back End and the Real World

### 32. Choosing and Ordering Instructions

LLVM did our back end for us. Here's what it was doing. A back end has three jobs, and each affects the others: pick instructions, decide which values live in registers, and put the instructions in a good order.

#### Instruction Selection

The IR says *what* to compute. The chip offers a menu of ways to do it, and some items on the menu do several things at once. ARM64 can multiply and add in one instruction (`madd`), or shift one input on its way into an addition. x86-64's `lea` was meant for addresses and gets used for arithmetic all the time.

The usual method is **tiling**. Picture the computation as a small tree and each machine instruction as a jigsaw piece that covers one or more nodes at some cost. Selection means covering the whole tree at the lowest total cost. Simple compilers grab the biggest piece that fits at each spot, called **maximal munch** (the same name and spirit as in the lexer). Better ones use dynamic programming to find the cheapest cover.

Compilers know charming tricks. For `long f(long w) { return w * 2 + 1; }`, clang at `-O1` on ARM64 gives:

```text
    mov  w8, #1
    orr  x0, x8, x0, lsl #1
```

No multiply, and no *add* either. Doubling always leaves the lowest bit at 0, so adding 1 is the same as OR-ing it in, and `orr` can shift one input for free.

Division by a constant is another classic. `x % 10` becomes a multiplication by a large magic number and a few shifts, since multiplying is several times faster than dividing on most chips. Look at `mod_ten` in `code/c/loops.c`.

Last comes **peephole optimization**: slide a small window over the finished instructions and replace silly sequences, such as storing a value and immediately loading it back.

#### Scheduling

Modern processors start several instructions per cycle and work on many at once, but an instruction can't start until its inputs are ready. A load from cache takes a few cycles. If the very next instruction needs the result, it waits.

**List scheduling** is the standard approach within a block. Draw arrows for "needs the result of," then repeatedly pick a ready instruction, preferring the one with the longest chain of work behind it. Moving an unrelated instruction into the gap after a load costs nothing and hides the delay.

Big processors also reorder instructions themselves while running (**out-of-order execution**), so scheduling matters most on small, in-order chips and in tight loops. It fights with register allocation, too: spreading work out keeps more values alive at once.

> **Try It Yourself (10 mins):** In Compiler Explorer, compile functions that multiply an `int` by 3, 5, 7, 9 and 10 for x86-64 at `-O2`. Which ones use `lea`, and which need more than one instruction? Now switch to ARM64. Which multiplications get cheaper?

### 33. Register Allocation: A Coloring Puzzle

Registers are the fastest storage in the machine, and there are only a few dozen of them: 16 general-purpose ones on classic x86-64, 31 on ARM64, some of them reserved. The IR pretends that there's no limit. **Register allocation** squares that circle, and it's often the most valuable thing the back end does, because the alternative is going to memory.

#### The Insight

Two values can share a register if they're never needed at the same time. So:

1. Use **liveness** (Section 20) to find when each value is needed.
2. Build the **interference graph**: one node per value, and an edge between two that are live at the same time.
3. **Color** the graph with *k* colors, one per register, so that no edge joins two nodes of the same color.

It's the same problem as coloring a map so that neighbors differ, or scheduling exams so that no student has two at once.

#### Worked Example

Eight instructions, seven values:

```text
instruction      live after
a = load x       a
b = load y       a b
c = a + b        a b c
d = a * 3        b c d
e = c - d        b e
f = b * e        e f
g = e + f        g
give g           -
```

Work backward from the bottom to get the right-hand column yourself. An instruction's result starts to matter *after* it, and its inputs matter *before* it. Then each time a value is written, it interferes with everything else that's live at that moment.

![Left: bars showing where each of seven values is live. Right: the interference graph with each node labeled with one of three registers](figures/registers.svg)

*Figure 8. Live ranges, and the graph they produce, colored with three registers. Each register has its own fill pattern as well as a label.*

`a`, `b` and `c` are all live at once, so three registers is the minimum. Here's how to color by hand, using **simplify and select**:

- **Simplify:** find a node with fewer than *k* neighbors. Whatever its neighbors get, there will be a color left for it, so set it aside on a stack and remove it. Repeat. With *k* = 3, `a` goes first (two neighbors). Then `c` drops to two, then `b`, and the rest are easy.
- **Select:** pop nodes off the stack, giving each the first color its neighbors aren't using.

```text
k = 3: removed in order a c b d e f g
  a=r1  b=r3  c=r2  d=r1  e=r2  f=r1  g=r1  no spills

with registers:
  r1 = load x
  r3 = load y
  r2 = r1 + r3
  r1 = r1 * 3
  r2 = r2 - r1
  r1 = r3 * r2
  r1 = r2 + r1
  give r1
```

Notice `r1 = r1 * 3`: `a` dies in the very instruction that creates `d`, so they share a register.

#### When You Run Out: Spilling

With two registers it can't be done, and `python3 theory/regalloc.py` reports that `b` must be **spilled**: kept in memory and loaded when needed. The allocator then inserts the loads and stores and tries again. A good one spills the value that costs the least, which means one that's rarely used and preferably not in a loop.

#### What Real Compilers Do

Coloring gives good results and takes time. **Linear scan** walks once over the live ranges in order and is much quicker, so JITs like it. Production allocators (LLVM's is called "greedy") are elaborate: they split live ranges so that a value can sit in a register during the hot loop and in memory elsewhere. They also **coalesce** copies, giving both sides of `x = y` one register so the copy disappears. That's how most phi nodes end up costing nothing.

> **Try It Yourself (15 mins):** For the block `a = load p; b = a + 1; c = a * b; d = b + c; e = c - d; give e`, write the live-after sets, draw the interference graph, and find the smallest number of registers. Check it by editing `EXAMPLE` in `theory/regalloc.py`.

### 34. Calling Conventions and the Stack

A function compiled by one compiler can call a function compiled by another, in another language, years apart. That works because of the **calling convention**: a treaty about who puts what where. It's part of a platform's **ABI** (application binary interface).

#### The Treaty's Terms

| | ARM64 (Linux, macOS) | x86-64 (Linux, macOS) | x86-64 (Windows) |
| :--- | :--- | :--- | :--- |
| Integer arguments | x0 – x7 | rdi, rsi, rdx, rcx, r8, r9 | rcx, rdx, r8, r9 |
| Further arguments | Stack | Stack | Stack |
| Integer result | x0 | rax | rax |
| Callee must preserve | x19 – x28, x29 | rbx, rbp, r12 – r15 | those, plus rdi and rsi |
| Return address | Register x30 | Pushed on the stack | Pushed on the stack |

Floating-point values travel in their own registers. The details beyond this table are intricate (structs, variadic functions, alignment), which is a good reason to let LLVM handle it. Even variadic functions differ: Apple's ARM64 rules pass `printf`'s variable arguments on the stack, while standard ARM64 uses registers first.

#### Who Saves the Registers?

If a caller has a value in a register and calls a function that uses the same register, someone must save it.

- **Caller-saved** registers may be trashed by any call. If you need the value afterward, save it yourself.
- **Callee-saved** registers must come back unchanged. A function that wants one saves it first and restores it before returning.

The register allocator plays these against each other: a value that lives across a call goes into a callee-saved register, and a short-lived one goes into a caller-saved register.

#### The Stack Frame

Each active call owns a **frame** holding what didn't fit in registers: spilled values, saved registers, and local arrays.

![Stack diagram with main's frame at the top, then the frames for fib of 3 and fib of 2 below, with an arrow showing that the stack grows downward](figures/stack_frame.svg)

*Figure 9. A typical stack while `fib(3)` is calling `fib(2)`, simplified. Real compilers order frames in various ways and skip parts they don't need.*

The code that sets a frame up is the **prologue**, and the code that tears it down is the **epilogue**. A **leaf function** (one that calls nothing) can often skip both.

A **tail call** is a call that's the very last thing a function does. Its frame is no longer needed, so the compiler can reuse it and turn the call into a jump. Recursion in that form then uses constant stack space. Some languages (Scheme) guarantee this. In C it's an optimization that may or may not happen.

*(The Pro Enough Guide to Reverse Engineering looks at the same frames from the other side, reading them in finished programs.)*

> **Try It Yourself (10 mins):** Compile `long g(long); long f(long a, long b) { return g(b) + a; }` with `clang -O1 -S`. Find where `a` is kept safe during the call. Which callee-saved register is used, and where does the function save that register's old value?

### 35. Linkers, Runtimes and Garbage Collectors

The compiler's output usually isn't a program yet. It needs to be joined with other pieces, and it needs services while it runs.

#### Object Files and Linking

Compile a file with `-c` and you get an **object file** with sections for code, constants and data, plus two lists that matter most here:

- a **symbol table**: "I define `t_gcd`; I need `tansy_show_int`,"
- **relocations**: "at byte 40 there's a call whose address I don't know yet. Please fill it in."

The **linker** reads all the object files, matches needs to definitions, lays everything out in one address space, and patches the blanks. The format is called ELF on Linux, Mach-O on macOS and PE on Windows, and the ideas are the same.

```mermaid
flowchart LR
    A["program.o (needs tansy_show_int)"] --> LD["Linker"]
    B["runtime.o (defines it, needs printf)"] --> LD
    LD --> EXE["Executable"]
    LIB["C library (shared)"] -. "loaded at start" .-> EXE
```

- **Static linking** copies library code into your executable. **Dynamic linking** leaves a note for the loader, which finds the shared library when the program starts.
- *Undefined symbol* means that someone promised a function and nobody delivered. *Duplicate symbol* means two files did.
- C++ and Rust **mangle** names, encoding types and modules into the symbol (`_ZN3foo3barEi`), so that overloads don't collide. `c++filt` translates back.

The `nm` command lists an object file's symbols: `T` for defined code, `U` for undefined.

#### The Runtime

Everything a language needs while running but doesn't put into your source is its **runtime**: startup code, memory allocation, panics and exceptions, threads, reflection. C's is tiny, Go's includes a scheduler, and Java's is a whole virtual machine.

#### Garbage Collection in Outline

If a language lets you create objects and never free them, someone has to clean up. There are two families:

**Reference counting.** Every object carries a count of how many references point to it. At zero, it's freed at once. It's simple and predictable, but every pointer copy costs a little, and two objects that point at each other never reach zero. Swift uses it with `weak` references to break such cycles. CPython uses it plus a separate cycle detector.

**Tracing.** Start at the **roots** (globals and the stack), follow every pointer, and mark what you reach. Whatever isn't marked is garbage.

| Scheme | Idea | Trade-off |
| :--- | :--- | :--- |
| **Mark and sweep** | Mark reachable objects, free the rest | Leaves holes in memory |
| **Copying** | Move survivors to a fresh area | No holes and very quick allocation, but needs spare space |
| **Generational** | Most objects die young, so check the young ones often and the old ones rarely | Must track pointers from old to young |
| **Concurrent** | Collect while the program runs | Short pauses, at some cost in total speed |

The compiler has to help. A tracing collector must know which registers and stack slots hold pointers, so the compiler emits **stack maps**. For concurrent and generational collectors it adds a **write barrier**, a few instructions at each pointer store. Tansy has no heap at all, so it needs none of this. If you add strings that can be joined, or arrays, this decision is next on your list.

Rust takes a third road. Its ownership rules let the compiler work out where to free things, with no collector at all. *(The Pro Enough Guide to Rust covers that.)*

Collectors are still an active field. For example, Go 1.26 (February 2026) switched to a redesigned one, called Green Tea, by default.

> **Try It Yourself (10 mins):** Compile Tansy's `runtime.c` with `clang -c`, then run `nm runtime.o`. Which symbols are undefined, and where will they come from? In Python, make two objects that refer to each other, `del` both names, and call `gc.collect()`. What does the number it returns mean?

### 36. JITs: Compiling While You Run

An ahead-of-time compiler must guess. A **just-in-time compiler** can watch. It knows which functions are hot, which branches are taken, and that `x` has been an integer the last ten thousand times. In exchange, every millisecond spent compiling comes out of the user's time.

#### Why Tiers?

![Line chart of total time against number of calls for an interpreter, a baseline JIT and an optimizing JIT, with crossover points marked](figures/tiers.svg)

*Figure 10. Made-up costs that show the shape of the trade-off. Code that runs a few times should be interpreted, warm code deserves a quick compile, and hot code deserves a careful one.*

You don't know in advance how often something will run, so you start cheap and upgrade as evidence arrives. That's **tiered compilation**. V8, the JavaScript engine in Chrome and Node.js, has four levels:

```mermaid
flowchart LR
    I["Ignition: bytecode interpreter"] --> S["Sparkplug: instant baseline code"]
    S --> M["Maglev: quick optimizer"]
    M --> T["TurboFan: full optimizer"]
    M -. "assumption failed" .-> I
    T -. "assumption failed" .-> I
```

The JVM's HotSpot works in a similar way, with an interpreter and two compilers, C1 and C2.

#### Betting, with an Escape Hatch

In `a + b` in JavaScript, the operands could be numbers, strings or objects. If they've always been small integers, a JIT compiles just an integer add, protected by a **guard**: a quick test that the bet still holds. If the guard fails, the engine **deoptimizes**: it rebuilds the interpreter's state in mid-function and carries on there, slower and correct. **Inline caches** use the same idea for `obj.name`: remember the object's layout from last time, and check that it's the same.

That's why consistent types make JavaScript fast. You're keeping the JIT's bets good.

CPython has an experimental JIT as well. In Python 3.15 it's still off by default. The release notes report an average gain of about 7 to 8 percent on x86-64 Linux and 11 to 12 percent on Apple silicon in the project's benchmarks. You can try it on builds that include it by setting `PYTHON_JIT=1`.

#### A JIT for Tansy in One Page

The `llvmlite` package puts LLVM inside a Python process. We already produce LLVM IR as text, so a JIT is mostly plumbing. From `code/jit/jit_tansy.py`:

```python
module = llvm.parse_assembly(driver.to_llvm(SOURCE))
# ... optimize ...
engine = llvm.create_mcjit_compiler(module, machine)
engine.finalize_object()
address = engine.get_function_address("t_fib")        # a plain machine address
fib = ctypes.CFUNCTYPE(ctypes.c_int64, ctypes.c_int64)(address)
answer = fib(30)
```

There's no clang and no file on disk. It turns text into machine code in memory, then calls it. One run on the same Mac printed:

```text
compiled in 48.3 ms
fib(30) = 832040 in 1.38 ms
the same function in plain Python: 38 ms
```

Look closely, because it's the lesson of this whole section: compiling took *longer* than plain Python needed to finish the job. For one call to `fib(30)`, the JIT loses. By the second call it's ahead, and at a hundred calls it isn't close.

> [!NOTE]
> **JITs and security.** A JIT needs memory that's written and then executed, which is what attackers want too. Systems respond with rules such as "never writable and executable at the same time" (W^X). iOS doesn't let ordinary apps create executable memory at all.

> **Try It Yourself (15 mins):** Run the JIT script with `uv run --no-project --with llvmlite python jit/jit_tansy.py`. Using your own numbers, work out how many calls to `fib(30)` it takes before the JIT is ahead of plain Python. Then change 30 to 20 and work it out again.

### 37. Compilers for Editors: Language Servers

The red squiggle under your typo, jump-to-definition, rename-everywhere: they all come from a compiler front end that never exits. Before 2016, every editor needed its own plugin for every language. The **Language Server Protocol (LSP)**, created by Microsoft for VS Code, made it *m + n* again, like the shared IR in Section 2. Write one server, and every editor that speaks the protocol can use it. The current version of the specification is 3.18.

```mermaid
sequenceDiagram
    participant E as Editor
    participant S as Language server
    E->>S: initialize
    S-->>E: here's what I can do
    E->>S: didOpen (full text)
    S-->>E: publishDiagnostics (errors)
    E->>S: didChange (user typed)
    S-->>E: publishDiagnostics
    E->>S: definition of name at line 7, column 11?
    S-->>E: hello.tan, line 2, column 5
```

Messages are JSON, usually sent over standard input and output.

#### Why a Batch Compiler Isn't Enough

- **The code is nearly always broken.** You're in the middle of typing it. The parser must produce a useful tree anyway, with "missing" nodes where things should be.
- **It must answer in milliseconds, on every keystroke.** So servers work **incrementally**: they remember results and recompute only what a change affects. Rust's `rust-analyzer` and the Roslyn compiler for C# are built around that idea. They're organized as *queries* ("what's the type of this function?") whose answers are cached, instead of phases that run from start to finish.
- **It needs positions for everything,** including names and comments that a normal compiler throws away.

This is also why **tree-sitter** exists. It keeps an approximate tree up to date as you type and always returns *something*, which is plenty for highlighting and folding.

#### A Server for Tansy?

You already have the hard part. `driver.front_end` returns a checked tree or a list of diagnostics with exact positions. A minimal server needs a loop that reads messages, runs the front end on each change, and sends the diagnostics back. The Python package `pygls` handles the protocol. One trap: LSP counts lines and characters from **zero**, and counts characters in UTF-16 units by default.

> **Try It Yourself (20 mins):** Without any protocol, write a function `definition(source, line, col)` that returns the position where the name under the cursor was declared. You'll need the checker to remember each variable's declaration span. What should happen when the file has a type error somewhere else?

### 38. Can You Trust Your Compiler? Testing, Proofs and a Famous Hack

Compilers are among the most reliable large programs there are. They also have bugs, and a compiler bug is special: your source is right, and the program is wrong.

#### Random Programs Find Real Bugs

In a well-known 2011 paper, Xuejun Yang, Yang Chen, Eric Eide and John Regehr described **Csmith**, a generator of random C programs that carefully avoid undefined behavior. They compiled each program with several compilers and compared the outputs. They reported more than 325 previously unknown bugs, and every compiler they tested both crashed and silently produced wrong code on valid input. That's the technique you used in Section 31.

The modern toolbox:

| Technique | How it works | Tools |
| :--- | :--- | :--- |
| **Differential testing** | Same program, several compilers or levels, compare | Csmith, YARPGen, your harness |
| **Coverage-guided fuzzing** | Mutate inputs, keep those that reach new code | AFL++, libFuzzer |
| **Metamorphic testing** | Change a program in a way that shouldn't matter, and check that it doesn't | Equivalence-modulo-inputs methods |
| **Translation validation** | After each pass, prove that *this* output matches *this* input | Alive2, for LLVM |
| **Test-case reduction** | Shrink a failing program automatically | C-Reduce, `llvm-reduce` |

Reduction is the unsung hero. A 500-line random program that fails is a chore. The four-line version is a bug report.

#### Proving It Instead

**CompCert** is a C compiler whose translation is accompanied by a machine-checked proof: the generated code behaves as the source says. The Csmith team did find problems in CompCert too, but in parts that weren't covered by the proof at the time. They found no wrong-code bugs in the proven middle. The code it generates is slower than what GCC produces at high optimization levels, and some safety-critical industries consider that a fair trade.

#### "Reflections on Trusting Trust"

When Ken Thompson accepted the Turing Award (for Unix, with Dennis Ritchie), he gave a short lecture, published in 1984, that people still talk about. In outline:

1. Modify a compiler so that when it compiles the `login` program, it adds a secret back door. Anyone reading the compiler's source would notice.
2. So add a second trick: when the compiler recognizes that it's compiling *itself*, it inserts both tricks into the new compiler.
3. Compile that once, then restore the clean source code. The source is now innocent, and the binary isn't. Each new compiler built with it inherits the back door, and no amount of source reading will show it.

His point was about trust: you can't fully trust code that you didn't create yourself, and source review alone can't settle the matter. In 2023 Russ Cox published and explained Thompson's actual code.

It isn't hopeless:

- **Diverse double-compiling,** described by David A. Wheeler: compile the compiler's source with a second, unrelated compiler, then use the result to compile the same source again. If the final binary is bit-for-bit identical to the suspect one, the suspect matches its source (as long as both compilers aren't compromised in the same way).
- **Reproducible builds** make the same source always give the same bytes, so that independent people can compare.
- **Bootstrappable builds** start from a tiny program that a person can inspect and build upward, step by step, to a full compiler.

```mermaid
flowchart TD
    SRC["Compiler source"] --> B1["Built by an unrelated compiler"]
    B1 --> S1["Stage 1: same behavior, different bytes"]
    SRC --> S1B["Source again"]
    S1 --> S2["Stage 2: source compiled by stage 1"]
    S1B --> S2
    S2 --> CMP{"Identical to the suspect binary?"}
    CMP -- yes --> OK["Binary matches its source"]
    CMP -- no --> INV["Investigate"]
```

> **Try It Yourself (20 mins):** Write a test-case reducer for Tansy in about 20 lines: given a failing program and a function that says "still fails?", try deleting each line in turn, and keep the deletion if the program still fails. Repeat until nothing can be deleted. Try it with one of the planted bugs from `tests/mutants.py`.

### 39. Compilers for Machine Learning, in Outline

A neural network is a program: a graph of operations on big arrays of numbers. Running it one operation at a time, as ordinary Python does, wastes a lot of hardware. So machine learning has become one of the busiest areas in compilers. *(For what these networks compute, see the Pro Enough Guide to Building LLMs. For the chips, see the Pro Enough Guide to Modern GPU Design.)*

#### Same Pipeline, Bigger Values

| Ordinary compiler | ML compiler |
| :--- | :--- |
| Source text | A model traced or captured from Python |
| AST | A graph of tensor operations |
| Types | Element type **and shape**: a 32 × 768 array of 16-bit floats |
| Inlining and CSE | **Fusion** and graph simplification |
| Register allocation | Planning how large buffers share memory |
| Instruction selection | Choosing tuned kernels, or generating loops for a GPU |

#### The Star Optimization: Fusion

Consider `y = relu(a * b + c)` on arrays with a million elements. Run naively, that's three loops, and each writes a million-element temporary to memory just so that the next can read it back. Fusion makes it one loop:

```text
for i in 0..1000000:   y[i] = max(0, a[i] * b[i] + c[i])
```

The arithmetic is the same, and the trips to memory drop sharply. On modern hardware, moving data usually costs more than computing with it, so that's where the win is. It's the same idea as keeping values in registers, at a larger scale.

Tiling comes next: work on blocks small enough to stay in cache or in a GPU's fast local memory. Chapter 11 of the Dragon Book covers the mathematics behind that.

#### Names You'll Hear

- **PyTorch's `torch.compile`:** TorchDynamo captures the graph from running Python code, and TorchInductor, the default back end, generates code from it.
- **XLA:** an open-source compiler that takes models from PyTorch, TensorFlow and JAX and targets CPUs, GPUs and Google's TPUs. **StableHLO** is a portable set of operations for handing it models.
- **MLIR:** the kit from Section 22, used inside many of these.
- **Apache TVM:** a long-running open-source compiler for many kinds of hardware.
- **Mojo:** a Python-flavored language from Modular, built on MLIR.

What makes the field hard is less the theory than the churn: new chips, new number formats, new model shapes, and a user base that expects ordinary Python to work.

> **Try It Yourself (10 mins):** In plain Python or NumPy, compute `max(0, a*b + c)` for a million elements as three separate array operations. Count the temporary arrays. Then write down the fused loop, and count how many values are read from and written to memory in each version.

### 40. My Compiler Is Wrong, Now What? (And Where to Go Next)

Your compiled program prints 7 and it should print 3. Don't start reading code at random. A compiler is a pipeline, and pipelines are lovely to debug, because you can look at every joint.

#### The Five-Step Playbook

1. **Reproduce it small.** Delete everything that isn't needed for the failure. Most of the time, the bug is obvious by the time you have five lines left.
2. **Find the phase by printing between phases.** Look at the tokens, then the tree, then the IR, then the LLVM output, and stop at the first one that's wrong. With Tansy: `tokens`, `ast`, `ir --no-opt`, `ir`, `llvm`.
3. **Turn things off.** Wrong with your optimizer and right without it? Disable one pass at a time.
4. **Compare with something you trust:** the interpreter, a hand calculation, or the same program written in C.
5. **Write the test before the fix.** It should fail now and pass afterward. Then ask what *other* programs the same mistake would break.

```mermaid
flowchart TD
    A("Does the tree look right?") -- no --> P["Lexer or parser: precedence, missing token"]
    A -- yes --> B("Is the interpreter right?")
    B -- no --> SEM["Semantics or checker: types, rounding, scope"]
    B -- yes --> C("Is the unoptimized build right?")
    C -- no --> G["Lowering or emitter: wrong block, wrong instruction"]
    C -- yes --> D("Is your optimizer plus -O0 right?")
    D -- no --> O["Your passes: missed effect, stale value"]
    D -- yes --> U["Only -O2 fails: undefined behavior in your IR"]
```

#### Symptoms and Usual Suspects

| Symptom | First suspect |
| :--- | :--- |
| `8 - 3 - 2` gives 7 | Associativity: binding powers swapped, or right recursion |
| `-2 ** 2` or `not a == b` is wrong | The power of a prefix operator |
| The parser hangs | Recovery or a loop that doesn't consume a token; left recursion |
| Error points at the wrong line | You used the current token, not the previous one; tabs or newlines miscounted |
| Ten errors for one typo | No error type, or recovery that restarts in a bad place |
| A variable changes "by itself" | Two variables share a slot: shadowing, or a scope not popped |
| Right in the interpreter, wrong when compiled, only for negative numbers | Rounding direction of `/` and `%`; signed or unsigned comparison |
| Right at `-O0`, wrong at `-O2` | Undefined behavior or a wrong flag in your IR |
| Code after an `if` runs twice or never | A branch to the wrong label; a missing jump at the end of a block |
| LLVM: "expected instruction opcode" | A block with no terminator before the next label |
| LLVM: "multiple definition of local value" | Name collision in your output, or not really SSA |
| LLVM: "Instruction does not dominate all uses" | A temporary used on a path where it was never computed |
| Linker: undefined symbol | The runtime isn't linked, or a name isn't spelled the same on both sides |
| Works on one machine only | Undefined behavior, or a calling-convention mismatch |

#### When the Bug Really Is in Clang

It almost never is. Before you report one: check your program with `-fsanitize=undefined,address`, try another compiler and another version, and reduce the case. If it survives all that, congratulations, and the LLVM and GCC teams would like to hear from you.

#### Where to Go Next

**Grow Tansy.** In rough order of difficulty: strings you can join, `break` and `continue`, arrays (now you need a heap and bounds checks), records, functions as values (now you need closures), modules, generics. Each one touches every phase, and that's the exercise.

**Change one end.** Write a bytecode VM and see how much faster it is than the tree-walker. Emit WebAssembly. Or replace LLVM with your own ARM64 or x86-64 back end that spills everything. It'll be slow and entirely yours.

**Contribute.** Clang, `rustc`, Go, CPython and Ruby all welcome newcomers, and improving an error message is a traditional first patch.

**Read one book properly.** Section 5 has the shortlist, and Appendix C has more.

You started with a box nobody could explain. You've now seen inside it, built one, and caught it lying. That's pro enough.

> **Try It Yourself (30 mins):** Have a friend (or `tests/mutants.py`) plant one bug in your copy of Tansy without telling you where. Find it with the playbook, and time yourself. Which step told you the most?

## Appendix A: The "Pro Enough" Compiler Design Cheat Sheet

### Look Inside a Real Compiler

| You want to see | Command | Note |
| :--- | :--- | :--- |
| The commands clang would run | `clang -### main.c` | Prints, doesn't run |
| The syntax tree | `clang -fsyntax-only -Xclang -ast-dump f.c` | Long; pipe it to `less` |
| LLVM IR | `clang -O1 -S -emit-llvm -o - f.c` | `-O0` is wordy, `-O1` is readable |
| Assembly | `clang -O2 -S -o - f.c` | Add `-masm=intel` on x86 |
| IR after each pass | `clang -O2 -mllvm -print-after-all -c f.c` | Goes to standard error |
| One pass alone | `opt -S -passes=mem2reg f.ll` | Needs full LLVM |
| Symbols in an object file | `nm f.o` | `T` defined, `U` undefined |
| Python's bytecode | `python3 -m dis f.py` | |
| Undefined behavior at run time | `clang -fsanitize=undefined f.c` | Add `address` for memory errors |
| Grammar conflicts, with examples | `bison -Wcounterexamples g.y` | Bison 3.7 or later |

### Drive Tansy (from the `code` Folder)

| You want to | Command |
| :--- | :--- |
| Run in the interpreter | `python3 -m tansy run f.tan` |
| Build a native program | `python3 -m tansy build f.tan -o f` |
| See tokens or the tree | `python3 -m tansy tokens f.tan`, `... ast f.tan` |
| See the IR before and after our passes | `python3 -m tansy ir --no-opt f.tan`, `... ir f.tan` |
| See the LLVM IR | `python3 -m tansy llvm f.tan` |
| Run all the tests | `python3 -m unittest discover -s tests` |
| Fuzz | `python3 tests/fuzz.py 500 1234` (count, first seed) |
| Test the tests | `python3 tests/mutants.py` |
| Rerun the race | `python3 bench.py` |

### Tansy on One Card

| Piece | Syntax |
| :--- | :--- |
| Function | `fun name(a: int, b: float) -> bool { ... }` |
| Variables | `let x = 1;` (fixed), `var y = 2;` (can change), `y = 3;` |
| Control flow | `if c { } else if d { } else { }`, `while c { }`, `each i in 0..n { }` |
| Return, print | `give x;`, `show "text", x, y;` |
| Conditional value | `when c then a else b` |
| Pipe | <code>x &#124;&gt; f(y)</code> means `f(x, y)` |
| Conversion | `x as float`, `y as int` |
| Comment | `# to the end of the line` |

Precedence, tightest first: calls, `**` (groups right), unary `-`, `as`, `*` `/` `%`, `+` `-`, comparisons (no chaining), `not`, `and`, `or`, `|>`.

### Front-End Recipes

| Problem | Recipe |
| :--- | :--- |
| ε-closure | Every state reachable by ε arrows alone, including where you started |
| NFA to DFA | A DFA state is a set of NFA states; move on a character, then take the closure |
| Minimize a DFA | Split accepting from not; split any group whose members go to different groups; repeat |
| FIRST(A B ...) | FIRST(A) without ε; if A can be empty, also FIRST(B), and so on |
| FOLLOW(X) | For each `H -> ... X rest`: add FIRST(rest) without ε; if rest can be empty, add FOLLOW(H) |
| LL(1) table | Use the rule for tokens in FIRST(body); if the body can be empty, also for tokens in FOLLOW(head) |
| Left recursion, top-down | Replace with a loop that folds to the left |
| Pratt, left-associative | (*n*, *n* + 1) |
| Pratt, right-associative | (*n* + 1, *n*) |
| SLR reduce | Dot at the end of the rule, and the next token in FOLLOW(head) |

### Middle and Back-End Recipes

| Problem | Recipe |
| :--- | :--- |
| Find basic blocks | Leaders: first instruction, every jump target, every instruction after a jump |
| Dominator | A dominates B if every path from the entry to B passes A |
| Place phis for x | In the dominance frontier of every block that assigns x; repeat for the new phis |
| Liveness | out = union of successors' in; in = use ∪ (out − def); sweep backward to a fixed point |
| Interference | When a value is written, it conflicts with everything else live just after |
| Color with *k* registers | Remove nodes with fewer than *k* neighbors onto a stack; pop and color |
| Safe integer division for LLVM | Check for zero; replace a divisor of −1 by 1 and use the negated value |

## Appendix B: The "Pro Enough" Glossary

### A
- **ABI (Application Binary Interface):** the machine-level agreement between separately compiled pieces: calling convention, data layout, symbol naming.
- **Accepting state:** an automaton state that means "the text so far matches."
- **AFL++ (American Fuzzy Lop, plus plus):** a popular coverage-guided fuzzer.
- **Aliasing:** two names or pointers referring to the same memory.
- **Alive2:** a tool that checks whether an LLVM optimization preserved a function's meaning.
- **`alloca`:** the LLVM instruction that reserves a slot in the stack frame.
- **Ambiguous grammar:** one that gives some string more than one parse tree.
- **ANTLR (ANother Tool for Language Recognition):** a parser generator with targets in many languages.
- **AOT (Ahead-Of-Time) compiler:** one that translates the whole program before it runs.
- **ARM64 (AArch64):** the 64-bit ARM instruction set in phones, Apple silicon and many servers.
- **As-if rule:** a compiler may change anything as long as the observable behavior is the same.
- **Associativity:** which way operators of equal precedence group.
- **AST (Abstract Syntax Tree):** the tree of a program's meaning, without punctuation.
- **Available expressions:** an analysis of which results have already been computed on every path.

### B
- **Back edge:** an arrow in the control-flow graph that returns to a block that dominates its source; the mark of a loop.
- **Back end:** the part of a compiler that knows about the target processor.
- **Basic block:** a run of instructions entered only at the top and left only at the bottom.
- **Binding power:** the number that says how hard an operator pulls on its operand in Pratt parsing.
- **Bison:** the GNU parser generator, successor to `yacc`.
- **Bitcode:** LLVM IR in its compact binary form.
- **Bootstrapping:** building a compiler with an earlier version of itself, or from something simpler.
- **Bytecode:** compact instructions for a virtual machine.

### C
- **C-Reduce:** a tool that shrinks a failing C program to a small one.
- **Calling convention:** the rules for passing arguments, returning results and saving registers.
- **Callee-saved register:** one that a called function must hand back unchanged.
- **Caller-saved register:** one that any call may overwrite.
- **Cascading errors:** false errors caused by an earlier real one.
- **CFG (Control-Flow Graph):** basic blocks connected by the jumps between them. (Elsewhere it can also mean context-free grammar.)
- **Clang:** LLVM's compiler for C, C++ and Objective-C.
- **Closure (language feature):** a function together with the outer variables it uses.
- **Closure (of items or states):** everything you can reach without consuming input.
- **Coalescing:** giving both sides of a copy the same register so that the copy disappears.
- **Code generator:** the phase that produces assembly or machine code.
- **Coercion:** an implicit type conversion.
- **CompCert:** a C compiler with a machine-checked proof of correct translation.
- **Compiler Explorer:** the website `godbolt.org`, which shows compiler output live.
- **Concrete syntax tree:** a tree that keeps every token, comment and space.
- **Constant folding:** computing constant expressions at compile time.
- **Constant propagation:** carrying known constants to where they're used.
- **Context-free grammar:** rewrite rules that describe nested structure.
- **Copy propagation:** replacing uses of a copy with the original.
- **CPython:** the standard implementation of Python.
- **CSE (Common Subexpression Elimination):** computing a repeated expression only once.
- **Csmith:** a generator of random C programs for testing compilers.

### D
- **Dangling else:** the ambiguity of which `if` an `else` belongs to.
- **Data-flow analysis:** computing facts at every program point by passing them around the CFG until nothing changes.
- **DCE (Dead Code Elimination):** deleting code whose result is never used.
- **Deoptimization:** falling back from optimized JIT code to the interpreter when an assumption fails.
- **Derivation:** the sequence of rule applications from the start symbol to a sentence.
- **Desugaring:** rewriting convenient syntax into simpler syntax.
- **DFA (Deterministic Finite Automaton):** a machine with at most one move per character.
- **Dialect:** a set of operations and types in MLIR.
- **Differential testing:** running the same input through several implementations and comparing.
- **Diverse double-compiling:** checking a compiler binary by rebuilding it by way of a second, independent compiler.
- **Dominance frontier:** the blocks where a block's dominance ends; where phis go.
- **Dominator:** a block that every path from the entry must pass through.
- **Dragon Book:** *Compilers: Principles, Techniques, and Tools*.
- **Driver:** the program that runs a compiler's phases, assembler and linker in order.
- **Dynamic scoping:** looking names up in the callers instead of the surrounding text.
- **Dynamic typing:** checking types while the program runs.

### E
- **ELF (Executable and Linkable Format):** the object and executable format on Linux.
- **Epilogue:** the code that takes down a stack frame.
- **ε (epsilon):** the empty string; an ε move consumes no input.
- **Error type:** a special type that silences follow-on errors.

### F
- **FIRST(X):** the tokens that X can start with.
- **Fixed point:** the state where repeating a step changes nothing.
- **flex:** a lexer generator that builds DFAs from regular expressions.
- **FOLLOW(X):** the tokens that can come right after X.
- **Frame:** one call's area on the stack.
- **Front end:** the part of a compiler that knows about the source language.
- **Fusion:** merging several array loops into one.
- **Fuzzing:** testing with large numbers of generated inputs.

### G
- **Garbage collection (GC):** automatically freeing memory that can no longer be reached.
- **GCC (GNU Compiler Collection):** the free compiler suite begun by Richard Stallman in 1987.
- **Generational collection:** checking young objects often and old ones rarely.
- **GLR (Generalized LR):** an LR variant that explores several parses at once.
- **Goto (in LR parsing):** the state reached by moving the dot over a symbol.
- **Guard:** a quick test in JIT code that an assumption still holds; also, a check around an unsafe instruction.

### H
- **Hindley–Milner:** a type-inference method that finds the most general types without annotations.
- **HIR (High-level Intermediate Representation):** the first of Rust's internal languages after the AST.
- **HotSpot:** the standard Java virtual machine, with compilers called C1 and C2.

### I
- **Ignition:** V8's bytecode interpreter.
- **Immediate dominator:** a block's closest dominator other than itself.
- **Implementation-defined behavior:** left to the compiler, which must document its choice.
- **Induction variable:** a variable that changes by a fixed amount in each iteration.
- **Inline cache:** remembering an object's layout at one place in the code to speed up later lookups.
- **Inlining:** replacing a call with the function's body.
- **Instruction selection:** choosing machine instructions to cover the IR.
- **Interference graph:** a graph joining values that can't share a register.
- **Interpreter:** a program that executes another program directly.
- **IR (Intermediate Representation):** the language a compiler uses between source and machine code.
- **Item:** a grammar rule with a dot marking progress.

### J
- **JAX:** a Python library for numerical computing that compiles through XLA.
- **JIT (Just-In-Time) compiler:** one that compiles while the program runs.
- **JVM (Java Virtual Machine):** the engine that runs Java bytecode.

### L
- **LALR(1) (Look-Ahead LR):** LR parsing with merged states; the default in `yacc` and `bison`.
- **Lark:** a parser library for Python.
- **Leader:** the first instruction of a basic block.
- **Leaf function:** one that calls no others.
- **Left recursion:** a rule whose body starts with its own head.
- **Lexeme:** the exact text of a token.
- **Lexer (scanner, tokenizer):** the phase that turns characters into tokens.
- **Lexical scoping:** a name's meaning is decided by the surrounding text.
- **libFuzzer:** LLVM's in-process, coverage-guided fuzzer.
- **LICM (Loop-Invariant Code Motion):** moving unchanging work out of a loop.
- **Linear scan:** a fast register allocator that walks over live ranges in order.
- **Linker:** the tool that joins object files into a program.
- **List scheduling:** ordering instructions by picking ready ones by priority.
- **Live:** said of a value that may still be read.
- **LL(1) (Left-to-right, Leftmost derivation):** top-down parsing with one token of lookahead.
- **LLVM:** the compiler toolkit used by Clang, Rust, Swift and Tansy. The name no longer stands for anything.
- **`llvm-reduce`:** LLVM's tool for shrinking a failing IR file.
- **llvmlite:** a Python package that wraps LLVM.
- **Lowering:** translating to a simpler, more machine-like form.
- **LR(1) (Left-to-right, Rightmost derivation in reverse):** bottom-up parsing with one token of lookahead.
- **LSP (Language Server Protocol):** the standard way for editors to talk to language tools.
- **LTO (Link-Time Optimization):** optimizing across files when linking.
- **LuaJIT:** a fast JIT-compiled implementation of Lua.

### M
- **Mach-O (Mach Object):** the object and executable format on macOS.
- **Maglev:** V8's quick optimizing compiler.
- **Mangling:** encoding types and modules into symbol names.
- **Mark and sweep:** a garbage collector that marks reachable objects and frees the rest.
- **Maximal munch:** always take the longest match; used for tokens and for instruction selection.
- **`mem2reg`:** the LLVM pass that turns stack slots into SSA values and phis.
- **Menhir:** a parser generator for OCaml.
- **Metamorphic testing:** changing a program in ways that shouldn't matter and checking that they don't.
- **Middle end:** the part that works on the IR and depends on neither the language nor the chip.
- **MIR (Mid-level Intermediate Representation):** the internal language where Rust's borrow checker works.
- **MLIR (Multi-Level Intermediate Representation):** an LLVM project for building IRs out of dialects.
- **Mojo:** a Python-like language from Modular, built on MLIR.
- **Mutation testing:** planting bugs to see whether the tests notice.

### N
- **Name resolution:** linking each use of a name to its declaration.
- **NaN (Not a Number):** the float result of things like 0.0 / 0.0; it isn't equal to anything, itself included.
- **NFA (Nondeterministic Finite Automaton):** a machine that may be in several states at once.
- **Nominal typing:** types match by name.
- **Nonterminal:** a grammar symbol that can be rewritten.
- **`nsw` (no signed wrap):** an LLVM promise that an operation doesn't overflow.

### O
- **Object file:** compiled code with blanks for the linker to fill in.
- **Occurs check:** the test that stops type inference from building an infinite type.
- **`opt`:** LLVM's command-line tool for running passes on IR.

### P
- **Panic-mode recovery:** skipping tokens until a likely restart point after a syntax error.
- **Parser:** the phase that turns tokens into a tree.
- **Parser generator:** a tool that writes a parser from a grammar.
- **Pass:** one walk over the program that analyzes or changes it.
- **PE (Portable Executable):** the object and executable format on Windows.
- **PEG (Parsing Expression Grammar):** a grammar style with ordered choices and no ambiguity.
- **Peephole optimization:** improving short sequences of instructions.
- **pest:** a parser generator for Rust.
- **Phi (φ) function:** SSA's "pick the value for the path you took."
- **Poison:** LLVM's marker for the result of a broken promise.
- **Pratt parsing:** parsing expressions by binding power. Also called precedence climbing.
- **Precedence:** which operators group more tightly.
- **Prologue:** the code that sets up a stack frame.
- **pygls:** a Python package for writing language servers.

### R
- **Reaching definitions:** an analysis of which assignments could supply each use.
- **Recursive descent:** a hand-written parser with one function per rule.
- **Reduce:** replace a rule's body on the stack with its head.
- **Reference counting:** freeing an object when nothing points to it any longer.
- **Reference implementation:** the version that defines the right answer.
- **Register allocation:** deciding which values live in registers.
- **Regular expression:** a pattern that a finite automaton can match.
- **Relocation:** a note telling the linker to fill in an address.
- **Reproducible build:** one where the same source always gives identical bytes.
- **Roots:** the globals and stack slots where a tracing collector starts.
- **Runtime:** the code that a language needs while its programs run.

### S
- **Sanitizer:** a compiler option that adds run-time checks, such as UBSan (undefined behavior) and ASan (memory addresses).
- **Scheduling:** ordering instructions to avoid waiting.
- **Scope:** the region of the program where a name is visible.
- **`select`:** an LLVM instruction that picks one of two values without a branch.
- **Semantic analysis:** checking names, types and other meaning.
- **Shadowing:** an inner name hiding an outer one.
- **Shift:** push the next token onto the parser's stack.
- **Shift/reduce conflict:** an LR table entry with two possible moves.
- **Short-circuit evaluation:** skipping the right side of `and` or `or` when the left decides.
- **SIL (Swift Intermediate Language):** Swift's own IR, above LLVM's.
- **SIMD (Single Instruction, Multiple Data):** instructions that work on several values at once.
- **SLR (Simple LR):** the LR method that uses FOLLOW sets to decide when to reduce.
- **Soundness:** the guarantee that accepted programs can't have certain errors.
- **Span:** a position range in the source.
- **Sparkplug:** V8's instant baseline compiler.
- **Spill:** keep a value in memory because registers ran out.
- **SSA (Static Single Assignment):** a form where each name is assigned exactly once.
- **StableHLO:** a portable set of machine-learning operations.
- **Stack map:** a record of where pointers live, for the garbage collector.
- **Static typing:** checking types before the program runs.
- **Strength reduction:** replacing an expensive operation with a cheaper one.
- **Structural typing:** types match by shape.
- **Subset construction:** converting an NFA into a DFA.
- **Symbol table:** the map from names to what's known about them; also, an object file's list of names.

### T
- **TAC (Three-Address Code):** IR with one operation and at most two inputs per instruction.
- **Tail call:** a call that's the last action of a function.
- **Tansy:** the language you build in this guide.
- **Temporary:** a name made up by the compiler for an intermediate result.
- **Terminal:** a grammar symbol that's a token.
- **Terminator:** the jump or return that ends a basic block.
- **Thompson's construction:** building an NFA from a regular expression, piece by piece.
- **Tiered compilation:** moving hot code from quick compilers to careful ones.
- **Tiling:** covering an expression tree with instructions; also, splitting loops into cache-sized blocks.
- **Token:** a word or symbol of the language.
- **`torch.compile`:** PyTorch's compiler entry point.
- **TorchDynamo:** the part of PyTorch that captures a graph from running Python code.
- **TorchInductor:** PyTorch's default code generator for captured graphs.
- **Translation validation:** proving that one particular compilation was correct.
- **Transpiler:** a source-to-source compiler.
- **tree-sitter:** an incremental parser system for editors.
- **Tree walk:** processing a tree by visiting each node and its children.
- **Trusting trust:** Ken Thompson's demonstration that a compiler binary can hide a back door that its source doesn't show.
- **TurboFan:** V8's full optimizing compiler.
- **TVM:** an open-source machine-learning compiler from Apache.
- **Type checker:** the phase that verifies that operations suit their values.

### U
- **UB (Undefined Behavior):** code for which the language promises nothing at all.
- **Unification:** making two types equal by filling in unknowns.
- **Unrolling:** repeating a loop's body to cut the number of jumps.
- **Unspecified behavior:** one of several allowed results, not documented.
- **uv:** a fast Python package and environment tool, used here to run scripts with extra packages.

### V
- **V8:** the JavaScript engine in Chrome and Node.js.
- **Vectorization:** using SIMD instructions for loop iterations.
- **Virtual machine (VM):** here, a program that executes bytecode.

### W
- **WebAssembly:** a portable low-level code format for browsers and servers.
- **Write barrier:** extra instructions at pointer stores that keep a collector informed.
- **W^X ("write xor execute"):** the rule that memory is never writable and executable at once.

### X
- **x86-64:** the 64-bit instruction set of Intel and AMD processors.
- **XLA (Accelerated Linear Algebra):** an open-source machine-learning compiler.

### Y
- **`yacc` (Yet Another Compiler-Compiler):** the classic Unix parser generator by Stephen C. Johnson.
- **YARPGen (Yet Another Random Program Generator):** a random program generator that targets optimizer bugs.

## Appendix C: Where to Learn More

### Books
- **Crafting Interpreters** by Robert Nystrom. The friendliest start: one language, two implementations. Free to read at `craftinginterpreters.com`.
- **Compilers: Principles, Techniques, and Tools** (2nd ed.) by Aho, Lam, Sethi and Ullman. The Dragon Book. See Section 5 for how to use it.
- **Engineering a Compiler** (3rd ed.) by Keith Cooper and Linda Torczon. The best second textbook, strong on optimization.
- **Modern Compiler Implementation in ML / C / Java** by Andrew Appel. One complete compiler, phase by phase.
- **Writing a C Compiler** by Nora Sandler (No Starch, 2024). Build a compiler for a real subset of C, step by step.
- **Writing An Interpreter In Go** and **Writing A Compiler In Go** by Thorsten Ball. Short, code-first and fun.
- **Types and Programming Languages** by Benjamin Pierce. The standard text on type systems, for when Section 16 leaves you wanting more.
- **Linkers and Loaders** by John Levine. Older, and still a clear account of what happens after the compiler.
- **The Garbage Collection Handbook** by Richard Jones, Antony Hosking and Eliot Moss. Everything about reclaiming memory.

### Courses, Free Online
- **Cornell CS 6120: Advanced Compilers.** A self-guided graduate course with videos and hands-on tasks. The natural next step after Part 3.
- **Alex Aiken's compilers course (Stanford).** A full introductory course with an optional project: a compiler for a small object-oriented language.
- **Nand to Tetris.** Build a computer from logic gates up, including a compiler for its language.

### Official Documentation
- **LLVM's "Kaleidoscope" tutorial** (`llvm.org/docs/tutorial`): a language front end in C++, step by step.
- **LLVM Language Reference:** the exact meaning of every IR instruction. Look up `sdiv` and `add` to see the fine print.
- **MLIR** (`mlir.llvm.org`): has its own "Toy" tutorial.
- **The Rust Compiler Development Guide:** a readable tour of a large production compiler.
- **The Bison manual:** also a good explanation of LALR parsing and conflicts.
- **Language Server Protocol specification:** published by Microsoft on GitHub Pages.

### Sites, Articles and Papers
- **Compiler Explorer** (`godbolt.org`): if you use one link from this page, make it this one.
- **"Simple but Powerful Pratt Parsing"** by Alex Kladov (matklad): a short, clear article on the method.
- **Eli Bendersky's blog:** years of careful posts on parsing, LLVM and JITs.
- **John Regehr's blog** (*Embedded in Academia*): undefined behavior and compiler testing from one of Csmith's authors.
- **"Reflections on Trusting Trust"** by Ken Thompson: a few pages you won't forget. Pair it with Russ Cox's 2023 article about running the real code.
- **Max Bernstein's list of programming-language resources:** a well-tended collection of links.

### Code Worth Reading
- **chibicc** by Rui Ueyama: a small C compiler whose commit history is written to be read in order.
- **Lua:** a complete, fast bytecode language in a modest amount of clean C.
- **CPython's `Grammar/python.gram` and `Python/` folder:** see a language you use every day from the inside.

### Practice
- **Advent of Code:** many years include a puzzle or two that wants a small parser or virtual machine.
- **The LLVM Discourse forum and the `r/ProgrammingLanguages` community on Reddit:** good places to show a hobby language and get useful comments.

### Sibling Guides
*Python*, *C* and *Rust* for the languages; *Discrete Math* for automata and graphs; *Reverse Engineering* for reading compiled code from the other side; *Building LLMs* and *Modern GPU Design* for what machine-learning compilers feed. Find them at [proenough.com/guides](https://proenough.com/guides/).

## Appendix D: Answers to the Try It Yourself Problems

**§1.** Open-ended. For a search box: tokens might be `from:`, a name, a quoted phrase, and plain words.

**§2.** The tree calls it a `BinaryOperator` with `'*'`; LLVM IR calls it `mul` (with `nsw`, Section 22); ARM64 assembly calls it `mul`, and x86-64 calls it `imul`.

**§3.** Regex library: usually a compiler to an internal program, plus an interpreter for it (some have JITs). Java: compiled to bytecode, then interpreted and JIT-compiled. Rust: ahead of time. Spreadsheet: usually an interpreter over a tree or simple bytecode. Sass: transpiler. Java and the regex library fit several rows.

**§4.** Dividing is slow, so the compiler shifts right by 3. A shift rounds *down*, and C division rounds toward zero, so for negative inputs it first adds 7. That's the extra work.

**§5.** Open-ended.

**§6.** (a) `x`, `<=`, `y`, `**`, `2`. (b) It gives `3` and then `abc`, two tokens. Many languages treat that as an error, which you can do by checking for a letter right after a number. (c) Use `[0-9]+(\.[0-9]+)?`.

**§7.** (a) and (c) State AB: "empty, or the last digit was 0" (not accepting). State C: "the last digit was 1" (accepting). From either one, `0` goes to AB and `1` goes to C.

**§8.** `((2 * 3) - 4) - 1` = 1. With `Expr -> Term - Expr`, it groups right: `(2 * 3) - (4 - 1)` = 3.

**§9.** FIRST gains `[` for Expr, Atom and List. FOLLOW gains `]` for all six nonterminals: List directly (it's followed by `]`), and the rest by inheritance. It's still LL(1).

**§10.** (a) It says "expected a value, found $". Better would be "the `(` after `f` was never closed." (c) After eating a comma, the loop goes back to its `while` test and is happy to find `)`. In the grammar, a comma must be followed by an Expr. Many languages allow trailing commas on purpose, since they make multi-line lists easier to edit.

**§11.** (a) In the inner call the minimum is 100, and the second `**` has left power 101, so it's absorbed: right grouping. (b) `"%": (70, 71)` and `"<": (50, 51)`. (c) It parses as `(-2) ** 2`, which is 4 instead of −4.

**§12.** (a) Shift `(`, shift `n`, reduce T → n, reduce E → T, shift `)`, reduce T → ( E ), reduce E → T, accept: four reductions. (b) It fails in state 5 (just after the minus), where `)` has no entry.

**§13.** The precedence list (`%left '*' '/' '%'`) and the rules (`expr '%' expr { $$ = fmod($1, $3); }`). The lexer already passes any single character through, so it needs nothing. With the two lines swapped, `+` binds tighter than `*`, and `1 + 2 * 3` gives 9.

**§14.** Lexical: 1. Dynamic: 2. Python prints 1. The Bash version prints 2.

**§15.** $2^{53} + 1$ can't be stored exactly in a double; it becomes $2^{53}$. For conversion: convenience. Against: large integers silently lose digits.

**§16.** The inner call says *a = b → c*. The outer call passes a *c* to `f`, so *c = b*. Result: `(a -> a) -> a -> a`.

**§17.** Open-ended.

**§18.** You need blocks for the first test (`a > 0`), the second test (`b > 0`), the comparison, each arm, the join, and the exit. The first test's false arrow must skip the second test. (Tansy makes extra blocks, because it computes the value of `and` first and then branches on it.)

**§19.** One, for `x`, in the test block: `x2 = phi(x1 from entry, x3 from body)`. Then `x3 = x2 * 2` in the body and `y1 = x2 + 1` at the end.

**§20.** entry: {n}; test: {a, b, n}; body: {a, b, n}; done: {a}. Two sweeps reach the answer and a third confirms it (going from the bottom up). `t` is used only inside `body`, so it's never live at a boundary.

**§21.** b = 4 (folding); c = x * 4 (propagation); d is the same expression (CSE); f = 0 and is unused (identity, then DCE). Left over: `t = x * 4; give t + t`.

**§22.** At `-O0`: four blocks and several loads and stores. At `-O2`: one block, using the intrinsic `llvm.smax` ("signed maximum").

**§23.** `int can_grow(int x) { return x < INT_MAX; }`

**§24.** −3 and −1. For Fibonacci, use two `var`s and an `each i in 0..15` loop with a `let` to hold the old value.

**§25.** Python's `|` takes the first match, so if `/` came first, `//` would become two tokens. Add it to `TOKEN_RE` and to `INFIX` as `(70, 71)`.

**§26.** Add a `used` flag to the variable's record, set it wherever a name is looked up for reading, and check it when the scope is popped. Most compilers don't warn about parameters by default.

**§27.** `fib(20)` makes 21,891 calls. Caching is safe because `fib`'s result depends only on its argument. It would be wrong for a function that uses `show`, since the output would vanish on repeated calls.

**§28.** Blocks: `body` (which ends by testing the condition) and `done`. The branch goes to `done` if the condition is true, and back to `body` otherwise.

**§29.** `n % 2` isn't guarded: the divisor is the constant 2. With a variable divisor you'll see the zero check, a trap block and the `select`s.

**§30.** (b) `x % 1` is 0 for every integer, so that's safe. `x / x` isn't: when `x` is 0 it must trap.

**§31.** Open-ended.

**§32.** x86-64: 3, 5 and 9 take a single `lea`. 7 is `8x − x`, and 10 is `2x` followed by `lea`: two instructions each. ARM64: 3, 5 and 9 take one `add` with a shift; 7 and 10 still take two.

**§33.** Live after each: {a}, {a, b}, {b, c}, {c, d}, {e}, {}. Edges: a–b, b–c, c–d. Two registers are enough.

**§34.** On ARM64, `x19`. The function saves the old `x19` on the stack in its prologue (`stp x20, x19, ...`) and restores it before returning. On x86-64 it's `rbx`, saved with `push`.

**§35.** The C library's `printf`, `fputs`, `fprintf`, `fflush` and `exit`, plus the names for standard output and error (your list may vary a little by system). They come from the C library at link and load time. `gc.collect()` returns how many unreachable objects it found.

**§36.** Solve compile time + *n* × JIT time < *n* × Python time. With the numbers in the text: *n* > 48.3 / (38 − 1.38), about 1.3, so two calls. `fib(20)` does about 123 times less work, so you'd need roughly 160 calls.

**§37.** The rest of the file should still work. That means the checker must keep its results even when it finds errors, instead of throwing them away.

**§38.** The shape: loop over the lines, build the program without line *i*, keep that version if it still fails, and repeat until a full pass removes nothing.

**§39.** Three operations, with two temporaries plus the result. Separately: 5 million reads and 3 million writes. Fused: 3 million reads and 1 million writes.

**§40.** Open-ended. Printing between phases usually narrows things down fastest.
