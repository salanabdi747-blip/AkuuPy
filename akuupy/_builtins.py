"""Whitelisted builtins and bound-method dispatch for the AkuuPy interpreter.

Everything exposed here is a module-level Python function from this file or a
method from the small allowlist in :mod:`akuupy._runtime`.  No host builtin,
module, class, or arbitrary callable is ever handed directly to AkuuPy code.
"""

from __future__ import annotations

import builtins as _py
from typing import TYPE_CHECKING, Any

from ._runtime import (
    AkuuClass,
    BoundMethod,
    BuiltinFunction,
    _ITERABLE_SET_METHODS,
    _MISSING,
    method_allowed,
)

if TYPE_CHECKING:  # pragma: no cover
    from .interpreter import Interpreter


# ---------------------------------------------------------------------------
# Small argument helpers
# ---------------------------------------------------------------------------


def _arity(
    interp: "Interpreter",
    name: str,
    args: list[Any],
    kwargs: dict[str, Any],
    minimum: int,
    maximum: int | None,
    allowed_kwargs: tuple[str, ...] = (),
) -> None:
    if len(args) < minimum or (maximum is not None and len(args) > maximum):
        if maximum == minimum:
            expected = f"{minimum}"
        elif maximum is None:
            expected = f"ugu yaraan {minimum}"
        else:
            expected = f"{minimum} ilaa {maximum}"
        interp._runtime_error(
            "TypeError",
            f"Tirada arguments-ka sax ma aha. {name}() wuxuu qaataa {expected} dood, laakiin {len(args)} ayaa la bixiyay.",
        )
    for key in kwargs:
        if key not in allowed_kwargs:
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. {name}() ma aqbalo doodda keyword ah '{key}'.",
            )


def _builtin_print(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> None:
    _arity(interp, "print", args, kwargs, 0, None, ("sep", "end"))
    sep = kwargs.get("sep", " ")
    if sep is None:
        sep = " "
    elif not isinstance(sep, str):
        interp._runtime_error(
            "TypeError",
            "Nooca xogta lama jaanqaadayo. print() 'sep' waa inuu noqdaa xarfo (str).",
        )
    end = kwargs.get("end", "\n")
    if end is None:
        end = "\n"
    elif not isinstance(end, str):
        interp._runtime_error(
            "TypeError",
            "Nooca xogta lama jaanqaadayo. print() 'end' waa inuu noqdaa xarfo (str).",
        )
    text = sep.join(str(item) for item in args) + end
    interp.stdout.write(text)
    return None


def _builtin_input(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> str:
    _arity(interp, "input", args, kwargs, 0, 1)
    prompt = "" if not args else str(args[0])

    if interp._input_fn is not None:
        data = interp._input_fn(prompt)
    else:
        if prompt:
            interp.stdout.write(prompt)
            interp.stdout.flush()
        line = interp.stdin.readline()
        if line == "":
            raise EOFError("EOF when reading a line")
        data = line.rstrip("\n")
        if data.endswith("\r"):
            data = data[:-1]

    if not isinstance(data, str):
        interp._runtime_error(
            "TypeError",
            "Nooca xogta lama jaanqaadayo. input_fn waa inuu soo celiyaa xarfo (str).",
        )
    return data


def _builtin_len(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "len", args, kwargs, 1, 1)
    return _py.len(args[0])


def _builtin_range(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> range:
    _arity(interp, "range", args, kwargs, 1, 3)
    for value in args:
        if not isinstance(value, int):
            interp._runtime_error(
                "TypeError",
                "Nooca xogta lama jaanqaadayo. range() wuxuu u baahan yahay tirooyin sax ah (integers).",
            )
    return _py.range(*args)


def _builtin_int(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    # int(x) / int(x, base): host validates the meaning of the arguments; the
    # positional bound is checked here so arity mistakes get the Somali message.
    _arity(interp, "int", args, kwargs, 0, 2, tuple(kwargs))
    result = _py.int(*args, **kwargs)
    interp._check_int_size(result)
    return result


def _builtin_float(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "float", args, kwargs, 0, 1)
    return _py.float(*args, **kwargs)


def _builtin_str(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> str:
    # str(object) / str(object, encoding, errors); encoding/errors keyword
    # names are forwarded to the host, which validates them.
    _arity(interp, "str", args, kwargs, 0, 3, tuple(kwargs))
    return _py.str(*args, **kwargs)


def _builtin_bool(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> bool:
    _arity(interp, "bool", args, kwargs, 0, 1)
    return _py.bool(*args, **kwargs)


def _sequence_builder(
    interp: "Interpreter", name: str, args: list[Any], kwargs: dict[str, Any], ctor
):
    _arity(interp, name, args, kwargs, 0, 1)
    if not args:
        return ctor()
    items = interp._collect_iterable(args[0], limit=interp.limits.max_sequence_length)
    return ctor(items)


def _builtin_list(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> list:
    return _sequence_builder(interp, "list", args, kwargs, list)


def _builtin_tuple(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> tuple:
    return _sequence_builder(interp, "tuple", args, kwargs, tuple)


def _builtin_set(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> set:
    return _sequence_builder(interp, "set", args, kwargs, set)


def _builtin_dict(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> dict:
    _arity(interp, "dict", args, kwargs, 0, 1, tuple(kwargs))
    result: dict[Any, Any] = {}
    if args:
        other = args[0]
        if isinstance(other, dict):
            items = list(other.items())
        else:
            items = interp._collect_iterable(
                other, limit=interp.limits.max_sequence_length
            )
        result.update(items)
    result.update(kwargs)
    return result


def _builtin_abs(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    _arity(interp, "abs", args, kwargs, 1, 1)
    result = _py.abs(args[0])
    if isinstance(result, int) and not isinstance(result, bool):
        interp._check_int_size(result)
    return result


def _builtin_round(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    _arity(interp, "round", args, kwargs, 1, 2, ("ndigits",))
    if len(args) == 2 and "ndigits" in kwargs:
        interp._runtime_error(
            "TypeError",
            "Tirada arguments-ka sax ma aha. round() waxaa loo helay qiime laba jeer doodda 'ndigits'.",
        )
    result = _py.round(*args, **kwargs)
    if isinstance(result, int) and not isinstance(result, bool):
        interp._check_int_size(result)
    return result


def _builtin_chr(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> str:
    _arity(interp, "chr", args, kwargs, 1, 1)
    return _py.chr(args[0])


def _builtin_ord(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "ord", args, kwargs, 1, 1)
    return _py.ord(args[0])


def _builtin_any(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> bool:
    _arity(interp, "any", args, kwargs, 1, 1)
    for item in interp._iter_values(args[0]):
        if item:
            return True
    return False


def _builtin_all(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> bool:
    _arity(interp, "all", args, kwargs, 1, 1)
    for item in interp._iter_values(args[0]):
        if not item:
            return False
    return True


def _builtin_sum(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    _arity(interp, "sum", args, kwargs, 1, 2, ("start",))
    if len(args) == 2 and "start" in kwargs:
        interp._runtime_error(
            "TypeError",
            "Tirada arguments-ka sax ma aha. sum() waxaa loo helay qiime laba jeer doodda 'start'.",
        )
    total = args[1] if len(args) == 2 else kwargs.get("start", 0)
    if isinstance(total, str):
        interp._runtime_error(
            "TypeError",
            "Nooca xogta lama jaanqaadayo. sum() kuma wada jirin xarfo (str); isticmaal ''.join().",
        )
    for item in interp._iter_values(args[0]):
        total = total + item
        if isinstance(total, int) and not isinstance(total, bool):
            interp._check_int_size(total)
        if isinstance(total, (str, list, tuple)) and len(total) > interp.limits.max_sequence_length:
            interp._limit(
                f"Xadka dhererka xogta ({interp.limits.max_sequence_length}) ayaa la gaaray."
            )
    return total


def _minmax(
    interp: "Interpreter",
    name: str,
    args: list[Any],
    kwargs: dict[str, Any],
    *,
    find_min: bool,
) -> Any:
    _arity(interp, name, args, kwargs, 1, None, ("key", "default"))
    key = kwargs.get("key", None)
    default = kwargs.get("default", _MISSING)
    if key is not None:
        interp._ensure_callable(key, f"{name}() key")

    if len(args) == 1:
        iterator = interp._iter_values(args[0])
        try:
            best = next(iterator)
        except StopIteration:
            if default is not _MISSING:
                return default
            interp._runtime_error(
                "ValueError", f"{name}() qiimaha la bixiyay (iterable) waa madhan yahay."
            )
        rest = iterator
    else:
        if default is not _MISSING:
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. {name}() 'default' lama isticmaali karo marka dood badan la bixiyo.",
            )
        best = args[0]
        rest = iter(args[1:])

    best_key = interp._invoke(key, [best], {}) if key is not None else best
    for item in rest:
        item_key = interp._invoke(key, [item], {}) if key is not None else item
        if (item_key < best_key) if find_min else (item_key > best_key):
            best = item
            best_key = item_key
    return best


def _builtin_min(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    return _minmax(interp, "min", args, kwargs, find_min=True)


def _builtin_max(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    return _minmax(interp, "max", args, kwargs, find_min=False)


def _builtin_sorted(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> list:
    _arity(interp, "sorted", args, kwargs, 1, 1, ("key", "reverse"))
    key = kwargs.get("key", None)
    if key is not None:
        interp._ensure_callable(key, "sorted() key")
    reverse = bool(kwargs.get("reverse", False))
    values = interp._collect_iterable(args[0], limit=interp.limits.max_sequence_length)

    if key is None:
        values.sort(reverse=reverse)
        return values

    decorated = [
        (interp._invoke(key, [item], {}), index, item)
        for index, item in enumerate(values)
    ]
    decorated.sort(key=lambda pair: pair[0], reverse=reverse)
    return [item for _, _, item in decorated]


def _builtin_reversed(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    _arity(interp, "reversed", args, kwargs, 1, 1)
    return _py.reversed(args[0])


def _builtin_enumerate(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    _arity(interp, "enumerate", args, kwargs, 1, 2, ("start",))
    if len(args) == 2 and "start" in kwargs:
        interp._runtime_error(
            "TypeError",
            "Tirada arguments-ka sax ma aha. enumerate() waxaa loo helay qiime laba jeer doodda 'start'.",
        )
    start = args[1] if len(args) == 2 else kwargs.get("start", 0)
    return _py.enumerate(interp._iter_values(args[0]), start)


def _builtin_zip(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    _arity(interp, "zip", args, kwargs, 0, None)
    return _py.zip(*(interp._iter_values(arg) for arg in args))


_BUILTIN_IMPLEMENTATIONS = {
    "print": _builtin_print,
    "input": _builtin_input,
    "len": _builtin_len,
    "range": _builtin_range,
    "int": _builtin_int,
    "float": _builtin_float,
    "str": _builtin_str,
    "bool": _builtin_bool,
    "list": _builtin_list,
    "tuple": _builtin_tuple,
    "dict": _builtin_dict,
    "set": _builtin_set,
    "abs": _builtin_abs,
    "round": _builtin_round,
    "chr": _builtin_chr,
    "ord": _builtin_ord,
    "any": _builtin_any,
    "all": _builtin_all,
    "sum": _builtin_sum,
    "min": _builtin_min,
    "max": _builtin_max,
    "sorted": _builtin_sorted,
    "reversed": _builtin_reversed,
    "enumerate": _builtin_enumerate,
    "zip": _builtin_zip,
}

BUILTIN_NAMES: tuple[str, ...] = tuple(_BUILTIN_IMPLEMENTATIONS)


def make_builtins() -> dict[str, BuiltinFunction]:
    """Create the per-interpreter builtin function namespace.

    ``BUILTIN_NAMES`` deliberately keeps the 25 function names from 0.2.0.
    ``make_extra_builtins`` adds the controlled ``super`` helper, and
    ``make_exception_classes`` adds built-in exception classes; neither is a
    host callable or an unrestricted Python builtin.
    """

    return {
        name: BuiltinFunction(name, implementation)
        for name, implementation in _BUILTIN_IMPLEMENTATIONS.items()
    }


def _builtin_super(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> Any:
    _arity(interp, "super", args, kwargs, 0, 2)
    return interp._make_super(args)


def make_extra_builtins() -> dict[str, Any]:
    return {"super": BuiltinFunction("super", _builtin_super)}


def make_exception_classes() -> dict[str, AkuuClass]:
    """Build the controlled built-in exception hierarchy for one interpreter."""

    classes: dict[str, AkuuClass] = {}

    def add(name: str, base: str | None) -> AkuuClass:
        base_class = None if base is None else classes[base]
        klass = AkuuClass(
            name=name,
            bases=() if base_class is None else (base_class,),
            is_exception=True,
            is_builtin=True,
        )
        klass.mro = (klass,) if base_class is None else (klass, *base_class.mro)
        classes[name] = klass
        return klass

    add("BaseException", None)
    add("Exception", "BaseException")
    add("ArithmeticError", "Exception")
    add("ZeroDivisionError", "ArithmeticError")
    add("OverflowError", "ArithmeticError")
    add("FloatingPointError", "ArithmeticError")
    add("AssertionError", "Exception")
    add("AttributeError", "Exception")
    add("EOFError", "Exception")
    add("ImportError", "Exception")
    add("ModuleNotFoundError", "ImportError")
    add("LookupError", "Exception")
    add("IndexError", "LookupError")
    add("KeyError", "LookupError")
    add("MemoryError", "Exception")
    add("NameError", "Exception")
    add("UnboundLocalError", "NameError")
    add("OSError", "Exception")
    add("FileNotFoundError", "OSError")
    add("PermissionError", "OSError")
    add("RuntimeError", "Exception")
    add("RecursionError", "RuntimeError")
    add("NotImplementedError", "RuntimeError")
    add("SecurityError", "RuntimeError")
    add("ExecutionLimitError", "RuntimeError")
    add("StopIteration", "Exception")
    add("SyntaxError", "Exception")
    add("TypeError", "Exception")
    add("ValueError", "Exception")
    add("UnicodeError", "ValueError")
    add("UnicodeDecodeError", "UnicodeError")
    return classes


# ---------------------------------------------------------------------------
# Bound methods
# ---------------------------------------------------------------------------


_FIXED_ONE_SET_METHODS = frozenset(
    {
        "symmetric_difference",
        "symmetric_difference_update",
        "isdisjoint",
        "issubset",
        "issuperset",
    }
)

_WIDTH_METHODS = frozenset({"center", "ljust", "rjust", "zfill"})

# Set methods that mutate the receiver and return None.  They run on a copy so
# the sequence limit is enforced before any change reaches the original set
# and a bad argument cannot leave it half-updated.
_SET_INPLACE_METHODS = frozenset(
    {
        "update",
        "difference_update",
        "intersection_update",
        "symmetric_difference_update",
    }
)


def _guard_method_width(
    interp: "Interpreter", obj: Any, name: str, args: list[Any]
) -> None:
    limit = interp.limits.max_sequence_length
    if isinstance(obj, str) and name in _WIDTH_METHODS and args:
        width = args[0]
        if isinstance(width, int) and width > limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
    if isinstance(obj, str) and name == "expandtabs":
        tabsize = args[0] if args else 8
        if isinstance(tabsize, int):
            estimate = len(obj) * (max(tabsize, 1) + 1)
            if estimate > limit:
                interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
    if isinstance(obj, str) and name == "replace" and len(args) in (2, 3):
        old, new = args[0], args[1]
        if isinstance(old, str) and isinstance(new, str):
            count = args[2] if len(args) == 3 else -1
            if not isinstance(count, int):
                return
            if count != 0:
                if old == "":
                    occurrences = len(obj) + 1
                else:
                    occurrences = obj.count(old)
                applied = occurrences if count < 0 else min(count, occurrences)
                estimated = len(obj) + applied * len(new)
                if estimated > limit:
                    interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")


def call_bound_method(
    interp: "Interpreter",
    method: BoundMethod,
    args: list[Any],
    kwargs: dict[str, Any],
) -> Any:
    """Invoke a whitelisted bound method with AkuuPy-safe iteration guards."""

    obj = method.obj
    name = method.name
    if not method_allowed(obj, name):
        interp._runtime_error(
            "AttributeError",
            f"Sifada '{name}' lagama helin nooca '{type(obj).__name__}'.",
        )

    limit = interp.limits.max_sequence_length

    if isinstance(obj, list) and name == "sort":
        # list.sort(*, key=None, reverse=False) -> None.  Sorting mutates the
        # list in place and is stable; key calls go through AkuuPy's wrapped
        # callables only, and keys are computed before the list is touched so a
        # failing key function leaves the list unchanged (as in CPython).
        if args:
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. sort() ma qaato dood boos ah, laakiin {len(args)} ayaa la bixiyay.",
            )
        for keyword_name in kwargs:
            if keyword_name not in ("key", "reverse"):
                interp._runtime_error(
                    "TypeError",
                    f"Tirada arguments-ka sax ma aha. sort() ma aqbalo doodda keyword ah '{keyword_name}'.",
                )
        key = kwargs.get("key", None)
        if key is not None:
            interp._ensure_callable(key, "sort() key")
        reverse = bool(kwargs.get("reverse", False))
        if key is None:
            obj.sort(reverse=reverse)
            return None
        decorated = [
            (interp._invoke(key, [item], {}), index, item)
            for index, item in enumerate(obj)
        ]
        decorated.sort(key=lambda pair: pair[0], reverse=reverse)
        obj[:] = [item for _, _, item in decorated]
        return None

    if isinstance(obj, str) and name == "join":
        _arity(interp, "join", args, kwargs, 1, 1)
        parts = interp._collect_iterable(args[0], limit=limit)
        total = len(obj) * max(len(parts) - 1, 0)
        for part in parts:
            if isinstance(part, str):
                total += len(part)
        if total > limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        result = obj.join(parts)
        if len(result) > limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        return result

    if isinstance(obj, list) and name == "extend":
        _arity(interp, "extend", args, kwargs, 1, 1)
        items = interp._collect_iterable(args[0], limit=limit)
        if len(obj) + len(items) > limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        obj.extend(items)
        return None

    if isinstance(obj, dict) and name == "update":
        if len(args) > 1:
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. update() waxay qaadataa ugu badnaan 1 dood oo boos ah, laakiin {len(args)} ayaa la bixiyay.",
            )
        # Build the result on a copy first: the sequence limit is checked
        # before any mutation, and a malformed iterable of pairs cannot
        # partially update the target dictionary.
        candidate = obj.copy()
        if args:
            other = args[0]
            if isinstance(other, dict):
                candidate.update(other)
            else:
                candidate.update(interp._collect_iterable(other, limit=limit))
        if kwargs:
            candidate.update(kwargs)
        if len(candidate) > limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        obj.update(candidate)
        return None

    # Single-item growth must respect the sequence bound too, otherwise
    # repeated append/insert/add could grow a container beyond the limit
    # without ever going through the bounded iterable helpers above.
    if isinstance(obj, list) and not kwargs and len(obj) + 1 > limit:
        if (name == "append" and len(args) == 1) or (
            name == "insert" and len(args) == 2
        ):
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
    if isinstance(obj, set) and name == "add" and not kwargs and len(args) == 1:
        try:
            already_present = args[0] in obj
        except TypeError:
            already_present = True  # unhashable: let the host method raise
        if not already_present and len(obj) + 1 > limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
    if (
        isinstance(obj, dict)
        and name == "setdefault"
        and not kwargs
        and 1 <= len(args) <= 2
    ):
        try:
            already_present = args[0] in obj
        except TypeError:
            already_present = True  # unhashable: let the host method raise
        if not already_present and len(obj) + 1 > limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")

    iterable_methods = _ITERABLE_SET_METHODS.get(type(obj))
    if iterable_methods is not None and name in iterable_methods:
        if kwargs:
            interp._runtime_error(
                "TypeError", f"Tirada arguments-ka sax ma aha. {name}() ma aqbalo doodda keyword ah."
            )
        if name in _FIXED_ONE_SET_METHODS and len(args) != 1:
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. {name}() wuxuu qaataa hal dood, laakiin {len(args)} ayaa la bixiyay.",
            )
        materialized = [interp._collect_iterable(arg, limit=limit) for arg in args]
        if isinstance(obj, set) and name in _SET_INPLACE_METHODS:
            candidate = obj.copy()
            getattr(candidate, name)(*materialized)
            if len(candidate) > limit:
                interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
            obj.clear()
            obj.update(candidate)
            return None
        result = getattr(obj, name)(*materialized)
        if (
            isinstance(result, (str, list, tuple, dict, set, frozenset))
            and len(result) > limit
        ):
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        return result

    # set.remove / set.pop raise KeyError for an absent member; report it as a
    # set lookup failure rather than the generic dictionary key message.
    if isinstance(obj, set) and name in ("remove", "pop"):
        if kwargs:
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. {name}() ma aqbalo doodda keyword ah.",
            )
        try:
            return getattr(obj, name)(*args)
        except KeyError as exc:
            interp._runtime_error("KeyError", f"Key-ga lama helin set-ka: {exc}.")

    _guard_method_width(interp, obj, name, args)
    attribute = getattr(obj, name, None)
    if not callable(attribute):
        interp._runtime_error(
            "AttributeError",
            f"Sifada '{name}' lagama helin nooca '{type(obj).__name__}'.",
        )
    result = attribute(*args, **kwargs)
    if isinstance(result, (str, list, tuple, dict, set, frozenset)) and len(result) > limit:
        interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
    return result


__all__ = [
    "BUILTIN_NAMES",
    "call_bound_method",
    "make_builtins",
    "make_exception_classes",
    "make_extra_builtins",
]
