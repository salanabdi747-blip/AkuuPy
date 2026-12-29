"""AkuuPy: a Somali-English mixed programming language built on Python.

Public API
----------
``translate(source)``
    Token-aware AkuuPy -> Python translation (returns Python source).
``Interpreter`` / ``run`` / ``run_file``
    Validate, analyze, and execute AkuuPy with the built-in AST interpreter.
``KEYWORDS`` / ``TRANSLATION_MAP``
    Read-only keyword registry.
``Diagnostic`` / ``TraceEvent``
    Structured JSON diagnostics and opt-in execution trace events.
"""

from .diagnostics import (
    DIAGNOSTIC_CODES,
    Diagnostic,
    diagnostic_from_error,
    diagnostic_from_os_error,
)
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
from ._stdlib._policy import JsonPolicy, StdlibPolicy
from .interpreter import ExecutionLimits, Interpreter, run, run_file
from .keywords import (
    AKUUPY_VERSION,
    KEYWORD_SPECS,
    KEYWORDS,
    PYTHON_TO_AKUU,
    TRANSLATION_MAP,
    KeywordSpec,
    get_keyword,
    is_akuu_keyword,
)
from .tracing import TraceEvent
from .translator import (
    Replacement,
    TranslationResult,
    translate,
    translate_with_details,
)

__version__ = AKUUPY_VERSION

__all__ = [
    "AKUUPY_VERSION",
    "__version__",
    "AkuuError",
    "AkuuRuntimeError",
    "AkuuSyntaxError",
    "DIAGNOSTIC_CODES",
    "Diagnostic",
    "ExecutionLimitError",
    "ExecutionLimits",
    "Interpreter",
    "JsonPolicy",
    "KEYWORDS",
    "KEYWORD_SPECS",
    "KeywordSpec",
    "PYTHON_TO_AKUU",
    "Replacement",
    "RuntimeFrame",
    "SecurityError",
    "StdlibPolicy",
    "TRANSLATION_MAP",
    "TraceEvent",
    "TranslationError",
    "TranslationResult",
    "UnsupportedFeatureError",
    "diagnostic_from_error",
    "diagnostic_from_os_error",
    "get_keyword",
    "is_akuu_keyword",
    "run",
    "run_file",
    "translate",
    "translate_with_details",
]
