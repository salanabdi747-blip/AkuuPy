"""Pure mathematical exports for ``stdlib.xisaab``."""

from __future__ import annotations

import math
from typing import Any, Callable, TYPE_CHECKING

from .._runtime import BuiltinFunction
from .._builtins import _arity

if TYPE_CHECKING:  # pragma: no cover
    from ..interpreter import Interpreter


def _type_error(interp: "Interpreter", name: str) -> None:
    interp._runtime_error(
        "TypeError",
        f"Nooca xogta lama jaanqaadayo. {name}() wuxuu u baahan yahay tiro sax ah (int ama float), bool lama aqbalo.",
    )


def _overflow(interp: "Interpreter", name: str, reason: str) -> None:
    interp._runtime_error("OverflowError", f"{name}(): {reason}")


def _domain(interp: "Interpreter", name: str, reason: str) -> None:
    interp._runtime_error("ValueError", f"{name}(): {reason}")


def _host_failure(
    interp: "Interpreter",
    name: str,
    exc: BaseException,
) -> None:
    # Construct a sanitized message; never include raw host exception text.
    if isinstance(exc, ValueError):
        _domain(interp, name, "qiimaha la bixiyay kuma habboona domain-ka shaqadan.")
    if isinstance(exc, OverflowError):
        _overflow(interp, name, "natiijadu way ka weynaatay xadka float-ka.")
    _domain(interp, name, "shaqadu way fashilantay qiimahan.")


def _require_number(interp: "Interpreter", name: str, value: Any) -> None:
    if type(value) not in (int, float):
        _type_error(interp, name)


def _to_float(interp: "Interpreter", name: str, value: Any) -> float:
    _require_number(interp, name, value)
    if type(value) is int:
        try:
            return float(value)
        except OverflowError:
            _overflow(
                interp,
                name,
                "tirada int-ka ah aad bay u weynaatay si loogu beddelo float.",
            )
    return value


def _sqrt_impl(interp: "Interpreter", x: float) -> float:
    if x < 0.0:
        _domain(interp, "sqrt", "tirada taban lama qaadan karo xidid labajibbaaran.")
    try:
        return math.sqrt(x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, "sqrt", exc)


def _sqrt(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "sqrt", args, kwargs, 1, 1)
    return _sqrt_impl(interp, _to_float(interp, "sqrt", args[0]))


def _rounding_impl(
    interp: "Interpreter", name: str, host: Callable[[float], int], value: Any
) -> int:
    _require_number(interp, name, value)
    if type(value) is int:
        interp._check_int_size(value)
        return value
    if math.isnan(value):
        _domain(interp, name, "NaN ma la beddeli karo tiro sax ah.")
    if math.isinf(value):
        _overflow(interp, name, "infinity lama beddeli karo tiro sax ah.")
    try:
        result = host(value)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, name, exc)
    interp._check_int_size(result)
    return result


def _floor(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "floor", args, kwargs, 1, 1)
    return _rounding_impl(interp, "floor", math.floor, args[0])


def _ceil(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "ceil", args, kwargs, 1, 1)
    return _rounding_impl(interp, "ceil", math.ceil, args[0])


def _log_impl(
    interp: "Interpreter",
    name: str,
    host: Callable[[float], float],
    x: float,
) -> float:
    if x <= 0.0:
        if math.isnan(x):
            pass
        else:
            _domain(interp, name, "logarithm-ka wuxuu u baahan yahay tiro ka weyn 0.")
    try:
        return host(x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, name, exc)


def _make_log(
    name: str, host: Callable[[float], float]
) -> Callable[["Interpreter", list[Any], dict[str, Any]], float]:
    def implementation(
        interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]
    ) -> float:
        _arity(interp, name, args, kwargs, 1, 1)
        return _log_impl(interp, name, host, _to_float(interp, name, args[0]))

    return implementation


def _exp_impl(interp: "Interpreter", x: float) -> float:
    try:
        return math.exp(x)
    except OverflowError:
        _overflow(interp, "exp", "natiijadu way ka weynaatay xadka float-ka.")
    except ValueError as exc:
        _host_failure(interp, "exp", exc)


def _exp(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "exp", args, kwargs, 1, 1)
    return _exp_impl(interp, _to_float(interp, "exp", args[0]))


def _trig_impl(
    interp: "Interpreter",
    name: str,
    host: Callable[[float], float],
    x: float,
) -> float:
    if math.isinf(x):
        _domain(interp, name, "infinity ma la xisaabin karo shaqadan trigonometric-ka.")
    try:
        return host(x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, name, exc)


def _make_trig(
    name: str, host: Callable[[float], float]
) -> Callable[["Interpreter", list[Any], dict[str, Any]], float]:
    def implementation(
        interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]
    ) -> float:
        _arity(interp, name, args, kwargs, 1, 1)
        return _trig_impl(interp, name, host, _to_float(interp, name, args[0]))

    return implementation


def _inverse_trig_impl(
    interp: "Interpreter",
    name: str,
    host: Callable[[float], float],
    x: float,
) -> float:
    if math.isnan(x):
        return x
    if math.isinf(x) or x < -1.0 or x > 1.0:
        _domain(interp, name, "domain-ku waa [-1, 1].")
    try:
        return host(x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, name, exc)


def _make_inverse_trig(
    name: str, host: Callable[[float], float]
) -> Callable[["Interpreter", list[Any], dict[str, Any]], float]:
    def implementation(
        interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]
    ) -> float:
        _arity(interp, name, args, kwargs, 1, 1)
        return _inverse_trig_impl(
            interp, name, host, _to_float(interp, name, args[0])
        )

    return implementation


def _atan(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "atan", args, kwargs, 1, 1)
    x = _to_float(interp, "atan", args[0])
    try:
        return math.atan(x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, "atan", exc)


def _atan2(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "atan2", args, kwargs, 2, 2)
    y = _to_float(interp, "atan2", args[0])
    x = _to_float(interp, "atan2", args[1])
    try:
        return math.atan2(y, x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, "atan2", exc)


def _degrees(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "degrees", args, kwargs, 1, 1)
    x = _to_float(interp, "degrees", args[0])
    if math.isnan(x):
        return x
    if math.isinf(x):
        return x
    try:
        result = math.degrees(x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, "degrees", exc)
    if not math.isfinite(result):
        _overflow(
            interp,
            "degrees",
            "natiijadu way ka weynaatay xadka float-ka.",
        )
    return result


def _radians(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "radians", args, kwargs, 1, 1)
    x = _to_float(interp, "radians", args[0])
    if math.isnan(x) or math.isinf(x):
        return x
    try:
        result = math.radians(x)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, "radians", exc)
    if math.isinf(result) or math.isnan(result):
        _overflow(
            interp,
            "radians",
            "natiijadu way ka weynaatay xadka float-ka.",
        )
    return result


def _predicate_impl(
    interp: "Interpreter",
    name: str,
    predicate: Callable[[float], bool],
    int_result: bool,
    value: Any,
) -> bool:
    _require_number(interp, name, value)
    if type(value) is int:
        return int_result
    try:
        return predicate(value)
    except (ValueError, OverflowError) as exc:
        _host_failure(interp, name, exc)


def _isfinite(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> bool:
    _arity(interp, "isfinite", args, kwargs, 1, 1)
    return _predicate_impl(interp, "isfinite", math.isfinite, True, args[0])


def _isnan(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> bool:
    _arity(interp, "isnan", args, kwargs, 1, 1)
    return _predicate_impl(interp, "isnan", math.isnan, False, args[0])


def _isinf(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> bool:
    _arity(interp, "isinf", args, kwargs, 1, 1)
    return _predicate_impl(interp, "isinf", math.isinf, False, args[0])


_EXPORTS: dict[str, Any] = {
    "PI": math.pi,
    "E": math.e,
    "TAU": math.tau,
    "sqrt": BuiltinFunction("sqrt", _sqrt),
    "floor": BuiltinFunction("floor", _floor),
    "ceil": BuiltinFunction("ceil", _ceil),
    "log": BuiltinFunction("log", _make_log("log", math.log)),
    "log10": BuiltinFunction("log10", _make_log("log10", math.log10)),
    "log2": BuiltinFunction("log2", _make_log("log2", math.log2)),
    "exp": BuiltinFunction("exp", _exp),
    "sin": BuiltinFunction("sin", _make_trig("sin", math.sin)),
    "cos": BuiltinFunction("cos", _make_trig("cos", math.cos)),
    "tan": BuiltinFunction("tan", _make_trig("tan", math.tan)),
    "asin": BuiltinFunction("asin", _make_inverse_trig("asin", math.asin)),
    "acos": BuiltinFunction("acos", _make_inverse_trig("acos", math.acos)),
    "atan": BuiltinFunction("atan", _atan),
    "atan2": BuiltinFunction("atan2", _atan2),
    "degrees": BuiltinFunction("degrees", _degrees),
    "radians": BuiltinFunction("radians", _radians),
    "isfinite": BuiltinFunction("isfinite", _isfinite),
    "isnan": BuiltinFunction("isnan", _isnan),
    "isinf": BuiltinFunction("isinf", _isinf),
}


def build_module(interp: "Interpreter") -> Any:
    from . import make_module

    return make_module("xisaab", _EXPORTS)


__all__ = ["build_module"]
