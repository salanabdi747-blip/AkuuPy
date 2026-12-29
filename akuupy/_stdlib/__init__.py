"""Internal registry for AkuuPy's three approved standard-library modules."""

from __future__ import annotations

from types import MappingProxyType
from typing import Any, TYPE_CHECKING

from .._runtime import AkuuModule

if TYPE_CHECKING:  # pragma: no cover
    from ..interpreter import Interpreter


APPROVED_STDLIB_MODULES: frozenset[str] = frozenset(
    {"stdlib.xisaab", "stdlib.waqti", "stdlib.json"}
)


def make_module(name: str, exports: dict[str, Any]) -> AkuuModule:
    """Build a read-only standard-library namespace from controlled exports."""

    return AkuuModule(
        name=f"stdlib.{name}",
        exports=MappingProxyType(dict(exports)),
    )


def build_stdlib_module(interp: "Interpreter", name: str) -> AkuuModule | None:
    """Return a fresh namespace for an approved leaf, or ``None`` if unknown."""

    if name == "stdlib.xisaab":
        from . import xisaab

        return xisaab.build_module(interp)
    if name == "stdlib.waqti":
        from . import waqti

        return waqti.build_module(interp)
    if name == "stdlib.json":
        from . import json_support

        return json_support.build_module(interp)
    return None


__all__ = ["APPROVED_STDLIB_MODULES", "build_stdlib_module", "make_module"]
