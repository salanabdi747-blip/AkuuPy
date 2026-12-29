"""ISO-8601 string time API for ``stdlib.waqti``."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, TYPE_CHECKING

from .._runtime import BuiltinFunction
from .._builtins import _arity

if TYPE_CHECKING:  # pragma: no cover
    from ..interpreter import Interpreter


_ISO_RE = re.compile(
    r"(?P<year>[0-9]{4})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})"
    r"(?:T(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2})"
    r"(?::(?P<second>[0-9]{2}))?"
    r"(?P<tz>Z|[+-][0-9]{2}:[0-9]{2})?)?"
)

_MAX_INPUT = 64
_MAX_PATTERN = 256


def _type_error(interp: "Interpreter", message: str) -> None:
    interp._runtime_error("TypeError", message)


def _value_error(interp: "Interpreter", message: str) -> None:
    interp._runtime_error("ValueError", message)


def _overflow(interp: "Interpreter", message: str) -> None:
    interp._runtime_error("OverflowError", message)


def _parse_offset(interp: "Interpreter", text: str) -> timezone:
    if text == "Z":
        return timezone.utc
    sign = 1 if text[0] == "+" else -1
    hours = int(text[1:3])
    minutes = int(text[4:6])
    if hours > 23 or minutes > 59:
        _value_error(interp, "waqti: offset-ka ISO-8601 waa mid aan sax ahayn.")
    if hours == 0 and minutes == 0:
        return timezone.utc
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def _parse_iso(interp: "Interpreter", value: Any) -> datetime:
    if type(value) is not str:
        _type_error(
            interp,
            "Nooca xogta lama jaanqaadayo. waqti() wuxuu u baahan yahay xarfo (str) ISO-8601 ah.",
        )
    if len(value) > _MAX_INPUT:
        interp._limit(
            f"Xadka dhererka xogta waqtiga ({_MAX_INPUT} code points) ayaa la gaaray."
        )
    match = _ISO_RE.fullmatch(value)
    if match is None:
        _value_error(
            interp,
            "waqti: qaabka ISO-8601 ma saxna; isticmaal YYYY-MM-DD ama YYYY-MM-DDTHH:MM[:SS][Z|±HH:MM].",
        )
    year = int(match.group("year"))
    month = int(match.group("month"))
    day = int(match.group("day"))
    hour_text = match.group("hour")
    if hour_text is None:
        hour = minute = second = 0
        tzinfo = timezone.utc
    else:
        hour = int(hour_text)
        minute = int(match.group("minute"))
        second_text = match.group("second")
        second = 0 if second_text is None else int(second_text)
        tz_text = match.group("tz")
        tzinfo = timezone.utc if tz_text is None else _parse_offset(interp, tz_text)
    if not 1 <= year <= 9999:
        _value_error(interp, "waqti: sanadku waa inuu u dhexeeyaa 0001 iyo 9999.")
    if not 1 <= month <= 12:
        _value_error(interp, "waqti: bishu waa inay u dhexeeyso 01 iyo 12.")
    if not 1 <= day <= 31:
        _value_error(interp, "waqti: maalintu waa inay u dhexeyso 01 iyo 31.")
    if not 0 <= hour <= 23:
        _value_error(interp, "waqti: saacaddu waa inay u dhexeyso 00 iyo 23.")
    if not 0 <= minute <= 59:
        _value_error(interp, "waqti: daqiiqaddu waa inay u dhexeyso 00 iyo 59.")
    if not 0 <= second <= 59:
        _value_error(interp, "waqti: ilbiriqsigu waa inuu u dhexeeyo 00 iyo 59.")
    try:
        return datetime(
            year, month, day, hour, minute, second, tzinfo=tzinfo
        )
    except ValueError:
        _value_error(
            interp,
            "waqti: taariikhdu ma saxna (maalinta/bisha/sanadka lama aqoonsan).",
        )


def _offset_text(offset: timedelta) -> str | None:
    total = int(offset.total_seconds())
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if seconds != 0:
        return None
    return f"{sign}{hours:02d}:{minutes:02d}"


def _fixed_iso(dt: datetime) -> str:
    offset = dt.utcoffset()
    if offset is None:  # pragma: no cover - parser always supplies tzinfo
        raise AssertionError("aware datetime expected")
    base = (
        f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d}"
        f"T{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    )
    text = _offset_text(offset)
    if text is None:  # pragma: no cover - parsed/fixed offsets are minute based
        return dt.isoformat(timespec="seconds")
    return base + text


def _instant_iso(dt: datetime) -> str:
    """Format an aware instant to second precision with a numeric offset."""

    offset = dt.utcoffset()
    if offset is None:  # pragma: no cover - validated aware input
        raise AssertionError("aware datetime expected")
    base = (
        f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d}"
        f"T{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    )
    text = _offset_text(offset)
    if text is None:
        # Rare historical local offsets with a seconds component: ISO-8601
        # still represents the exact instant.
        return dt.isoformat(timespec="seconds")
    return base + text


def _read_clock(interp: "Interpreter", name: str) -> datetime:
    configured = interp.stdlib_policy.clock
    if configured is None:
        try:
            return datetime.now(timezone.utc)
        except Exception:
            interp._runtime_error(
                "RuntimeError",
                f"waqti.{name}(): saacadda nidaamka lama akhriyi karo.",
            )
    try:
        result = configured()
    except Exception:
        interp._runtime_error(
            "RuntimeError",
            f"waqti.{name}(): saacadda la aaminay (clock) waxay tuurtay khalad lama filaan ah.",
        )
    if not isinstance(result, datetime):
        _type_error(
            interp,
            f"waqti.{name}(): saacadda la aaminay waa inay soo celisaa datetime aware ah.",
        )
    try:
        offset = result.utcoffset()
    except Exception:
        interp._runtime_error(
            "RuntimeError",
            f"waqti.{name}(): saacadda la aaminay waxay soo celisay timezone aan sax ahayn.",
        )
    if result.tzinfo is None or offset is None:
        _value_error(
            interp,
            f"waqti.{name}(): saacadda la aaminay waa inay soo celisaa datetime aware ah (ma aha naive).",
        )
    return result


def _local_astimezone(value: datetime) -> datetime:
    """Convert an aware instant to host-local time at call time (no cache)."""

    return value.astimezone()


def _now(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> str:
    _arity(interp, "now", args, kwargs, 0, 0)
    instant = _read_clock(interp, "now")
    try:
        local = _local_astimezone(instant)
        return _instant_iso(local.replace(microsecond=0))
    except (OverflowError, ValueError):
        _overflow(
            interp,
            "waqti.now(): beddelka saacadda maxalliga ah wuu ka baxayaa xadka.",
        )
    except Exception:
        interp._runtime_error(
            "RuntimeError",
            "waqti.now(): saacadda la aaminay lama beddeli karo waqti maxalli ah.",
        )
    raise AssertionError("unreachable")  # pragma: no cover


def _now_utc(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> str:
    _arity(interp, "now_utc", args, kwargs, 0, 0)
    instant = _read_clock(interp, "now_utc")
    try:
        utc = instant.astimezone(timezone.utc)
        return _instant_iso(utc.replace(microsecond=0))
    except (OverflowError, ValueError):
        _overflow(interp, "waqti.now_utc(): beddelka UTC wuu ka baxayaa xadka.")
    except Exception:
        interp._runtime_error(
            "RuntimeError",
            "waqti.now_utc(): saacadda la aaminay lama beddeli karo UTC.",
        )
    raise AssertionError("unreachable")  # pragma: no cover


def _format(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> str:
    _arity(interp, "format", args, kwargs, 2, 2)
    dt = _parse_iso(interp, args[0])
    pattern = args[1]
    if type(pattern) is not str:
        _type_error(
            interp,
            "Nooca xogta lama jaanqaadayo. waqti.format() pattern-ku waa inuu xarfo (str) noqdaa.",
        )
    if len(pattern) > _MAX_PATTERN:
        interp._limit(
            f"Xadka dhererka pattern-ka waqtiga ({_MAX_PATTERN} code points) ayaa la gaaray."
        )
    offset = dt.utcoffset()
    assert offset is not None
    offset_value = _offset_text(offset)
    if offset_value is None:  # pragma: no cover - parser offsets are minute based
        offset_value = dt.isoformat(timespec="seconds")[-9:]
    values = {
        "YYYY": f"{dt.year:04d}",
        "MM": f"{dt.month:02d}",
        "DD": f"{dt.day:02d}",
        "HH": f"{dt.hour:02d}",
        "mm": f"{dt.minute:02d}",
        "SS": f"{dt.second:02d}",
        "OFFSET": offset_value,
    }
    pieces: list[str] = []
    produced = 0
    limit = interp.limits.max_sequence_length
    i = 0
    length = len(pattern)
    while i < length:
        ch = pattern[i]
        if ch == "\\":
            if i + 1 >= length:
                _value_error(
                    interp,
                    "waqti.format(): pattern-ku wuxuu ku dhammaaday backslash aan la escape-garayn.",
                )
            piece = pattern[i + 1]
            i += 2
        else:
            piece = None
            if pattern.startswith("OFFSET", i):
                piece = values["OFFSET"]
                i += 6
            elif pattern.startswith("YYYY", i):
                piece = values["YYYY"]
                i += 4
            elif pattern.startswith("MM", i):
                piece = values["MM"]
                i += 2
            elif pattern.startswith("DD", i):
                piece = values["DD"]
                i += 2
            elif pattern.startswith("HH", i):
                piece = values["HH"]
                i += 2
            elif pattern.startswith("mm", i):
                piece = values["mm"]
                i += 2
            elif pattern.startswith("SS", i):
                piece = values["SS"]
                i += 2
            if piece is None:
                piece = ch
                i += 1
        produced += len(piece)
        if produced > limit:
            interp._limit(
                f"Xadka dhererka xogta ({limit}) ayaa la gaaray."
            )
        pieces.append(piece)
    return "".join(pieces)


def _duration_int(interp: "Interpreter", name: str, value: Any) -> int:
    if type(value) is not int:
        _type_error(
            interp,
            f"Nooca xogta lama jaanqaadayo. waqti.add() '{name}' waa inuu noqdaa tiro sax ah (int), bool lama aqbalo.",
        )
    return value


def _bind_add(
    interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]
) -> tuple[Any, int, int, int, int]:
    if len(args) > 1:
        interp._runtime_error(
            "TypeError",
            "Tirada arguments-ka sax ma aha. waqti.add() wuxuu qaataa hal dood oo value ah iyo doodda keyword ah days/hours/minutes/seconds.",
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
                "Tirada arguments-ka sax ma aha. waqti.add() wuxuu u baahan yahay dood 'value'.",
            )
        value = options.pop("value")
    allowed = ("days", "hours", "minutes", "seconds")
    for key in options:
        if key not in allowed:
            interp._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. waqti.add() ma aqbalo doodda keyword ah '{key}'.",
            )
    days = _duration_int(interp, "days", options.get("days", 0))
    hours = _duration_int(interp, "hours", options.get("hours", 0))
    minutes = _duration_int(interp, "minutes", options.get("minutes", 0))
    seconds = _duration_int(interp, "seconds", options.get("seconds", 0))
    return value, days, hours, minutes, seconds


def _add(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> str:
    value, days, hours, minutes, seconds = _bind_add(interp, args, kwargs)
    dt = _parse_iso(interp, value)
    try:
        delta = timedelta(
            days=days, hours=hours, minutes=minutes, seconds=seconds
        )
    except (OverflowError, ValueError):
        _overflow(
            interp,
            "waqti.add(): muddada la bixiyay aad bay u weynaatay si loo matalo.",
        )
    try:
        result = dt + delta
    except (OverflowError, ValueError):
        _overflow(
            interp,
            "waqti.add(): natiijadu waxay ka baxaysaa sanadaha 0001..9999.",
        )
    return _fixed_iso(result)


def _diff(interp: "Interpreter", args: list[Any], kwargs: dict[str, Any]) -> int:
    _arity(interp, "diff", args, kwargs, 2, 2)
    first = _parse_iso(interp, args[0])
    second = _parse_iso(interp, args[1])
    delta = second - first
    return delta.days * 86400 + delta.seconds


_EXPORTS: dict[str, Any] = {
    "now": BuiltinFunction("now", _now),
    "now_utc": BuiltinFunction("now_utc", _now_utc),
    "format": BuiltinFunction("format", _format),
    "add": BuiltinFunction("add", _add),
    "diff": BuiltinFunction("diff", _diff),
}


def build_module(interp: "Interpreter") -> Any:
    from . import make_module

    return make_module("waqti", _EXPORTS)


__all__ = ["build_module"]
