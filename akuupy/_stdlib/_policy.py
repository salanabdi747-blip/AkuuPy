"""Trusted host-side policy configuration for AkuuPy's standard library."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable


def _positive_exact_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or type(value) is not int or value <= 0:
        raise ValueError(f"{name} must be an exact positive integer.")
    return value


@dataclass(frozen=True)
class JsonPolicy:
    """Resource bounds for pure in-memory ``stdlib.json`` operations."""

    max_chars: int = 1_000_000
    max_depth: int = 64
    max_nodes: int = 100_000
    max_string_length: int = 1_000_000
    max_integer_digits: int = 4_300

    def __post_init__(self) -> None:
        for name in (
            "max_chars",
            "max_depth",
            "max_nodes",
            "max_string_length",
            "max_integer_digits",
        ):
            _positive_exact_int(name, getattr(self, name))
        if not 1 <= self.max_depth <= 128:
            raise ValueError("max_depth must be in the range 1..128.")
        if not 1 <= self.max_integer_digits <= 4_300:
            raise ValueError("max_integer_digits must be in the range 1..4300.")


@dataclass(frozen=True)
class StdlibPolicy:
    """Standard-library policy; trusted host configuration, never guest-writable."""

    json: JsonPolicy = field(default_factory=JsonPolicy)
    clock: Callable[[], datetime] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.json, JsonPolicy):
            raise TypeError("json must be a JsonPolicy instance.")
        if self.clock is not None and not callable(self.clock):
            raise TypeError("clock must be callable or None.")


__all__ = ["JsonPolicy", "StdlibPolicy"]
