"""Error types and user-facing Somali error formatting for AkuuPy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class RuntimeFrame:
    """One AkuuPy call-stack frame captured when a runtime error occurred."""

    name: str
    lineno: int
    filename: str
    source_line: str = ""


def source_line_at(source: str, lineno: int | None) -> str | None:
    """Return the 1-based source line *lineno*, if it exists."""

    if lineno is None or lineno < 1:
        return None
    lines = source.splitlines()
    if lineno <= len(lines):
        return lines[lineno - 1]
    return None


class AkuuError(Exception):
    """Base class for all expected, user-facing AkuuPy errors."""

    title = "Khalad"

    def __init__(
        self,
        message: str,
        *,
        filename: str | None = None,
        lineno: int | None = None,
        column: int | None = None,
        source_line: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.filename = filename
        self.lineno = lineno
        self.column = column
        self.source_line = source_line

    def format(self) -> str:
        lines = [f"{self.title}: {self.message}"]
        if self.lineno is not None:
            _append_source_location(
                lines, self.filename, self.lineno, self.column, self.source_line
            )
        elif self.filename:
            lines.append(f'  File "{self.filename}"')
        return "\n".join(lines)

    def __str__(self) -> str:  # pragma: no cover - trivial delegation
        return self.format()


_MAX_TRACEBACK_FRAMES = 12


def _append_source_location(
    lines: list[str],
    filename: str | None,
    lineno: int,
    column: int | None,
    source_line: str | None,
) -> None:
    name = filename or "<akuu>"
    lines.append(f'  File "{name}", line {lineno}')
    if source_line is not None:
        display_line = source_line.rstrip("\r\n")
        lines.append(f"    {display_line}")
        if column is not None:
            column = max(0, min(column, len(display_line)))
            lines.append("    " + " " * column + "^")


class TranslationError(AkuuError):
    """The source could not be tokenized/translated safely."""

    title = "Khalad turjumaad (TranslationError)"


class AkuuSyntaxError(AkuuError):
    """The translated program is not valid AkuuPy/Python syntax."""

    title = "Khalad qaab-dhismeed (SyntaxError)"


class UnsupportedFeatureError(AkuuSyntaxError):
    """The program uses a feature outside the AkuuPy 0.3 subset."""

    title = "Khalad qaab-dhismeed (UnsupportedFeatureError)"

    def __init__(self, feature: str, *, message: str | None = None, **kwargs) -> None:
        self.feature = feature
        if message is None:
            message = f"Maanta lama taageero: {feature}."
        super().__init__(message, **kwargs)


class AkuuRuntimeError(AkuuError):
    """A runtime error raised while executing an AkuuPy program."""

    title = "Khalad fulin"

    def __init__(
        self,
        message: str,
        *,
        python_type: str = "RuntimeError",
        frames: Iterable[RuntimeFrame] = (),
        **kwargs,
    ) -> None:
        super().__init__(message, **kwargs)
        self.python_type = python_type
        self.frames = tuple(frames)

    def format(self) -> str:
        lines = [f"Khalad: {self.message} ({self.python_type})"]
        if self.frames:
            frames: list[RuntimeFrame | None] = list(self.frames)
            omitted = 0
            if len(frames) > _MAX_TRACEBACK_FRAMES:
                head = 4
                tail = _MAX_TRACEBACK_FRAMES - head - 1
                omitted = len(frames) - head - tail
                frames = frames[:head] + [None] + frames[-tail:]
            for frame in frames:
                if frame is None:
                    lines.append(f"  ... {omitted} frames oo dhexe ayaa la dhaafay ...")
                    continue
                lines.append(
                    f'  File "{frame.filename}", line {frame.lineno}, in {frame.name}'
                )
                if frame.source_line:
                    lines.append(f"    {frame.source_line.strip()}")
        elif self.lineno is not None:
            _append_source_location(
                lines, self.filename, self.lineno, self.column, self.source_line
            )
        elif self.filename:
            lines.append(f'  File "{self.filename}"')
        return "\n".join(lines)

    def __str__(self) -> str:  # pragma: no cover - trivial delegation
        return self.format()


class SecurityError(AkuuRuntimeError):
    """Access to a forbidden host/Python capability was attempted."""

    def __init__(self, message: str, **kwargs) -> None:
        kwargs.setdefault("python_type", "SecurityError")
        super().__init__(message, **kwargs)


class ExecutionLimitError(AkuuRuntimeError):
    """A configured execution limit (steps, recursion, size) was exceeded."""

    def __init__(self, message: str, **kwargs) -> None:
        kwargs.setdefault("python_type", "ExecutionLimitError")
        super().__init__(message, **kwargs)


def exception_message_for_instance(instance: object) -> str:
    """Return a message for an exception value caught in AkuuPy code."""

    attrs = getattr(instance, "attrs", None)
    if not isinstance(attrs, dict):
        return str(instance)
    args = attrs.get("args")
    if isinstance(args, tuple):
        if not args:
            return ""
        if len(args) == 1:
            return str(args[0])
        return str(args)
    if "message" in attrs:
        return str(attrs["message"])
    return ""


def describe_host_exception(exc: BaseException) -> tuple[str, str]:
    """Translate a Python exception into a Somali message and type name.

    The English technical detail is kept in many messages so that developers
    can still diagnose the underlying Python failure.
    """

    type_name = type(exc).__name__

    if isinstance(exc, ZeroDivisionError):
        return "Qaybinta eber (0) lama sameyn karo.", type_name
    if isinstance(exc, UnboundLocalError):
        return "Doorsoomaha maxalliga ah ee aan wali la xidhin ayaa la isticmaalay.", type_name
    if isinstance(exc, NameError):
        return f"Magac lama aqoonsan. Variable aan jirin: {exc}", type_name
    if isinstance(exc, TypeError):
        return f"Nooca xogta lama jaanqaadayo. Nooca xogta khaldan: {exc}", type_name
    if isinstance(exc, ValueError):
        return f"Qiimaha la bixiyay khaldan: {exc}", type_name
    if isinstance(exc, IndexError):
        return (
            f"Index-ka aad codsatay lama helin. Tilmaamuhu wuu ka baxsan yahay xadka: {exc}",
            type_name,
        )
    if isinstance(exc, KeyError):
        return (
            f"Dictionary key-ga lama helin. Furaha {exc} lagama helin dikshinarka.",
            type_name,
        )
    if isinstance(exc, AttributeError):
        return f"Sifada la codsaday lama helin: {exc}", type_name
    if isinstance(exc, EOFError):
        return "Input-ka wuu dhammaaday; wax badan lama bixin.", type_name
    if isinstance(exc, OverflowError):
        return f"Tirada aad ayay u weynaatay: {exc}", type_name
    if isinstance(exc, RecursionError):
        return "Xadka recursion-ka ee Python ayaa la gaaray.", type_name
    if isinstance(exc, MemoryError):
        return "Xusuustu way dhammaatay.", type_name
    if isinstance(exc, OSError):
        return f"Khalad nidaam (I/O): {exc}", type_name
    if isinstance(exc, AssertionError):
        return "Hubinta (assert) waa fashilantay.", type_name
    return f"Khalad lama filaan ah: {exc}", type_name


__all__ = [
    "AkuuError",
    "AkuuRuntimeError",
    "AkuuSyntaxError",
    "ExecutionLimitError",
    "RuntimeFrame",
    "SecurityError",
    "TranslationError",
    "UnsupportedFeatureError",
    "describe_host_exception",
    "source_line_at",
]
