"""Runtime values, environments, limits, and method allowlists for AkuuPy."""

from __future__ import annotations

import ast
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, TYPE_CHECKING

from ._analysis import ScopeInfo

if TYPE_CHECKING:  # pragma: no cover
    from .interpreter import Interpreter


# ---------------------------------------------------------------------------
# Resource limits
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExecutionLimits:
    """Resource limits enforced by :class:`akuupy.interpreter.Interpreter`.

    Defaults are deliberately finite so that simple accidental infinite loops,
    runaway recursion, or huge integer/sequence allocations fail with a clear
    AkuuPy error instead of hanging the host process.
    """

    max_steps: int = 1_000_000
    max_recursion_depth: int = 100
    max_sequence_length: int = 1_000_000
    max_integer_bits: int = 1_000_000
    max_power_exponent: int = 10_000

    def __post_init__(self) -> None:
        for name in (
            "max_steps",
            "max_recursion_depth",
            "max_sequence_length",
            "max_integer_bits",
            "max_power_exponent",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} waa inuu noqdaa tiro sax ah oo ka weyn 0.")


DEFAULT_LIMITS = ExecutionLimits()


# ---------------------------------------------------------------------------
# Runtime value wrappers
# ---------------------------------------------------------------------------


_MISSING = object()
"""Sentinel for a required keyword-only parameter without a default."""


@dataclass
class Env:
    """A lexical environment: local bindings plus a link to its closure."""

    parent: "Env | None"
    scope: ScopeInfo
    is_module: bool = False
    values: dict[str, Any] = field(default_factory=dict)


@dataclass(eq=False, repr=False)
class UserFunction:
    """A function defined in AkuuPy source."""

    name: str
    node: ast.FunctionDef
    scope: ScopeInfo
    closure: Env
    defaults: tuple[Any, ...]
    kw_defaults: tuple[Any, ...]
    filename: str = "<akuu>"
    source_lines: tuple[str, ...] = ()
    source_map: Any = None
    scopes: dict[int, ScopeInfo] = field(default_factory=dict)
    owner_class: "AkuuClass | None" = None

    def __repr__(self) -> str:
        return f"<shaqo {self.name}>"

    __str__ = __repr__


@dataclass(eq=False, repr=False)
class LambdaFunction:
    """An anonymous function created by a ``lambda`` expression."""

    name: str
    node: ast.Lambda
    scope: ScopeInfo
    closure: Env
    defaults: tuple[Any, ...]
    kw_defaults: tuple[Any, ...]
    filename: str = "<akuu>"
    source_lines: tuple[str, ...] = ()
    source_map: Any = None
    scopes: dict[int, ScopeInfo] = field(default_factory=dict)
    owner_class: "AkuuClass | None" = None

    def __repr__(self) -> str:
        return "<shaqo <lambda>>"

    __str__ = __repr__


_EXCEPTIONS_BEING_FORMATTED: ContextVar[frozenset[int]] = ContextVar(
    "akuupy_exceptions_being_formatted", default=frozenset()
)


def _exception_message(instance: "AkuuInstance") -> str:
    """Return a Python-like message for an AkuuPy exception instance.

    Exception ``args`` are user-controlled and may contain the exception
    itself (directly or through a container).  A recursion guard keeps
    ``str(exception)``/``repr(exception)`` bounded instead of leaking a host
    ``RecursionError`` that could escape the interpreter boundary.
    """

    key = id(instance)
    active = _EXCEPTIONS_BEING_FORMATTED.get()
    if key in active:
        return instance.klass.name
    token = _EXCEPTIONS_BEING_FORMATTED.set(active | {key})
    try:
        args = instance.attrs.get("args")
        if isinstance(args, tuple):
            if not args:
                return ""
            if len(args) == 1:
                return str(args[0])
            return str(args)
        if "message" in instance.attrs:
            return str(instance.attrs["message"])
        return ""
    finally:
        _EXCEPTIONS_BEING_FORMATTED.reset(token)


class AkuuInstance:
    """A controlled, interpreter-owned instance of an :class:`AkuuClass`."""

    __slots__ = ("klass", "attrs", "_frames", "_cause")

    def __init__(self, klass: "AkuuClass", attrs: dict[str, Any] | None = None) -> None:
        self.klass = klass
        self.attrs: dict[str, Any] = {} if attrs is None else attrs
        self._frames: tuple[Any, ...] = ()
        self._cause: "AkuuInstance | None" = None

    def __repr__(self) -> str:
        if self.klass.is_exception:
            return f"{self.klass.name}({_exception_message(self)!r})"
        return f"<{self.klass.name} object>"

    def __str__(self) -> str:
        if self.klass.is_exception:
            return _exception_message(self)
        return f"<{self.klass.name} object>"


@dataclass(eq=False, repr=False)
class AkuuClass:
    """A controlled AkuuPy class (user-defined or a built-in exception)."""

    name: str
    bases: tuple["AkuuClass", ...] = ()
    attrs: dict[str, Any] = field(default_factory=dict)
    mro: tuple["AkuuClass", ...] = ()
    is_exception: bool = False
    is_builtin: bool = False

    def __post_init__(self) -> None:
        if not self.mro:
            self.mro = (self,)

    def __repr__(self) -> str:
        return f"<fasal {self.name}>"

    __str__ = __repr__


def compute_c3_mro(klass: AkuuClass, bases: tuple[AkuuClass, ...]) -> tuple[AkuuClass, ...]:
    """Compute the C3 linearization for a user-defined class."""

    if not bases:
        return (klass,)
    sequences: list[list[AkuuClass]] = [list(base.mro) for base in bases]
    sequences.append(list(bases))
    result: list[AkuuClass] = [klass]
    while True:
        sequences = [sequence for sequence in sequences if sequence]
        if not sequences:
            return tuple(result)
        for sequence in sequences:
            candidate = sequence[0]
            if all(candidate not in other[1:] for other in sequences):
                break
        else:
            names = ", ".join(base.name for base in bases)
            raise ValueError(f"inconsistent MRO for {klass.name}({names})")
        result.append(candidate)
        for sequence in sequences:
            if sequence and sequence[0] is candidate:
                sequence.pop(0)


@dataclass(eq=False, repr=False)
class BoundUserMethod:
    """A user-defined method bound to a controlled instance."""

    instance: AkuuInstance
    function: "UserFunction | LambdaFunction"
    owner: AkuuClass | None = None

    def __repr__(self) -> str:
        return f"<hab {self.function.name}>"

    __str__ = __repr__


@dataclass(eq=False, repr=False)
class AkuuSuper:
    """The controlled proxy returned by ``super(...)``."""

    instance: AkuuInstance
    after_class: AkuuClass

    def __repr__(self) -> str:
        return "<super>"

    __str__ = __repr__


@dataclass(eq=False, repr=False)
class BoundExceptionInit:
    """Native ``super().__init__(...)`` for built-in exception/object bases."""

    instance: AkuuInstance
    set_exception_args: bool = True

    def __repr__(self) -> str:
        return "<hab __init__>"

    __str__ = __repr__


@dataclass(eq=False, repr=False)
class AkuuModule:
    """A loaded AkuuPy module namespace."""

    name: str
    env: Env | None = None
    children: dict[str, "AkuuModule"] = field(default_factory=dict)
    path: Any = None
    exports: Mapping[str, Any] | None = None

    def __repr__(self) -> str:
        return f"<module '{self.name}'>"

    __str__ = __repr__


@dataclass(eq=False, repr=False)
class BuiltinFunction:
    """One whitelisted builtin from :mod:`akuupy._builtins`."""

    name: str
    impl: Callable[["Interpreter", list[Any], dict[str, Any]], Any]

    def __repr__(self) -> str:
        return f"<shaqo builtin {self.name}>"

    __str__ = __repr__


@dataclass(eq=False, repr=False)
class BoundMethod:
    """A whitelisted bound method of a safe built-in value."""

    obj: Any
    name: str

    def __repr__(self) -> str:
        return f"<hab {self.name}>"

    __str__ = __repr__


@dataclass
class _Frame:
    """Mutable current frame; snapshotted into immutable RuntimeFrames."""

    name: str
    lineno: int
    filename: str = "<akuu>"
    source_lines: tuple[str, ...] = ()
    owner_class: "AkuuClass | None" = None
    instance: "AkuuInstance | None" = None
    column: int | None = None
    precise_lines: bool = False


class _ReturnSignal(Exception):
    def __init__(self, value: Any) -> None:
        self.value = value


class _BreakSignal(Exception):
    pass


class _ContinueSignal(Exception):
    pass


class _AkuuRaised(BaseException):
    """Internal carrier for a language-level raised exception instance."""

    def __init__(
        self,
        instance: Any,
        frames: tuple[Any, ...] = (),
        *,
        cause: Any = None,
        cause_frames: tuple[Any, ...] = (),
    ) -> None:
        super().__init__(instance)
        self.instance = instance
        self.frames = tuple(frames)
        self.cause = cause
        self.cause_frames = tuple(cause_frames)


# ---------------------------------------------------------------------------
# Attribute/method allowlist
# ---------------------------------------------------------------------------


_METHOD_ALLOWLIST: dict[type, frozenset[str]] = {
    str: frozenset(
        {
            "capitalize",
            "casefold",
            "center",
            "count",
            "endswith",
            "expandtabs",
            "find",
            "index",
            "isalnum",
            "isalpha",
            "isascii",
            "isdecimal",
            "isdigit",
            "isidentifier",
            "islower",
            "isnumeric",
            "isprintable",
            "isspace",
            "istitle",
            "isupper",
            "join",
            "ljust",
            "lower",
            "lstrip",
            "partition",
            "removeprefix",
            "removesuffix",
            "replace",
            "rfind",
            "rindex",
            "rjust",
            "rpartition",
            "rsplit",
            "rstrip",
            "split",
            "splitlines",
            "startswith",
            "strip",
            "swapcase",
            "title",
            "upper",
            "zfill",
        }
    ),
    list: frozenset(
        {
            "append",
            "clear",
            "copy",
            "count",
            "extend",
            "index",
            "insert",
            "pop",
            "remove",
            "reverse",
            "sort",
        }
    ),
    tuple: frozenset({"count", "index"}),
    dict: frozenset(
        {
            "clear",
            "copy",
            "get",
            "items",
            "keys",
            "pop",
            "popitem",
            "setdefault",
            "update",
            "values",
        }
    ),
    set: frozenset(
        {
            "add",
            "clear",
            "copy",
            "difference",
            "difference_update",
            "discard",
            "intersection",
            "intersection_update",
            "isdisjoint",
            "issubset",
            "issuperset",
            "pop",
            "remove",
            "symmetric_difference",
            "symmetric_difference_update",
            "union",
            "update",
        }
    ),
    frozenset: frozenset(
        {
            "copy",
            "difference",
            "intersection",
            "isdisjoint",
            "issubset",
            "issuperset",
            "symmetric_difference",
            "union",
        }
    ),
}

# Set methods that consume arbitrary iterables.  Their arguments are
# materialized through AkuuPy's step/sequence-limited iterator first so that
# ``s.update(range(10**12))`` cannot bypass the interpreter's execution limits.
_ITERABLE_SET_METHODS: dict[type, frozenset[str]] = {
    set: frozenset(
        {
            "difference",
            "difference_update",
            "intersection",
            "intersection_update",
            "isdisjoint",
            "issubset",
            "issuperset",
            "symmetric_difference",
            "symmetric_difference_update",
            "union",
            "update",
        }
    ),
    frozenset: frozenset(
        {
            "difference",
            "intersection",
            "isdisjoint",
            "issubset",
            "issuperset",
            "symmetric_difference",
            "union",
        }
    ),
}


def method_allowed(obj: Any, name: str) -> bool:
    """Return whether *name* is a whitelisted method on *obj*'s exact type."""

    if name.startswith("_"):
        return False
    return name in _METHOD_ALLOWLIST.get(type(obj), frozenset())


__all__ = [
    "AkuuClass",
    "AkuuInstance",
    "AkuuModule",
    "AkuuSuper",
    "BoundExceptionInit",
    "BoundMethod",
    "BoundUserMethod",
    "BuiltinFunction",
    "DEFAULT_LIMITS",
    "Env",
    "ExecutionLimits",
    "LambdaFunction",
    "UserFunction",
    "_AkuuRaised",
    "_BreakSignal",
    "_ContinueSignal",
    "_Frame",
    "_ITERABLE_SET_METHODS",
    "_METHOD_ALLOWLIST",
    "_MISSING",
    "_ReturnSignal",
    "_exception_message",
    "compute_c3_mro",
    "method_allowed",
]
