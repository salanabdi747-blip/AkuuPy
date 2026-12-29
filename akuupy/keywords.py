"""Keyword registry for AkuuPy.

This module is the single source of truth for the Somali keywords understood by
the translator.  New keywords can be added by extending ``_KEYWORD_SPECS``.

Only *exact* NAME tokens are translated.  Identifiers such as ``magac`` or
``tirooyin`` are left untouched, and attribute names after a dot are preserved
by the translator.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

AKUUPY_VERSION = "0.5.0"


@dataclass(frozen=True)
class KeywordSpec:
    """Description of one AkuuPy keyword and its Python equivalent."""

    akuu: str
    python: str
    category: str
    description: str


_KEYWORD_SPECS: tuple[KeywordSpec, ...] = (
    KeywordSpec("daabac", "print", "builtin", "Soo bandhig qoraalka ama qiimaha."),
    KeywordSpec("geli", "input", "builtin", "Ka akhri xog isticmaalaha."),
    KeywordSpec("haddii", "if", "conditional", "Shuruud: haddii ay run tahay."),
    KeywordSpec("haddii_kale", "else", "conditional", "Haddii shuruuddu been tahay."),
    KeywordSpec(
        "haddii_kale_haddii",
        "elif",
        "conditional",
        "Shuruud kale oo la tijaabinayo.",
    ),
    KeywordSpec("inta", "while", "loop", "Wareeg inta shuruuddu run tahay."),
    KeywordSpec("ku_celi", "for", "loop", "Wareeg ku celi shay kasta."),
    KeywordSpec("gudaha", "in", "operator", "Xubin ka mid ah (in)."),
    KeywordSpec("shaqo", "def", "function", "Qeex shaqo (function)."),
    KeywordSpec("soo_celi", "return", "function", "Soo celi qiime shaqo."),
    KeywordSpec("Run", "True", "constant", "Qiimaha run (True)."),
    KeywordSpec("Been", "False", "constant", "Qiimaha been (False)."),
    KeywordSpec("iyo", "and", "operator", "AND macquul ah."),
    KeywordSpec("ama", "or", "operator", "OR macquul ah."),
    KeywordSpec("ma", "not", "operator", "NOT macquul ah."),
    KeywordSpec("fasal", "class", "class", "Qeex fasal (class)."),
    KeywordSpec("isku_day", "try", "exception", "Isku day (try) in la fuliyo."),
    KeywordSpec("haddii_qalad_dhaco", "except", "exception", "Qabo khalad (except)."),
    KeywordSpec("ugu_dambayn", "finally", "exception", "Fuli si walba (finally)."),
    KeywordSpec("tuur_qalad", "raise", "exception", "Tuur khalad (raise)."),
    KeywordSpec("soo_geli", "import", "module", "Soo geli module AkuuPy ah (import)."),
)

# MappingProxyType keeps the public registry read-only at runtime.
KEYWORDS = MappingProxyType({spec.akuu: spec for spec in _KEYWORD_SPECS})
TRANSLATION_MAP = MappingProxyType({spec.akuu: spec.python for spec in _KEYWORD_SPECS})
PYTHON_TO_AKUU = MappingProxyType({spec.python: spec.akuu for spec in _KEYWORD_SPECS})
KEYWORD_SPECS = tuple(_KEYWORD_SPECS)


def get_keyword(name: str) -> KeywordSpec | None:
    """Return the specification for an AkuuPy keyword, or ``None``."""

    return KEYWORDS.get(name)


def is_akuu_keyword(name: str) -> bool:
    """Return ``True`` when *name* is a reserved AkuuPy keyword."""

    return name in KEYWORDS


__all__ = [
    "AKUUPY_VERSION",
    "KEYWORDS",
    "KEYWORD_SPECS",
    "KeywordSpec",
    "PYTHON_TO_AKUU",
    "TRANSLATION_MAP",
    "get_keyword",
    "is_akuu_keyword",
]
