"""Pure in-memory strict JSON support for ``stdlib.json``.

``parse`` runs an authoritative iterative structural pre-scan before calling
the host parser; ``stringify`` validates iteratively and then emits into a
bounded sink in small pieces.  No file or stream helpers exist here.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from typing import Any, TYPE_CHECKING

from .._runtime import BuiltinFunction
from .._builtins import _arity
from ..errors import AkuuError

if TYPE_CHECKING:  # pragma: no cover
    from ..interpreter import Interpreter


class _JsonSyntaxError(Exception):
    """Internal bounded-parser syntax/value failure mapped to ValueError."""


class _JsonLimitExceeded(Exception):
    """Internal resource-bound failure mapped to ExecutionLimitError."""


class _JsonTypeError(Exception):
    """Internal unsupported-type failure mapped to TypeError."""


@lru_cache(maxsize=None)
def _pow10(digits: int) -> int:
    return 10**digits


def _hex4(text: str, pos: int, n: int) -> int:
    if pos + 4 > n:
        return -1
    value = 0
    for offset in range(4):
        code = ord(text[pos + offset])
        if 48 <= code <= 57:
            digit = code - 48
        elif 65 <= code <= 70:
            digit = code - 55
        elif 97 <= code <= 102:
            digit = code - 87
        else:
            return -1
        value = (value << 4) | digit
    return value


# ---------------------------------------------------------------------------
# Authoritative iterative structural pre-scan (runs before json.loads)
# ---------------------------------------------------------------------------


class _Prescan:
    def __init__(
        self,
        text: str,
        policy: Any,
        limits: Any,
    ) -> None:
        self.text = text
        self.n = len(text)
        self.i = 0
        self.max_depth = policy.max_depth
        self.max_nodes = policy.max_nodes
        self.max_string = min(
            policy.max_string_length, limits.max_sequence_length
        )
        self.max_container = limits.max_sequence_length
        self.max_int_digits = policy.max_integer_digits
        self.nodes = 0
        # Frames are [kind, state, container_length]; bounded by max_depth.
        self.stack: list[list[Any]] = []

    def _limit(self, message: str) -> None:
        raise _JsonLimitExceeded(message)

    def _syntax(self, message: str) -> None:
        raise _JsonSyntaxError(message)

    def _skip_ws(self, pos: int) -> int:
        text = self.text
        n = self.n
        while pos < n:
            ch = text[pos]
            if ch == " " or ch == "\t" or ch == "\n" or ch == "\r":
                pos += 1
            else:
                break
        return pos

    def _count_node(self) -> None:
        self.nodes += 1
        if self.nodes > self.max_nodes:
            self._limit(
                "json.parse(): xadka tirada nodes-ka JSON-ka (max_nodes) ayaa la gaaray."
            )

    def _scan_string(self) -> None:
        text = self.text
        n = self.n
        i = self.i
        if i >= n or text[i] != '"':  # pragma: no cover - caller invariant
            self._syntax("json.parse(): string-ka waa inuu ka bilaabmaa '\"'.")
        i += 1
        decoded_length = 0
        max_string = self.max_string
        while True:
            if i >= n:
                self._syntax("json.parse(): string-ka lama xiray.")
            ch = text[i]
            if ch == '"':
                self.i = i + 1
                return
            if ch == "\\":
                if i + 1 >= n:
                    self._syntax(
                        "json.parse(): escape-ka string-ka ma dhamaystirna."
                    )
                esc = text[i + 1]
                if esc in '"\\/bfnrt':
                    decoded_length += 1
                    if decoded_length > max_string:
                        self._limit(
                            "json.parse(): xadka dhererka string-ka la falanqeeyay (max_string_length) ayaa la gaaray."
                        )
                    i += 2
                    continue
                if esc == "u":
                    code = _hex4(text, i + 2, n)
                    if code < 0:
                        self._syntax(
                            "json.parse(): \\u escape waa mid aan sax ahayn."
                        )
                    if 0xD800 <= code <= 0xDBFF:
                        # A high surrogate immediately followed by a valid
                        # low-surrogate \u escape is one supplementary code
                        # point.  Otherwise it is one lone surrogate.
                        if (
                            i + 12 <= n
                            and text[i + 6] == "\\"
                            and text[i + 7] == "u"
                        ):
                            low = _hex4(text, i + 8, n)
                            if 0xDC00 <= low <= 0xDFFF:
                                decoded_length += 1
                                if decoded_length > max_string:
                                    self._limit(
                                        "json.parse(): xadka dhererka string-ka la falanqeeyay (max_string_length) ayaa la gaaray."
                                    )
                                i += 12
                                continue
                    decoded_length += 1
                    if decoded_length > max_string:
                        self._limit(
                            "json.parse(): xadka dhererka string-ka la falanqeeyay (max_string_length) ayaa la gaaray."
                        )
                    i += 6
                    continue
                self._syntax(
                    "json.parse(): escape string aan la aqoonsan ayaa la helay."
                )
            if ord(ch) < 0x20:
                self._syntax(
                    "json.parse(): xaraf control ah oo aan la escape-garayn ayaa ku jira string-ka."
                )
            decoded_length += 1
            if decoded_length > max_string:
                self._limit(
                    "json.parse(): xadka dhererka string-ka la falanqeeyay (max_string_length) ayaa la gaaray."
                )
            i += 1

    def _scan_number(self) -> None:
        text = self.text
        n = self.n
        i = self.i
        if text[i] == "-":
            i += 1
        if i >= n:
            self._syntax("json.parse(): tiro JSON ah oo aan dhamaystirnayn.")
        ch = text[i]
        if ch == "0":
            int_digits = 1
            i += 1
            if i < n and "0" <= text[i] <= "9":
                self._syntax(
                    "json.parse(): tiro JSON ah oo leh hore-zero aan la ogolayn."
                )
        elif "1" <= ch <= "9":
            start = i
            i += 1
            while i < n and "0" <= text[i] <= "9":
                i += 1
            int_digits = i - start
        else:
            self._syntax("json.parse(): tiro JSON ah oo aan sax ahayn.")
        has_fraction = False
        has_exponent = False
        if i < n and text[i] == ".":
            has_fraction = True
            i += 1
            if i >= n or not ("0" <= text[i] <= "9"):
                self._syntax(
                    "json.parse(): tiro JSON ah oo qayb jajab ah oo aan dhamaystirnayn."
                )
            while i < n and "0" <= text[i] <= "9":
                i += 1
        if i < n and (text[i] == "e" or text[i] == "E"):
            has_exponent = True
            i += 1
            if i < n and (text[i] == "+" or text[i] == "-"):
                i += 1
            if i >= n or not ("0" <= text[i] <= "9"):
                self._syntax(
                    "json.parse(): tiro JSON ah oo exponent ah oo aan dhamaystirnayn."
                )
            while i < n and "0" <= text[i] <= "9":
                i += 1
        if not has_fraction and not has_exponent:
            if int_digits > self.max_int_digits:
                self._limit(
                    "json.parse(): xadka tirada godadka tirooyinka int-ka JSON-ka (max_integer_digits) ayaa la gaaray."
                )
        self.i = i

    def _begin_value(self) -> bool:
        p = self._skip_ws(self.i)
        if p >= self.n:
            self._syntax("json.parse(): qiime JSON ah ayaa la filayay.")
        ch = self.text[p]
        if ch == "[" or ch == "{":
            if len(self.stack) + 1 > self.max_depth:
                self._limit(
                    "json.parse(): xadka qoto dheer ee containers-ka JSON-ka (max_depth) ayaa la gaaray."
                )
            self._count_node()
            self.i = p + 1
            if ch == "[":
                self.stack.append(["array", "start", 0])
            else:
                self.stack.append(["object", "start", 0])
            return True
        if ch == '"':
            self._count_node()
            self.i = p
            self._scan_string()
            return False
        if ch == "-" or ("0" <= ch <= "9"):
            self._count_node()
            self.i = p
            self._scan_number()
            return False
        if ch == "t":
            if not self.text.startswith("true", p):
                self._syntax("json.parse(): literal JSON ah oo aan sax ahayn.")
            self._count_node()
            self.i = p + 4
            return False
        if ch == "f":
            if not self.text.startswith("false", p):
                self._syntax("json.parse(): literal JSON ah oo aan sax ahayn.")
            self._count_node()
            self.i = p + 5
            return False
        if ch == "n":
            if not self.text.startswith("null", p):
                self._syntax("json.parse(): literal JSON ah oo aan sax ahayn.")
            self._count_node()
            self.i = p + 4
            return False
        self._syntax("json.parse(): qiime JSON ah oo aan sax ahayn ayaa la helay.")

    def run(self) -> None:
        self.i = self._skip_ws(0)
        if self.i >= self.n:
            self._syntax("json.parse(): xogta JSON-ku waa madhan tahay.")
        if self._begin_value():
            while self.stack:
                frame = self.stack[-1]
                if frame[0] == "array":
                    state = frame[1]
                    if state == "start" or state == "value":
                        p = self._skip_ws(self.i)
                        if p >= self.n:
                            self._syntax("json.parse(): array-ga lama xiray.")
                        ch = self.text[p]
                        if state == "start" and ch == "]":
                            self.i = p + 1
                            self.stack.pop()
                            continue
                        if state == "value" and ch == "]":
                            self._syntax(
                                "json.parse(): comma dheeraad ah oo array-ga ku jira."
                            )
                        if frame[2] >= self.max_container:
                            self._limit(
                                "json.parse(): xadka tirada xubnaha array-ga (max_sequence_length) ayaa la gaaray."
                            )
                        frame[2] += 1
                        frame[1] = "after"
                        self.i = p
                        self._begin_value()
                    else:
                        p = self._skip_ws(self.i)
                        if p >= self.n:
                            self._syntax("json.parse(): array-ga lama xiray.")
                        ch = self.text[p]
                        if ch == ",":
                            self.i = p + 1
                            frame[1] = "value"
                            continue
                        if ch == "]":
                            self.i = p + 1
                            self.stack.pop()
                            continue
                        self._syntax(
                            "json.parse(): array-ga wuxuu u baahan yahay ',' ama ']'."
                        )
                else:
                    state = frame[1]
                    if state == "start" or state == "key":
                        p = self._skip_ws(self.i)
                        if p >= self.n:
                            self._syntax("json.parse(): object-ka lama xiray.")
                        ch = self.text[p]
                        if state == "start" and ch == "}":
                            self.i = p + 1
                            self.stack.pop()
                            continue
                        if state == "key" and ch == "}":
                            self._syntax(
                                "json.parse(): comma dheeraad ah oo object-ka ku jira."
                            )
                        if ch != '"':
                            self._syntax(
                                "json.parse(): object-ka wuxuu u baahan yahay fure string ah."
                            )
                        if frame[2] >= self.max_container:
                            self._limit(
                                "json.parse(): xadka tirada xubnaha object-ka (max_sequence_length) ayaa la gaaray."
                            )
                        frame[2] += 1
                        self._count_node()
                        self.i = p
                        self._scan_string()
                        frame[1] = "colon"
                    elif state == "colon":
                        p = self._skip_ws(self.i)
                        if p >= self.n or self.text[p] != ":":
                            self._syntax(
                                "json.parse(): object-ka wuxuu u baahan yahay ':'."
                            )
                        self.i = p + 1
                        frame[1] = "value"
                    elif state == "value":
                        p = self._skip_ws(self.i)
                        if p >= self.n:
                            self._syntax(
                                "json.parse(): qiimaha object-ka lama helin."
                            )
                        self.i = p
                        frame[1] = "after"
                        self._begin_value()
                    else:
                        p = self._skip_ws(self.i)
                        if p >= self.n:
                            self._syntax("json.parse(): object-ka lama xiray.")
                        ch = self.text[p]
                        if ch == ",":
                            self.i = p + 1
                            frame[1] = "key"
                            continue
                        if ch == "}":
                            self.i = p + 1
                            self.stack.pop()
                            continue
                        self._syntax(
                            "json.parse(): object-ka wuxuu u baahan yahay ',' ama '}'."
                        )
        p = self._skip_ws(self.i)
        if p != self.n:
            self._syntax(
                "json.parse(): waxaa jira xog dheeraad ah ama qaab khaldan."
            )


# ---------------------------------------------------------------------------
# Bounded host parse callbacks and independent decimal conversion
# ---------------------------------------------------------------------------


def _parse_int_token(token: str, max_digits: int, max_bits: int) -> int:
    if not token or token == "-":
        raise _JsonSyntaxError("json.parse(): tiro int ah oo aan sax ahayn.")
    negative = token[0] == "-"
    digits = token[1:] if negative else token
    if not digits:
        raise _JsonSyntaxError("json.parse(): tiro int ah oo aan sax ahayn.")
    for ch in digits:
        if ch < "0" or ch > "9":
            raise _JsonSyntaxError("json.parse(): tiro int ah oo aan sax ahayn.")
    if len(digits) > max_digits:
        raise _JsonLimitExceeded(
            "json.parse(): xadka tirada godadka tirooyinka int-ka JSON-ka (max_integer_digits) ayaa la gaaray."
        )
    length = len(digits)
    pos = 0
    first = length % 9
    value = 0
    if first:
        value = int(digits[:first])
        pos = first
    while pos < length:
        value = value * 1_000_000_000 + int(digits[pos : pos + 9])
        pos += 9
    if negative:
        value = -value
    if value.bit_length() > max_bits:
        raise _JsonLimitExceeded(
            "json.parse(): xadka cabbirka tirooyinka (max_integer_bits) ayaa la gaaray."
        )
    return value


def _parse_float_token(token: str) -> float:
    try:
        value = float(token)
    except (ValueError, OverflowError):
        raise _JsonSyntaxError(
            "json.parse(): tirada float-ka JSON-ka lama beddeli karo binary64."
        ) from None
    if not math.isfinite(value):
        raise _JsonSyntaxError(
            "json.parse(): tirada float-ka JSON-ku waxay noqotay NaN ama Infinity; lama ogola."
        )
    return value


def _reject_constant(token: str) -> Any:
    raise _JsonSyntaxError(
        "json.parse(): joogsi JSON aan caadi ahayn (NaN/Infinity) lama ogola."
    )


def _pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    seen: set[str] = set()
    for key, value in pairs:
        if key in seen:
            raise _JsonSyntaxError(
                "json.parse(): fure object ah oo soo noqnoqday (duplicate key) lama ogola."
            )
        seen.add(key)
        result[key] = value
    return result


# ---------------------------------------------------------------------------
# Iterative post-parse invariant validation (defense-in-depth only)
# ---------------------------------------------------------------------------


class _PostParseValidator:
    def __init__(self, policy: Any, limits: Any) -> None:
        self.max_depth = policy.max_depth
        self.max_nodes = policy.max_nodes
        self.max_string = min(
            policy.max_string_length, limits.max_sequence_length
        )
        self.max_container = limits.max_sequence_length
        self.max_int_digits = policy.max_integer_digits
        self.max_bits = limits.max_integer_bits
        self.pow10 = _pow10(self.max_int_digits)
        self.nodes = 0
        self.active: set[int] = set()
        self.stack: list[list[Any]] = []

    def _visit(self, value: Any, enclosing_depth: int) -> None:
        self.nodes += 1
        if self.nodes > self.max_nodes:
            raise _JsonLimitExceeded(
                "json.parse(): xadka tirada nodes-ka JSON-ka (max_nodes) ayaa la gaaray."
            )
        t = type(value)
        if value is None or t is bool:
            return
        if t is int:
            if value.bit_length() > self.max_bits:
                raise _JsonLimitExceeded(
                    "json.parse(): xadka cabbirka tirooyinka (max_integer_bits) ayaa la gaaray."
                )
            if abs(value) >= self.pow10:
                raise _JsonLimitExceeded(
                    "json.parse(): xadka tirada godadka tirooyinka int-ka JSON-ka (max_integer_digits) ayaa la gaaray."
                )
            return
        if t is float:
            if not math.isfinite(value):
                raise _JsonSyntaxError(
                    "json.parse(): tiro float ah oo aan dhamaystirnayn ayaa la helay."
                )
            return
        if t is str:
            if len(value) > self.max_string:
                raise _JsonLimitExceeded(
                    "json.parse(): xadka dhererka string-ka la falanqeeyay (max_string_length) ayaa la gaaray."
                )
            return
        if t is list or t is dict:
            depth = enclosing_depth + 1
            if depth > self.max_depth:
                raise _JsonLimitExceeded(
                    "json.parse(): xadka qoto dheer ee containers-ka JSON-ka (max_depth) ayaa la gaaray."
                )
            if len(value) > self.max_container:
                raise _JsonLimitExceeded(
                    "json.parse(): xadka tirada xubnaha container-ka (max_sequence_length) ayaa la gaaray."
                )
            ident = id(value)
            if ident in self.active:
                raise _JsonSyntaxError(
                    "json.parse(): natiijadu waxay leedahay wareeg aan la filayn."
                )
            self.active.add(ident)
            iterator = iter(value) if t is list else iter(value.items())
            self.stack.append(["array" if t is list else "object", depth, iterator, ident])
            return
        raise _JsonSyntaxError(
            "json.parse(): natiijadu waxay ka kooban tahay nooc aan la ogolayn."
        )

    def run(self, root: Any) -> None:
        self._visit(root, 0)
        while self.stack:
            frame = self.stack[-1]
            if frame[0] == "array":
                try:
                    child = next(frame[2])
                except StopIteration:
                    self.active.remove(frame[3])
                    self.stack.pop()
                    continue
                self._visit(child, frame[1])
            else:
                try:
                    key, value = next(frame[2])
                except StopIteration:
                    self.active.remove(frame[3])
                    self.stack.pop()
                    continue
                self.nodes += 1
                if self.nodes > self.max_nodes:
                    raise _JsonLimitExceeded(
                        "json.parse(): xadka tirada nodes-ka JSON-ka (max_nodes) ayaa la gaaray."
                    )
                if type(key) is not str:
                    raise _JsonSyntaxError(
                        "json.parse(): fure object ah oo aan string ahayn ayaa la helay."
                    )
                if len(key) > self.max_string:
                    raise _JsonLimitExceeded(
                        "json.parse(): xadka dhererka furaha la falanqeeyay (max_string_length) ayaa la gaaray."
                    )
                self._visit(value, frame[1])


# ---------------------------------------------------------------------------
# Public parse adapter
# ---------------------------------------------------------------------------


def _parse_builtin(
    interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]
) -> Any:
    _arity(interp, "json.parse", args, kwargs, 1, 1)
    text = args[0]
    if type(text) is not str:
        interp._runtime_error(
            "TypeError",
            "Nooca xogta lama jaanqaadayo. json.parse() wuxuu u baahan yahay xarfo (str).",
        )
    policy = interp.stdlib_policy.json
    limits = interp.limits
    if len(text) > policy.max_chars:
        interp._limit(
            "json.parse(): xadka dhererka xogta JSON-ka (max_chars) ayaa la gaaray."
        )
    int_hook = lambda token: _parse_int_token(  # noqa: E731
        token, policy.max_integer_digits, limits.max_integer_bits
    )
    try:
        _Prescan(text, policy, limits).run()
        result = json.loads(
            text,
            object_pairs_hook=_pairs_hook,
            parse_constant=_reject_constant,
            parse_int=int_hook,
            parse_float=_parse_float_token,
        )
        _PostParseValidator(policy, limits).run(result)
    except _JsonLimitExceeded as exc:
        interp._limit(str(exc))
    except _JsonSyntaxError as exc:
        interp._runtime_error("ValueError", str(exc))
    except AkuuError:
        raise
    except RecursionError:
        interp._limit(
            "json.parse(): xadka recursion-ka ee host parser-ka ayaa la gaaray."
        )
    except (ValueError, OverflowError):
        interp._runtime_error("ValueError", "json.parse(): xogta JSON-ka ma saxna.")
    except Exception:
        interp._runtime_error(
            "ValueError", "json.parse(): xogta JSON-ka lama falanqayn karo."
        )
    return result


# ---------------------------------------------------------------------------
# Pre-emission validation for stringify
# ---------------------------------------------------------------------------


class _StringifyValidator:
    def __init__(self, policy: Any, limits: Any) -> None:
        self.max_depth = policy.max_depth
        self.max_nodes = policy.max_nodes
        self.max_string = min(
            policy.max_string_length, limits.max_sequence_length
        )
        self.max_container = limits.max_sequence_length
        self.max_int_digits = policy.max_integer_digits
        self.max_bits = limits.max_integer_bits
        self.pow10 = _pow10(self.max_int_digits)
        self.nodes = 0
        self.active: set[int] = set()
        self.stack: list[list[Any]] = []

    def _visit(self, value: Any, enclosing_depth: int) -> None:
        self.nodes += 1
        if self.nodes > self.max_nodes:
            raise _JsonLimitExceeded(
                "json.stringify(): xadka tirada nodes-ka JSON-ka (max_nodes) ayaa la gaaray."
            )
        t = type(value)
        if value is None or t is bool:
            return
        if t is int:
            if value.bit_length() > self.max_bits:
                raise _JsonLimitExceeded(
                    "json.stringify(): xadka cabbirka tirooyinka (max_integer_bits) ayaa la gaaray."
                )
            if abs(value) >= self.pow10:
                raise _JsonLimitExceeded(
                    "json.stringify(): xadka tirada godadka tirooyinka int-ka JSON-ka (max_integer_digits) ayaa la gaaray."
                )
            return
        if t is float:
            if not math.isfinite(value):
                raise _JsonSyntaxError(
                    "json.stringify(): tirada float-ka waa NaN ama Infinity; lama ogola."
                )
            return
        if t is str:
            if len(value) > self.max_string:
                raise _JsonLimitExceeded(
                    "json.stringify(): xadka dhererka string-ka (max_string_length) ayaa la gaaray."
                )
            return
        if t is list or t is tuple:
            depth = enclosing_depth + 1
            if depth > self.max_depth:
                raise _JsonLimitExceeded(
                    "json.stringify(): xadka qoto dheer ee containers-ka JSON-ka (max_depth) ayaa la gaaray."
                )
            if len(value) > self.max_container:
                raise _JsonLimitExceeded(
                    "json.stringify(): xadka tirada xubnaha container-ka (max_sequence_length) ayaa la gaaray."
                )
            ident = id(value)
            if ident in self.active:
                raise _JsonSyntaxError(
                    "json.stringify(): qiimuhu wuxuu leeyahay wareeg (cycle)."
                )
            self.active.add(ident)
            self.stack.append(["array", depth, iter(value), ident])
            return
        if t is dict:
            depth = enclosing_depth + 1
            if depth > self.max_depth:
                raise _JsonLimitExceeded(
                    "json.stringify(): xadka qoto dheer ee containers-ka JSON-ka (max_depth) ayaa la gaaray."
                )
            if len(value) > self.max_container:
                raise _JsonLimitExceeded(
                    "json.stringify(): xadka tirada xubnaha container-ka (max_sequence_length) ayaa la gaaray."
                )
            ident = id(value)
            if ident in self.active:
                raise _JsonSyntaxError(
                    "json.stringify(): qiimuhu wuxuu leeyahay wareeg (cycle)."
                )
            self.active.add(ident)
            self.stack.append(["object", depth, iter(value.items()), ident])
            return
        raise _JsonTypeError(
            "json.stringify(): nooca xogta lama taageero; kaliya None, bool, int, float, str, list, tuple, iyo dict oo fure str ah ayaa la ogol yahay."
        )

    def run(self, root: Any) -> None:
        self._visit(root, 0)
        while self.stack:
            frame = self.stack[-1]
            if frame[0] == "array":
                try:
                    child = next(frame[2])
                except StopIteration:
                    self.active.remove(frame[3])
                    self.stack.pop()
                    continue
                self._visit(child, frame[1])
            else:
                try:
                    key, value = next(frame[2])
                except StopIteration:
                    self.active.remove(frame[3])
                    self.stack.pop()
                    continue
                self.nodes += 1
                if self.nodes > self.max_nodes:
                    raise _JsonLimitExceeded(
                        "json.stringify(): xadka tirada nodes-ka JSON-ka (max_nodes) ayaa la gaaray."
                    )
                if type(key) is not str:
                    raise _JsonTypeError(
                        "json.stringify(): fure dict ah waa inuu noqdaa str sax ah."
                    )
                if len(key) > self.max_string:
                    raise _JsonLimitExceeded(
                        "json.stringify(): xadka dhererka furaha (max_string_length) ayaa la gaaray."
                    )
                self._visit(value, frame[1])


# ---------------------------------------------------------------------------
# Bounded incremental escaping and emission
# ---------------------------------------------------------------------------


class _Emitter:
    def __init__(self, indent: int | None, budget: int) -> None:
        self.indent = indent
        self.budget = budget
        self.parts: list[str] = []
        self.emitted = 0
        self.stack: list[list[Any]] = []

    def _append(self, piece: str) -> None:
        piece_length = len(piece)
        if self.emitted + piece_length > self.budget:
            # Abort immediately: discard everything buffered so far and never
            # append a piece that would cross the output cap.
            self.parts.clear()
            raise _JsonLimitExceeded(
                "json.stringify(): xadka dhererka natiijada JSON-ka ayaa la gaaray."
            )
        self.parts.append(piece)
        self.emitted += piece_length

    def _spaces(self, level: int) -> None:
        # indent is not None when called; emit in fixed chunks and charge each.
        total = (self.indent or 0) * level
        while total > 0:
            chunk = 64 if total > 64 else total
            self._append(" " * chunk)
            total -= chunk

    def _newline_indent(self, level: int) -> None:
        self._append("\n")
        if self.indent:
            self._spaces(level)

    def _emit_string(self, text: str) -> None:
        self._append('"')
        for ch in text:
            code = ord(ch)
            if ch == '"':
                piece = '\\"'
            elif ch == "\\":
                piece = "\\\\"
            elif code == 8:
                piece = "\\b"
            elif code == 12:
                piece = "\\f"
            elif code == 10:
                piece = "\\n"
            elif code == 13:
                piece = "\\r"
            elif code == 9:
                piece = "\\t"
            elif code < 0x20:
                piece = f"\\u{code:04x}"
            else:
                piece = ch
            self._append(piece)
        self._append('"')

    def _emit_int(self, value: int) -> None:
        if value < 0:
            self._append("-")
            number = -value
        else:
            number = value
        if number == 0:
            self._append("0")
            return
        chunks: list[int] = []
        while number:
            number, remainder = divmod(number, 1_000_000_000)
            chunks.append(remainder)
        first = True
        for chunk in reversed(chunks):
            if first:
                self._append(str(chunk))
                first = False
            else:
                self._append(f"{chunk:09d}")

    def _emit_scalar(self, value: Any) -> None:
        t = type(value)
        if value is None:
            self._append("null")
        elif t is bool:
            self._append("true" if value else "false")
        elif t is int:
            self._emit_int(value)
        elif t is float:
            self._append(repr(value))
        else:
            self._emit_string(value)

    def _emit_value(self, value: Any, depth: int) -> None:
        t = type(value)
        if t is list or t is tuple:
            if not value:
                self._append("[]")
                return
            self._append("[")
            if self.indent is not None:
                self._newline_indent(depth)
            self.stack.append(["array", depth, iter(value), True])
            return
        if t is dict:
            if not value:
                self._append("{}")
                return
            self._append("{")
            if self.indent is not None:
                self._newline_indent(depth)
            self.stack.append(["object", depth, iter(value.items()), True])
            return
        self._emit_scalar(value)

    def run(self, root: Any) -> str:
        self._emit_value(root, 1)
        while self.stack:
            frame = self.stack[-1]
            kind = frame[0]
            depth = frame[1]
            iterator = frame[2]
            if kind == "array":
                try:
                    item = next(iterator)
                except StopIteration:
                    if self.indent is not None:
                        self._newline_indent(depth - 1)
                    self._append("]")
                    self.stack.pop()
                    continue
                if frame[3]:
                    frame[3] = False
                else:
                    self._append(",")
                    if self.indent is not None:
                        self._newline_indent(depth)
                    else:
                        self._append(" ")
                self._emit_value(item, depth + 1)
            else:
                try:
                    key, value = next(iterator)
                except StopIteration:
                    if self.indent is not None:
                        self._newline_indent(depth - 1)
                    self._append("}")
                    self.stack.pop()
                    continue
                if frame[3]:
                    frame[3] = False
                else:
                    self._append(",")
                    if self.indent is not None:
                        self._newline_indent(depth)
                    else:
                        self._append(" ")
                self._emit_string(key)
                self._append(": ")
                self._emit_value(value, depth + 1)
        return "".join(self.parts)


# ---------------------------------------------------------------------------
# Public stringify adapter
# ---------------------------------------------------------------------------


def _bind_stringify(
    interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]
) -> tuple[Any, Any]:
    if len(args) > 1:
        interp._runtime_error(
            "TypeError",
            "Tirada arguments-ka sax ma aha. json.stringify() wuxuu qaataa hal dood oo value ah iyo doodda keyword ah indent.",
        )
    options = dict(kwargs)
    if len(args) == 1:
        if "value" in options:
            interp._runtime_error(
                "TypeError",
                "Tirada arguments-ka sax ma aha. Keyword argument 'value' waxaa la bixiyay laba jeer.",
            )
        value = args[0]
    else:
        if "value" not in options:
            interp._runtime_error(
                "TypeError",
                "Tirada arguments-ka sax ma aha. json.stringify() wuxuu u baahan yahay dood 'value'.",
            )
        value = options.pop("value")
    for key in options:
        if key != "indent":
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. json.stringify() ma aqbalo doodda keyword ah '{key}'.",
            )
    return value, options.get("indent", None)


def _stringify_builtin(
    interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]
) -> str:
    value, indent = _bind_stringify(interp, args, kwargs)
    if indent is not None:
        if type(indent) is not int:
            interp._runtime_error(
                "TypeError",
                "Nooca xogta lama jaanqaadayo. json.stringify() 'indent' waa inuu noqdaa None ama tiro sax ah (int), bool lama aqbalo.",
            )
        if indent < 0 or indent > 16:
            interp._runtime_error(
                "ValueError",
                "json.stringify(): 'indent' waa inuu u dhexeeyaa 0 iyo 16.",
            )
    policy = interp.stdlib_policy.json
    limits = interp.limits
    budget = min(policy.max_chars, limits.max_sequence_length)
    try:
        _StringifyValidator(policy, limits).run(value)
        return _Emitter(indent, budget).run(value)
    except _JsonLimitExceeded as exc:
        interp._limit(str(exc))
    except _JsonSyntaxError as exc:
        interp._runtime_error("ValueError", str(exc))
    except _JsonTypeError as exc:
        interp._runtime_error("TypeError", str(exc))
    except RecursionError:
        interp._limit(
            "json.stringify(): xadka recursion-ka ee host-ka ayaa la gaaray."
        )
    except Exception:
        interp._runtime_error(
            "ValueError", "json.stringify(): qiimaha lama qoraali karo."
        )
    raise AssertionError("unreachable")  # pragma: no cover


_EXPORTS: dict[str, Any] = {
    "parse": BuiltinFunction("parse", _parse_builtin),
    "stringify": BuiltinFunction("stringify", _stringify_builtin),
}


def build_module(interp: "Interpreter") -> Any:
    from . import make_module

    return make_module("json", _EXPORTS)


__all__ = ["build_module"]
