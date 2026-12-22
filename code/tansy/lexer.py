"""Characters in, tokens out."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .diagnostics import CompileError, Diagnostic, Span

KEYWORDS = {
    "fun", "give", "let", "var", "if", "else", "while", "each", "in", "show",
    "when", "then", "and", "or", "not", "as", "true", "false",
}

# Order matters: Python's `|` takes the first alternative that matches, so the
# longer operators must come before their own prefixes ("**" before "*").
TOKEN_RE = re.compile(r"""
    (?P<space>   [ \t\r\n]+ | \#[^\n]* )
  | (?P<float>   [0-9]+ \. [0-9]+ (?: [eE] [+-]? [0-9]+ )? )
  | (?P<int>     [0-9]+ )
  | (?P<name>    [A-Za-z_] [A-Za-z_0-9]* )
  | (?P<string>  " [^"\n]* " )
  | (?P<op>      \|> | -> | \*\* | \.\. | == | != | <= | >= | [-+*/%<>=(){},:;] )
""", re.VERBOSE)


@dataclass(frozen=True)
class Token:
    kind: str      # "int", "float", "name", "string", "eof", or the text itself
    text: str
    span: Span


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    problems: list[Diagnostic] = []
    pos, line, line_start = 0, 1, 0
    while pos < len(source):
        match = TOKEN_RE.match(source, pos)
        if match is None:
            span = Span(line, pos - line_start + 1)
            bad = source[pos]
            hint = "strings must close on the same line" if bad == '"' else ""
            problems.append(Diagnostic(f"unexpected character {bad!r}", span, hint))
            pos += 1                      # skip it and keep going
            continue
        text, group = match.group(), match.lastgroup
        if group == "space":
            newlines = text.count("\n")
            if newlines:
                line += newlines
                line_start = pos + text.rindex("\n") + 1
        else:
            span = Span(line, pos - line_start + 1, len(text))
            is_fixed = group == "op" or text in KEYWORDS
            tokens.append(Token(text if is_fixed else group, text, span))
        pos = match.end()
    tokens.append(Token("eof", "", Span(line, pos - line_start + 1)))
    if problems:
        raise CompileError(problems)
    return tokens
