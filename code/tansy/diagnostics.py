"""Source positions and error messages. Every other phase uses this one."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    """A stretch of source text on one line (line and col start at 1)."""
    line: int
    col: int
    length: int = 1


@dataclass
class Diagnostic:
    message: str
    span: Span
    help: str = ""

    def render(self, source: str, filename: str) -> str:
        lines = source.split("\n")
        text = lines[self.span.line - 1] if self.span.line <= len(lines) else ""
        gutter = " " * len(str(self.span.line))
        carets = "^" * max(1, self.span.length)
        out = [
            f"error: {self.message}",
            f"{gutter}--> {filename}:{self.span.line}:{self.span.col}",
            f"{gutter} |",
            f"{self.span.line} | {text}",
            f"{gutter} | {' ' * (self.span.col - 1)}{carets}",
        ]
        if self.help:
            out.append(f"{gutter} = help: {self.help}")
        return "\n".join(out)


class CompileError(Exception):
    """Raised at the end of a phase that found one or more problems."""

    def __init__(self, diagnostics: list[Diagnostic]):
        super().__init__("; ".join(d.message for d in diagnostics))
        self.diagnostics = diagnostics


class RuntimeTrap(Exception):
    """A Tansy program did something its rules forbid, such as x / 0."""
