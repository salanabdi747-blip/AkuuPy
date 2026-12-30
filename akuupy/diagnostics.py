"""Structured diagnostics for AkuuPy developer tools.

The human-facing error formatter lives in :mod:`akuupy.errors`.  This module
adds a stable, JSON-serializable view of those same errors for editors, CI
jobs, and other tooling, without changing the interpreter's error behavior.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .errors import (
    AkuuError,
    AkuuRuntimeError,
    AkuuSyntaxError,
    ExecutionLimitError,
    RuntimeFrame,
    SecurityError,
    TranslationError,
    UnsupportedFeatureError,
)

# Stable diagnostic code ranges:
#   AKU0001 translation       AKU0002 syntax
#   AKU0003 unsupported       AKU0004 security
#   AKU0005 execution limit   AKU0100 runtime
#   AKU0103 file I/O
DIAGNOSTIC_CODES = {
    "AkuuError": "AKU0000",
    "TranslationError": "AKU0001",
    "AkuuSyntaxError": "AKU0002",
    "UnsupportedFeatureError": "AKU0003",
    "SecurityError": "AKU0004",
    "ExecutionLimitError": "AKU0005",
    "AkuuRuntimeError": "AKU0100",
    "FileError": "AKU0103",
}


@dataclass(frozen=True)
class Diagnostic:
    """One structured, serializable diagnostic produced by AkuuPy."""

    code: str
    phase: str
    message: str
    exception_type: str
    severity: str = "error"
    filename: str | None = None
    line: int | None = None
    column: int | None = None
    source_line: str | None = None
    hint: str | None = None
    stack: tuple[RuntimeFrame, ...] = ()
    cause: "Diagnostic | None" = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary with stable keys."""

        data: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity,
            "phase": self.phase,
            "message": self.message,
            "type": self.exception_type,
            "filename": self.filename,
            "line": self.line,
            "column": self.column,
            "source_line": self.source_line,
            "hint": self.hint,
        }
        if self.stack:
            data["stack"] = [
                {
                    "function": frame.name,
                    "filename": frame.filename,
                    "line": frame.lineno,
                    "column": frame.column,
                    "source_line": frame.source_line or None,
                }
                for frame in self.stack
            ]
        if self.cause is not None:
            data["cause"] = self.cause.to_dict()
        return data


def _diagnostic_type(error: AkuuError) -> str:
    """Return the Python-style type name for *error*."""

    if isinstance(error, UnsupportedFeatureError):
        return "UnsupportedFeatureError"
    if isinstance(error, TranslationError):
        return "TranslationError"
    if isinstance(error, SecurityError):
        return "SecurityError"
    if isinstance(error, ExecutionLimitError):
        return "ExecutionLimitError"
    if isinstance(error, AkuuSyntaxError):
        return "SyntaxError"
    if isinstance(error, AkuuRuntimeError):
        return error.python_type
    return type(error).__name__


def diagnostic_from_error(error: AkuuError) -> Diagnostic:
    """Convert an :class:`AkuuError` into a structured :class:`Diagnostic`."""

    stack: tuple[RuntimeFrame, ...] = ()
    cause: Diagnostic | None = None
    if isinstance(error, AkuuRuntimeError):
        stack = tuple(error.frames)
        if error.cause is not None:
            cause = diagnostic_from_error(error.cause)
    return Diagnostic(
        code=getattr(error, "code", DIAGNOSTIC_CODES["AkuuError"]),
        phase=getattr(error, "phase", "runtime"),
        message=error.message,
        exception_type=_diagnostic_type(error),
        filename=error.filename,
        line=error.lineno,
        column=error.column,
        source_line=error.source_line,
        hint=error.hint,
        stack=stack,
        cause=cause,
    )


def diagnostic_from_os_error(error: BaseException, filename: str) -> Diagnostic:
    """Convert a file read/decode failure into a file diagnostic."""

    return Diagnostic(
        code=DIAGNOSTIC_CODES["FileError"],
        phase="io",
        message=f"Khalad fayl: lama akhri karo '{filename}': {error}",
        exception_type=type(error).__name__,
        filename=filename,
        hint=(
            "Hubi in faylku jiro, uu yahay fayl la akhriyi karo, "
            "oo uu isticmaalo UTF-8 (check the path and UTF-8 encoding)."
        ),
    )


__all__ = [
    "DIAGNOSTIC_CODES",
    "Diagnostic",
    "diagnostic_from_error",
    "diagnostic_from_os_error",
]
