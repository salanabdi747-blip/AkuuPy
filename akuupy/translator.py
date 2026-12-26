"""Token-aware AkuuPy -> Python source translator.

The translator uses :mod:`tokenize`; it never uses string replacement on the
whole source.  Only exact ``NAME`` tokens found in the keyword registry are
rewritten, so strings, comments, indentation, line endings, identifiers, and
normal Python syntax are preserved byte-for-byte outside the replaced names.

Context rule
------------
A keyword token immediately following ``.`` is an attribute name and is *not*
translated.  This keeps constructs such as ``obj.ma`` intact.  All other exact
keyword names are reserved words and are translated wherever they occur.
"""

from __future__ import annotations

import io
import tokenize
from dataclasses import dataclass

from .errors import TranslationError, source_line_at
from .keywords import TRANSLATION_MAP

# Tokens that do not count as the previous syntactic token when deciding
# whether a NAME is an attribute after a dot.
_NON_SIGNIFICANT = {
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENDMARKER,
    getattr(tokenize, "ENCODING", -1),
}


@dataclass(frozen=True)
class Replacement:
    """One keyword replacement performed by the translator."""

    akuu: str
    python: str
    lineno: int
    column: int
    end_lineno: int
    end_column: int


@dataclass(frozen=True)
class TranslationResult:
    """Result of translating one AkuuPy source string."""

    original: str
    translated: str
    filename: str
    replacements: tuple[Replacement, ...]

    @property
    def changed(self) -> bool:
        return bool(self.replacements)

    @property
    def replacement_count(self) -> int:
        return len(self.replacements)


def translate(source: str, filename: str = "<akuu>") -> str:
    """Translate AkuuPy source to Python source and return the code."""

    return translate_with_details(source, filename=filename).translated


def translate_with_details(source: str, filename: str = "<akuu>") -> TranslationResult:
    """Translate *source* and return code plus replacement metadata."""

    if not isinstance(source, str):
        raise TypeError("source must be a str")

    line_offsets = _line_offsets(source)
    previous_significant: tokenize.TokenInfo | None = None
    found: list[tuple[tokenize.TokenInfo, str]] = []

    try:
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        for token in tokens:
            if token.type == tokenize.NAME:
                python_name = TRANSLATION_MAP.get(token.string)
                is_attribute = (
                    previous_significant is not None
                    and previous_significant.type == tokenize.OP
                    and previous_significant.string == "."
                )
                if python_name is not None and not is_attribute:
                    found.append((token, python_name))

            if token.type not in _NON_SIGNIFICANT:
                previous_significant = token
    except (tokenize.TokenError, IndentationError, TabError) as exc:
        raise _translation_error_from_tokenize(exc, source, filename) from exc

    # Apply right-to-left so earlier character offsets stay valid.
    translated = source
    for token, python_name in reversed(found):
        start = _absolute_offset(line_offsets, token.start)
        end = _absolute_offset(line_offsets, token.end)
        translated = translated[:start] + python_name + translated[end:]

    replacements = tuple(
        Replacement(
            akuu=token.string,
            python=python_name,
            lineno=token.start[0],
            column=token.start[1],
            end_lineno=token.end[0],
            end_column=token.end[1],
        )
        for token, python_name in found
    )

    return TranslationResult(
        original=source,
        translated=translated,
        filename=filename,
        replacements=replacements,
    )


def _line_offsets(source: str) -> list[int]:
    """Return the absolute character offset at which each 1-based line starts."""

    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    return offsets


def _absolute_offset(offsets: list[int], position: tuple[int, int]) -> int:
    row, column = position
    return offsets[row - 1] + column


def _translation_error_from_tokenize(
    exc: BaseException, source: str, filename: str
) -> TranslationError:
    if isinstance(exc, tokenize.TokenError):
        detail = str(exc.args[0]) if exc.args else str(exc)
        position = exc.args[1] if len(exc.args) > 1 else None
        lineno = position[0] if isinstance(position, tuple) and position else None
        column = position[1] if isinstance(position, tuple) and len(position) > 1 else None
    else:
        detail = getattr(exc, "msg", None) or str(exc)
        lineno = getattr(exc, "lineno", None)
        offset = getattr(exc, "offset", None)
        # IndentationError offsets are 1-based; AkuuPy columns are 0-based.
        column = max(offset - 1, 0) if isinstance(offset, int) else None

    return TranslationError(
        f"Lambarrada (tokens) lama fahmin: {detail}",
        filename=filename,
        lineno=lineno,
        column=column,
        source_line=source_line_at(source, lineno),
    )


__all__ = [
    "Replacement",
    "TranslationResult",
    "translate",
    "translate_with_details",
]
