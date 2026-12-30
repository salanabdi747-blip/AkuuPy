"""Error types and user-facing Somali error formatting for AkuuPy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterable

if TYPE_CHECKING:
    from .diagnostics import Diagnostic

_TRANSLATION_HINT = (
    "Hubi xargaha (quotes), qawska, iyo badhanka (indentation); "
    "faylku waa inuu isticmaalo UTF-8."
)
_UNSUPPORTED_HINT = (
    "Qaabkan lama taageero AkuuPy 0.6.1; eeg README qaybta "
    "'Language supported in 0.6'."
)
_SECURITY_HINT = (
    "AkuuPy ma ogola sifooyin gaar ah (private/dunder), awoodo host ah, "
    "ama module-yada ka baxsan module root-ka la oggolaaday."
)
_LIMIT_HINT = (
    "Hubi loop/recursion-kaaga ama kordhi xadka CLI (--max-...) "
    "haddii loo baahdo."
)


def _hint_for_syntax(message: str) -> str | None:
    lower = message.lower()
    if "expected ':'" in lower:
        return "Ku dar ':' dhamaadka bayaanka (add ':' at the end of the statement)."
    if any(
        marker in lower
        for marker in (
            "was never closed",
            "unmatched",
            "does not match opening parenthesis",
            "unexpected eof",
        )
    ):
        return "Hubi qawska furan iyo kan xiran (check matching brackets)."
    if "unterminated string" in lower or "unterminated triple-quoted" in lower:
        return "Hubi in xargaha (quotes) la xiray (close the string literal)."
    if "unexpected indent" in lower or "unindent does not match" in lower:
        return "Hubi badhanka (indentation) ee sadarka iyo kan ka horreeya."
    if "invalid syntax" in lower:
        return (
            "Hubi qaab-dhismeedka bayaanka; eeg README qaybta luuqadda "
            "la taageeray (check statement syntax)."
        )
    return None


def _hint_for_runtime(python_type: str) -> str | None:
    hints = {
        "NameError": (
            "Hubi in magacu sax yahay oo la qeexay ka hor isticmaalkiisa "
            "(check spelling and define the name before use)."
        ),
        "UnboundLocalError": (
            "Xidh doorsoome maxalli ah ka hor inta aan la isticmaalgin "
            "(assign the local before reading it)."
        ),
        "ZeroDivisionError": (
            "Hubi qiimaha qaybiyaha ka hor qaybinta (guard the divisor)."
        ),
        "TypeError": (
            "Hubi nooca xogta iyo tirada doodaha (check value types and "
            "argument counts)."
        ),
        "ValueError": (
            "Hubi qiimaha la bixiyay (check the value passed to the operation)."
        ),
        "IndexError": (
            "Hubi in index-ku uu ku jiro xadka xogta (check the sequence bounds)."
        ),
        "KeyError": (
            "Hubi furaha dict-ka ama isticmaal .get() (check the key or use .get())."
        ),
        "AttributeError": (
            "Hubi magaca sifada ama method-ka (check the attribute/method name)."
        ),
        "ImportError": (
            "Hubi module-ka iyo wareegga import-ka (check the module and import cycle)."
        ),
        "ModuleNotFoundError": (
            "Hubi in module-ku yahay fayl .ak oo ku jiro --module-root ama "
            "leaf la oggolaaday ee stdlib (xisaab, waqti, json)."
        ),
        "RecursionError": (
            "Hubi shuruudda joojinta recursion-ka (verify the base case)."
        ),
        "EOFError": (
            "Bixi input badan ama hubi input-ka la filayay (provide expected input)."
        ),
        "AssertionError": (
            "Hubi shuruudda 'assert' (check the asserted condition)."
        ),
        "OSError": (
            "Hubi faylasha iyo awoodaha nidaamka (check files and system access)."
        ),
    }
    return hints.get(python_type)


@dataclass(frozen=True)
class RuntimeFrame:
    """One AkuuPy call-stack frame captured when a runtime error occurred."""

    name: str
    lineno: int
    filename: str
    source_line: str = ""
    column: int | None = None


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
    code = "AKU0000"
    phase = "runtime"

    def __init__(
        self,
        message: str,
        *,
        filename: str | None = None,
        lineno: int | None = None,
        column: int | None = None,
        source_line: str | None = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.filename = filename
        self.lineno = lineno
        self.column = column
        self.source_line = source_line
        self.hint = hint

    def to_diagnostic(self) -> "Diagnostic":
        """Return this error as a structured :class:`akuupy.Diagnostic`."""

        from .diagnostics import diagnostic_from_error

        return diagnostic_from_error(self)

    def format(self) -> str:
        lines = [f"{self.title}: {self.message}"]
        if self.lineno is not None:
            _append_source_location(
                lines, self.filename, self.lineno, self.column, self.source_line
            )
        elif self.filename:
            lines.append(f'  File "{self.filename}"')
        _append_hint(lines, self.hint)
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


def _append_hint(lines: list[str], hint: str | None) -> None:
    if hint:
        lines.append(f"  Tilmaam (hint): {hint}")


class TranslationError(AkuuError):
    """The source could not be tokenized/translated safely."""

    title = "Khalad turjumaad (TranslationError)"
    code = "AKU0001"
    phase = "translation"

    def __init__(self, message: str, *, hint: str | None = None, **kwargs) -> None:
        super().__init__(
            message,
            hint=hint if hint is not None else _TRANSLATION_HINT,
            **kwargs,
        )


class AkuuSyntaxError(AkuuError):
    """The translated program is not valid AkuuPy/Python syntax."""

    title = "Khalad qaab-dhismeed (SyntaxError)"
    code = "AKU0002"
    phase = "syntax"

    def __init__(self, message: str, *, hint: str | None = None, **kwargs) -> None:
        super().__init__(
            message,
            hint=hint if hint is not None else _hint_for_syntax(message),
            **kwargs,
        )


class UnsupportedFeatureError(AkuuSyntaxError):
    """The program uses a feature outside the supported AkuuPy subset."""

    title = "Khalad qaab-dhismeed (UnsupportedFeatureError)"
    code = "AKU0003"
    phase = "validation"

    def __init__(
        self,
        feature: str,
        *,
        message: str | None = None,
        hint: str | None = None,
        **kwargs,
    ) -> None:
        self.feature = feature
        if message is None:
            message = f"Maanta lama taageero: {feature}."
        super().__init__(
            message,
            hint=hint if hint is not None else _UNSUPPORTED_HINT,
            **kwargs,
        )


class AkuuRuntimeError(AkuuError):
    """A runtime error raised while executing an AkuuPy program."""

    title = "Khalad fulin"
    code = "AKU0100"
    phase = "runtime"

    def __init__(
        self,
        message: str,
        *,
        python_type: str = "RuntimeError",
        frames: Iterable[RuntimeFrame] = (),
        hint: str | None = None,
        cause: "AkuuRuntimeError | None" = None,
        **kwargs,
    ) -> None:
        super().__init__(
            message,
            hint=hint if hint is not None else _hint_for_runtime(python_type),
            **kwargs,
        )
        self.python_type = python_type
        self.frames = tuple(frames)
        self.cause = cause

    def _format_header_and_frames(self) -> list[str]:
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
                    display_line = frame.source_line.strip()
                    lines.append(f"    {display_line}")
                    if frame.column is not None:
                        leading = len(frame.source_line) - len(
                            frame.source_line.lstrip()
                        )
                        caret_column = max(
                            0, min(frame.column - leading, len(display_line))
                        )
                        lines.append("    " + " " * caret_column + "^")
        elif self.lineno is not None:
            _append_source_location(
                lines, self.filename, self.lineno, self.column, self.source_line
            )
        elif self.filename:
            lines.append(f'  File "{self.filename}"')
        return lines

    def format(self) -> str:
        lines = self._format_header_and_frames()
        if self.cause is not None:
            lines.append("  Khaladka asalka ah (direct cause):")
            for cause_line in self.cause.format().splitlines():
                lines.append(f"  {cause_line}")
        _append_hint(lines, self.hint)
        return "\n".join(lines)

    def __str__(self) -> str:  # pragma: no cover - trivial delegation
        return self.format()


class SecurityError(AkuuRuntimeError):
    """Access to a forbidden host/Python capability was attempted."""

    code = "AKU0004"
    phase = "security"

    def __init__(
        self, message: str, *, hint: str | None = None, **kwargs
    ) -> None:
        kwargs.setdefault("python_type", "SecurityError")
        super().__init__(
            message,
            hint=hint if hint is not None else _SECURITY_HINT,
            **kwargs,
        )


class ExecutionLimitError(AkuuRuntimeError):
    """A configured execution limit (steps, recursion, size) was exceeded."""

    code = "AKU0005"
    phase = "limit"

    def __init__(
        self, message: str, *, hint: str | None = None, **kwargs
    ) -> None:
        kwargs.setdefault("python_type", "ExecutionLimitError")
        super().__init__(
            message,
            hint=hint if hint is not None else _LIMIT_HINT,
            **kwargs,
        )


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
