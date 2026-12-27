"""Execution trace events for AkuuPy debugging foundations.

Tracing is opt-in.  With no ``trace_hook`` installed, the interpreter skips
trace event construction and formatting altogether.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TraceEvent:
    """One execution event emitted by :class:`akuupy.Interpreter`.

    ``kind`` is one of ``call``, ``line``, ``return``, or ``exception``.
    ``depth`` is the active AkuuPy frame depth after entering a call and before
    leaving a return.  ``source_line`` is the original ``.ak`` source line.
    """

    kind: str
    filename: str
    lineno: int
    function: str
    source_line: str = ""
    column: int | None = None
    depth: int = 1
    detail: str | None = None

    def format(self) -> str:
        """Return a stable one-line human-readable representation."""

        parts = [
            f"TRACE {self.kind}",
            f"{self.filename}:{self.lineno}",
            f"depth={self.depth}",
            self.function,
        ]
        if self.detail:
            parts.append(f"({self.detail})")
        text = " ".join(parts)
        if self.source_line:
            text += f": {self.source_line.strip()}"
        return text

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation."""

        return {
            "kind": self.kind,
            "filename": self.filename,
            "line": self.lineno,
            "column": self.column,
            "function": self.function,
            "depth": self.depth,
            "detail": self.detail,
            "source_line": self.source_line,
        }


__all__ = ["TraceEvent"]
