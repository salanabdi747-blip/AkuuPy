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
    except Exception as exc:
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


# ---------------------------------------------------------------------------
# 0.6.0 additions: tolerance, truncation, exact integers, norms, and fsum
# ---------------------------------------------------------------------------

_LN2 = math.log(2.0)
_BIT_ESTIMATE_MARGIN = 64
_COMB_STEP_DIVISOR = 16384


def _int_type_error(interp: "Interpreter", name: str) -> None:
    interp._runtime_error(
        "TypeError",
        f"Nooca xogta lama jaanqaadayo. {name}() wuxuu u baahan yahay tiro sax ah oo int ah (bool lama aqbalo).",
    )


def _require_int(interp: "Interpreter", name: str, value: Any) -> int:
    if type(value) is not int:
        _int_type_error(interp, name)
    interp._check_int_size(value)
    return value


def _bit_limit(interp: "Interpreter") -> None:
    limit = interp.limits.max_integer_bits
    interp._limit(
        f"Xadka cabbirka tirooyinka ({limit} bits) ayaa la gaaray."
    )


def _log2_int_lower(value: int) -> float:
    """Return a lower approximation of ``log2(value)`` for a positive int."""

    bits = value.bit_length()
    if bits <= 53:
        return math.log2(value)
    shift = bits - 53
    top = value >> shift
    return shift + math.log2(top)


def _log2_factorial_exact_estimate(k: int) -> float:
    if k < 2:
        return 0.0
    try:
        return math.lgamma(k + 1.0) / _LN2
    except (OverflowError, ValueError):
        return float("inf")


def _rounding_with_step(
    interp: "Interpreter",
    name: str,
    host: Callable[[float], int],
    value: Any,
) -> int:
    interp._charge_steps(1)
    return _rounding_impl(interp, name, host, value)


def _trunc(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "trunc", args, kwargs, 1, 1)
    return _rounding_with_step(interp, "trunc", math.trunc, args[0])


def _isclose(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> bool:
    _arity(interp, "isclose", args, kwargs, 2, 2, ("rel_tol", "abs_tol"))
    interp._charge_steps(1)
    a = _to_float(interp, "isclose", args[0])
    b = _to_float(interp, "isclose", args[1])
    rel_tol = _to_float(interp, "isclose", kwargs.get("rel_tol", 1e-09))
    abs_tol = _to_float(interp, "isclose", kwargs.get("abs_tol", 0.0))
    if rel_tol < 0.0 or abs_tol < 0.0:
        _domain(
            interp,
            "isclose",
            "tolerances-ka (rel_tol, abs_tol) waa inay noqdaan tirooyin aan tabaneyn.",
        )
    try:
        return math.isclose(a, b, rel_tol=rel_tol, abs_tol=abs_tol)
    except Exception as exc:
        _host_failure(interp, "isclose", exc)


def _gcd(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "gcd", args, kwargs, 2, 2)
    a = _require_int(interp, "gcd", args[0])
    b = _require_int(interp, "gcd", args[1])
    smallest_bits = min(abs(a).bit_length(), abs(b).bit_length())
    interp._charge_steps(1 + (smallest_bits + 63) // 64)
    try:
        result = math.gcd(a, b)
    except Exception as exc:
        _host_failure(interp, "gcd", exc)
    interp._check_int_size(result)
    return result


def _lcm(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "lcm", args, kwargs, 2, 2)
    a = _require_int(interp, "lcm", args[0])
    b = _require_int(interp, "lcm", args[1])
    smallest_bits = min(abs(a).bit_length(), abs(b).bit_length())
    interp._charge_steps(1 + (smallest_bits + 63) // 64)
    if a == 0 or b == 0:
        return 0
    try:
        common = math.gcd(a, b)
    except Exception as exc:
        _host_failure(interp, "lcm", exc)
    reduced = abs(a) // common
    second = abs(b)
    # bit_length(x * y) is either the sum of the operand bit lengths or one
    # less.  Reject definite over-limit products before the multiplication.
    if reduced.bit_length() + second.bit_length() - 1 > interp.limits.max_integer_bits:
        _bit_limit(interp)
    result = reduced * second
    interp._check_int_size(result)
    return result


def _hypot(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "hypot", args, kwargs, 2, 2)
    interp._charge_steps(1)
    x = _to_float(interp, "hypot", args[0])
    y = _to_float(interp, "hypot", args[1])
    try:
        result = math.hypot(x, y)
    except Exception as exc:
        _host_failure(interp, "hypot", exc)
    if math.isfinite(x) and math.isfinite(y) and not math.isfinite(result):
        _overflow(interp, "hypot", "natiijadu way ka weynaatay xadka float-ka.")
    return result


def _factorial(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "factorial", args, kwargs, 1, 1)
    n = _require_int(interp, "factorial", args[0])
    if n < 0:
        _domain(interp, "factorial", "factorial() laguma qeexin tirooyin taban.")
    if n < 2:
        interp._charge_steps(1)
        return 1
    max_bits = interp.limits.max_integer_bits
    # n! >= 2 ** (n - 1), so the result has at least n bits for n >= 2.
    if n > max_bits:
        _bit_limit(interp)
    try:
        bits_estimate = math.lgamma(n + 1.0) / _LN2
    except (OverflowError, ValueError):
        _bit_limit(interp)
    if bits_estimate > max_bits + _BIT_ESTIMATE_MARGIN:
        _bit_limit(interp)
    interp._charge_steps(max(1, int(bits_estimate)))
    try:
        result = math.factorial(n)
    except Exception as exc:
        _host_failure(interp, "factorial", exc)
    interp._check_int_size(result)
    return result


def _comb(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "comb", args, kwargs, 2, 2)
    n = _require_int(interp, "comb", args[0])
    k = _require_int(interp, "comb", args[1])
    if n < 0:
        _domain(interp, "comb", "n waa inuu noqdaa tiro aan tabaneyn.")
    if k < 0:
        _domain(interp, "comb", "k waa inuu noqdaa tiro aan tabaneyn.")
    if k > n:
        interp._charge_steps(1)
        return 0
    k = min(k, n - k)
    if k == 0:
        interp._charge_steps(1)
        return 1
    if k == 1:
        interp._charge_steps(1)
        return n
    max_bits = interp.limits.max_integer_bits
    # C(n, k) >= 2 ** k for k <= n / 2.
    if k > max_bits:
        _bit_limit(interp)
    try:
        if n <= 10**9:
            estimate = (
                math.lgamma(n + 1.0)
                - math.lgamma(n - k + 1.0)
                - math.lgamma(k + 1.0)
            ) / _LN2
            low_estimate = estimate - 1.0
            high_estimate = estimate + 1.0
        else:
            log2_k_fact = _log2_factorial_exact_estimate(k)
            low_estimate = k * _log2_int_lower(n - k + 1) - log2_k_fact - 1.0
            high_estimate = (
                k * (_log2_int_lower(n) + 1e-9) - log2_k_fact + 1.0
            )
    except (OverflowError, ValueError):
        _bit_limit(interp)
    if not (math.isfinite(low_estimate) and math.isfinite(high_estimate)):
        _bit_limit(interp)
    if low_estimate > max_bits + _BIT_ESTIMATE_MARGIN:
        _bit_limit(interp)
    bits_for_cost = max(1, int(math.ceil(high_estimate)))
    step_cost = (k * bits_for_cost) // _COMB_STEP_DIVISOR + 1
    interp._charge_steps(step_cost)
    try:
        result = math.comb(n, k)
    except Exception as exc:
        _host_failure(interp, "comb", exc)
    interp._check_int_size(result)
    return result


def _perm(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "perm", args, kwargs, 2, 2)
    n = _require_int(interp, "perm", args[0])
    k = _require_int(interp, "perm", args[1])
    if n < 0:
        _domain(interp, "perm", "n waa inuu noqdaa tiro aan tabaneyn.")
    if k < 0:
        _domain(interp, "perm", "k waa inuu noqdaa tiro aan tabaneyn.")
    if k > n:
        interp._charge_steps(1)
        return 0
    if k == 0:
        interp._charge_steps(1)
        return 1
    if k == 1:
        interp._charge_steps(1)
        return n
    max_bits = interp.limits.max_integer_bits
    # perm(n, k) has at least k! bits for n >= k; k! has at least k bits.
    if k > max_bits:
        _bit_limit(interp)
    try:
        if n <= 10**9:
            estimate = (
                math.lgamma(n + 1.0) - math.lgamma(n - k + 1.0)
            ) / _LN2
            low_estimate = estimate - 1.0
            high_estimate = estimate + 1.0
        else:
            low_estimate = k * _log2_int_lower(n - k + 1) - 1.0
            high_estimate = k * (_log2_int_lower(n) + 1e-9) + 1.0
    except (OverflowError, ValueError):
        _bit_limit(interp)
    if not (math.isfinite(low_estimate) and math.isfinite(high_estimate)):
        _bit_limit(interp)
    if low_estimate > max_bits + _BIT_ESTIMATE_MARGIN:
        _bit_limit(interp)
    interp._charge_steps(max(1, int(math.ceil(high_estimate))))
    try:
        result = math.perm(n, k)
    except Exception as exc:
        _host_failure(interp, "perm", exc)
    interp._check_int_size(result)
    return result


def _fsum(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> float:
    _arity(interp, "fsum", args, kwargs, 1, 1)
    interp._charge_steps(1)
    limit = interp.limits.max_sequence_length
    values: list[float] = []
    for item in interp._iter_values(args[0]):
        if len(values) >= limit:
            interp._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        values.append(_to_float(interp, "fsum", item))
    try:
        return math.fsum(values)
    except ValueError:
        _domain(
            interp,
            "fsum",
            "+infinity iyo -infinity isku dhex jira lama isku geyn karo.",
        )
    except OverflowError:
        _overflow(
            interp,
            "fsum",
            "natiijadu way ka weynaatay xadka float-ka.",
        )
    except Exception as exc:
        _host_failure(interp, "fsum", exc)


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
    "isclose": BuiltinFunction("isclose", _isclose),
    "trunc": BuiltinFunction("trunc", _trunc),
    "gcd": BuiltinFunction("gcd", _gcd),
    "lcm": BuiltinFunction("lcm", _lcm),
    "hypot": BuiltinFunction("hypot", _hypot),
    "factorial": BuiltinFunction("factorial", _factorial),
    "comb": BuiltinFunction("comb", _comb),
    "perm": BuiltinFunction("perm", _perm),
    "fsum": BuiltinFunction("fsum", _fsum),
}


def build_module(interp: "Interpreter") -> Any:
    from . import make_module

    return make_module("xisaab", _EXPORTS)


__all__ = ["build_module"]
