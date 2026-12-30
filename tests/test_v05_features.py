"""Tests for AkuuPy 0.6.0: the three approved standard-library modules.

Coverage includes the virtual ``stdlib`` namespace and policy plumbing,
``stdlib.xisaab``, ``stdlib.waqti``, pure in-memory ``stdlib.json`` (including
the authoritative pre-scan and bounded incremental emitter), CLI behavior,
and the deferred filesystem/networking absence boundary.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import io
import json
import math
import os
import socket
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from dataclasses import FrozenInstanceError, fields as dataclass_fields
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import akuupy
from akuupy import (
    ExecutionLimits,
    Interpreter,
    JsonPolicy,
    StdlibPolicy,
    run,
    run_file,
)
from akuupy._builtins import BUILTIN_NAMES, make_exception_classes
from akuupy._runtime import BuiltinFunction, _METHOD_ALLOWLIST
from akuupy._stdlib import APPROVED_STDLIB_MODULES, build_stdlib_module
from akuupy._stdlib import _policy as policy_impl
from akuupy._stdlib import json_support as json_impl
from akuupy.cli import main as cli_main
from akuupy.errors import (
    AkuuError,
    AkuuRuntimeError,
    ExecutionLimitError,
    SecurityError,
    UnsupportedFeatureError,
)
from akuupy.keywords import AKUUPY_VERSION, KEYWORD_SPECS, KEYWORDS

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "main.py"


def run_main(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
    )


def _cwd_only_stat_guard():
    """Reject os.stat calls except canonicalizing the current directory.

    CPython 3.12 ``Path.resolve()`` calls ``stat()`` on the resolved working
    directory during interpreter root setup; newer versions do not.  This
    keeps the stdlib I/O guards strict while allowing that pre-existing
    runtime canonicalization step.
    """
    real_stat = os.stat
    allowed = {
        os.path.normcase(os.path.abspath(os.getcwd())),
        os.path.normcase(os.path.realpath(os.getcwd())),
    }

    def guarded_stat(path, *args, **kwargs):
        try:
            candidate = os.path.normcase(
                os.path.abspath(os.fsdecode(os.fspath(path)))
            )
        except TypeError:
            candidate = None
        if candidate in allowed:
            return real_stat(path, *args, **kwargs)
        raise AssertionError("stat must not be called")

    return guarded_stat


def _iso_from_datetime(value: datetime) -> str:
    """Test-side ISO second-precision formatter (not production code)."""

    value = value.replace(microsecond=0)
    offset = value.utcoffset()
    assert offset is not None
    total = int(offset.total_seconds())
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    base = (
        f"{value.year:04d}-{value.month:02d}-{value.day:02d}"
        f"T{value.hour:02d}:{value.minute:02d}:{value.second:02d}"
    )
    if seconds:
        return value.isoformat(timespec="seconds")
    return f"{base}{sign}{hours:02d}:{minutes:02d}"


class V05TestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tempdir.cleanup)
        # Resolve once so path-alias platforms (Windows RUNNER~1, macOS
        # /var -> /private/var) compare canonical runtime paths consistently.
        self.tempdir = Path(self._tempdir.name).resolve()

    def write_ak(self, relative: str, source: str) -> Path:
        path = self.tempdir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source.encode("utf-8"))
        return path

    def make_interpreter(
        self,
        *,
        limits: ExecutionLimits | None = None,
        module_root: Path | None = None,
        stdlib_policy: StdlibPolicy | None = None,
        stdin_text: str = "",
    ) -> tuple[Interpreter, io.StringIO]:
        stdout = io.StringIO()
        interpreter = Interpreter(
            stdin=io.StringIO(stdin_text),
            stdout=stdout,
            limits=limits,
            module_root=module_root,
            stdlib_policy=stdlib_policy,
        )
        return interpreter, stdout

    def run_ak(
        self,
        source: str,
        *,
        limits: ExecutionLimits | None = None,
        module_root: Path | None = None,
        stdlib_policy: StdlibPolicy | None = None,
        filename: str = "<test>",
    ) -> str:
        interpreter, stdout = self.make_interpreter(
            limits=limits,
            module_root=module_root,
            stdlib_policy=stdlib_policy,
        )
        interpreter.run(source, filename=filename)
        return stdout.getvalue()

    def assert_ak_error(
        self,
        source: str,
        error_type: type[BaseException],
        *,
        python_type: str | None = None,
        contains: tuple[str, ...] = (),
        limits: ExecutionLimits | None = None,
        module_root: Path | None = None,
        stdlib_policy: StdlibPolicy | None = None,
        filename: str = "<test>",
    ) -> BaseException:
        interpreter, _ = self.make_interpreter(
            limits=limits,
            module_root=module_root,
            stdlib_policy=stdlib_policy,
        )
        with self.assertRaises(error_type) as caught:
            interpreter.run(source, filename=filename)
        error = caught.exception
        if python_type is not None:
            self.assertIsInstance(error, AkuuRuntimeError)
            assert isinstance(error, AkuuRuntimeError)
            self.assertEqual(error.python_type, python_type)
            text = error.message
        else:
            text = str(error)
        for fragment in contains:
            self.assertIn(fragment, text)
        return error

    def stdlib_call(
        self,
        module_name: str,
        function_name: str,
        *args: object,
        kwargs: dict[str, object] | None = None,
        limits: ExecutionLimits | None = None,
        stdlib_policy: StdlibPolicy | None = None,
    ) -> object:
        interpreter, _ = self.make_interpreter(
            limits=limits, stdlib_policy=stdlib_policy
        )
        module = build_stdlib_module(interpreter, f"stdlib.{module_name}")
        self.assertIsNotNone(module)
        assert module is not None
        func = module.exports[function_name]
        self.assertIsInstance(func, BuiltinFunction)
        return interpreter._invoke(func, list(args), dict(kwargs or {}))

    def assert_stdlib_error(
        self,
        module_name: str,
        function_name: str,
        args: tuple[object, ...],
        error_type: type[BaseException],
        *,
        python_type: str | None = None,
        contains: tuple[str, ...] = (),
        kwargs: dict[str, object] | None = None,
        limits: ExecutionLimits | None = None,
        stdlib_policy: StdlibPolicy | None = None,
    ) -> BaseException:
        with self.assertRaises(error_type) as caught:
            self.stdlib_call(
                module_name,
                function_name,
                *args,
                kwargs=kwargs,
                limits=limits,
                stdlib_policy=stdlib_policy,
            )
        error = caught.exception
        if python_type is not None:
            self.assertIsInstance(error, AkuuRuntimeError)
            assert isinstance(error, AkuuRuntimeError)
            self.assertEqual(error.python_type, python_type)
            text = error.message
        else:
            text = str(error)
        for fragment in contains:
            self.assertIn(fragment, text)
        return error

    def parse_counted(
        self,
        text: object,
        *,
        policy: JsonPolicy | None = None,
        limits: ExecutionLimits | None = None,
    ) -> tuple[object | None, BaseException | None, int]:
        stdlib_policy = (
            StdlibPolicy(json=policy) if policy is not None else None
        )
        real_loads = json.loads
        result: object | None = None
        error: BaseException | None = None
        with mock.patch.object(
            json_impl.json, "loads", wraps=real_loads
        ) as spy:
            try:
                result = self.stdlib_call(
                    "json",
                    "parse",
                    text,
                    limits=limits,
                    stdlib_policy=stdlib_policy,
                )
            except BaseException as exc:  # noqa: BLE001 - asserted by caller
                error = exc
            calls = spy.call_count
        return result, error, calls


# ---------------------------------------------------------------------------
# Infrastructure, policy, and import boundary
# ---------------------------------------------------------------------------


class V05InfrastructureTests(V05TestCase):
    def test_version_and_policy_exports_are_0_6_1(self) -> None:
        self.assertEqual(AKUUPY_VERSION, "0.6.1")
        self.assertEqual(akuupy.__version__, "0.6.1")
        self.assertTrue({"JsonPolicy", "StdlibPolicy"}.issubset(set(akuupy.__all__)))
        self.assertIs(akuupy.JsonPolicy, JsonPolicy)
        self.assertIs(akuupy.StdlibPolicy, StdlibPolicy)

    def test_existing_allowlists_are_unchanged(self) -> None:
        self.assertEqual(len(BUILTIN_NAMES), 25)
        self.assertEqual(len(KEYWORD_SPECS), 21)
        self.assertEqual(len(KEYWORDS), 21)
        self.assertEqual(len(make_exception_classes()), 31)
        self.assertEqual(
            set(_METHOD_ALLOWLIST), {str, list, tuple, dict, set, frozenset}
        )
        for name in (
            "sqrt",
            "floor",
            "now",
            "now_utc",
            "parse",
            "stringify",
            "sleep",
            "open",
            "read",
            "write",
            "http",
            "socket",
        ):
            self.assertNotIn(name, BUILTIN_NAMES)

    def test_json_policy_defaults_valid_bounds_and_frozen(self) -> None:
        policy = JsonPolicy()
        self.assertEqual(policy.max_chars, 1_000_000)
        self.assertEqual(policy.max_depth, 64)
        self.assertEqual(policy.max_nodes, 100_000)
        self.assertEqual(policy.max_string_length, 1_000_000)
        self.assertEqual(policy.max_integer_digits, 4_300)
        with self.assertRaises(FrozenInstanceError):
            policy.max_depth = 3  # type: ignore[misc]
        for kwargs in (
            {},
            {"max_depth": 1},
            {"max_depth": 128},
            {"max_integer_digits": 1},
            {"max_integer_digits": 4_300},
            {"max_chars": 1},
            {"max_chars": 10**30},
            {"max_nodes": 1},
            {"max_nodes": 10**30},
            {"max_string_length": 1},
            {"max_string_length": 10**30},
        ):
            with self.subTest(kwargs=kwargs):
                created = JsonPolicy(**kwargs)
                for name, value in kwargs.items():
                    self.assertEqual(getattr(created, name), value)

    def test_json_policy_invalid_values_raise_value_error(self) -> None:
        invalid = [
            ("max_chars", 0),
            ("max_chars", -1),
            ("max_chars", True),
            ("max_chars", 1.0),
            ("max_chars", "1"),
            ("max_chars", None),
            ("max_depth", 0),
            ("max_depth", -1),
            ("max_depth", 129),
            ("max_depth", True),
            ("max_depth", 1.0),
            ("max_depth", "1"),
            ("max_nodes", 0),
            ("max_nodes", -5),
            ("max_nodes", False),
            ("max_nodes", 2.0),
            ("max_string_length", 0),
            ("max_string_length", -1),
            ("max_string_length", True),
            ("max_string_length", 3.0),
            ("max_integer_digits", 0),
            ("max_integer_digits", -1),
            ("max_integer_digits", 4_301),
            ("max_integer_digits", True),
            ("max_integer_digits", 5.0),
        ]
        for name, value in invalid:
            with self.subTest(name=name, value=value):
                with self.assertRaises(ValueError):
                    JsonPolicy(**{name: value})

    def test_stdlib_policy_validation_and_frozen(self) -> None:
        default = StdlibPolicy()
        self.assertIsInstance(default.json, JsonPolicy)
        self.assertIsNone(default.clock)
        with self.assertRaises(FrozenInstanceError):
            default.clock = lambda: datetime.now(timezone.utc)  # type: ignore[misc]
        fixed = StdlibPolicy(
            json=JsonPolicy(max_depth=2),
            clock=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        self.assertEqual(fixed.json.max_depth, 2)
        self.assertTrue(callable(fixed.clock))
        with self.assertRaises(TypeError):
            StdlibPolicy(json=object())  # type: ignore[arg-type]
        for bad_clock in (1, "now", object(), [], {}):
            with self.subTest(clock=bad_clock):
                with self.assertRaises(TypeError):
                    StdlibPolicy(clock=bad_clock)  # type: ignore[arg-type]

    def test_interpreter_policy_plumbing_is_optional_and_read_only(self) -> None:
        default_interpreter = Interpreter()
        self.assertIsInstance(default_interpreter.stdlib_policy, StdlibPolicy)
        policy = StdlibPolicy(json=JsonPolicy(max_depth=2))
        interpreter = Interpreter(stdlib_policy=policy)
        self.assertIs(interpreter.stdlib_policy, policy)
        with self.assertRaises(AttributeError):
            interpreter.stdlib_policy = StdlibPolicy()  # type: ignore[misc]
        with self.assertRaises(TypeError):
            Interpreter(stdlib_policy=object())  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            run("daabac(1)\n", stdlib_policy=object())  # type: ignore[arg-type]
        source = self.write_ak(
            "policy.ak",
            "soo_geli stdlib.json as j\n"
            "daabac(j.stringify(j.parse('{\"a\": [1, 2]}')))\n",
        )
        stdout = io.StringIO()
        run_file(source, stdout=stdout, stdlib_policy=policy)
        self.assertEqual(stdout.getvalue(), '{"a": [1, 2]}\n')
        with self.assertRaises(TypeError):
            run_file(source, stdout=io.StringIO(), stdlib_policy=object())  # type: ignore[arg-type]

    def test_stdlib_alias_and_dotted_imports(self) -> None:
        source = (
            "soo_geli stdlib.xisaab as x\n"
            "soo_geli stdlib.waqti as w\n"
            "soo_geli stdlib.json as j\n"
            "daabac(x.sqrt(16), w.diff('2026-01-02', '2026-01-01'), "
            "j.stringify(j.parse('[1, 2]')))\n"
            "soo_geli stdlib.xisaab\n"
            "daabac(stdlib.xisaab.floor(3.9))\n"
            "soo_geli stdlib.json\n"
            "daabac(stdlib.json.parse('true'))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "4.0 -86400 [1, 2]\n3\nTrue\n",
        )
        source_dotted_only = "soo_geli stdlib.waqti\ndaabac(stdlib.waqti.format('2026-12-27', 'YYYY-MM-DD'))\n"
        self.assertEqual(
            self.run_ak(source_dotted_only), "2026-12-27\n"
        )

    def test_unknown_root_and_deferred_imports_raise_catchable_module_not_found(
        self,
    ) -> None:
        names = [
            "stdlib",
            "stdlib.fayl",
            "stdlib.fayl.extra",
            "stdlib.http",
            "stdlib.http.client",
            "stdlib.math",
            "stdlib.time",
            "stdlib.unknown",
            "stdlib.json.read",
            "stdlib.json.write",
            "stdlib.xisaab.extra",
            "stdlib.waqti.extra",
            "stdlib.json.extra",
        ]
        for name in names:
            with self.subTest(name=name):
                source = f"soo_geli {name}\n"
                error = self.assert_ak_error(
                    source,
                    AkuuRuntimeError,
                    python_type="ModuleNotFoundError",
                )
                self.assertNotIsInstance(error, SecurityError)
                self.assertEqual(error.code, "AKU0100")
                self.assertTrue(error.hint)
        caught_source = (
            "isku_day:\n"
            "    soo_geli stdlib.fayl\n"
            "haddii_qalad_dhaco ModuleNotFoundError as e:\n"
            "    daabac('caught', e.args[0])\n"
        )
        self.assertIn("caught Module-ka 'stdlib.fayl'", self.run_ak(caught_source))
        caught_root = (
            "isku_day:\n"
            "    soo_geli stdlib\n"
            "haddii_qalad_dhaco ModuleNotFoundError:\n"
            "    daabac('caught root')\n"
        )
        self.assertEqual(self.run_ak(caught_root), "caught root\n")

    def test_stdlib_exports_are_exact_and_contain_no_host_objects(self) -> None:
        expected = {
            "xisaab": {
                "PI",
                "E",
                "TAU",
                "sqrt",
                "floor",
                "ceil",
                "log",
                "log10",
                "log2",
                "exp",
                "sin",
                "cos",
                "tan",
                "asin",
                "acos",
                "atan",
                "atan2",
                "degrees",
                "radians",
                "isfinite",
                "isnan",
                "isinf",
                "isclose",
                "trunc",
                "gcd",
                "lcm",
                "hypot",
                "factorial",
                "comb",
                "perm",
                "fsum",
            },
            "waqti": {"now", "now_utc", "format", "add", "diff"},
            "json": {"parse", "stringify"},
        }
        interpreter = Interpreter()
        for module_name, names in expected.items():
            with self.subTest(module=module_name):
                module = build_stdlib_module(interpreter, f"stdlib.{module_name}")
                self.assertIsNotNone(module)
                assert module is not None
                self.assertEqual(set(module.exports), names)
                for name, value in module.exports.items():
                    self.assertNotIsInstance(value, types.ModuleType)
                    self.assertNotIsInstance(value, types.FunctionType)
                    if module_name == "xisaab" and name in {"PI", "E", "TAU"}:
                        self.assertIs(type(value), float)
                    else:
                        self.assertIsInstance(value, BuiltinFunction)
        self.assertEqual(
            APPROVED_STDLIB_MODULES,
            frozenset({"stdlib.xisaab", "stdlib.waqti", "stdlib.json"}),
        )
        for unsupported in (
            "stdlib",
            "stdlib.fayl",
            "stdlib.http",
            "stdlib.math",
            "stdlib.xisaab.extra",
        ):
            self.assertIsNone(
                build_stdlib_module(interpreter, unsupported), unsupported
            )

    def test_stdlib_module_namespace_mutation_is_uncatchable(self) -> None:
        cases = [
            (
                "soo_geli stdlib.xisaab as x\n",
                "x.PI = 3\n",
                "x.PI = 3",
            ),
            (
                "soo_geli stdlib.xisaab as x\n",
                "del x.sqrt\n",
                "del x.sqrt",
            ),
            (
                "soo_geli stdlib.waqti as w\n",
                "w.now = 1\n",
                "w.now = 1",
            ),
            (
                "soo_geli stdlib.waqti as w\n",
                "del w.now_utc\n",
                "del w.now_utc",
            ),
            (
                "soo_geli stdlib.json as j\n",
                "j.parse = 1\n",
                "j.parse = 1",
            ),
            (
                "soo_geli stdlib.json as j\n",
                "del j.stringify\n",
                "del j.stringify",
            ),
            (
                "soo_geli stdlib.json\n",
                "stdlib.json.parse = 1\n",
                "stdlib.json.parse = 1",
            ),
        ]
        for imports, mutation, expression in cases:
            with self.subTest(expression=expression):
                source = (
                    imports
                    + "isku_day:\n"
                    + f"    {mutation}"
                    + "haddii_qalad_dhaco ValueError:\n"
                    + "    daabac('must not catch')\n"
                )
                error = self.assert_ak_error(
                    source,
                    UnsupportedFeatureError,
                    contains=("attribute assignment/deletion", expression),
                )
                self.assertEqual(error.code, "AKU0003")
                self.assertEqual(error.feature, "attribute assignment/deletion")

    def test_stdlib_missing_exports_and_host_attributes_are_unavailable(self) -> None:
        for expression in (
            "j.read",
            "j.write",
            "j.loads",
            "j.dumps",
            "j.json",
            "w.sleep",
            "w.datetime",
            "x.math",
            "x.abs",
            "x.round",
        ):
            with self.subTest(expression=expression):
                module_alias = expression[0]
                imports = {
                    "j": "soo_geli stdlib.json as j\n",
                    "w": "soo_geli stdlib.waqti as w\n",
                    "x": "soo_geli stdlib.xisaab as x\n",
                }[module_alias]
                self.assert_ak_error(
                    imports + f"daabac({expression})\n",
                    AkuuRuntimeError,
                    python_type="AttributeError",
                )

    def test_reserved_stdlib_namespace_beats_local_files_and_never_falls_back(
        self,
    ) -> None:
        self.write_ak("stdlib.ak", "this is not valid @@@\n")
        self.write_ak("stdlib/xisaab.ak", "raise_error = 1 / 0\n")
        self.write_ak("stdlib/fayl.ak", "daabac('LOCAL FAYL')\n")
        self.write_ak("stdlib/http.ak", "daabac('LOCAL HTTP')\n")
        self.write_ak("xisaab.ak", "LOCAL = 99\n")
        module_root = self.tempdir
        source = (
            "soo_geli stdlib.xisaab as xs\n"
            "soo_geli xisaab\n"
            "daabac(xs.sqrt(16), xisaab.LOCAL)\n"
        )
        self.assertEqual(
            self.run_ak(source, module_root=module_root), "4.0 99\n"
        )
        for name in ("stdlib", "stdlib.fayl", "stdlib.http"):
            with self.subTest(name=name):
                self.assert_ak_error(
                    f"soo_geli {name}\n",
                    AkuuRuntimeError,
                    python_type="ModuleNotFoundError",
                    module_root=module_root,
                )

    def test_interpreter_reset_rebuilds_stdlib_namespaces_and_keeps_policy(
        self,
    ) -> None:
        policy = StdlibPolicy(json=JsonPolicy(max_depth=4))
        interpreter, stdout = self.make_interpreter(stdlib_policy=policy)
        with mock.patch(
            "akuupy.interpreter.build_stdlib_module",
            wraps=build_stdlib_module,
        ) as builder:
            interpreter.run(
                "soo_geli stdlib.json as j\ndaabac(j.parse('1'))\n"
            )
            self.assertEqual(stdout.getvalue(), "1\n")
            self.assertEqual(builder.call_count, 1)
            self.assertEqual(interpreter._stdlib_modules.keys(), {"stdlib.json"})
            interpreter.run(
                "soo_geli stdlib.json as j\ndaabac(j.parse('2'))\n"
            )
            self.assertEqual(stdout.getvalue(), "1\n2\n")
            self.assertEqual(builder.call_count, 2)
            self.assertEqual(interpreter._stdlib_modules.keys(), {"stdlib.json"})
        self.assertIs(interpreter.stdlib_policy, policy)
        self.assertEqual(interpreter.stdlib_policy.json.max_depth, 4)

    def test_no_file_policy_or_deferred_python_modules_exist(self) -> None:
        self.assertFalse(hasattr(akuupy, "FilePolicy"))
        self.assertFalse(hasattr(policy_impl, "FilePolicy"))
        stdlib_dir = ROOT / "akuupy" / "_stdlib"
        for name in ("fayl.py", "http.py", "_paths.py", "_io.py"):
            self.assertFalse((stdlib_dir / name).exists(), name)
        for flag in (
            "--file-root",
            "--allow-file",
            "--allow-network",
            "--json-max-chars",
            "--clock",
        ):
            self.assertNotIn(flag, MAIN.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# stdlib.xisaab
# ---------------------------------------------------------------------------

_MATH_CONVERTING_UNARY = [
    "sqrt",
    "log",
    "log10",
    "log2",
    "exp",
    "sin",
    "cos",
    "tan",
    "asin",
    "acos",
    "atan",
    "degrees",
    "radians",
]


class V05XisaabTests(V05TestCase):
    def test_constants_values_and_read_only(self) -> None:
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.xisaab as x\n"
                "daabac(x.PI, x.E, x.TAU)\n"
            ),
            f"{math.pi} {math.e} {math.tau}\n",
        )
        for assignment in ("x.PI = 0\n", "del x.E\n"):
            with self.subTest(assignment=assignment):
                self.assert_ak_error(
                    "soo_geli stdlib.xisaab as x\n" + assignment,
                    UnsupportedFeatureError,
                    contains=("attribute assignment/deletion",),
                )

    def test_success_table_known_values(self) -> None:
        calls = [
            ("sqrt(0)", 0.0),
            ("sqrt(16)", 4.0),
            ("sqrt(2)", math.sqrt(2)),
            ("sqrt(0.25)", 0.5),
            ("floor(3.7)", 3),
            ("floor(-3.2)", -4),
            ("ceil(3.2)", 4),
            ("ceil(-3.7)", -3),
            ("floor(5)", 5),
            ("ceil(-5)", -5),
            ("log(1)", 0.0),
            ("log(2)", math.log(2)),
            ("log10(1000)", 3.0),
            ("log2(8)", 3.0),
            ("exp(0)", 1.0),
            ("exp(1)", math.exp(1)),
            ("exp(-1000)", 0.0),
            ("sin(0)", 0.0),
            ("sin(PI / 2)".replace("PI", "x.PI"), math.sin(math.pi / 2)),
            ("cos(0)", 1.0),
            ("tan(0)", 0.0),
            ("asin(0)", 0.0),
            ("asin(1)", math.asin(1.0)),
            ("acos(1)", 0.0),
            ("acos(-1)", math.acos(-1.0)),
            ("atan(0)", 0.0),
            ("atan(1)", math.atan(1.0)),
            ("atan2(1, 1)", math.atan2(1.0, 1.0)),
            ("atan2(0.0, -0.0)", math.atan2(0.0, -0.0)),
            ("atan2(-1, -1)", math.atan2(-1.0, -1.0)),
            ("atan2(1, 0)", math.atan2(1.0, 0.0)),
            ("degrees(x.PI)", 180.0),
            ("degrees(0)", 0.0),
            ("radians(180)", math.radians(180.0)),
            ("radians(0)", 0.0),
        ]
        source = "soo_geli stdlib.xisaab as x\n" + "".join(
            f"daabac(x.{call})\n" for call, _ in calls
        )
        lines = self.run_ak(source).splitlines()
        self.assertEqual(len(lines), len(calls))
        for (call, expected), line in zip(calls, lines):
            with self.subTest(call=call):
                if type(expected) is int:
                    self.assertEqual(line, str(expected))
                else:
                    self.assertEqual(float(line), expected)

    def test_predicates_known_values_and_int_classification(self) -> None:
        source = (
            "soo_geli stdlib.xisaab as x\n"
            "nan = float('nan')\n"
            "inf = float('inf')\n"
            "big = 10 ** 400\n"
            "daabac(x.isfinite(0), x.isfinite(-5), x.isfinite(big), "
            "x.isfinite(1.5), x.isfinite(inf), x.isfinite(-inf), x.isfinite(nan))\n"
            "daabac(x.isnan(0), x.isnan(big), x.isnan(1.5), x.isnan(inf), x.isnan(nan))\n"
            "daabac(x.isinf(0), x.isinf(big), x.isinf(1.5), x.isinf(inf), x.isinf(-inf), x.isinf(nan))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "True True True True False False False\n"
            "False False False False True\n"
            "False False False True True False\n",
        )

    def test_domain_errors_map_to_catchable_value_error(self) -> None:
        cases = [
            "sqrt(-1)",
            "sqrt(-0.5)",
            "sqrt(float('-inf'))",
            "log(0)",
            "log(-1)",
            "log(-0.0)",
            "log(float('-inf'))",
            "log10(0)",
            "log10(-1)",
            "log2(0)",
            "log2(-1)",
            "asin(2)",
            "asin(-1.01)",
            "asin(float('inf'))",
            "asin(float('-inf'))",
            "acos(2)",
            "acos(-2)",
            "acos(float('inf'))",
            "sin(float('inf'))",
            "sin(float('-inf'))",
            "cos(float('inf'))",
            "cos(float('-inf'))",
            "tan(float('inf'))",
            "tan(float('-inf'))",
            "floor(float('nan'))",
            "ceil(float('nan'))",
        ]
        for expression in cases:
            with self.subTest(expression=expression):
                error = self.assert_ak_error(
                    "soo_geli stdlib.xisaab as x\n"
                    f"daabac(x.{expression})\n",
                    AkuuRuntimeError,
                    python_type="ValueError",
                    contains=(".", "():"),
                )
                self.assertNotIn("Traceback", error.message)
                self.assertNotIn("math domain", error.message)
                caught = (
                    "soo_geli stdlib.xisaab as x\n"
                    "isku_day:\n"
                    f"    x.{expression}\n"
                    "haddii_qalad_dhaco ValueError as e:\n"
                    "    daabac('caught')\n"
                )
                self.assertEqual(self.run_ak(caught), "caught\n")

    def test_overflow_errors_and_int_to_float_uniform_conversion(self) -> None:
        cases = [
            "exp(1000)",
            "exp(1e308)",
            "degrees(1e308)",
            "degrees(-1e308)",
            "floor(float('inf'))",
            "ceil(float('inf'))",
            "floor(float('-inf'))",
            "ceil(float('-inf'))",
        ]
        for name in _MATH_CONVERTING_UNARY:
            cases.append(f"{name}(10 ** 400)")
        cases.extend(["atan2(10 ** 400, 1)", "atan2(1, 10 ** 400)"])
        for expression in cases:
            with self.subTest(expression=expression):
                error = self.assert_ak_error(
                    "soo_geli stdlib.xisaab as x\n"
                    f"daabac(x.{expression})\n",
                    AkuuRuntimeError,
                    python_type="OverflowError",
                )
                self.assertNotIn("Traceback", error.message)
                self.assertIn("(", error.message)

    def test_floor_and_ceil_preserve_large_int_without_float_conversion(self) -> None:
        source = (
            "soo_geli stdlib.xisaab as x\n"
            "big = 10 ** 400\n"
            "daabac(x.floor(big) == big, x.ceil(big) == big)\n"
            "daabac(x.floor(-big) == -big, x.ceil(-big) == -big)\n"
        )
        self.assertEqual(
            self.run_ak(source), "True True\nTrue True\n"
        )
        # `10 ** 400` cannot be converted to float, but floor preserves it.
        self.assert_stdlib_error(
            "xisaab",
            "sqrt",
            (10**400,),
            AkuuRuntimeError,
            python_type="OverflowError",
        )

    def test_floor_and_ceil_result_bit_limit_is_uncatchable_limit(self) -> None:
        limits = ExecutionLimits(max_integer_bits=64)
        for name in ("floor", "ceil"):
            with self.subTest(name=name):
                source = (
                    "soo_geli stdlib.xisaab as x\n"
                    "isku_day:\n"
                    f"    daabac(x.{name}(1e308))\n"
                    "haddii_qalad_dhaco ExecutionLimitError:\n"
                    "    daabac('must not catch')\n"
                )
                error = self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    limits=limits,
                    contains=("bits",),
                )
                self.assertEqual(error.code, "AKU0005")
        # A huge int input is checked directly by _check_int_size too.
        interpreter, _ = self.make_interpreter(
            limits=ExecutionLimits(max_integer_bits=64)
        )
        module = build_stdlib_module(interpreter, "stdlib.xisaab")
        assert module is not None
        with self.assertRaises(ExecutionLimitError):
            interpreter._invoke(
                module.exports["floor"], [10**100], {}
            )

    def test_rejected_types_including_bool_for_every_function(self) -> None:
        bad_values = ["True", "False", "'x'", "[1]", "{'a': 1}", "None"]
        for name in _MATH_CONVERTING_UNARY + ["floor", "ceil", "isfinite", "isnan", "isinf"]:
            for bad in bad_values:
                with self.subTest(name=name, bad=bad):
                    self.assert_ak_error(
                        "soo_geli stdlib.xisaab as x\n"
                        f"daabac(x.{name}({bad}))\n",
                        AkuuRuntimeError,
                        python_type="TypeError",
                    )
        for bad in bad_values:
            for position in (0, 1):
                args = ["1", "1"]
                args[position] = bad
                with self.subTest(name="atan2", args=args):
                    self.assert_ak_error(
                        "soo_geli stdlib.xisaab as x\n"
                        f"daabac(x.atan2({args[0]}, {args[1]}))\n",
                        AkuuRuntimeError,
                        python_type="TypeError",
                    )

    def test_wrong_arity_and_keywords_are_type_errors(self) -> None:
        one_arg_names = _MATH_CONVERTING_UNARY + [
            "floor",
            "ceil",
            "isfinite",
            "isnan",
            "isinf",
        ]
        cases: list[str] = []
        for name in one_arg_names:
            cases.extend(
                [
                    f"x.{name}()",
                    f"x.{name}(1, 2)",
                    f"x.{name}(value=1)",
                    f"x.{name}(1, extra=2)",
                ]
            )
        cases.extend(
            [
                "x.atan2()",
                "x.atan2(1)",
                "x.atan2(1, 2, 3)",
                "x.atan2(y=1, x=2)",
                "x.atan2(1, 2, extra=3)",
            ]
        )
        for expression in cases:
            with self.subTest(expression=expression):
                self.assert_ak_error(
                    "soo_geli stdlib.xisaab as x\n"
                    f"daabac({expression})\n",
                    AkuuRuntimeError,
                    python_type="TypeError",
                )

    def test_nan_and_infinity_table(self) -> None:
        source = (
            "soo_geli stdlib.xisaab as x\n"
            "nan = float('nan')\n"
            "inf = float('inf')\n"
            "ninf = float('-inf')\n"
            "daabac(x.isnan(x.sqrt(nan)), x.isinf(x.sqrt(inf)), x.sqrt(inf) > 0)\n"
            "daabac(x.isnan(x.log(nan)), x.isinf(x.log(inf)), x.log(inf) > 0)\n"
            "daabac(x.isnan(x.log10(nan)), x.isnan(x.log2(nan)))\n"
            "daabac(x.isnan(x.exp(nan)), x.isinf(x.exp(inf)), x.exp(ninf) == 0.0)\n"
            "daabac(x.isnan(x.sin(nan)), x.isnan(x.cos(nan)), x.isnan(x.tan(nan)))\n"
            "daabac(x.isnan(x.asin(nan)), x.isnan(x.acos(nan)), x.isnan(x.atan(nan)))\n"
            "daabac(x.isnan(x.atan2(nan, 1)), x.isnan(x.atan2(1, nan)))\n"
            "daabac(x.isinf(x.atan(inf)), x.atan(inf) > 0, x.atan(ninf) < 0)\n"
            "daabac(x.isnan(x.degrees(nan)), x.isinf(x.degrees(inf)), "
            "x.degrees(inf) > 0, x.degrees(ninf) < 0)\n"
            "daabac(x.isnan(x.radians(nan)), x.isinf(x.radians(inf)), "
            "x.radians(ninf) < 0)\n"
            "daabac(x.sqrt(-0.0) == 0.0, x.atan2(inf, inf) > 0, x.atan2(ninf, inf) < 0)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "True True True\n"
            "True True True\n"
            "True True\n"
            "True True True\n"
            "True True True\n"
            "True True True\n"
            "True True\n"
            "False True True\n"
            "True True True True\n"
            "True True True\n"
            "True True True\n",
        )

    def test_local_xisaab_module_is_unaffected(self) -> None:
        self.write_ak("xisaab.ak", "X = 77\n")
        source_path = self.write_ak(
            "main.ak",
            "soo_geli xisaab\n"
            "soo_geli stdlib.xisaab as x\n"
            "daabac(xisaab.X, x.sqrt(81))\n",
        )
        stdout = io.StringIO()
        run_file(source_path, stdout=stdout, module_root=self.tempdir)
        self.assertEqual(stdout.getvalue(), "77 9.0\n")

    def test_xisaab_stdlib_errors_never_use_security_error(self) -> None:
        for expression in (
            "x.sqrt(-1)",
            "x.floor(True)",
            "x.log(10 ** 400)",
        ):
            with self.subTest(expression=expression):
                with self.assertRaises(AkuuRuntimeError):
                    self.run_ak(
                        "soo_geli stdlib.xisaab as x\n"
                        f"daabac({expression})\n"
                    )


# ---------------------------------------------------------------------------
# stdlib.waqti
# ---------------------------------------------------------------------------


class V05WaqtiTests(V05TestCase):
    def test_now_and_now_utc_use_same_clock_read_and_truncate(self) -> None:
        fixed = datetime(
            2026, 12, 27, 12, 0, 0, 999999, tzinfo=timezone(timedelta(hours=3))
        )
        calls = 0

        def clock() -> datetime:
            nonlocal calls
            calls += 1
            return fixed

        policy = StdlibPolicy(clock=clock)
        output = self.run_ak(
            "soo_geli stdlib.waqti as w\n"
            "hadda = w.now()\n"
            "utc = w.now_utc()\n"
            "daabac(hadda)\n"
            "daabac(utc)\n",
            stdlib_policy=policy,
        )
        lines = output.splitlines()
        self.assertEqual(len(lines), 2)
        expected_now = _iso_from_datetime(fixed.astimezone())
        expected_utc = "2026-12-27T09:00:00+00:00"
        self.assertEqual(lines[0], expected_now)
        self.assertEqual(lines[1], expected_utc)
        self.assertNotIn(".999999", lines[0])
        self.assertNotIn(".999999", lines[1])
        self.assertNotIn("Z", lines[1])
        first = datetime.fromisoformat(lines[0])
        second = datetime.fromisoformat(lines[1])
        self.assertEqual(first, second)
        self.assertEqual(first.microsecond, 0)
        self.assertEqual(calls, 2)

    def test_now_local_conversion_boundary_host_change_and_no_cache(self) -> None:
        fixed = datetime(
            2026, 12, 27, 12, 0, 0, 999999, tzinfo=timezone(timedelta(hours=3))
        )
        calls = 0

        def clock() -> datetime:
            nonlocal calls
            calls += 1
            return fixed

        zone_a = timezone(timedelta(hours=2))
        zone_b = timezone(timedelta(hours=-5))
        conversions = [
            fixed.astimezone(zone_a),
            fixed.astimezone(zone_b),
        ]
        with mock.patch(
            "akuupy._stdlib.waqti._local_astimezone",
            side_effect=conversions,
        ) as convert:
            output = self.run_ak(
                "soo_geli stdlib.waqti as w\n"
                "daabac(w.now())\n"
                "daabac(w.now_utc())\n"
                "daabac(w.now())\n",
                stdlib_policy=StdlibPolicy(clock=clock),
            )
        self.assertEqual(
            output,
            "2026-12-27T11:00:00+02:00\n"
            "2026-12-27T09:00:00+00:00\n"
            "2026-12-27T04:00:00-05:00\n",
        )
        self.assertEqual(convert.call_count, 2)
        self.assertEqual(calls, 3)
        truncated = fixed.replace(microsecond=0)
        self.assertEqual(datetime.fromisoformat(output.splitlines()[0]), truncated)
        self.assertEqual(datetime.fromisoformat(output.splitlines()[1]), truncated)
        self.assertEqual(datetime.fromisoformat(output.splitlines()[2]), truncated)
        # A host configured to UTC gets +00:00 from the same +03:00 clock.
        with mock.patch(
            "akuupy._stdlib.waqti._local_astimezone",
            side_effect=lambda value: value.astimezone(timezone.utc),
        ):
            output_utc_host = self.run_ak(
                "soo_geli stdlib.waqti as w\ndaabac(w.now())\n",
                stdlib_policy=StdlibPolicy(clock=clock),
            )
        self.assertEqual(output_utc_host, "2026-12-27T09:00:00+00:00\n")

    def test_clock_contract_violations_are_catchable_and_sanitized(self) -> None:
        cases = [
            (lambda: 123, "TypeError"),
            (lambda: "2026-01-01", "TypeError"),
            (lambda: datetime(2026, 1, 1, 12, 0, 0), "ValueError"),
        ]
        for clock, python_type in cases:
            for function in ("now", "now_utc"):
                with self.subTest(function=function, python_type=python_type):
                    policy = StdlibPolicy(clock=clock)
                    self.assert_ak_error(
                        f"soo_geli stdlib.waqti as w\ndaabac(w.{function}())\n",
                        AkuuRuntimeError,
                        python_type=python_type,
                        contains=("waqti.", "saacadda"),
                        stdlib_policy=policy,
                    )
        secret = "SUPER-SECRET-HOST-MESSAGE-42"

        def broken() -> datetime:
            raise RuntimeError(secret)

        for function in ("now", "now_utc"):
            with self.subTest(function=function):
                error = self.assert_ak_error(
                    f"soo_geli stdlib.waqti as w\ndaabac(w.{function}())\n",
                    AkuuRuntimeError,
                    python_type="RuntimeError",
                    stdlib_policy=StdlibPolicy(clock=broken),
                )
                self.assertIn("waqti.", error.message)
                self.assertNotIn(secret, error.message)
                self.assertNotIn("Traceback", error.message)
        caught = (
            "soo_geli stdlib.waqti as w\n"
            "isku_day:\n"
            "    daabac(w.now())\n"
            "haddii_qalad_dhaco RuntimeError as e:\n"
            "    daabac('caught runtime', 'secret' in e.args[0])\n"
        )
        self.assertEqual(
            self.run_ak(caught, stdlib_policy=StdlibPolicy(clock=broken)),
            "caught runtime False\n",
        )
        caught_type = (
            "soo_geli stdlib.waqti as w\n"
            "isku_day:\n"
            "    daabac(w.now())\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('caught type')\n"
        )
        self.assertEqual(
            self.run_ak(
                caught_type, stdlib_policy=StdlibPolicy(clock=lambda: 5)
            ),
            "caught type\n",
        )

    def test_clock_reads_are_independent_between_calls(self) -> None:
        values = [
            datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 0, 0, 1, 500000, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 0, 0, 2, tzinfo=timezone.utc),
        ]
        index = 0

        def clock() -> datetime:
            nonlocal index
            value = values[index]
            index += 1
            return value

        output = self.run_ak(
            "soo_geli stdlib.waqti as w\n"
            "daabac(w.now_utc())\n"
            "daabac(w.now_utc())\n"
            "daabac(w.now())\n",
            stdlib_policy=StdlibPolicy(clock=clock),
        )
        expected_now = _iso_from_datetime(values[2].astimezone())
        self.assertEqual(
            output,
            "2026-01-01T00:00:00+00:00\n"
            "2026-01-01T00:00:01+00:00\n"
            f"{expected_now}\n",
        )
        self.assertEqual(index, 3)

    def test_default_clock_returns_aware_second_precision_strings(self) -> None:
        output = self.run_ak(
            "soo_geli stdlib.waqti as w\n"
            "daabac(w.now())\n"
            "daabac(w.now_utc())\n"
        )
        local_text, utc_text = output.splitlines()
        self.assertRegex(
            local_text, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$"
        )
        self.assertRegex(
            utc_text, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00$"
        )
        self.assertIsNotNone(datetime.fromisoformat(local_text).utcoffset())
        self.assertIsNotNone(datetime.fromisoformat(utc_text).utcoffset())
        self.assertNotIn("Z", utc_text)
        self.assertIs(type(self.stdlib_call("waqti", "now_utc")), str)
        self.assertIs(type(self.stdlib_call("waqti", "now")), str)

    def test_format_tokens_literals_and_case_sensitivity(self) -> None:
        cases = [
            (
                "2026-03-05T07:08:09+03:30",
                "YYYY MM DD HH mm SS OFFSET",
                "2026 03 05 07 08 09 +03:30",
            ),
            (
                "2026-03-05T07:08:09-05:30",
                "YYYY-MM-DDTHH:mm:SSOFFSET",
                "2026-03-05T07:08:09-05:30",
            ),
            (
                "2026-03-05",
                "YYYY-MM-DD HH:mm:SS OFFSET",
                "2026-03-05 00:00:00 +00:00",
            ),
            (
                "2026-03-05T07:08",
                "YYYY-MM-DD HH:mm:SS OFFSET",
                "2026-03-05 07:08:00 +00:00",
            ),
            (
                "2026-03-05T07:08:09Z",
                "HH:mm:SS OFFSET",
                "07:08:09 +00:00",
            ),
            (
                "2026-03-05T07:08:09-00:00",
                "OFFSET HH",
                "+00:00 07",
            ),
            (
                "2026-03-05T07:08:09+00:00",
                "OFFSET",
                "+00:00",
            ),
            (
                "2026-03-05",
                "yy YY SSS OFFSE OFFSETX XOFFSET YYYYY",
                "yy YY 00S OFFSE +00:00X X+00:00 2026Y",
            ),
            (
                "2026-03-05",
                "MM|mm|M|m",
                "03|00|M|m",
            ),
            ("2026-03-05", "", ""),
        ]
        for value, pattern, expected in cases:
            with self.subTest(pattern=pattern):
                self.assertEqual(
                    self.stdlib_call("waqti", "format", value, pattern),
                    expected,
                )

    def test_format_backslash_escape_grammar(self) -> None:
        cases = [
            (r"\YYYY", "YYYY"),
            (r"X\MM", "XMM"),
            (r"\\", "\\"),
            (r"\\YYYY", "\\2026"),
            (r"\a", "a"),
            (r"\OFFSET", "OFFSET"),
            (r"MM\mm", "12mm"),
            (r"\YMM", "Y12"),
            (r"\\\YYYY", r"\YYYY"),
            (r"\😀-YYYY", "😀-2026"),
        ]
        for pattern, expected in cases:
            with self.subTest(pattern=pattern):
                self.assertEqual(
                    self.stdlib_call(
                        "waqti", "format", "2026-12-27", pattern
                    ),
                    expected,
                )
        for trailing in ("\\", "YYYY\\", "X\\\\\\", "MM\\"):
            with self.subTest(trailing=trailing):
                self.assert_stdlib_error(
                    "waqti",
                    "format",
                    ("2026-12-27", trailing),
                    AkuuRuntimeError,
                    python_type="ValueError",
                    contains=("waqti.format", "backslash"),
                )
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.waqti as w\n"
                "daabac(w.format('2026-12-27', '\\\\YYYY'))\n"
            ),
            "YYYY\n",
        )

    def test_parse_iso_grammar_accepts_strict_forms(self) -> None:
        valid = [
            "2026-12-27",
            "2026-12-27T12:34",
            "2026-12-27T12:34:56",
            "2026-12-27T12:34Z",
            "2026-12-27T12:34:56Z",
            "2026-12-27T12:34:56+03:00",
            "2026-12-27T12:34:56-05:30",
            "2026-12-27T12:34:56+23:59",
            "2026-12-27T12:34:56-23:59",
            "2026-12-27T12:34:56-00:00",
            "2026-12-27T12:34:56+00:00",
            "2024-02-29",
            "2024-02-29T23:59:59Z",
            "2000-02-29T00:00:00Z",
            "0001-01-01",
            "0001-01-01T00:00:00+00:00",
            "9999-12-31T23:59:59+00:00",
        ]
        for value in valid:
            with self.subTest(value=value):
                result = self.stdlib_call(
                    "waqti", "add", value, kwargs={}
                )
                self.assertIs(type(result), str)
                self.assertIn("T", result)
                self.assertNotIn("Z", result)
                self.assertEqual(
                    self.stdlib_call(
                        "waqti", "diff", value, value
                    ),
                    0,
                )

    def test_parse_iso_grammar_rejects_invalid_forms(self) -> None:
        invalid = [
            "",
            " ",
            "2026-12-27 ",
            " 2026-12-27",
            "2026-12-27\n",
            "2026-12-27 12:00:00",
            "2026-12-27t12:00:00",
            "2026-12-27T12:00:00z",
            "2026-12-27T12:00:00.5",
            "2026-12-27T12:00:00.000",
            "2026-12-27T12:00:60",
            "2026-12-27T24:00:00",
            "2026-12-27T12:60:00",
            "2026-12-27T12",
            "2026-12-27T12:",
            "2026-12-27T12:0",
            "2026-12-27T1:00",
            "2026-12-27Z",
            "2026-12-27+00:00",
            "2026-00-27",
            "2026-13-01",
            "2026-12-00",
            "2026-12-32",
            "2026-02-29",
            "2023-02-29",
            "1900-02-29",
            "2100-02-29T00:00:00Z",
            "0000-01-01",
            "10000-01-01",
            "2026-12-27T12:00:00+24:00",
            "2026-12-27T12:00:00+12:60",
            "2026-12-27T12:00:00+03",
            "2026-12-27T12:00:00+0300",
            "2026-12-27T12:00:00+3:00",
            "2026-12-27T12:00:00 +03:00",
            "2026/12/27",
            "27-12-2026",
            "2026-12-27T12:00:00+03:00x",
            "2026-12-27T12:00:00ZZ",
            "2026-12-27T12:00:00--00:00",
        ]
        for value in invalid:
            with self.subTest(value=value):
                self.assert_stdlib_error(
                    "waqti",
                    "format",
                    (value, "YYYY"),
                    AkuuRuntimeError,
                    python_type="ValueError",
                    contains=("waqti",),
                )

    def test_time_input_and_pattern_caps_are_uncatchable_limits(self) -> None:
        value_64 = "2" * 64
        value_65 = "2" * 65
        self.assert_stdlib_error(
            "waqti",
            "format",
            (value_64, "YYYY"),
            AkuuRuntimeError,
            python_type="ValueError",
        )
        for function, args, kwargs in [
            ("format", (value_65, "YYYY"), None),
            ("add", (value_65,), {"days": 1}),
            ("diff", ("2026-01-01", value_65), None),
            ("diff", (value_65, "2026-01-01"), None),
        ]:
            with self.subTest(function=function, args=args):
                self.assert_stdlib_error(
                    "waqti",
                    function,
                    args,
                    ExecutionLimitError,
                    kwargs=kwargs,
                    contains=("64",),
                )
        pattern_256 = "a" * 256
        pattern_257 = "a" * 257
        self.assertEqual(
            self.stdlib_call("waqti", "format", "2026-12-27", pattern_256),
            pattern_256,
        )
        self.assert_stdlib_error(
            "waqti",
            "format",
            ("2026-12-27", pattern_257),
            ExecutionLimitError,
            contains=("256",),
        )
        # Cap is checked before parsing an otherwise invalid overlong value.
        self.assert_stdlib_error(
            "waqti",
            "format",
            ("!" * 65, "YYYY"),
            ExecutionLimitError,
        )
        # Execution limits are uncatchable from .ak code.
        uncatchable = (
            "soo_geli stdlib.waqti as w\n"
            "isku_day:\n"
            f"    daabac(w.format({value_65!r}, 'YYYY'))\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n"
        )
        error = self.assert_ak_error(
            uncatchable, ExecutionLimitError, contains=("64",)
        )
        self.assertEqual(error.code, "AKU0005")
        uncatchable_pattern = (
            "soo_geli stdlib.waqti as w\n"
            "isku_day:\n"
            f"    daabac(w.format('2026-12-27', {pattern_257!r}))\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n"
        )
        self.assert_ak_error(
            uncatchable_pattern, ExecutionLimitError, contains=("256",)
        )

    def test_format_result_respects_sequence_length_limit(self) -> None:
        limits = ExecutionLimits(max_sequence_length=10)
        self.assertEqual(
            self.stdlib_call(
                "waqti",
                "format",
                "2026-12-27",
                "YYYY-MM-DD",
                limits=limits,
            ),
            "2026-12-27",
        )
        self.assert_stdlib_error(
            "waqti",
            "format",
            ("2026-12-27", "YYYY-MM-DD "),
            ExecutionLimitError,
            limits=limits,
            contains=("10",),
        )
        self.assert_stdlib_error(
            "waqti",
            "format",
            ("2026-12-27", "OFFSETYYYY "),
            ExecutionLimitError,
            limits=limits,
            contains=("10",),
        )

    def test_add_values_normalization_and_offset_preservation(self) -> None:
        cases = [
            (("2026-12-27",), {"days": 1}, "2026-12-28T00:00:00+00:00"),
            (("2026-12-27",), {}, "2026-12-27T00:00:00+00:00"),
            (("2026-12-27T01:02",), {"seconds": 3}, "2026-12-27T01:02:03+00:00"),
            (
                ("2026-12-27T01:02:03",),
                {"days": 1, "hours": 1, "minutes": 1, "seconds": 1},
                "2026-12-28T02:03:04+00:00",
            ),
            (
                ("2026-12-27T01:02:03",),
                {"days": -1, "hours": -2, "minutes": -3, "seconds": -4},
                "2026-12-25T22:58:59+00:00",
            ),
            (
                ("2026-12-27T01:02:03+03:00",),
                {"days": 1},
                "2026-12-28T01:02:03+03:00",
            ),
            (
                ("2026-12-27T01:02:03-05:30",),
                {"minutes": -90},
                "2026-12-26T23:32:03-05:30",
            ),
            (
                ("2026-12-27T01:02:03Z",),
                {"seconds": 0},
                "2026-12-27T01:02:03+00:00",
            ),
            (
                ("2026-12-27T01:02:03-00:00",),
                {"seconds": 0},
                "2026-12-27T01:02:03+00:00",
            ),
            (
                ("2024-02-28T23:59:59+00:00",),
                {"seconds": 1},
                "2024-02-29T00:00:00+00:00",
            ),
            (
                ("2024-02-29T00:00:00+00:00",),
                {"days": 1},
                "2024-03-01T00:00:00+00:00",
            ),
            (
                ("2023-02-28",),
                {"days": 1},
                "2023-03-01T00:00:00+00:00",
            ),
            (
                ("0001-01-01",),
                {"days": 1},
                "0001-01-02T00:00:00+00:00",
            ),
            (
                ("0001-01-01T00:00:00+00:00",),
                {},
                "0001-01-01T00:00:00+00:00",
            ),
            (
                ("9999-12-31T23:59:59+00:00",),
                {},
                "9999-12-31T23:59:59+00:00",
            ),
            (
                ("9999-12-31T23:59:59+00:00",),
                {"seconds": -1},
                "9999-12-31T23:59:58+00:00",
            ),
            (
                ("2026-12-27T12:00:00+05:45",),
                {"seconds": 60},
                "2026-12-27T12:01:00+05:45",
            ),
        ]
        for args, kwargs, expected in cases:
            with self.subTest(args=args, kwargs=kwargs):
                self.assertEqual(
                    self.stdlib_call("waqti", "add", *args, kwargs=kwargs),
                    expected,
                )
        self.assertEqual(
            self.stdlib_call(
                "waqti", "add", kwargs={"value": "2026-12-27", "days": 1}
            ),
            "2026-12-28T00:00:00+00:00",
        )

    def test_add_overflow_and_duration_boundaries(self) -> None:
        overflow_cases = [
            (("9999-12-31T23:59:59+00:00",), {"seconds": 1}),
            (("9999-12-31T23:59:59-23:59",), {"seconds": 1}),
            (("0001-01-01T00:00:00+00:00",), {"seconds": -1}),
            (("0001-01-01",), {"days": -1}),
            (("2026-01-01",), {"days": 10**20}),
            (("2026-01-01",), {"hours": 10**20}),
            (("2026-01-01",), {"minutes": 10**20}),
            (("2026-01-01",), {"seconds": 10**20}),
            (("2026-01-01",), {"days": -10**20}),
        ]
        for args, kwargs in overflow_cases:
            with self.subTest(args=args, kwargs=kwargs):
                self.assert_stdlib_error(
                    "waqti",
                    "add",
                    args,
                    AkuuRuntimeError,
                    python_type="OverflowError",
                    kwargs=kwargs,
                )

    def test_add_argument_validation_and_keyword_only_rule(self) -> None:
        for kwargs in [
            {"days": True},
            {"hours": False},
            {"minutes": 1.0},
            {"seconds": "1"},
            {"days": None},
            {"days": [1]},
        ]:
            with self.subTest(kwargs=kwargs):
                self.assert_stdlib_error(
                    "waqti",
                    "add",
                    ("2026-01-01",),
                    AkuuRuntimeError,
                    python_type="TypeError",
                    kwargs=kwargs,
                )
        for bad_value in (1, True, None, 1.0, [], {}):
            with self.subTest(value=bad_value):
                self.assert_stdlib_error(
                    "waqti",
                    "add",
                    (bad_value,),
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
        cases = [
            ((), {}),
            (("2026-01-01", "2026-01-02"), {}),
            (("2026-01-01",), {"unknown": 1}),
            (("2026-01-01",), {"value": "2026-01-01"}),
            ((), {"days": 1}),
            ((), {"value": 5}),
            ((), {"value": "2026-01-01", "days": True}),
        ]
        for args, kwargs in cases:
            with self.subTest(args=args, kwargs=kwargs):
                self.assert_stdlib_error(
                    "waqti",
                    "add",
                    args,
                    AkuuRuntimeError,
                    python_type="TypeError",
                    kwargs=kwargs,
                )

    def test_diff_values_type_and_errors(self) -> None:
        cases = [
            ("2026-01-01", "2026-01-02", 86400),
            ("2026-01-02", "2026-01-01", -86400),
            ("2026-01-01", "2026-01-01", 0),
            (
                "2026-12-27T00:00:00+00:00",
                "2026-12-27T03:00:00+03:00",
                0,
            ),
            (
                "2026-12-27T03:00:00+03:00",
                "2026-12-27T00:00:00+00:00",
                0,
            ),
            (
                "2026-12-27T00:00:00+03:00",
                "2026-12-27T00:00:00+00:00",
                10800,
            ),
            ("2024-02-28", "2024-03-01", 2 * 86400),
            (
                "2024-12-31T23:59:59+00:00",
                "2025-01-01T00:00:00+00:00",
                1,
            ),
            ("2026-01-01T00:00:00", "2026-01-01T00:00:00Z", 0),
            ("2026-01-01", "2026-01-01T00:00:00+00:00", 0),
        ]
        for first, second, expected in cases:
            with self.subTest(first=first, second=second):
                result = self.stdlib_call("waqti", "diff", first, second)
                self.assertIs(type(result), int)
                self.assertEqual(result, expected)
        span = self.stdlib_call(
            "waqti", "diff", "0001-01-01", "9999-12-31"
        )
        expected_span = int(
            (
                datetime(9999, 12, 31, tzinfo=timezone.utc)
                - datetime(1, 1, 1, tzinfo=timezone.utc)
            ).total_seconds()
        )
        self.assertIs(type(span), int)
        self.assertEqual(span, expected_span)
        for args in [
            (),
            ("2026-01-01",),
            ("2026-01-01", "2026-01-02", "2026-01-03"),
        ]:
            with self.subTest(arity=args):
                self.assert_stdlib_error(
                    "waqti",
                    "diff",
                    args,
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
        for bad in (1, True, None, 1.0, [], {}):
            with self.subTest(bad=bad):
                self.assert_stdlib_error(
                    "waqti",
                    "diff",
                    (bad, "2026-01-01"),
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
                self.assert_stdlib_error(
                    "waqti",
                    "diff",
                    ("2026-01-01", bad),
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
        for bad in ("", "2026-02-29", "2026-13-01", "not-a-date"):
            with self.subTest(bad=bad):
                self.assert_stdlib_error(
                    "waqti",
                    "diff",
                    (bad, "2026-01-01"),
                    AkuuRuntimeError,
                    python_type="ValueError",
                )

    def test_waqti_argument_types_arity_and_no_kwargs(self) -> None:
        for bad in (1, True, None, 1.0, [], {}):
            with self.subTest(function="format value", bad=bad):
                self.assert_stdlib_error(
                    "waqti",
                    "format",
                    (bad, "YYYY"),
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
            with self.subTest(function="format pattern", bad=bad):
                self.assert_stdlib_error(
                    "waqti",
                    "format",
                    ("2026-12-27", bad),
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
        for function in ("now", "now_utc"):
            for args, kwargs in [((1,), None), ((), {"extra": 1})]:
                with self.subTest(function=function, args=args):
                    self.assert_stdlib_error(
                        "waqti",
                        function,
                        args,
                        AkuuRuntimeError,
                        python_type="TypeError",
                        kwargs=kwargs,
                    )
        for args, kwargs in [
            (("2026-12-27",), None),
            (("2026-12-27", "YYYY", "extra"), None),
            (("2026-12-27", "YYYY"), {"extra": 1}),
        ]:
            with self.subTest(args=args):
                self.assert_stdlib_error(
                    "waqti",
                    "format",
                    args,
                    AkuuRuntimeError,
                    python_type="TypeError",
                    kwargs=kwargs,
                )

    def test_waqti_values_are_plain_and_dunder_attributes_blocked(self) -> None:
        self.assertIs(
            type(self.stdlib_call("waqti", "format", "2026-12-27", "YYYY")),
            str,
        )
        self.assertIs(
            type(self.stdlib_call("waqti", "add", "2026-12-27")), str
        )
        self.assertIs(
            type(self.stdlib_call("waqti", "diff", "2026-12-27", "2026-12-28")),
            int,
        )
        for expression in (
            "w.format('2026-12-27', 'YYYY').__class__",
            "w.add('2026-12-27').__class__",
            "w.diff('2026-12-27', '2026-12-28').__class__",
            "w.now_utc().__class__",
        ):
            with self.subTest(expression=expression):
                self.assert_ak_error(
                    "soo_geli stdlib.waqti as w\n"
                    f"daabac({expression})\n",
                    SecurityError,
                )

    def test_waqti_errors_are_catchable_without_raw_host_text(self) -> None:
        source = (
            "soo_geli stdlib.waqti as w\n"
            "isku_day:\n"
            "    daabac(w.format('2026-02-29', 'YYYY'))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('caught value', 'Traceback' in e.args[0])\n"
            "isku_day:\n"
            "    daabac(w.add('9999-12-31T23:59:59+00:00', seconds=1))\n"
            "haddii_qalad_dhaco OverflowError as e:\n"
            "    daabac('caught overflow', 'Traceback' in e.args[0])\n"
            "isku_day:\n"
            "    daabac(w.add('2026-01-01', days=True))\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac('caught type')\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "caught value False\ncaught overflow False\ncaught type\n",
        )


# ---------------------------------------------------------------------------
# stdlib.json — parsing
# ---------------------------------------------------------------------------


class V05JsonParseTests(V05TestCase):
    def test_parse_scalar_container_values_and_exact_types(self) -> None:
        scalar_cases = [
            ("null", None, type(None)),
            ("true", True, bool),
            ("false", False, bool),
            ("0", 0, int),
            ("-0", 0, int),
            ("123", 123, int),
            ("-123", -123, int),
            ("1.5", 1.5, float),
            ("1e3", 1000.0, float),
            ("1E+3", 1000.0, float),
            ("-0.0", -0.0, float),
            ("1e-400", 0.0, float),
            ("-1e-400", -0.0, float),
            ('"hello"', "hello", str),
            ('""', "", str),
            ('"a\\"b\\\\c\\/d\\b\\f\\n\\r\\t"', 'a"b\\c/d\b\f\n\r\t', str),
            (r'"\u0041\u00e9\u6c34"', "Aé水", str),
            (r'"\ud83d\ude00"', "😀", str),
            (r'"\ud800"', "\ud800", str),
            ('"' + chr(0xD800) + '"', "\ud800", str),
            ('"😀"', "😀", str),
            ('"😀😀😀"', "😀😀😀", str),
            ("[]", [], list),
            ("{}", {}, dict),
        ]
        for text, expected, expected_type in scalar_cases:
            with self.subTest(text=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertIs(type(result), expected_type)
                self.assertEqual(result, expected)
        for text in ("-0.0", "-1e-400"):
            result = self.stdlib_call("json", "parse", text)
            self.assertIs(type(result), float)
            self.assertEqual(math.copysign(1.0, result), -1.0)
        self.assertEqual(self.stdlib_call("json", "parse", '"-0"'), "-0")
        self.assertIs(type(self.stdlib_call("json", "parse", '"-0"')), str)
        # True/1, False/0 remain distinct values and distinct types.
        self.assertIs(self.stdlib_call("json", "parse", "true"), True)
        self.assertIs(self.stdlib_call("json", "parse", "false"), False)
        self.assertIsNot(self.stdlib_call("json", "parse", "1"), True)
        self.assertIsNot(self.stdlib_call("json", "parse", "0"), False)

        nested_text = (
            ' \t\r\n {"b": [1, 2.5, true, false, null], '
            '"a": {"empty": {}, "list": []}, "magac": "Aamu"} \n'
        )
        result, error, calls = self.parse_counted(nested_text)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertIs(type(result), dict)
        self.assertEqual(list(result), ["b", "a", "magac"])
        self.assertIs(type(result["b"]), list)
        self.assertEqual(result["b"], [1, 2.5, True, False, None])
        self.assertIs(type(result["b"][2]), bool)
        self.assertIs(type(result["b"][0]), int)
        self.assertIs(type(result["b"][1]), float)
        self.assertEqual(result["a"], {"empty": {}, "list": []})
        self.assertEqual(result["magac"], "Aamu")

    def test_parse_valid_forms_reach_host_parser_once(self) -> None:
        valid = [
            "null",
            "true",
            "false",
            "0",
            "-0",
            "123",
            "-123",
            "1.5",
            "-0.0",
            "1e3",
            "1E-3",
            "1e+3",
            '"abc"',
            r'"\"\\\/\b\f\n\r\t"',
            r'"\u0041\u00e9\u6c34"',
            r'"\ud83d\ude00"',
            r'"\ud800"',
            '"' + chr(0xD800) + '"',
            "[]",
            "{}",
            "[1, 2, 3]",
            '{"a": 1, "b": [true, false, null], "c": {"d": "e"}}',
            " \t\r\n [1] \n",
            r'[{"k": "v"}, [], {}, null, -0.0, 1e-400]',
        ]
        for text in valid:
            with self.subTest(text=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                expected = json.loads(text)
                self.assertEqual(result, expected)
                self.assertIs(type(result), type(expected))

    def test_parse_exact_large_integers_within_caps(self) -> None:
        text = "9" * 1000
        result, error, calls = self.parse_counted(text)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertIs(type(result), int)
        self.assertEqual(result, int("9" * 1000))
        negative = "-" + "1" + "0" * 999
        result, error, calls = self.parse_counted(negative)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertIs(type(result), int)
        self.assertEqual(result, -(10**999))

    def test_parse_malformed_corpus_is_rejected_by_prescan_without_host_parse(
        self,
    ) -> None:
        invalid = [
            "",
            " ",
            "\t\n\r",
            "\f1",
            "\ufeff1",
            "\u00a01",
            "null null",
            "1 2",
            "{}[]",
            "truex",
            "falsey",
            "nul",
            "tru",
            "fals",
            "falsee",
            "True",
            "False",
            "None",
            "'a'",
            '"abc',
            '"' + "a\nb" + '"',
            '"' + "a\tb" + '"',
            '"' + "a\x00b" + '"',
            '"' + "a\x1fb" + '"',
            r'"\x"',
            r'"\a"',
            r'"\0"',
            r'"\U0041"',
            r'"\u12"',
            r'"\u123"',
            r'"\u12G4"',
            r'"\u123"',
            r'"\ud800\uZZZZ"',
            r'"\"',
            r'"\u0041',
            '"',
            "\\",
            "+",
            "+1",
            ".1",
            "1.",
            "1.e2",
            "1e",
            "1e+",
            "1e++2",
            "01",
            "-01",
            "-00",
            "-",
            "--1",
            "0x10",
            "1_000",
            "1.2.3",
            "Infinity",
            "-Infinity",
            "NaN",
            "nan",
            "inf",
            "[",
            "]",
            "[]]",
            "[,]",
            "[1,]",
            "[1 2]",
            "[,1]",
            "[1,,2]",
            "[1",
            "[1,",
            "[true false]",
            "[1]]",
            "{",
            "}",
            "{}x",
            "{,}",
            '{"a"}',
            '{"a":}',
            '{"a":1,}',
            '{"a":1 "b":2}',
            '{"a" 1}',
            '{a:1}',
            "{'a':1}",
            '{"a":1]',
            '{"a":1}}',
            '{"a":1,,"b":2}',
            '{"a":1',
            '{"a": true "b": false}',
            "//x\n1",
            "/*x*/1",
            "1//x",
            '"abc"x',
        ]
        for text in invalid:
            with self.subTest(text=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(result)
                self.assertIsInstance(error, AkuuRuntimeError)
                assert isinstance(error, AkuuRuntimeError)
                self.assertEqual(error.python_type, "ValueError")
                self.assertEqual(error.code, "AKU0100")
                self.assertTrue(error.message.startswith("json.parse():"))
                self.assertNotIn("Traceback", error.message)
                self.assertEqual(calls, 0)

    def test_parse_raw_control_characters_each_rejected_while_del_is_valid(
        self,
    ) -> None:
        for code in range(0x20):
            with self.subTest(code=code):
                text = '"a' + chr(code) + 'b"'
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(result)
                self.assertIsInstance(error, AkuuRuntimeError)
                assert isinstance(error, AkuuRuntimeError)
                self.assertEqual(error.python_type, "ValueError")
                self.assertEqual(calls, 0)
        del_text = '"a' + chr(0x7F) + 'b"'
        result, error, calls = self.parse_counted(del_text)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertEqual(result, "a\x7fb")
        self.assertEqual(result, json.loads(del_text))

    def test_parse_duplicate_keys_caught_in_bounded_host_parse(self) -> None:
        cases = [
            '{"a": 1, "a": 2}',
            '{"a": 1, "\\u0061": 2}',
            '{"\\u0061": 1, "a": 2}',
            '{"x": {"b": 1, "b": 2}}',
            '{"a": 1, "b": 2, "a": 3}',
            '{"\\ud83d\\ude00": 1, "😀": 2}',
            '{"😀": 1, "\\ud83d\\ude00": 2}',
        ]
        for text in cases:
            with self.subTest(text=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(result)
                self.assertIsInstance(error, AkuuRuntimeError)
                assert isinstance(error, AkuuRuntimeError)
                self.assertEqual(error.python_type, "ValueError")
                self.assertEqual(calls, 1)
                self.assertIn("duplicate key", error.message)
                self.assertNotIn("Traceback", error.message)
                self.assertNotIn("json.decoder", error.message)
        for text in ('{"a": 1, "A": 2}', '{"a": 1, "b": 2}'):
            with self.subTest(valid=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertEqual(len(result), 2)

    def test_parse_non_finite_constants_and_float_overflow(self) -> None:
        constant_cases = [
            "NaN",
            "Infinity",
            "-Infinity",
            "[NaN]",
            '{"a": Infinity}',
            "[1, nan]",
            "[-Infinity, 1]",
            "NaN ",
        ]
        for text in constant_cases:
            with self.subTest(text=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(result)
                self.assertIsInstance(error, AkuuRuntimeError)
                assert isinstance(error, AkuuRuntimeError)
                self.assertEqual(error.python_type, "ValueError")
                self.assertEqual(calls, 0)
        overflow_cases = [
            "1e400",
            "-1e400",
            "1e309",
            "[1e400]",
            '{"a": -1e400}',
            "[-1e-400, 1e400]",
        ]
        for text in overflow_cases:
            with self.subTest(text=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(result)
                self.assertIsInstance(error, AkuuRuntimeError)
                assert isinstance(error, AkuuRuntimeError)
                self.assertEqual(error.python_type, "ValueError")
                self.assertEqual(calls, 1)
                self.assertTrue(error.message.startswith("json.parse():"))
                self.assertNotIn("Traceback", error.message)
        # Underflow is finite and allowed, with the sign preserved.
        for text, negative in (("1e-400", False), ("-1e-400", True)):
            with self.subTest(underflow=text):
                result, error, calls = self.parse_counted(text)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertIs(type(result), float)
                self.assertEqual(result, 0.0)
                self.assertEqual(
                    math.copysign(1.0, result), -1.0 if negative else 1.0
                )

    def test_parse_callback_defense_backstops_directly(self) -> None:
        for token in ("NaN", "Infinity", "-Infinity", "nan"):
            with self.subTest(token=token):
                with self.assertRaises(json_impl._JsonSyntaxError):
                    json_impl._reject_constant(token)
        for token in ("1e400", "-1e400", "1e309", "-1e309"):
            with self.subTest(token=token):
                with self.assertRaises(json_impl._JsonSyntaxError):
                    json_impl._parse_float_token(token)
        with self.assertRaises(json_impl._JsonSyntaxError):
            json_impl._parse_float_token("not-a-number")
        self.assertEqual(json_impl._parse_float_token("1e3"), 1000.0)
        self.assertEqual(json_impl._parse_float_token("-1e-400"), -0.0)
        self.assertEqual(
            math.copysign(1.0, json_impl._parse_float_token("-1e-400")), -1.0
        )
        with self.assertRaises(json_impl._JsonSyntaxError):
            json_impl._pairs_hook([("a", 1), ("a", 2)])
        with self.assertRaises(json_impl._JsonSyntaxError):
            json_impl._pairs_hook([("😀", 1), ("😀", 2)])
        self.assertEqual(
            json_impl._pairs_hook([("b", 1), ("a", 2)]),
            {"b": 1, "a": 2},
        )

    def test_prescan_depth_boundary_before_host_parser(self) -> None:
        policy = JsonPolicy(max_depth=3)
        accepted = [
            "1",
            "[]",
            "[[]]",
            "[[[]]]",
            '{"a": {"b": {"c": 1}}}',
        ]
        for text in accepted:
            with self.subTest(accept=text):
                result, error, calls = self.parse_counted(text, policy=policy)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
        rejected = [
            "[[[[]]]]",
            '{"a": {"b": {"c": {"d": 1}}}}',
            "[1, [2, [3, [4]]]]",
        ]
        for text in rejected:
            with self.subTest(reject=text):
                result, error, calls = self.parse_counted(text, policy=policy)
                self.assertIsNone(result)
                self.assertIsInstance(error, ExecutionLimitError)
                self.assertEqual(calls, 0)
                assert isinstance(error, ExecutionLimitError)
                self.assertEqual(error.code, "AKU0005")
                self.assertIn("max_depth", str(error))
        with self.subTest(max_depth=1):
            for text, ok in (
                ("1", True),
                ("[]", True),
                ("[1]", True),
                ("{}", True),
                ('{"a": 1}', True),
                ("[[]]", False),
                ('{"a": {}}', False),
                ("[[1]]", False),
            ):
                with self.subTest(text=text, ok=ok):
                    result, error, calls = self.parse_counted(
                        text, policy=JsonPolicy(max_depth=1)
                    )
                    if ok:
                        self.assertIsNone(error)
                        self.assertEqual(calls, 1)
                        self.assertIsNotNone(result)
                    else:
                        self.assertIsInstance(error, ExecutionLimitError)
                        self.assertEqual(calls, 0)
        # Structurally-looking text inside strings does not count as depth.
        text = r'["[[[[{{{{", "]]]]", {"k": "[[[[[{{{{", "q": "\"[[[\\"}]'
        result, error, calls = self.parse_counted(
            text, policy=JsonPolicy(max_depth=2)
        )
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0], "[[[[{{{{")
        self.assertEqual(result[2]["q"], '"[[[\\')

    def test_prescan_node_boundary_including_keys_before_host_parser(
        self,
    ) -> None:
        cases = [
            ("null", 1),
            ("true", 1),
            ("1", 1),
            ("[]", 1),
            ("{}", 1),
            ("[1, 2]", 3),
            ("[null, true]", 3),
            ('{"a": 1}', 3),
            ("[[]]", 2),
            ('{"a": []}', 3),
            ('{"a": [1, 2]}', 5),
            ('{"a": {"b": 2}, "c": 3}', 7),
            ('{"a": 0, "b": 0, "c": 0, "d": 0}', 9),
        ]
        for text, nodes in cases:
            with self.subTest(text=text, nodes=nodes):
                result, error, calls = self.parse_counted(
                    text, policy=JsonPolicy(max_nodes=nodes)
                )
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                if text == "null":
                    self.assertIsNone(result)
                else:
                    self.assertIsNotNone(result)
                if nodes > 1:
                    result, error, calls = self.parse_counted(
                        text, policy=JsonPolicy(max_nodes=nodes - 1)
                    )
                    self.assertIsNone(result)
                    self.assertIsInstance(error, ExecutionLimitError)
                    self.assertEqual(calls, 0)
                    assert isinstance(error, ExecutionLimitError)
                    self.assertIn("max_nodes", str(error))
        # Keys themselves count as nodes and are charged before their value.
        result, error, calls = self.parse_counted(
            '{"a": 1}', policy=JsonPolicy(max_nodes=2)
        )
        self.assertIsInstance(error, ExecutionLimitError)
        self.assertEqual(calls, 0)
        # Brackets/braces inside strings do not count as nodes.
        text = '["[]", "{}", "{\\"a\\": 1}"]'
        result, error, calls = self.parse_counted(
            text, policy=JsonPolicy(max_nodes=4)
        )
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertEqual(result, ["[]", "{}", '{"a": 1}'])

    def test_prescan_container_length_boundary_before_host_parser(self) -> None:
        limits = ExecutionLimits(max_sequence_length=3)
        accepted = [
            "[]",
            "{}",
            "[1, 2, 3]",
            '{"a": 1, "b": 2, "c": 3}',
            "[[1, 2, 3], [1, 2, 3], [1, 2, 3]]",
            '[{"x": 1}, {"y": 2}, {"z": 3}]',
        ]
        for text in accepted:
            with self.subTest(accept=text):
                result, error, calls = self.parse_counted(text, limits=limits)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
        rejected = [
            "[1, 2, 3, 4]",
            "[1,2,3,4]",
            '{"a": 1, "b": 2, "c": 3, "d": 4}',
            "[[1, 2, 3], [1, 2, 3, 4]]",
            '{"x": [1, 2, 3], "y": [1, 2, 3, 4]}',
        ]
        for text in rejected:
            with self.subTest(reject=text):
                result, error, calls = self.parse_counted(text, limits=limits)
                self.assertIsNone(result)
                self.assertIsInstance(error, ExecutionLimitError)
                self.assertEqual(calls, 0)
                assert isinstance(error, ExecutionLimitError)
                self.assertIn("max_sequence_length", str(error))
        # Object members count decoded keys; 4 members rejected, 3 accepted.
        two = ExecutionLimits(max_sequence_length=2)
        for text, ok in (
            ("[1, 2]", True),
            ("[1, 2, 3]", False),
            ('{"a": 1, "b": 2}', True),
            ('{"a": 1, "b": 2, "c": 3}', False),
        ):
            with self.subTest(text=text, ok=ok):
                result, error, calls = self.parse_counted(text, limits=two)
                if ok:
                    self.assertIsNone(error)
                    self.assertEqual(calls, 1)
                else:
                    self.assertIsInstance(error, ExecutionLimitError)
                    self.assertEqual(calls, 0)
                    assert isinstance(error, ExecutionLimitError)
                    self.assertIn("max_sequence_length", str(error))

    def test_prescan_decoded_string_and_key_length_boundaries(self) -> None:
        string_cases = [
            ('"abc"', "abc", 3),
            ('"😀😀😀"', "😀😀😀", 3),
            (r'"\ud83d\ude00\ud83d\ude00\ud83d\ude00"', "😀😀😀", 3),
            (r'"\ud800\ud800\ud800"', "\ud800" * 3, 3),
            (r'"\u0000\u0000\u0000"', "\x00" * 3, 3),
            (r'"\ud800\u0041"', "\ud800A", 2),
            (r'"\ud800A"', "\ud800A", 2),
            (r'"\ud800\udc00"', "\U00010000", 1),
            (r'"\ud800\udc00A"', "\U00010000A", 2),
            ('"a' + chr(0xD800) + 'b"', "a\ud800b", 3),
            (r'"\"\\\/\b\f\n\r\t"', '"\\/\b\f\n\r\t', 8),
            (r'"a\"b"', 'a"b', 3),
            (r'"a\\b"', "a\\b", 3),
            (r'"a\\"', "a\\", 2),
            (r'"a\""', 'a"', 2),
            (r'"\u0061\u0062"', "ab", 2),
            ('"ééé"', "ééé", 3),
            ('"مرحبا"', "مرحبا", 5),
            ('" Somali "', " Somali ", 8),
        ]
        for text, expected, decoded_len in string_cases:
            with self.subTest(text=text):
                oracle = json.loads(text)
                self.assertEqual(len(oracle), decoded_len)
                self.assertEqual(oracle, expected)
                result, error, calls = self.parse_counted(
                    text, policy=JsonPolicy(max_string_length=decoded_len)
                )
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertEqual(result, expected)
                if decoded_len > 1:
                    result, error, calls = self.parse_counted(
                        text,
                        policy=JsonPolicy(max_string_length=decoded_len - 1),
                    )
                    self.assertIsNone(result)
                    self.assertIsInstance(error, ExecutionLimitError)
                    self.assertEqual(calls, 0)
                    assert isinstance(error, ExecutionLimitError)
                    self.assertIn("max_string_length", str(error))

        key_cases = [
            (r'{"\u0061": 1}', "a", 1),
            (r'{"\ud83d\ude00": 1}', "😀", 1),
            (r'{"\ud800": 1}', "\ud800", 1),
            (r'{"\u0000": 1}', "\x00", 1),
            (r'{"\u0061\u0062": 1}', "ab", 2),
            ('{"😀😀": 1}', "😀😀", 2),
            ('{"abc": 1}', "abc", 3),
        ]
        for text, expected_key, decoded_len in key_cases:
            with self.subTest(key_text=text):
                oracle = json.loads(text)
                key = next(iter(oracle))
                self.assertEqual(len(key), decoded_len)
                self.assertEqual(key, expected_key)
                result, error, calls = self.parse_counted(
                    text, policy=JsonPolicy(max_string_length=decoded_len)
                )
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertEqual(list(result), [expected_key])
                if decoded_len > 1:
                    result, error, calls = self.parse_counted(
                        text,
                        policy=JsonPolicy(max_string_length=decoded_len - 1),
                    )
                    self.assertIsNone(result)
                    self.assertIsInstance(error, ExecutionLimitError)
                    self.assertEqual(calls, 0)
                    assert isinstance(error, ExecutionLimitError)
                    self.assertIn("max_string_length", str(error))

        # Effective bound is min(JsonPolicy.max_string_length,
        # limits.max_sequence_length) for both values and keys.
        limits = ExecutionLimits(max_sequence_length=3)
        for text, ok in (
            ('"abc"', True),
            ('"abcd"', False),
            (r'"\u0061\u0062\u0063"', True),
            (r'"\u0061\u0062\u0063\u0064"', False),
            (r'"\ud83d\ude00\ud83d\ude00\ud83d\ude00"', True),
            (r'"\ud83d\ude00\ud83d\ude00\ud83d\ude00\ud83d\ude00"', False),
            ('{"abc": 1}', True),
            ('{"abcd": 1}', False),
            (r'{"\u0061\u0062\u0063": 1}', True),
            (r'{"\u0061\u0062\u0063\u0064": 1}', False),
            (r'{"\ud83d\ude00": 1}', True),
        ):
            with self.subTest(effective=text, ok=ok):
                result, error, calls = self.parse_counted(
                    text,
                    policy=JsonPolicy(max_string_length=100),
                    limits=limits,
                )
                if ok:
                    self.assertIsNone(error)
                    self.assertEqual(calls, 1)
                else:
                    self.assertIsInstance(error, ExecutionLimitError)
                    self.assertEqual(calls, 0)
                    assert isinstance(error, ExecutionLimitError)
                    self.assertIn("max_string_length", str(error))
        # The minimum also applies when the policy bound is the smaller one.
        result, error, calls = self.parse_counted(
            '"abcd"',
            policy=JsonPolicy(max_string_length=3),
            limits=ExecutionLimits(max_sequence_length=100),
        )
        self.assertIsInstance(error, ExecutionLimitError)
        self.assertEqual(calls, 0)

    def test_prescan_integer_digit_boundary_excluding_sign(self) -> None:
        policy = JsonPolicy(max_integer_digits=5)
        for text, expected in (
            ("12345", 12345),
            ("-12345", -12345),
            ("0", 0),
            ("-0", 0),
            ("99999", 99999),
        ):
            with self.subTest(accept=text):
                result, error, calls = self.parse_counted(text, policy=policy)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertEqual(result, expected)
        for text in ("123456", "-123456", "100000", "-100000"):
            with self.subTest(reject=text):
                result, error, calls = self.parse_counted(text, policy=policy)
                self.assertIsNone(result)
                self.assertIsInstance(error, ExecutionLimitError)
                self.assertEqual(calls, 0)
                assert isinstance(error, ExecutionLimitError)
                self.assertIn("max_integer_digits", str(error))
        # Fraction/exponent forms are floats and are not digit-limited.
        for text in ("1.23456", "12345.0", "12345e0", "1e10"):
            with self.subTest(float_form=text):
                result, error, calls = self.parse_counted(
                    text, policy=JsonPolicy(max_integer_digits=1)
                )
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertIs(type(result), float)
        with self.subTest("one_digit_cap"):
            for text, ok in (("9", True), ("-9", True), ("10", False)):
                with self.subTest(text=text):
                    result, error, calls = self.parse_counted(
                        text, policy=JsonPolicy(max_integer_digits=1)
                    )
                    if ok:
                        self.assertIsNone(error)
                        self.assertEqual(calls, 1)
                    else:
                        self.assertIsInstance(error, ExecutionLimitError)
                        self.assertEqual(calls, 0)
        # Policy hard cap 4300: exactly 4300 digits accepted, 4301 rejected
        # by the pre-scan before json.loads.
        max_digits = JsonPolicy().max_integer_digits
        self.assertEqual(max_digits, 4300)
        at_cap = "1" + "0" * (max_digits - 1)
        result, error, calls = self.parse_counted(at_cap)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertEqual(result, 10 ** (max_digits - 1))
        negative_cap = "-" + at_cap
        result, error, calls = self.parse_counted(negative_cap)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertEqual(result, -(10 ** (max_digits - 1)))
        over_cap = "1" + "0" * max_digits
        result, error, calls = self.parse_counted(over_cap)
        self.assertIsNone(result)
        self.assertIsInstance(error, ExecutionLimitError)
        self.assertEqual(calls, 0)
        assert isinstance(error, ExecutionLimitError)
        self.assertIn("max_integer_digits", str(error))
        result, error, calls = self.parse_counted("-" + over_cap)
        self.assertIsInstance(error, ExecutionLimitError)
        self.assertEqual(calls, 0)

    def test_parse_max_chars_checked_before_scanning_and_parsing(self) -> None:
        policy = JsonPolicy(max_chars=5)
        result, error, calls = self.parse_counted("12345", policy=policy)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertEqual(result, 12345)
        for text in ("123456", " " * 6, "!!!!!!", "[" * 6):
            with self.subTest(text=text):
                result, error, calls = self.parse_counted(text, policy=policy)
                self.assertIsNone(result)
                self.assertIsInstance(error, ExecutionLimitError)
                self.assertEqual(calls, 0)
                assert isinstance(error, ExecutionLimitError)
                self.assertIn("max_chars", str(error))
        # Invalid syntax within size is ValueError, still without host parse.
        result, error, calls = self.parse_counted("!!!!!", policy=policy)
        self.assertIsInstance(error, AkuuRuntimeError)
        assert isinstance(error, AkuuRuntimeError)
        self.assertEqual(error.python_type, "ValueError")
        self.assertEqual(calls, 0)
        # max_chars counts Unicode code points, not UTF-8 bytes.
        emoji_one = '"😀"'  # 3 code points, 6 UTF-8 bytes
        emoji_two = '"😀😀"'  # 4 code points, 10 UTF-8 bytes
        for text, ok in ((emoji_one, True), (emoji_two, False)):
            with self.subTest(text=text, ok=ok):
                result, error, calls = self.parse_counted(
                    text, policy=JsonPolicy(max_chars=3)
                )
                if ok:
                    self.assertIsNone(error)
                    self.assertEqual(calls, 1)
                    self.assertEqual(result, "😀")
                else:
                    self.assertIsInstance(error, ExecutionLimitError)
                    self.assertEqual(calls, 0)
                    assert isinstance(error, ExecutionLimitError)
                    self.assertIn("max_chars", str(error))
        # One code point over the default cap is rejected before scanning.
        over = " " * (JsonPolicy().max_chars + 1)
        result, error, calls = self.parse_counted(over)
        self.assertIsInstance(error, ExecutionLimitError)
        self.assertEqual(calls, 0)

    def test_parse_errors_are_catchable_and_sanitized_in_ak(self) -> None:
        source = (
            "soo_geli stdlib.json as j\n"
            "isku_day:\n"
            "    daabac(j.parse('{bad'))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('caught syntax', e.args[0])\n"
            "isku_day:\n"
            "    daabac(j.parse('{\"a\": 1, \"\\\\u0061\": 2}'))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('caught duplicate', 'Traceback' in e.args[0])\n"
            "isku_day:\n"
            "    daabac(j.parse('1e400'))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('caught float', 'Traceback' in e.args[0])\n"
            "isku_day:\n"
            "    daabac(j.parse('NaN'))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('caught constant')\n"
        )
        output = self.run_ak(source)
        lines = output.splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith("caught syntax json.parse():"))
        self.assertNotIn("Expecting", lines[0])
        self.assertEqual(
            lines[1:],
            [
                "caught duplicate False",
                "caught float False",
                "caught constant",
            ],
        )
        # Non-str input and wrong arity/keywords are TypeError.
        for expression in (
            "j.parse(1)",
            "j.parse(None)",
            "j.parse(True)",
            "j.parse([1])",
            "j.parse()",
            "j.parse('1', '2')",
            "j.parse(text='1')",
            "j.parse('1', extra=2)",
        ):
            with self.subTest(expression=expression):
                self.assert_ak_error(
                    "soo_geli stdlib.json as j\n" f"daabac({expression})\n",
                    AkuuRuntimeError,
                    python_type="TypeError",
                )

    def test_parse_limits_are_uncatchable_execution_limit_errors_in_ak(
        self,
    ) -> None:
        cases = [
            (
                JsonPolicy(max_chars=4),
                'j.parse("12345")',
                "max_chars",
            ),
            (
                JsonPolicy(max_depth=2),
                'j.parse("[[[1]]]")',
                "max_depth",
            ),
            (
                JsonPolicy(max_nodes=3),
                'j.parse("[1, 2, 3]")',
                "max_nodes",
            ),
            (
                JsonPolicy(max_string_length=2),
                'j.parse("\\"abc\\"")',
                "max_string_length",
            ),
            (
                JsonPolicy(max_integer_digits=4),
                'j.parse("12345")',
                "max_integer_digits",
            ),
        ]
        for policy, expression, label in cases:
            with self.subTest(label=label):
                source = (
                    "soo_geli stdlib.json as j\n"
                    "isku_day:\n"
                    f"    daabac({expression})\n"
                    "haddii_qalad_dhaco ExecutionLimitError:\n"
                    "    daabac('must not catch')\n"
                )
                error = self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    contains=(label,),
                    stdlib_policy=StdlibPolicy(json=policy),
                )
                self.assertEqual(error.code, "AKU0005")
        # Container limit through ExecutionLimits is also uncatchable.
        source = (
            "soo_geli stdlib.json as j\n"
            "isku_day:\n"
            "    daabac(j.parse('[1, 2, 3]'))\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n"
        )
        self.assert_ak_error(
            source,
            ExecutionLimitError,
            contains=("max_sequence_length",),
            limits=ExecutionLimits(max_sequence_length=2),
        )

    def test_parse_integer_bits_limit_after_bounded_conversion(self) -> None:
        limits = ExecutionLimits(max_integer_bits=64)
        accepted = [
            ("0", 0),
            ("1", 1),
            ("-1", -1),
            ("9223372036854775807", 2**63 - 1),
            ("9223372036854775808", 2**63),
            ("-9223372036854775808", -(2**63)),
            ("18446744073709551615", 2**64 - 1),
            ("-18446744073709551615", -(2**64 - 1)),
        ]
        for text, expected in accepted:
            with self.subTest(accept=text):
                result, error, calls = self.parse_counted(text, limits=limits)
                self.assertIsNone(error)
                self.assertEqual(calls, 1)
                self.assertEqual(result, expected)
        for text in (
            "18446744073709551616",
            "-18446744073709551616",
            "[1, 2, 18446744073709551616]",
        ):
            with self.subTest(reject=text):
                result, error, calls = self.parse_counted(text, limits=limits)
                self.assertIsNone(result)
                self.assertIsInstance(error, ExecutionLimitError)
                self.assertEqual(calls, 1)
                assert isinstance(error, ExecutionLimitError)
                self.assertIn("max_integer_bits", str(error))
                self.assertEqual(error.code, "AKU0005")
        # One-bit boundary.
        one_bit = ExecutionLimits(max_integer_bits=1)
        for text, ok in (("0", True), ("1", True), ("-1", True), ("2", False), ("-2", False)):
            with self.subTest(one_bit=text, ok=ok):
                result, error, calls = self.parse_counted(text, limits=one_bit)
                if ok:
                    self.assertIsNone(error)
                    self.assertEqual(calls, 1)
                else:
                    self.assertIsInstance(error, ExecutionLimitError)
                    self.assertEqual(calls, 1)
        # max_integer_bits is uncatchable in .ak code.
        source = (
            "soo_geli stdlib.json as j\n"
            "isku_day:\n"
            "    daabac(j.parse('18446744073709551616'))\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n"
        )
        error = self.assert_ak_error(
            source,
            ExecutionLimitError,
            contains=("max_integer_bits",),
            limits=limits,
        )
        self.assertEqual(error.code, "AKU0005")

    def test_parse_aborts_at_first_violation_limit_vs_syntax(self) -> None:
        cases = [
            ("[[", JsonPolicy(max_depth=1), None, ExecutionLimitError, 0),
            ("[[[", JsonPolicy(max_depth=3), None, AkuuRuntimeError, 0),
            ("[1,]", JsonPolicy(max_depth=1), None, AkuuRuntimeError, 0),
            (
                "[1,2",
                None,
                ExecutionLimits(max_sequence_length=1),
                ExecutionLimitError,
                0,
            ),
            (
                "[1,2",
                None,
                ExecutionLimits(max_sequence_length=2),
                AkuuRuntimeError,
                0,
            ),
            (
                "[1,2,]",
                None,
                ExecutionLimits(max_sequence_length=2),
                AkuuRuntimeError,
                0,
            ),
            (
                '"abc',
                JsonPolicy(max_string_length=2),
                None,
                ExecutionLimitError,
                0,
            ),
            (
                '"abc',
                JsonPolicy(max_string_length=3),
                None,
                AkuuRuntimeError,
                0,
            ),
            (
                "[12345, 1e400]",
                JsonPolicy(max_integer_digits=4),
                None,
                ExecutionLimitError,
                0,
            ),
            (
                "[1e400]",
                JsonPolicy(max_integer_digits=1),
                None,
                AkuuRuntimeError,
                1,
            ),
            (
                "[[[[",
                JsonPolicy(max_depth=2, max_nodes=3),
                None,
                ExecutionLimitError,
                0,
            ),
        ]
        for text, policy, limits, error_type, expected_calls in cases:
            with self.subTest(text=text, policy=policy, limits=limits):
                result, error, calls = self.parse_counted(
                    text, policy=policy, limits=limits
                )
                self.assertIsNone(result)
                self.assertIsInstance(error, error_type)
                self.assertEqual(calls, expected_calls)
                if error_type is ExecutionLimitError:
                    assert isinstance(error, ExecutionLimitError)
                    self.assertEqual(error.code, "AKU0005")
                else:
                    assert isinstance(error, AkuuRuntimeError)
                    self.assertEqual(error.python_type, "ValueError")

    def test_parse_sys_int_max_str_digits_independence(self) -> None:
        if not hasattr(sys, "set_int_max_str_digits"):
            self.skipTest("host Python has no int_max_str_digits setting")
        old = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            text = "1" + "0" * 999  # 1000 digits, above the host cap
            policy = JsonPolicy(
                max_integer_digits=1000, max_chars=10_000
            )
            result, error, calls = self.parse_counted(text, policy=policy)
            self.assertIsNone(error)
            self.assertEqual(calls, 1)
            self.assertIs(type(result), int)
            self.assertEqual(result, 10**999)
            # Over digit policy is still rejected by the pre-scan.
            over = "1" + "0" * 1000
            result, error, calls = self.parse_counted(over, policy=policy)
            self.assertIsNone(result)
            self.assertIsInstance(error, ExecutionLimitError)
            self.assertEqual(calls, 0)
            assert isinstance(error, ExecutionLimitError)
            self.assertIn("max_integer_digits", str(error))
            self.assertNotIn("4300", str(error))
            self.assertNotIn("Exceeds", str(error))
            # Stringify uses internal chunked decimal formatting too.
            output = self.stdlib_call(
                "json",
                "stringify",
                10**999,
                stdlib_policy=StdlibPolicy(json=policy),
            )
            self.assertIs(type(output), str)
            self.assertEqual(output, text)
            self.assertEqual(len(output), 1000)
            # Round-trip parse -> stringify without host int/str limit.
            parsed, error, calls = self.parse_counted(text, policy=policy)
            self.assertIsNone(error)
            self.assertEqual(calls, 1)
            output = self.stdlib_call(
                "json",
                "stringify",
                parsed,
                stdlib_policy=StdlibPolicy(json=policy),
            )
            self.assertEqual(output, text)
            # At the policy hard cap too.
            cap_policy = JsonPolicy(
                max_integer_digits=4_300, max_chars=10_000
            )
            cap_text = "9" * 4_300
            result, error, calls = self.parse_counted(
                cap_text, policy=cap_policy
            )
            self.assertIsNone(error)
            self.assertEqual(calls, 1)
            output = self.stdlib_call(
                "json",
                "stringify",
                result,
                stdlib_policy=StdlibPolicy(json=cap_policy),
            )
            self.assertEqual(output, cap_text)
            # Stringify rejects one digit over the configured policy.
            result, error, calls = self.parse_counted(
                "9" * 4_301, policy=cap_policy
            )
            self.assertIsInstance(error, ExecutionLimitError)
            self.assertEqual(calls, 0)
            self.assert_stdlib_error(
                "json",
                "stringify",
                (10**4300,),
                ExecutionLimitError,
                stdlib_policy=StdlibPolicy(json=cap_policy),
                contains=("max_integer_digits",),
            )
        finally:
            sys.set_int_max_str_digits(old)
        self.assertEqual(sys.get_int_max_str_digits(), old)

    def test_post_parse_validator_invariants_as_defense_in_depth(self) -> None:
        policy = JsonPolicy(
            max_depth=2,
            max_nodes=10,
            max_string_length=2,
            max_integer_digits=2,
        )
        limits = ExecutionLimits(
            max_sequence_length=2, max_integer_bits=8
        )
        validator = json_impl._PostParseValidator(policy, limits)
        for value in (
            None,
            True,
            False,
            0,
            -99,
            1.5,
            "ab",
            [],
            [1, 2],
            {},
            {"a": 1},
            [[]],
        ):
            with self.subTest(accept=repr(value)):
                json_impl._PostParseValidator(policy, limits).run(value)
        shared = ["a"]
        json_impl._PostParseValidator(policy, limits).run([shared, shared])

        def limit_error(value: object, *, label: str, p: JsonPolicy | None = None, l: ExecutionLimits | None = None) -> None:
            v = json_impl._PostParseValidator(p or policy, l or limits)
            with self.assertRaises(json_impl._JsonLimitExceeded) as caught:
                v.run(value)
            self.assertIn(label, str(caught.exception))

        cycle_list: list[object] = []
        cycle_list.append(cycle_list)
        cycle_dict: dict[str, object] = {}
        cycle_dict["a"] = cycle_dict
        mutual_a: list[object] = []
        mutual_b = [mutual_a]
        mutual_a.append(mutual_b)
        syntax_cases = [
            float("nan"),
            float("inf"),
            float("-inf"),
            ("x",),
            {1, 2},
            object(),
            {1: 2},
            {True: 1},
            {"a": 1, 2: 3},
            cycle_list,
            cycle_dict,
            {"a": float("nan")},
            ["ok", object()],
        ]
        for value in syntax_cases:
            with self.subTest(syntax=type(value).__name__):
                with self.assertRaises(json_impl._JsonSyntaxError):
                    json_impl._PostParseValidator(policy, limits).run(value)
        # Mutual cycles are caught once depth is within its cap.
        deep_policy = JsonPolicy(
            max_depth=5,
            max_nodes=10,
            max_string_length=2,
            max_integer_digits=2,
        )
        with self.assertRaises(json_impl._JsonSyntaxError):
            json_impl._PostParseValidator(deep_policy, limits).run(mutual_a)
        limit_error([[[1]]], label="max_depth")
        limit_error(
            [1, 2, 3],
            label="max_nodes",
            p=JsonPolicy(max_depth=2, max_nodes=3, max_string_length=2, max_integer_digits=2),
            l=ExecutionLimits(max_sequence_length=10, max_integer_bits=8),
        )
        limit_error({"a": 1}, label="max_nodes", p=JsonPolicy(max_depth=2, max_nodes=2, max_string_length=2, max_integer_digits=2))
        limit_error("abc", label="max_string_length")
        limit_error({"abc": 1}, label="max_string_length")
        limit_error(100, label="max_integer_digits")
        limit_error(
            100,
            label="max_integer_bits",
            p=JsonPolicy(max_depth=2, max_nodes=10, max_string_length=2, max_integer_digits=3),
            l=ExecutionLimits(max_sequence_length=2, max_integer_bits=6),
        )
        limit_error(
            [1, 2, 3],
            label="max_sequence_length",
            p=JsonPolicy(max_depth=2, max_nodes=20, max_string_length=2, max_integer_digits=2),
        )
        limit_error(
            {"a": 1, "b": 2, "c": 3},
            label="max_sequence_length",
            p=JsonPolicy(max_depth=2, max_nodes=20, max_string_length=2, max_integer_digits=2),
        )

    def test_parse_post_validation_catches_malicious_host_results(self) -> None:
        policy = JsonPolicy(max_depth=2, max_nodes=10, max_string_length=2, max_integer_digits=2)
        limits = ExecutionLimits(max_sequence_length=2, max_integer_bits=8)
        stdlib_policy = StdlibPolicy(json=policy)
        cycle: list[object] = []
        cycle.append(cycle)
        cases = [
            ([[[1]]], ExecutionLimitError, "max_depth"),
            ([1, 2, 3], ExecutionLimitError, "max_sequence_length"),
            ("abc", ExecutionLimitError, "max_string_length"),
            ({"abc": 1}, ExecutionLimitError, "max_string_length"),
            (100, ExecutionLimitError, "max_integer_digits"),
            (float("nan"), AkuuRuntimeError, None),
            (float("inf"), AkuuRuntimeError, None),
            ({"a": 1, 2: 3}, AkuuRuntimeError, None),
            ((1, 2), AkuuRuntimeError, None),
            (object(), AkuuRuntimeError, None),
            (cycle, AkuuRuntimeError, None),
        ]
        for value, expected_error, fragment in cases:
            with self.subTest(value=repr(value)):
                with mock.patch.object(
                    json_impl.json, "loads", return_value=value
                ) as loads:
                    with self.assertRaises(expected_error) as caught:
                        self.stdlib_call(
                            "json",
                            "parse",
                            "1",
                            limits=limits,
                            stdlib_policy=stdlib_policy,
                        )
                self.assertEqual(loads.call_count, 1)
                error = caught.exception
                if expected_error is AkuuRuntimeError:
                    assert isinstance(error, AkuuRuntimeError)
                    self.assertEqual(error.python_type, "ValueError")
                    self.assertTrue(error.message.startswith("json.parse():"))
                else:
                    assert isinstance(error, ExecutionLimitError)
                    if fragment is not None:
                        self.assertIn(fragment, str(error))
        with mock.patch.object(
            json_impl.json, "loads", return_value=[[[1]]]
        ):
            with self.assertRaises(ExecutionLimitError) as caught:  # depth 3 > 2
                self.stdlib_call(
                    "json",
                    "parse",
                    "1",
                    stdlib_policy=StdlibPolicy(
                        json=JsonPolicy(max_depth=2, max_nodes=50, max_string_length=50, max_integer_digits=50)
                    ),
                )
            self.assertIn("max_depth", str(caught.exception))
        # Bits limit is enforced by the post-parse defense layer too.
        with mock.patch.object(
            json_impl.json, "loads", return_value=100
        ):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "parse",
                    "1",
                    limits=ExecutionLimits(max_sequence_length=2, max_integer_bits=6),
                    stdlib_policy=StdlibPolicy(
                        json=JsonPolicy(max_depth=2, max_nodes=10, max_string_length=2, max_integer_digits=3)
                    ),
                )
            self.assertIn("max_integer_bits", str(caught.exception))

    def test_parse_host_parser_backstops_are_sanitized_and_mapped(self) -> None:
        for side_effect, expected_type, fragment in (
            (RecursionError("deep host recursion"), ExecutionLimitError, "recursion"),
            (ValueError("SECRET-HOST-VALUE"), AkuuRuntimeError, None),
            (OverflowError("SECRET-HOST-OVERFLOW"), AkuuRuntimeError, None),
            (RuntimeError("SECRET-HOST-RUNTIME"), AkuuRuntimeError, None),
            (TypeError("SECRET-HOST-TYPE"), AkuuRuntimeError, None),
        ):
            with self.subTest(side_effect=type(side_effect).__name__):
                with mock.patch.object(
                    json_impl.json, "loads", side_effect=side_effect
                ) as loads:
                    with self.assertRaises(expected_type) as caught:
                        self.stdlib_call("json", "parse", "1")
                self.assertEqual(loads.call_count, 1)
                error = caught.exception
                text = error.message if isinstance(error, AkuuRuntimeError) else str(error)
                self.assertNotIn("SECRET", text)
                self.assertNotIn("Traceback", text)
                if type(error) is AkuuRuntimeError:
                    self.assertEqual(error.python_type, "ValueError")
                    self.assertTrue(text.startswith("json.parse():"))
                else:
                    self.assertEqual(error.code, "AKU0005")
                    if fragment is not None:
                        self.assertIn(fragment, text)

    def test_parse_results_accessible_as_akuupy_values(self) -> None:
        source = (
            "soo_geli stdlib.json as j\n"
            "x = j.parse('{\"magac\": \"Aamu\", \"tirooyin\": [1, 2.5, true, null], \"ok\": false}')\n"
            "daabac(x[\"magac\"], x[\"tirooyin\"][0], x[\"tirooyin\"][1], x[\"tirooyin\"][2], x[\"tirooyin\"][3], x[\"ok\"])\n"
            "daabac(len(x), len(x[\"tirooyin\"]))\n"
            "daabac(j.stringify(x, indent=2))\n"
        )
        output = self.run_ak(source)
        self.assertEqual(
            output,
            "Aamu 1 2.5 True None False\n"
            "3 4\n"
            "{\n"
            '  "magac": "Aamu",\n'
            '  "tirooyin": [\n'
            "    1,\n"
            "    2.5,\n"
            "    true,\n"
            "    null\n"
            "  ],\n"
            '  "ok": false\n'
            "}\n",
        )


# ---------------------------------------------------------------------------
# stdlib.json — stringify
# ---------------------------------------------------------------------------

_OUTPUT_LIMIT_FRAGMENT = "xadka dhererka natiijada"


def _json_oracle(value: object, indent: int | None = None) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=False,
        indent=indent,
    )


class V05JsonStringifyTests(V05TestCase):
    @contextmanager
    def observe_emitter(self):
        original = json_impl._Emitter._append
        events: list[dict[str, object]] = []
        instances: list[object] = []

        def spy(emitter_self, piece):
            if not instances or instances[-1] is not emitter_self:
                instances.append(emitter_self)
            before = emitter_self.emitted
            length = len(piece)
            event = {
                "piece": piece,
                "length": length,
                "before": before,
                "budget": emitter_self.budget,
                "ok": False,
            }
            events.append(event)
            original(emitter_self, piece)
            event["ok"] = True
            event["after"] = emitter_self.emitted

        with mock.patch.object(json_impl._Emitter, "_append", spy):
            yield events, instances

    def assert_emitter_ok(
        self, events: list[dict[str, object]], budget: int, output: str
    ) -> None:
        self.assertTrue(events)
        for index, event in enumerate(events):
            self.assertTrue(event["ok"], index)
            self.assertEqual(event["budget"], budget)
            self.assertEqual(
                event["after"], event["before"] + event["length"], index
            )
            self.assertLessEqual(event["after"], budget, index)
        self.assertEqual(events[-1]["after"], len(output))
        self.assertEqual(
            "".join(event["piece"] for event in events), output
        )

    def assert_emitter_failed(
        self,
        events: list[dict[str, object]],
        instances: list[object],
        budget: int,
        error: BaseException,
    ) -> None:
        self.assertIsInstance(error, ExecutionLimitError)
        self.assertTrue(events)
        failed = events[-1]
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["budget"], budget)
        self.assertEqual(
            sum(
                event["length"]
                for event in events[:-1]  # type: ignore[misc]
                if event["ok"]
            ),
            failed["before"],
        )
        for event in events[:-1]:
            self.assertTrue(event["ok"])
            self.assertLessEqual(event["after"], budget)
            self.assertEqual(event["budget"], budget)
        self.assertGreater(
            failed["before"] + failed["length"], budget  # type: ignore[operator]
        )
        self.assertLessEqual(failed["before"], budget)  # type: ignore[arg-type]
        self.assertTrue(instances)
        emitter = instances[-1]
        self.assertEqual(emitter.parts, [])  # type: ignore[attr-defined]
        self.assertEqual(emitter.emitted, failed["before"])  # type: ignore[attr-defined]

    def test_stringify_oracle_scalars_containers_unicode_and_escapes(
        self,
    ) -> None:
        control_all = "".join(chr(code) for code in range(0x20))
        values: list[object] = [
            None,
            True,
            False,
            0,
            1,
            -1,
            123456789012345678901234567890,
            -123456789012345678901234567890,
            1.5,
            -0.0,
            0.0,
            1e20,
            1e-7,
            "",
            "hello",
            "Aamu",
            "é",
            "日本語",
            "مرحبا",
            "😀",
            "Soomaali العربية 日本語 😀",
            '"',
            "\\",
            "\b",
            "\f",
            "\n",
            "\r",
            "\t",
            "\x00",
            "\x01",
            "\x1f",
            "\x7f",
            control_all,
            'quote" slash\\ nl\n tab\t nul\x00',
            "\ud800",
            "\udfff",
            "a\ud800b😀",
            [],
            {},
            [[]],
            [1, 2.5, True, False, None, -0.0],
            (1, 2, 3),
            (),
            (1, (2, [3, {"a": (4,)}])),
            {
                "b": 1,
                "a": [1, 2],
                "magac": "Aamu",
                "unicode": "Soomaali العربية 日本語 😀",
                "escapes": "quote\" slash\\ nl\n tab\t nul\x00",
                "empty": "",
                "nested": {"x": {}, "y": [], "z": [True, None, -0.0]},
            },
        ]
        for indent in (None, 0, 1, 2, 4, 16):
            for index, value in enumerate(values):
                with self.subTest(indent=indent, index=index):
                    oracle = _json_oracle(value, indent)
                    kwargs = {} if indent is None else {"indent": indent}
                    output = self.stdlib_call(
                        "json", "stringify", value, kwargs=kwargs
                    )
                    self.assertIs(type(output), str)
                    self.assertEqual(output, oracle)
        # Explicit indent=None is the same as omitting indent.
        value = {"a": [1, 2]}
        self.assertEqual(
            self.stdlib_call(
                "json", "stringify", value, kwargs={"indent": None}
            ),
            _json_oracle(value, None),
        )
        # Insertion order is preserved, not sorted.
        ordered = {"z": 1, "a": 2, "m": 3}
        self.assertEqual(
            self.stdlib_call("json", "stringify", ordered),
            '{"z": 1, "a": 2, "m": 3}',
        )

    def test_stringify_type_indent_tuples_and_output_types(self) -> None:
        self.assertEqual(self.stdlib_call("json", "stringify", True), "true")
        self.assertEqual(self.stdlib_call("json", "stringify", False), "false")
        self.assertEqual(self.stdlib_call("json", "stringify", 1), "1")
        self.assertEqual(self.stdlib_call("json", "stringify", 0), "0")
        self.assertEqual(self.stdlib_call("json", "stringify", None), "null")
        self.assertEqual(
            self.stdlib_call("json", "stringify", (1, 2)), "[1, 2]"
        )
        self.assertEqual(self.stdlib_call("json", "stringify", ()), "[]")
        self.assertEqual(
            self.stdlib_call(
                "json", "stringify", (1, (2, [3, (4,)]))
            ),
            "[1, [2, [3, [4]]]]",
        )
        self.assertEqual(
            self.stdlib_call("json", "stringify", {"t": (1, 2)}),
            '{"t": [1, 2]}',
        )
        for indent in (0, 1, 2, 4, 16):
            with self.subTest(indent=indent):
                value = (1, {"a": (2, 3)}, [])
                self.assertEqual(
                    self.stdlib_call(
                        "json", "stringify", value, kwargs={"indent": indent}
                    ),
                    _json_oracle(value, indent),
                )
        for value in (None, True, 0, 1.5, "x", [], {}, [1], {"a": 1}):
            self.assertIs(
                type(self.stdlib_call("json", "stringify", value)), str
            )

    def test_stringify_indent_and_arity_validation(self) -> None:
        for bad in (True, False, "2", 2.0, 2.5, [], {}, (2,), object()):
            with self.subTest(indent=bad):
                error = self.assert_stdlib_error(
                    "json",
                    "stringify",
                    (1,),
                    AkuuRuntimeError,
                    python_type="TypeError",
                    kwargs={"indent": bad},
                )
                self.assertIn("indent", error.message)
                self.assertNotIn("Traceback", error.message)
        for bad in (-1, -2, 17, 100, 10**20):
            with self.subTest(indent=bad):
                error = self.assert_stdlib_error(
                    "json",
                    "stringify",
                    (1,),
                    AkuuRuntimeError,
                    python_type="ValueError",
                    kwargs={"indent": bad},
                )
                self.assertIn("0", error.message)
                self.assertIn("16", error.message)
                self.assertNotIn("Traceback", error.message)
        for indent in (0, 16):
            with self.subTest(valid_indent=indent):
                value = {"a": [1, {"b": 2}]}
                self.assertEqual(
                    self.stdlib_call(
                        "json", "stringify", value, kwargs={"indent": indent}
                    ),
                    _json_oracle(value, indent),
                )
        invalid_calls = [
            ((), {}),
            ((1, 2), {}),
            ((), {"indent": 2}),
            ((), {"value": 1, "indent": 2, "extra": 3}),
            ((1,), {"value": 2}),
            ((1,), {"extra": 2}),
            ((1,), {"indent": 2, "extra": 3}),
        ]
        for args, kwargs in invalid_calls:
            with self.subTest(args=args, kwargs=kwargs):
                self.assert_stdlib_error(
                    "json",
                    "stringify",
                    args,
                    AkuuRuntimeError,
                    python_type="TypeError",
                    kwargs=kwargs,
                )
        self.assertEqual(
            self.stdlib_call(
                "json",
                "stringify",
                kwargs={"value": {"a": 1}, "indent": 2},
            ),
            '{\n  "a": 1\n}',
        )

    def test_stringify_unsupported_types_and_keys_are_type_errors(self) -> None:
        values: list[object] = [
            set(),
            {1, 2},
            frozenset({1}),
            b"x",
            bytearray(b"x"),
            memoryview(b"x"),
            object(),
            types.SimpleNamespace(a=1),
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            complex(1, 2),
            json,
            print,
            type,
            ValueError("x"),
            [1, {"a": set()}],
            {"a": (1, object())},
            (1, [2, {3}]),
            {"ok": [1, 2], "bad": {1, 2}},
        ]
        for value in values:
            with self.subTest(value=type(value).__name__):
                error = self.assert_stdlib_error(
                    "json",
                    "stringify",
                    (value,),
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
                self.assertTrue(error.message.startswith("json.stringify():"))
                self.assertNotIn("JSON serializable", error.message)
                self.assertNotIn("Traceback", error.message)
                self.assertNotIn("Object of type", error.message)
        for key in (1, 0, True, False, None, 1.5, (1, 2), b"a"):
            with self.subTest(key=key):
                error = self.assert_stdlib_error(
                    "json",
                    "stringify",
                    ({key: "v"},),
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
                self.assertIn("fure", error.message)
                self.assertNotIn("Traceback", error.message)

    def test_stringify_unsupported_types_in_ak_are_catchable(self) -> None:
        source = (
            "soo_geli stdlib.json as j\n"
            "soo_geli stdlib.xisaab as x\n"
            "fasal Shay:\n"
            "    pass\n"
            "shay = Shay()\n"
            "isku_day:\n"
            "    daabac(j.stringify({1: 'a'}))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('key')\n"
            "isku_day:\n"
            "    daabac(j.stringify(shay))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('instance')\n"
            "isku_day:\n"
            "    daabac(j.stringify(Shay))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('class')\n"
            "isku_day:\n"
            "    daabac(j.stringify(x))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('module')\n"
            "isku_day:\n"
            "    daabac(j.stringify(x.sqrt))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('function')\n"
            "isku_day:\n"
            "    daabac(j.stringify({3, 4}))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('set')\n"
            "isku_day:\n"
            "    daabac(j.stringify([1, [2, {3}]]))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('nested')\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "key\ninstance\nclass\nmodule\nfunction\nset\nnested\n",
        )

    def test_stringify_cycles_raise_value_error_and_shared_refs_succeed(
        self,
    ) -> None:
        cycle_list: list[object] = []
        cycle_list.append(cycle_list)
        cycle_dict: dict[str, object] = {}
        cycle_dict["self"] = cycle_dict
        nested_cycle_list: list[object] = []
        nested_cycle_dict: dict[str, object] = {"a": nested_cycle_list}
        nested_cycle_list.append(nested_cycle_dict)
        tuple_list: list[object] = []
        tuple_cycle = (1, tuple_list)
        tuple_list.append(tuple_cycle)
        for value in (
            cycle_list,
            cycle_dict,
            nested_cycle_list,
            tuple_cycle,
            {"ok": 1, "bad": cycle_dict},
            [1, 2, cycle_list],
        ):
            with self.subTest(cycle=type(value).__name__):
                error = self.assert_stdlib_error(
                    "json",
                    "stringify",
                    (value,),
                    AkuuRuntimeError,
                    python_type="ValueError",
                )
                self.assertIn("cycle", error.message)
                self.assertNotIn("Traceback", error.message)
        # Cycles with very small output caps still fail with ValueError before
        # emission is attempted.
        with mock.patch.object(
            json_impl, "_Emitter", side_effect=AssertionError("emitter ran")
        ) as emitter:
            for value in (cycle_list, cycle_dict, tuple_cycle):
                with self.subTest(tiny_cap_cycle=type(value).__name__):
                    self.assert_stdlib_error(
                        "json",
                        "stringify",
                        (value,),
                        AkuuRuntimeError,
                        python_type="ValueError",
                        stdlib_policy=StdlibPolicy(
                            json=JsonPolicy(max_chars=1)
                        ),
                    )
            self.assertEqual(emitter.call_count, 0)
        # Reused non-cyclic references are allowed and serialized each time.
        shared_list = [1, 2]
        self.assertEqual(
            self.stdlib_call("json", "stringify", [shared_list, shared_list]),
            "[[1, 2], [1, 2]]",
        )
        shared_dict = {"x": 1, "y": [2]}
        shared_root = {"first": shared_dict, "second": shared_dict}
        self.assertEqual(
            self.stdlib_call("json", "stringify", shared_root),
            _json_oracle(shared_root, None),
        )
        self.assertEqual(
            self.stdlib_call(
                "json", "stringify", shared_root, kwargs={"indent": 2}
            ),
            _json_oracle(shared_root, 2),
        )
        shared_tuple = (1, (2, 3))
        self.assertEqual(
            self.stdlib_call(
                "json", "stringify", (shared_tuple, shared_tuple, shared_dict)
            ),
            _json_oracle((shared_tuple, shared_tuple, shared_dict), None),
        )
        leaf = {"v": 1}
        branch = {"l": leaf, "r": leaf}
        dag = [branch, branch, [leaf, leaf]]
        self.assertEqual(
            self.stdlib_call("json", "stringify", dag),
            _json_oracle(dag, None),
        )
        self.assertEqual(
            self.stdlib_call(
                "json", "stringify", dag, kwargs={"indent": 2}
            ),
            _json_oracle(dag, 2),
        )
        shared_empty_list: list[object] = []
        shared_empty_dict: dict[str, object] = {}
        self.assertEqual(
            self.stdlib_call(
                "json",
                "stringify",
                [shared_empty_list, shared_empty_list, shared_empty_dict],
            ),
            "[[], [], {}]",
        )

    def test_stringify_cycles_and_shared_refs_in_ak(self) -> None:
        source = (
            "soo_geli stdlib.json as j\n"
            "a = []\n"
            "a.append(a)\n"
            "isku_day:\n"
            "    daabac(j.stringify(a))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('list cycle', 'cycle' in e.args[0])\n"
            "d = {}\n"
            "d['self'] = d\n"
            "isku_day:\n"
            "    daabac(j.stringify(d))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('dict cycle', 'cycle' in e.args[0])\n"
            "b = [1, 2]\n"
            "daabac(j.stringify([b, b]))\n"
            "daabac(j.stringify({'x': b, 'y': b}, indent=0))\n"
        )
        expected_indent0 = _json_oracle({"x": [1, 2], "y": [1, 2]}, 0)
        self.assertEqual(
            self.run_ak(source),
            "list cycle True\n"
            "dict cycle True\n"
            "[[1, 2], [1, 2]]\n"
            f"{expected_indent0}\n",
        )

    def test_stringify_validation_precedes_output_cap_error(self) -> None:
        cycle: list[object] = []
        cycle.append(cycle)
        cases: list[tuple[object, JsonPolicy, ExecutionLimits | None, type[BaseException], str | None, str]] = [
            (cycle, JsonPolicy(max_chars=1), None, AkuuRuntimeError, "ValueError", "cycle"),
            (
                float("nan"),
                JsonPolicy(max_chars=1),
                None,
                AkuuRuntimeError,
                "ValueError",
                "NaN",
            ),
            (
                float("inf"),
                JsonPolicy(max_chars=1),
                None,
                AkuuRuntimeError,
                "ValueError",
                "NaN",
            ),
            (
                float("-inf"),
                JsonPolicy(max_chars=1),
                None,
                AkuuRuntimeError,
                "ValueError",
                "NaN",
            ),
            (
                {1, 2},
                JsonPolicy(max_chars=1),
                None,
                AkuuRuntimeError,
                "TypeError",
                "json.stringify()",
            ),
            (
                {1: 2},
                JsonPolicy(max_chars=1),
                None,
                AkuuRuntimeError,
                "TypeError",
                "fure",
            ),
            (
                object(),
                JsonPolicy(max_chars=1),
                None,
                AkuuRuntimeError,
                "TypeError",
                "json.stringify()",
            ),
            (
                [[1]],
                JsonPolicy(max_chars=1, max_depth=1),
                None,
                ExecutionLimitError,
                None,
                "max_depth",
            ),
            (
                [1, 2],
                JsonPolicy(max_chars=1, max_nodes=2),
                None,
                ExecutionLimitError,
                None,
                "max_nodes",
            ),
            (
                "abc",
                JsonPolicy(max_chars=1, max_string_length=2),
                None,
                ExecutionLimitError,
                None,
                "max_string_length",
            ),
            (
                {"abc": 1},
                JsonPolicy(max_chars=1, max_string_length=2),
                None,
                ExecutionLimitError,
                None,
                "max_string_length",
            ),
            (
                [1, 2, 3],
                JsonPolicy(max_chars=1),
                ExecutionLimits(max_sequence_length=2),
                ExecutionLimitError,
                None,
                "max_sequence_length",
            ),
            (
                12345,
                JsonPolicy(max_chars=1, max_integer_digits=4),
                None,
                ExecutionLimitError,
                None,
                "max_integer_digits",
            ),
            (
                2**64,
                JsonPolicy(max_chars=1),
                ExecutionLimits(max_integer_bits=64),
                ExecutionLimitError,
                None,
                "max_integer_bits",
            ),
        ]
        for value, policy, limits, error_type, python_type, fragment in cases:
            with self.subTest(fragment=fragment, value=type(value).__name__):
                with mock.patch.object(
                    json_impl,
                    "_Emitter",
                    side_effect=AssertionError("emitter must not run"),
                ) as emitter:
                    with self.assertRaises(error_type) as caught:
                        self.stdlib_call(
                            "json",
                            "stringify",
                            value,
                            stdlib_policy=StdlibPolicy(json=policy),
                            limits=limits,
                        )
                self.assertEqual(emitter.call_count, 0)
                error = caught.exception
                if python_type is not None:
                    assert isinstance(error, AkuuRuntimeError)
                    self.assertEqual(error.python_type, python_type)
                    self.assertIn(fragment, error.message)
                else:
                    assert isinstance(error, ExecutionLimitError)
                    self.assertEqual(error.code, "AKU0005")
                    self.assertIn(fragment, str(error))
        # Once validation passes, emitter is constructed and the output cap is
        # enforced during emission.
        with mock.patch.object(
            json_impl, "_Emitter", wraps=json_impl._Emitter
        ) as emitter_spy:
            self.assertEqual(
                self.stdlib_call(
                    "json",
                    "stringify",
                    1,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=1)),
                ),
                "1",
            )
            self.assertEqual(emitter_spy.call_count, 1)
            self.assert_stdlib_error(
                "json",
                "stringify",
                ("a",),
                ExecutionLimitError,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=1)),
                contains=(_OUTPUT_LIMIT_FRAGMENT,),
            )
            self.assertEqual(emitter_spy.call_count, 2)

    def test_stringify_output_cap_boundaries(self) -> None:
        cases: list[tuple[object, int | None]] = [
            (None, None),
            (True, None),
            (False, None),
            (0, None),
            (12, None),
            (1.5, None),
            (-0.0, None),
            (1e20, None),
            ("abc", None),
            ("", None),
            ("😀", None),
            ("\x00", None),
            ("\t", None),
            ([], None),
            ({}, None),
            ([1, 2], None),
            ({"a": 1}, None),
            ([1, 2], 0),
            ({"a": [1, {"b": 2}]}, 2),
            ({"a": [1, {"b": 2}]}, 4),
            ({"a": [1, {"b": 2}]}, 16),
            ((1, 2), None),
            ([[[[[1]]]]], 16),
        ]
        for value, indent in cases:
            with self.subTest(value=value, indent=indent):
                oracle = _json_oracle(value, indent)
                kwargs = {} if indent is None else {"indent": indent}
                exact = StdlibPolicy(
                    json=JsonPolicy(max_chars=len(oracle))
                )
                output = self.stdlib_call(
                    "json",
                    "stringify",
                    value,
                    kwargs=kwargs,
                    stdlib_policy=exact,
                )
                self.assertIs(type(output), str)
                self.assertEqual(output, oracle)
                self.assertEqual(len(output), len(oracle))
                if len(oracle) > 1:
                    too_small = StdlibPolicy(
                        json=JsonPolicy(max_chars=len(oracle) - 1)
                    )
                    self.assert_stdlib_error(
                        "json",
                        "stringify",
                        (value,),
                        ExecutionLimitError,
                        kwargs=kwargs,
                        stdlib_policy=too_small,
                        contains=(_OUTPUT_LIMIT_FRAGMENT,),
                    )
        # The output budget is min(max_chars, limits.max_sequence_length).
        for policy_chars, sequence_limit, ok in (
            (6, 100, True),
            (5, 100, False),
            (100, 6, True),
            (100, 5, False),
            (6, 6, True),
            (6, 5, False),
            (5, 6, False),
            (4, 4, False),
        ):
            with self.subTest(
                policy_chars=policy_chars, sequence_limit=sequence_limit, ok=ok
            ):
                policy = StdlibPolicy(
                    json=JsonPolicy(max_chars=policy_chars)
                )
                limits = ExecutionLimits(max_sequence_length=sequence_limit)
                if ok:
                    self.assertEqual(
                        self.stdlib_call(
                            "json",
                            "stringify",
                            [1, 2],
                            stdlib_policy=policy,
                            limits=limits,
                        ),
                        "[1, 2]",
                    )
                else:
                    self.assert_stdlib_error(
                        "json",
                        "stringify",
                        ([1, 2],),
                        ExecutionLimitError,
                        stdlib_policy=policy,
                        limits=limits,
                        contains=(_OUTPUT_LIMIT_FRAGMENT,),
                    )
        # Under max_sequence_length, effective validator bounds apply first.
        limits4 = ExecutionLimits(max_sequence_length=4)
        self.assert_stdlib_error(
            "json",
            "stringify",
            ("abcde",),
            ExecutionLimitError,
            limits=limits4,
            contains=("max_string_length",),
        )
        self.assert_stdlib_error(
            "json",
            "stringify",
            ("abcd",),
            ExecutionLimitError,
            limits=limits4,
            contains=(_OUTPUT_LIMIT_FRAGMENT,),
        )
        with mock.patch.object(
            json_impl, "_Emitter", side_effect=AssertionError("emitter ran")
        ) as emitter:
            self.assert_stdlib_error(
                "json",
                "stringify",
                ([1, 2, 3, 4],),
                ExecutionLimitError,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=100)),
                limits=ExecutionLimits(max_sequence_length=3),
                contains=("max_sequence_length",),
            )
            self.assertEqual(emitter.call_count, 0)
        self.assert_stdlib_error(
            "json",
            "stringify",
            ({"abcde": 1},),
            ExecutionLimitError,
            stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=100)),
            limits=limits4,
            contains=("max_string_length",),
        )

    def test_stringify_output_cap_uncatchable_in_ak(self) -> None:
        source = (
            "soo_geli stdlib.json as j\n"
            "isku_day:\n"
            "    daabac(j.stringify([1, 2]))\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n"
        )
        error = self.assert_ak_error(
            source,
            ExecutionLimitError,
            contains=(_OUTPUT_LIMIT_FRAGMENT,),
            stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=5)),
        )
        self.assertEqual(error.code, "AKU0005")

    def test_stringify_incremental_emitter_strings_and_controls(self) -> None:
        # Plain string exactly at and one over the cap.
        oracle = '"abc"'
        self.assertEqual(len(oracle), 5)
        policy5 = StdlibPolicy(json=JsonPolicy(max_chars=5))
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json", "stringify", "abc", stdlib_policy=policy5
            )
        self.assertEqual(output, oracle)
        self.assert_emitter_ok(events, 5, oracle)
        self.assertEqual(
            [event["piece"] for event in events], ['"', "a", "b", "c", '"']
        )
        policy4 = StdlibPolicy(json=JsonPolicy(max_chars=4))
        output = None
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                output = self.stdlib_call(
                    "json", "stringify", "abc", stdlib_policy=policy4
                )
        self.assertIsNone(output)
        self.assert_emitter_failed(events, instances, 4, caught.exception)
        self.assertEqual(
            [event["piece"] for event in events], ['"', "a", "b", "c", '"']
        )
        self.assertIn(_OUTPUT_LIMIT_FRAGMENT, str(caught.exception))

        # Three NUL characters expand to six characters each: 2 + 18 = 20.
        value = "\x00" * 3
        oracle = _json_oracle(value, None)
        self.assertEqual(len(oracle), 20)
        self.assertEqual(oracle, '"\\u0000\\u0000\\u0000"')
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                value,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=20)),
            )
        self.assertEqual(output, oracle)
        self.assert_emitter_ok(events, 20, oracle)
        self.assertEqual(
            [event["length"] for event in events], [1, 6, 6, 6, 1]
        )
        # Cap 18: the third NUL expansion (would reach 19) must be rejected
        # before it is appended.
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    value,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=18)),
                )
        self.assert_emitter_failed(events, instances, 18, caught.exception)
        self.assertEqual([event["length"] for event in events], [1, 6, 6, 6])
        self.assertEqual(events[-1]["before"], 13)
        self.assertEqual(events[-2]["after"], 13)
        self.assertFalse(events[-1]["ok"])
        # Cap 19: all content fits, the closing quote crosses the cap.
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    value,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=19)),
                )
        self.assert_emitter_failed(events, instances, 19, caught.exception)
        self.assertEqual(events[-1]["piece"], '"')
        self.assertEqual(events[-1]["before"], 19)

        # Adversarial 100 NULs: emission stops at the cap, never after
        # processing all 100 code points.
        long_nuls = "\x00" * 100
        long_oracle = _json_oracle(long_nuls, None)
        self.assertEqual(len(long_oracle), 602)
        with mock.patch.object(
            json_impl.json, "dumps", side_effect=AssertionError("dumps called")
        ) as dumps:
            with self.observe_emitter() as (events, instances):
                with self.assertRaises(ExecutionLimitError) as caught:
                    self.stdlib_call(
                        "json",
                        "stringify",
                        long_nuls,
                        stdlib_policy=StdlibPolicy(
                            json=JsonPolicy(max_chars=50)
                        ),
                    )
            self.assertEqual(dumps.call_count, 0)
        self.assert_emitter_failed(events, instances, 50, caught.exception)
        self.assertEqual(
            [event["length"] for event in events], [1] + [6] * 9
        )
        self.assertEqual(events[-1]["before"], 49)
        self.assertEqual(
            sum(event["length"] for event in events if event["ok"]), 49
        )
        # At the exact 602 cap it succeeds with one piece per NUL.
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                long_nuls,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=602)),
            )
        self.assertEqual(output, long_oracle)
        self.assert_emitter_ok(events, 602, long_oracle)
        self.assertEqual(len(events), 102)
        self.assertEqual(
            [event["length"] for event in events], [1] + [6] * 100 + [1]
        )

        # 100 quote characters expand to 2 characters each: 2 + 200 = 202.
        quotes = '"' * 100
        quotes_oracle = _json_oracle(quotes, None)
        self.assertEqual(len(quotes_oracle), 202)
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    quotes,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=20)),
                )
        self.assert_emitter_failed(events, instances, 20, caught.exception)
        self.assertEqual([event["length"] for event in events], [1] + [2] * 10)
        self.assertEqual(events[-1]["before"], 19)
        self.assertEqual(events[-1]["piece"], '\\"')

        # Mixed simple escapes and control escapes stay bounded per piece.
        mixed = '"\\\b\f\n\r\t\x01\x1f'
        mixed_oracle = _json_oracle(mixed, None)
        self.assertEqual(len(mixed_oracle), 28)
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                mixed,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=28)),
            )
        self.assertEqual(output, mixed_oracle)
        self.assert_emitter_ok(events, 28, mixed_oracle)
        self.assertTrue(all(event["length"] <= 6 for event in events))
        pieces = [event["piece"] for event in events]
        for expected_piece in ('\\"', "\\\\", "\\b", "\\f", "\\n", "\\r", "\\t", "\\u0001", "\\u001f"):
            self.assertIn(expected_piece, pieces)
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    mixed,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=27)),
                )
        self.assert_emitter_failed(events, instances, 27, caught.exception)
        self.assertEqual(events[-1]["piece"], '"')
        self.assertEqual(events[-1]["before"], 27)

    def test_stringify_incremental_emitter_indentation_and_numbers(self) -> None:
        # Indentation is emitted in bounded chunks and charged per append.
        deep = [[[[[1]]]]]
        oracle = _json_oracle(deep, 16)
        policy_exact = StdlibPolicy(
            json=JsonPolicy(max_chars=len(oracle))
        )
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                deep,
                kwargs={"indent": 16},
                stdlib_policy=policy_exact,
            )
        self.assertEqual(output, oracle)
        self.assert_emitter_ok(events, len(oracle), oracle)
        space_pieces = [
            event["piece"]
            for event in events
            if set(event["piece"]) == {" "}
        ]
        self.assertTrue(space_pieces)
        self.assertTrue(all(len(piece) <= 64 for piece in space_pieces))
        self.assertIn(" " * 64, space_pieces)
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    deep,
                    kwargs={"indent": 16},
                    stdlib_policy=StdlibPolicy(
                        json=JsonPolicy(max_chars=len(oracle) - 1)
                    ),
                )
        self.assert_emitter_failed(
            events, instances, len(oracle) - 1, caught.exception
        )

        # 41-digit integer is emitted in base-1e9 chunks, each <= 9 chars.
        big = 10**40
        big_text = "1" + "0" * 40
        self.assertEqual(len(big_text), 41)
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                big,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=41)),
            )
        self.assertEqual(output, big_text)
        self.assert_emitter_ok(events, 41, big_text)
        self.assertEqual(
            [event["piece"] for event in events],
            ["10000", "000000000", "000000000", "000000000", "000000000"],
        )
        self.assertTrue(all(event["length"] <= 9 for event in events))
        self.assertNotIn(big_text, [event["piece"] for event in events])
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    big,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=40)),
                )
        self.assert_emitter_failed(events, instances, 40, caught.exception)
        self.assertEqual(
            [event["piece"] for event in events],
            ["10000", "000000000", "000000000", "000000000", "000000000"],
        )
        self.assertEqual(events[-1]["before"], 32)
        self.assertEqual(events[-1]["length"], 9)
        self.assertEqual(
            sum(event["length"] for event in events if event["ok"]), 32
        )

        # Negative integers charge the sign separately, then the chunks.
        negative_text = "-" + big_text
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                -big,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=42)),
            )
        self.assertEqual(output, negative_text)
        self.assert_emitter_ok(events, 42, negative_text)
        self.assertEqual(
            [event["piece"] for event in events],
            ["-", "10000", "000000000", "000000000", "000000000", "000000000"],
        )
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    -big,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=41)),
                )
        self.assert_emitter_failed(events, instances, 41, caught.exception)
        self.assertEqual(events[-1]["before"], 33)
        self.assertEqual(events[-1]["length"], 9)

        # Fixed literal text and float text are charged before append.
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                1e20,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=5)),
            )
        self.assertEqual(output, "1e+20")
        self.assert_emitter_ok(events, 5, "1e+20")
        self.assertEqual([event["piece"] for event in events], ["1e+20"])
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    1e20,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=4)),
                )
        self.assert_emitter_failed(events, instances, 4, caught.exception)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["piece"], "1e+20")
        self.assertEqual(events[0]["before"], 0)
        self.assertEqual(events[0]["length"], 5)
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    None,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=3)),
                )
        self.assert_emitter_failed(events, instances, 3, caught.exception)
        self.assertEqual(events[0]["piece"], "null")
        self.assertEqual(events[0]["before"], 0)
        self.assertEqual(events[0]["length"], 4)
        # Composite values charge every structural piece too.
        value = [1.5, 2.5]
        oracle = _json_oracle(value, None)
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                value,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=len(oracle))),
            )
        self.assertEqual(output, oracle)
        self.assert_emitter_ok(events, len(oracle), oracle)
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json",
                    "stringify",
                    value,
                    stdlib_policy=StdlibPolicy(
                        json=JsonPolicy(max_chars=len(oracle) - 1)
                    ),
                )
        self.assert_emitter_failed(
            events, instances, len(oracle) - 1, caught.exception
        )

    def test_stringify_string_emits_per_code_point_no_unbounded_fragment(
        self,
    ) -> None:
        value = "a" * 200 + '"' + "\\" + "\x00"
        oracle = _json_oracle(value, None)
        with self.observe_emitter() as (events, instances):
            output = self.stdlib_call(
                "json",
                "stringify",
                value,
                stdlib_policy=StdlibPolicy(
                    json=JsonPolicy(max_chars=len(oracle))
                ),
            )
        self.assertEqual(output, oracle)
        self.assert_emitter_ok(events, len(oracle), oracle)
        self.assertEqual(len(events), 205)
        self.assertEqual(events[0]["piece"], '"')
        self.assertEqual(
            [event["piece"] for event in events[1:201]], ["a"] * 200
        )
        self.assertEqual(
            [event["piece"] for event in events[-5:]],
            ["a", '\\"', "\\\\", "\\u0000", '"'],
        )
        self.assertTrue(all(event["length"] <= 6 for event in events))
        with self.observe_emitter() as (events, instances):
            with self.assertRaises(ExecutionLimitError) as caught:
                self.stdlib_call(
                    "json", "stringify", value,
                    stdlib_policy=StdlibPolicy(
                        json=JsonPolicy(max_chars=len(oracle) - 5)
                    ),
                )
        self.assert_emitter_failed(
            events, instances, len(oracle) - 5, caught.exception
        )
        self.assertEqual(instances[-1].parts, [])

    def test_stringify_limits_depth_nodes_strings_containers_and_ints(
        self,
    ) -> None:
        # Depth boundary: root container = depth 1, max_depth=3.
        policy_depth = JsonPolicy(max_depth=3)
        for value in (
            1,
            [],
            [[]],
            [[[]]],
            {},
            {"a": {"b": {"c": 1}}},
            (1, (2, (3,))),
        ):
            with self.subTest(depth_accept=repr(value)):
                self.stdlib_call(
                    "json", "stringify", value,
                    stdlib_policy=StdlibPolicy(json=policy_depth),
                )
        for value in (
            [[[[]]]],
            {"a": {"b": {"c": {"d": 1}}}},
            (1, (2, (3, (4,)))),
        ):
            with self.subTest(depth_reject=repr(value)):
                with mock.patch.object(
                    json_impl, "_Emitter", side_effect=AssertionError("emitter ran")
                ) as emitter:
                    self.assert_stdlib_error(
                        "json", "stringify", (value,), ExecutionLimitError,
                        stdlib_policy=StdlibPolicy(json=policy_depth),
                        contains=("max_depth",),
                    )
                    self.assertEqual(emitter.call_count, 0)
        policy_depth1 = JsonPolicy(max_depth=1)
        for value, ok in (
            (1, True),
            ([], True),
            ([1], True),
            ({"a": 1}, True),
            ((), True),
            ([[1]], False),
            ({"a": {}}, False),
            ({"a": []}, False),
            ((1, (2,)), False),
        ):
            with self.subTest(max_depth1=repr(value), ok=ok):
                if ok:
                    self.stdlib_call(
                        "json", "stringify", value,
                        stdlib_policy=StdlibPolicy(json=policy_depth1),
                    )
                else:
                    self.assert_stdlib_error(
                        "json", "stringify", (value,), ExecutionLimitError,
                        stdlib_policy=StdlibPolicy(json=policy_depth1),
                        contains=("max_depth",),
                    )

        # Node counting (values + object keys), for tuples too.
        node_cases = [
            (None, 1),
            ([], 1),
            ({}, 1),
            ([1, 2], 3),
            ((1, 2), 3),
            ({"a": 1}, 3),
            ("abc", 1),
            ([[]], 2),
            ({"a": []}, 3),
            ({"a": [1, 2]}, 5),
            ({"a": {"b": 2}, "c": 3}, 7),
            ({"a": 0, "b": 0, "c": 0, "d": 0}, 9),
        ]
        for value, nodes in node_cases:
            with self.subTest(nodes=nodes, value=value):
                self.stdlib_call(
                    "json", "stringify", value,
                    stdlib_policy=StdlibPolicy(json=JsonPolicy(max_nodes=nodes)),
                )
                if nodes > 1:
                    with mock.patch.object(
                        json_impl, "_Emitter", side_effect=AssertionError("emitter ran")
                    ) as emitter:
                        self.assert_stdlib_error(
                            "json", "stringify", (value,), ExecutionLimitError,
                            stdlib_policy=StdlibPolicy(
                                json=JsonPolicy(max_nodes=nodes - 1)
                            ),
                            contains=("max_nodes",),
                        )
                        self.assertEqual(emitter.call_count, 0)

        # String and key length boundaries (code points).
        policy_string = JsonPolicy(max_string_length=3)
        for value in ("abc", {"abc": 0}, ["abc"], {"k": "abc"}):
            with self.subTest(string_accept=value):
                self.stdlib_call(
                    "json", "stringify", value,
                    stdlib_policy=StdlibPolicy(json=policy_string),
                )
        for value in ("abcd", {"abcd": 0}, ["abcd"], {"k": "abcd"}, {"k": ["abcd"]}):
            with self.subTest(string_reject=value):
                self.assert_stdlib_error(
                    "json", "stringify", (value,), ExecutionLimitError,
                    stdlib_policy=StdlibPolicy(json=policy_string),
                    contains=("max_string_length",),
                )

        # Integer decimal digit boundary (sign excluded).
        policy_digits = JsonPolicy(max_integer_digits=5)
        for value in (0, 9, -9, 99999, -99999, 10**5 - 1, -(10**5 - 1)):
            with self.subTest(int_accept=value):
                output = self.stdlib_call(
                    "json", "stringify", value,
                    stdlib_policy=StdlibPolicy(json=policy_digits),
                )
                self.assertEqual(output, str(value))
        for value in (100000, -100000, 10**5, -(10**5)):
            with self.subTest(int_reject=value):
                with mock.patch.object(
                    json_impl, "_Emitter", side_effect=AssertionError("emitter ran")
                ) as emitter:
                    self.assert_stdlib_error(
                        "json", "stringify", (value,), ExecutionLimitError,
                        stdlib_policy=StdlibPolicy(json=policy_digits),
                        contains=("max_integer_digits",),
                    )
                    self.assertEqual(emitter.call_count, 0)
        policy_digit1 = JsonPolicy(max_integer_digits=1)
        for value, ok in ((0, True), (9, True), (-9, True), (10, False), (-10, False)):
            with self.subTest(digit1=value, ok=ok):
                if ok:
                    self.assertEqual(
                        self.stdlib_call(
                            "json", "stringify", value,
                            stdlib_policy=StdlibPolicy(json=policy_digit1),
                        ),
                        str(value),
                    )
                else:
                    self.assert_stdlib_error(
                        "json", "stringify", (value,), ExecutionLimitError,
                        stdlib_policy=StdlibPolicy(json=policy_digit1),
                        contains=("max_integer_digits",),
                    )

        # Integer bit boundary enforced before emission.
        limits_bits = ExecutionLimits(max_integer_bits=10)
        for value in (0, 1, -1, 1023, -1023, 512, -512):
            with self.subTest(bits_accept=value):
                self.assertEqual(
                    self.stdlib_call(
                        "json", "stringify", value, limits=limits_bits
                    ),
                    str(value),
                )
        for value in (1024, -1024, 2048, 10**20):
            with self.subTest(bits_reject=value):
                with mock.patch.object(
                    json_impl, "_Emitter", side_effect=AssertionError("emitter ran")
                ) as emitter:
                    self.assert_stdlib_error(
                        "json", "stringify", (value,), ExecutionLimitError,
                        limits=limits_bits,
                        contains=("max_integer_bits",),
                    )
                    self.assertEqual(emitter.call_count, 0)
        limits_bit1 = ExecutionLimits(max_integer_bits=1)
        for value, ok in ((0, True), (1, True), (-1, True), (2, False), (-2, False)):
            with self.subTest(bit1=value, ok=ok):
                if ok:
                    self.stdlib_call(
                        "json", "stringify", value, limits=limits_bit1
                    )
                else:
                    self.assert_stdlib_error(
                        "json", "stringify", (value,), ExecutionLimitError,
                        limits=limits_bit1,
                        contains=("max_integer_bits",),
                    )

    def test_stringify_validator_direct_boundaries(self) -> None:
        policy = JsonPolicy(
            max_depth=2,
            max_nodes=10,
            max_string_length=2,
            max_integer_digits=2,
            max_chars=1000,
        )
        limits = ExecutionLimits(max_sequence_length=2, max_integer_bits=8)
        for value in (
            None,
            True,
            False,
            0,
            -99,
            1.5,
            "ab",
            [],
            [1, 2],
            {},
            {"a": 1},
            [[]],
            (1, 2),
        ):
            with self.subTest(accept=repr(value)):
                json_impl._StringifyValidator(policy, limits).run(value)

        def limit_error(
            value: object,
            *,
            label: str,
            p: JsonPolicy | None = None,
            l: ExecutionLimits | None = None,
        ) -> None:
            validator = json_impl._StringifyValidator(p or policy, l or limits)
            with self.assertRaises(json_impl._JsonLimitExceeded) as caught:
                validator.run(value)
            self.assertIn(label, str(caught.exception))

        limit_error([[[1]]], label="max_depth")
        limit_error(
            [1, 2],
            label="max_nodes",
            p=JsonPolicy(
                max_depth=2,
                max_nodes=2,
                max_string_length=2,
                max_integer_digits=2,
            ),
        )
        limit_error(
            {"a": 1},
            label="max_nodes",
            p=JsonPolicy(
                max_depth=2,
                max_nodes=2,
                max_string_length=2,
                max_integer_digits=2,
            ),
        )
        limit_error("abc", label="max_string_length")
        limit_error({"abc": 1}, label="max_string_length")
        limit_error([1, 2, 3], label="max_sequence_length")
        limit_error({"a": 1, "b": 2, "c": 3}, label="max_sequence_length")
        limit_error((1, 2, 3), label="max_sequence_length")
        limit_error(100, label="max_integer_digits")
        limit_error(
            200,
            label="max_integer_bits",
            p=JsonPolicy(
                max_depth=2,
                max_nodes=10,
                max_string_length=2,
                max_integer_digits=3,
            ),
            l=ExecutionLimits(max_sequence_length=2, max_integer_bits=7),
        )
        # Effective string bound min(max_string_length, max_sequence_length).
        min_policy = JsonPolicy(
            max_depth=2,
            max_nodes=10,
            max_string_length=100,
            max_integer_digits=2,
        )
        min_limits = ExecutionLimits(max_sequence_length=2, max_integer_bits=8)
        for value in ("ab", {"ab": 1}, ["ab"]):
            json_impl._StringifyValidator(min_policy, min_limits).run(value)
        for value in ("abc", {"abc": 1}, ["abc"]):
            with self.subTest(effective_min=repr(value)):
                with self.assertRaises(json_impl._JsonLimitExceeded) as caught:
                    json_impl._StringifyValidator(
                        min_policy, min_limits
                    ).run(value)
                self.assertIn("max_string_length", str(caught.exception))

        # Exact container bound equals limits.max_sequence_length.
        container_policy = JsonPolicy(
            max_depth=10,
            max_nodes=100,
            max_string_length=10,
            max_integer_digits=2,
        )
        container_limits = ExecutionLimits(
            max_sequence_length=3, max_integer_bits=8
        )
        for value in (
            [1, 2, 3],
            (1, 2, 3),
            {"a": 1, "b": 2, "c": 3},
            [[1, 2, 3], [1, 2, 3], [1, 2, 3]],
        ):
            json_impl._StringifyValidator(
                container_policy, container_limits
            ).run(value)
        for value in (
            [1, 2, 3, 4],
            (1, 2, 3, 4),
            {"a": 1, "b": 2, "c": 3, "d": 4},
            [[1, 2, 3, 4]],
        ):
            with self.subTest(container_reject=repr(value)):
                with self.assertRaises(json_impl._JsonLimitExceeded) as caught:
                    json_impl._StringifyValidator(
                        container_policy, container_limits
                    ).run(value)
                self.assertIn("max_sequence_length", str(caught.exception))

        # Syntax/type-level failures are distinct internal classes.
        cycle: list[object] = []
        cycle.append(cycle)
        cycle_dict: dict[str, object] = {}
        cycle_dict["a"] = cycle_dict
        for value in (float("nan"), float("inf"), cycle, cycle_dict):
            with self.subTest(syntax=type(value).__name__):
                with self.assertRaises(json_impl._JsonSyntaxError):
                    json_impl._StringifyValidator(policy, limits).run(value)
        for value in (
            set(),
            {"a", "b"},
            b"x",
            object(),
            (1, object()),
            {1: 2},
            {True: 1},
            {None: 1},
        ):
            with self.subTest(type_error=type(value).__name__):
                with self.assertRaises(json_impl._JsonTypeError):
                    json_impl._StringifyValidator(policy, limits).run(value)
        # Shared non-cyclic references pass the active-path cycle check.
        shared = ["a"]
        json_impl._StringifyValidator(policy, limits).run([shared, shared])

    def test_stringify_exact_types_reject_subclasses(self) -> None:
        class MyInt(int):
            pass

        class MyFloat(float):
            pass

        class MyStr(str):
            pass

        class MyList(list):
            pass

        class MyTuple(tuple):
            pass

        class MyDict(dict):
            pass

        for value in (
            MyInt(5),
            MyFloat(1.5),
            MyStr("x"),
            MyList([1]),
            MyTuple((1, 2)),
            MyDict({"a": 1}),
            {"k": MyInt(1)},
            {"k": MyStr("v")},
            (MyInt(1),),
        ):
            with self.subTest(subclass=type(value).__name__):
                self.assert_stdlib_error(
                    "json", "stringify", (value,),
                    AkuuRuntimeError, python_type="TypeError",
                )
        self.assert_stdlib_error(
            "json", "stringify", ({MyStr("a"): 1},),
            AkuuRuntimeError, python_type="TypeError",
            contains=("fure",),
        )
        self.assertEqual(self.stdlib_call("json", "stringify", True), "true")
        self.assertEqual(self.stdlib_call("json", "stringify", 1), "1")
        self.assertEqual(self.stdlib_call("json", "stringify", False), "false")
        self.assertEqual(self.stdlib_call("json", "stringify", 0), "0")

    def test_stringify_ak_roundtrip_indent_and_unicode(self) -> None:
        xog = {"magac": "Aamu", "xisaab": [1, 2, 3], "ok": True, "waxba": None}
        unicode_dict = {"x": "😀 العربية 日本語"}
        source = (
            "soo_geli stdlib.json as j\n"
            "xog = {'magac': 'Aamu', 'xisaab': [1, 2, 3], 'ok': Run, 'waxba': None}\n"
            "qoraal = j.stringify(xog)\n"
            "daabac(qoraal)\n"
            "daabac(qoraal == j.stringify(j.parse(qoraal)))\n"
            "daabac(j.stringify(xog, indent=2))\n"
            "daabac(j.stringify((1, 2), indent=0))\n"
            "daabac(j.stringify(value=xog, indent=None))\n"
            "daabac(j.stringify(j.parse(j.stringify((1, 2)))))\n"
            "daabac(j.stringify({'x': '😀 العربية 日本語'}))\n"
        )
        expected = (
            _json_oracle(xog, None) + "\n"
            + "True\n"
            + _json_oracle(xog, 2) + "\n"
            + _json_oracle((1, 2), 0) + "\n"
            + _json_oracle(xog, None) + "\n"
            + "[1, 2]\n"
            + _json_oracle(unicode_dict, None) + "\n"
        )
        self.assertEqual(self.run_ak(source), expected)
        self.assertNotIn("\\u", _json_oracle(unicode_dict, None))
        self.assertNotIn("\\ud83d", _json_oracle(unicode_dict, None))

    def test_stringify_ak_argument_errors_are_catchable(self) -> None:
        source = (
            "soo_geli stdlib.json as j\n"
            "isku_day:\n"
            "    daabac(j.stringify())\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('no args')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, 2))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('positional indent')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, indent=Run))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('bool indent')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, indent='2'))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('str indent')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, indent=2.0))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('float indent')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, indent=17))\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac('range high')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, indent=-1))\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac('range low')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, foo=2))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('unknown kw')\n"
            "isku_day:\n"
            "    daabac(j.stringify(indent=2))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('missing value')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, value=2))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('positional plus value')\n"
            "isku_day:\n"
            "    daabac(j.stringify(1, indent=2, extra=3))\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('extra kw')\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "no args\npositional indent\nbool indent\nstr indent\n"
            "float indent\nrange high\nrange low\nunknown kw\n"
            "missing value\npositional plus value\nextra kw\n",
        )

    def test_stringify_ak_limits_uncatchable(self) -> None:
        cases = [
            (
                StdlibPolicy(json=JsonPolicy(max_depth=2)),
                None,
                "j.stringify([[[1]]])",
                "max_depth",
            ),
            (
                StdlibPolicy(json=JsonPolicy(max_nodes=3)),
                None,
                "j.stringify([1, 2, 3])",
                "max_nodes",
            ),
            (
                StdlibPolicy(json=JsonPolicy(max_string_length=2)),
                None,
                "j.stringify('abc')",
                "max_string_length",
            ),
            (
                StdlibPolicy(json=JsonPolicy(max_integer_digits=4)),
                None,
                "j.stringify(12345)",
                "max_integer_digits",
            ),
            (
                None,
                ExecutionLimits(max_integer_bits=8),
                "j.stringify(1000)",
                "cabbirka tirooyinka",
            ),
            (
                None,
                ExecutionLimits(max_sequence_length=2),
                "j.stringify([1, 2, 3])",
                "dhererka xogta",
            ),
            (
                StdlibPolicy(json=JsonPolicy(max_chars=4)),
                None,
                "j.stringify([1, 2])",
                _OUTPUT_LIMIT_FRAGMENT,
            ),
        ]
        for stdlib_policy, limits, expression, fragment in cases:
            with self.subTest(fragment=fragment, expression=expression):
                source = (
                    "soo_geli stdlib.json as j\n"
                    "isku_day:\n"
                    f"    daabac({expression})\n"
                    "haddii_qalad_dhaco ExecutionLimitError:\n"
                    "    daabac('must not catch')\n"
                )
                error = self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    contains=(fragment,),
                    stdlib_policy=stdlib_policy,
                    limits=limits,
                )
                self.assertEqual(error.code, "AKU0005")
        # A tiny cap with an otherwise structural error still reports the
        # structural problem, not the output cap.
        source = (
            "soo_geli stdlib.json as j\n"
            "a = []\n"
            "a.append(a)\n"
            "isku_day:\n"
            "    daabac(j.stringify(a))\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac('caught cycle')\n"
        )
        self.assertEqual(
            self.run_ak(
                source,
                stdlib_policy=StdlibPolicy(json=JsonPolicy(max_chars=1)),
            ),
            "caught cycle\n",
        )

    def test_stringify_no_json_dumps_full_value_or_user_strings(self) -> None:
        values = [
            {"a": [1, 2, 3], "b": {"c": "quote\" slash\\ newline\n"}},
            "user string with \x00 and \" and \\ and 😀",
            {"key\"\\\x01": "value\x00\t"},
            [("tuples", 1.5, True, None, -0.0)],
            "x" * 500,
            {"k" * 100: "v" * 100},
        ]
        for value in values:
            for indent in (None, 2, 16):
                with self.subTest(
                    value=type(value).__name__, indent=indent
                ):
                    oracle = _json_oracle(value, indent)
                    kwargs = {} if indent is None else {"indent": indent}
                    with mock.patch.object(
                        json_impl.json,
                        "dumps",
                        side_effect=AssertionError("json.dumps called"),
                    ) as dumps:
                        output = self.stdlib_call(
                            "json", "stringify", value, kwargs=kwargs
                        )
                    self.assertEqual(dumps.call_count, 0)
                    self.assertEqual(output, oracle)

    def test_stringify_host_backstops_sanitized_and_recursion_mapped(
        self,
    ) -> None:
        for side_effect, expected_type, fragment in (
            (RecursionError("host recursion SECRET"), ExecutionLimitError, "recursion"),
            (ValueError("SECRET-HOST-VALUE"), AkuuRuntimeError, None),
            (RuntimeError("SECRET-HOST-RUNTIME"), AkuuRuntimeError, None),
            (TypeError("SECRET-HOST-TYPE"), AkuuRuntimeError, None),
            (OverflowError("SECRET-HOST-OVERFLOW"), AkuuRuntimeError, None),
        ):
            with self.subTest(stage="emitter", exc=type(side_effect).__name__):
                with mock.patch.object(
                    json_impl._Emitter, "run", side_effect=side_effect
                ):
                    with self.assertRaises(expected_type) as caught:
                        self.stdlib_call("json", "stringify", [1, 2, 3])
                error = caught.exception
                text = (
                    error.message
                    if isinstance(error, AkuuRuntimeError)
                    else str(error)
                )
                self.assertNotIn("SECRET", text)
                self.assertNotIn("Traceback", text)
                if type(error) is AkuuRuntimeError:
                    self.assertEqual(error.python_type, "ValueError")
                    self.assertTrue(text.startswith("json.stringify():"))
                else:
                    self.assertEqual(error.code, "AKU0005")
                    if fragment is not None:
                        self.assertIn(fragment, text)
            with self.subTest(stage="validator", exc=type(side_effect).__name__):
                with mock.patch.object(
                    json_impl._StringifyValidator, "run", side_effect=side_effect
                ):
                    with self.assertRaises(expected_type) as caught:
                        self.stdlib_call("json", "stringify", [1, 2, 3])
                error = caught.exception
                text = (
                    error.message
                    if isinstance(error, AkuuRuntimeError)
                    else str(error)
                )
                self.assertNotIn("SECRET", text)
                self.assertNotIn("Traceback", text)
                if type(error) is AkuuRuntimeError:
                    self.assertEqual(error.python_type, "ValueError")
                    self.assertTrue(text.startswith("json.stringify():"))
                else:
                    self.assertEqual(error.code, "AKU0005")
                    if fragment is not None:
                        self.assertIn(fragment, text)

    def test_stringify_lone_surrogates_are_pure_str_without_encoding(
        self,
    ) -> None:
        s = "a" + chr(0xD800) + "😀" + chr(0xDFFF) + "b"
        oracle = _json_oracle(s, None)
        self.assertEqual(oracle, '"' + s + '"')
        output = self.stdlib_call("json", "stringify", s)
        self.assertIs(type(output), str)
        self.assertEqual(output, oracle)
        self.assertEqual(len(output), len(s) + 2)
        for indent in (0, 2):
            self.assertEqual(
                self.stdlib_call(
                    "json", "stringify", {"k": s}, kwargs={"indent": indent}
                ),
                _json_oracle({"k": s}, indent),
            )
        parsed, error, calls = self.parse_counted(output)
        self.assertIsNone(error)
        self.assertEqual(calls, 1)
        self.assertEqual(parsed, s)
        raw_json = '"' + chr(0xD800) + '"'
        parsed = self.stdlib_call("json", "parse", raw_json)
        self.assertIs(type(parsed), str)
        self.assertEqual(parsed, chr(0xD800))
        output_one = self.stdlib_call(
            "json", "stringify", chr(0xD800)
        )
        self.assertEqual(output_one, '"' + chr(0xD800) + '"')
        self.assertEqual(len(output_one), 3)
        lone_key = {chr(0xD800): 1}
        self.assertEqual(
            self.stdlib_call("json", "stringify", lone_key),
            '{"' + chr(0xD800) + '": 1}',
        )


# ---------------------------------------------------------------------------
# stdlib.json — containment and pure in-memory boundaries
# ---------------------------------------------------------------------------


class V05JsonSecurityTests(V05TestCase):
    def test_json_values_expose_no_host_objects_or_dunder_attributes(
        self,
    ) -> None:
        result = self.stdlib_call(
            "json",
            "parse",
            '{"a": [1, "s", true, null, 2.5, {"b": []}]}',
        )
        self.assertIs(type(result), dict)
        self.assertIs(type(result["a"]), list)
        self.assertIs(type(result["a"][0]), int)
        self.assertIs(type(result["a"][1]), str)
        self.assertIs(type(result["a"][2]), bool)
        self.assertIs(type(result["a"][3]), type(None))
        self.assertIs(type(result["a"][4]), float)
        self.assertIs(type(result["a"][5]), dict)
        self.assertIs(type(result["a"][5]["b"]), list)
        expressions = [
            "x.__class__",
            "x['a'].__class__",
            "x['a'][0].__class__",
            "x['a'][1].__class__",
            "x['a'][1].upper.__class__",
            "j.parse.__class__",
            "j.stringify.__class__",
            "j.__class__",
            "x.keys.__class__",
        ]
        for expression in expressions:
            with self.subTest(expression=expression):
                source = (
                    "soo_geli stdlib.json as j\n"
                    "x = j.parse('{\"a\": [1, \"s\", true, null, 2.5]}')\n"
                    "isku_day:\n"
                    f"    daabac({expression})\n"
                    "haddii_qalad_dhaco Exception:\n"
                    "    daabac('must not catch')\n"
                )
                self.assert_ak_error(source, SecurityError)
        for expression in (
            "x.read",
            "j.read",
            "j.write",
            "j.loads",
            "j.dumps",
            "j.encoder",
            "j.decoder",
            "j.JSONDecoder",
            "j.json",
        ):
            with self.subTest(expression=expression):
                imports = (
                    "soo_geli stdlib.json as j\n"
                    "x = j.parse('{\"a\": 1}')\n"
                )
                error = self.assert_ak_error(
                    imports + f"daabac({expression})\n",
                    AkuuRuntimeError,
                )
                self.assertIs(type(error), AkuuRuntimeError)
                self.assertEqual(error.python_type, "AttributeError")
        self.assert_ak_error(
            "soo_geli stdlib.json as j\ndaabac(j.__dict__)\n",
            SecurityError,
        )

    def test_json_errors_never_leak_raw_host_text_or_content(self) -> None:
        secret = "SECRET-CONTENT-DO-NOT-ECHO"
        cases = [
            ("parse", ("[" + secret,), None),
            ("parse", ('{"a": 1, "a": 2}',), None),
            ("parse", ("1e400",), None),
            ("parse", ("NaN",), None),
            ("parse", (123,), None),
            ("stringify", ({secret, "x"},), None),
            ("stringify", ({1: secret},), None),
            ("stringify", (float("nan"),), None),
            ("stringify", (float("inf"),), None),
            ("stringify", ("x",), {"indent": 17}),
        ]
        for function, args, kwargs in cases:
            with self.subTest(function=function, args=args):
                with self.assertRaises(AkuuRuntimeError) as caught:
                    self.stdlib_call(
                        "json", function, *args, kwargs=kwargs
                    )
                error = caught.exception
                self.assertEqual(error.code, "AKU0100")
                self.assertNotIn(secret, error.message)
                self.assertNotIn("Traceback", error.message)
                self.assertNotIn("json.decoder", error.message)
                self.assertNotIn("line 1 column", error.message)
                self.assertNotIn("Exceeds the limit", error.message)

    def test_json_import_and_calls_perform_no_filesystem_or_network_io(
        self,
    ) -> None:
        # Construct the interpreter and module before installing I/O traps:
        # Interpreter.__init__ canonicalizes cwd, which calls os.stat on
        # Python 3.12. Every JSON parse/stringify operation runs under traps.
        interpreter, stdout = self.make_interpreter()
        module = build_stdlib_module(interpreter, "stdlib.json")
        self.assertIsNotNone(module)
        assert module is not None
        parse = module.exports["parse"]
        stringify = module.exports["stringify"]
        self.assertIsInstance(parse, BuiltinFunction)
        self.assertIsInstance(stringify, BuiltinFunction)
        stat_guard = _cwd_only_stat_guard()
        with contextlib.ExitStack() as stack:
            for target, name in (
                (builtins, "open"),
                (io, "open"),
                (os, "open"),
                (os, "listdir"),
                (socket, "socket"),
                (socket, "create_connection"),
            ):
                stack.enter_context(
                    mock.patch.object(
                        target,
                        name,
                        side_effect=AssertionError(f"{name} must not be called"),
                    )
                )
            stack.enter_context(
                mock.patch.object(os, "stat", side_effect=stat_guard)
            )
            interpreter.run(
                "soo_geli stdlib.json as j\n"
                "x = j.parse('{\"a\": [1, 2, true, null]}')\n"
                "daabac(j.stringify(x))\n"
                "daabac(j.stringify(x, indent=2))\n",
                filename="<test>",
            )
            output = stdout.getvalue()
            self.assertEqual(
                output,
                '{"a": [1, 2, true, null]}\n'
                "{\n"
                '  "a": [\n'
                "    1,\n"
                "    2,\n"
                "    true,\n"
                "    null\n"
                "  ]\n"
                "}\n",
            )
            for value in ({"k": "v"}, [1, 2, 3], "text"):
                encoded = interpreter._invoke(stringify, [value], {})
                decoded = interpreter._invoke(parse, [encoded], {})
                self.assertEqual(decoded, value)

    def test_stdlib_sources_have_no_forbidden_imports_or_calls(self) -> None:
        stdlib_dir = ROOT / "akuupy" / "_stdlib"
        allowed_roots = {
            "__future__",
            "json",
            "math",
            "functools",
            "typing",
            "re",
            "datetime",
            "dataclasses",
            "types",
        }
        for path in sorted(stdlib_dir.glob("*.py")):
            with self.subTest(module=path.name):
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            self.assertIn(alias.name.split(".")[0], allowed_roots)
                    elif isinstance(node, ast.ImportFrom):
                        if node.level == 0:
                            self.assertIn(
                                (node.module or "").split(".")[0],
                                allowed_roots,
                            )
                    elif isinstance(node, ast.Attribute):
                        self.assertNotEqual(node.attr, "dumps")
                        self.assertNotEqual(node.attr, "dump")
                        self.assertNotEqual(node.attr, "load")
                    elif isinstance(node, ast.Name):
                        self.assertNotIn(
                            node.id,
                            {
                                "open",
                                "eval",
                                "exec",
                                "compile",
                                "__import__",
                            },
                        )
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("json.dumps", text)
                self.assertNotIn("json.dump", text)
                self.assertNotIn("os.", text)
                self.assertNotIn("pathlib", text)
                self.assertNotIn("socket", text)
                self.assertNotIn("subprocess", text)


# ---------------------------------------------------------------------------
# CLI behavior for 0.6.0
# ---------------------------------------------------------------------------


class V05CliTests(V05TestCase):
    def run_cli(
        self,
        *args: str,
        input_text: str | None = None,
        cwd: Path | None = None,
        module: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        command = (
            [sys.executable, "-m", "akuupy", *args]
            if module
            else [sys.executable, str(MAIN), *args]
        )
        return subprocess.run(
            command,
            cwd=str(cwd or ROOT),
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="strict",
        )

    def test_version_flag_is_0_6_1_for_both_entry_points(self) -> None:
        for module in (False, True):
            with self.subTest(module=module):
                result = self.run_cli("--version", module=module)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "akuupy 0.6.1\n")
                self.assertEqual(result.stderr, "")
        self.assertEqual(AKUUPY_VERSION, "0.6.1")
        self.assertEqual(akuupy.__version__, "0.6.1")

    def test_help_and_parser_have_no_deferred_or_policy_flags(self) -> None:
        forbidden = (
            "--file-root",
            "--allow-file",
            "--allow-network",
            "--file-policy",
            "--json-policy",
            "--json-max-chars",
            "--json-max-depth",
            "--json-max-nodes",
            "--clock",
            "--timezone",
            "--network",
        )
        for args in (
            ("--help",),
            ("run", "--help"),
            ("check", "--help"),
            ("translate", "--help"),
            ("keywords", "--help"),
        ):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                for flag in forbidden:
                    self.assertNotIn(flag, result.stdout)
        run_help = self.run_cli("run", "--help")
        for flag in (
            "--module-root",
            "--max-steps",
            "--max-recursion",
            "--max-sequence-length",
            "--max-integer-bits",
            "--max-power-exponent",
            "--show-translation",
            "--trace",
        ):
            self.assertIn(flag, run_help.stdout)
        check_help = self.run_cli("check", "--help")
        self.assertIn("--json", check_help.stdout)
        # Argparse rejects the deferred flags instead of accepting them.
        for args in (
            ("run", "x.ak", "--file-root", "."),
            ("run", "x.ak", "--allow-file", "read"),
            ("run", "x.ak", "--allow-network"),
            ("run", "x.ak", "--clock", "utc"),
            ("check", "x.ak", "--json-policy", "default"),
            ("check", "x.ak", "--file-root", "."),
        ):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("unrecognized arguments", result.stderr)
                self.assertNotIn("Traceback (most recent call last)", result.stderr)

    def test_cli_source_literals_add_no_stdlib_policy_flags(self) -> None:
        cli_source = (ROOT / "akuupy" / "cli.py").read_text(encoding="utf-8")
        tree = ast.parse(cli_source)
        flags = {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value.startswith("--")
        }
        self.assertEqual(
            flags,
            {
                "--version",
                "--module-root",
                "--max-steps",
                "--max-recursion",
                "--max-sequence-length",
                "--max-integer-bits",
                "--max-power-exponent",
                "--show-translation",
                "--trace",
                "--json",
            },
        )
        # No file/network/clock/policy option is registered through argparse.
        for forbidden in (
            "file_root",
            "allow_file",
            "allow_network",
            "file_policy",
            "json_policy",
            "clock",
            "timezone",
        ):
            self.assertNotIn(f'"{forbidden}"', cli_source)
            self.assertNotIn(f"'{forbidden}'", cli_source)

    def test_check_is_static_only_for_stdlib_and_deferred_names(self) -> None:
        path = self.write_ak(
            "static.ak",
            "soo_geli stdlib.xisaab as x\n"
            "soo_geli stdlib.waqti as w\n"
            "soo_geli stdlib.json as j\n"
            "soo_geli stdlib\n"
            "soo_geli stdlib.fayl\n"
            "soo_geli stdlib.http as h\n"
            "soo_geli stdlib.unknown\n"
            'daabac("MUST NOT RUN")\n'
            "daabac(x.sqrt(16) / 0)\n"
            "daabac(j.parse('not json'))\n",
        )
        result = self.run_cli("check", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f"Waa sax: {path}\n")
        self.assertEqual(result.stderr, "")
        self.assertNotIn("MUST NOT RUN", result.stdout)

    def test_check_json_schema_is_unchanged_for_stdlib_files(self) -> None:
        good = self.write_ak(
            "good.ak",
            "soo_geli stdlib.xisaab as x\n"
            "soo_geli stdlib.json as j\n"
            "soo_geli stdlib.fayl\n"
            "daabac(x.sqrt(16))\n"
            "daabac(j.parse('[]'))\n",
        )
        bad = self.write_ak("bad.ak", "haddii Run\n    daabac('x')\n")
        result = self.run_cli("check", "--json", str(good), str(bad))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertEqual(
            set(payload),
            {"ok", "files_checked", "error_count", "passed", "diagnostics"},
        )
        self.assertIs(payload["ok"], False)
        self.assertEqual(payload["files_checked"], 2)
        self.assertEqual(payload["error_count"], 1)
        self.assertEqual(payload["passed"], [str(good)])
        self.assertEqual(len(payload["diagnostics"]), 1)
        diagnostic = payload["diagnostics"][0]
        self.assertEqual(
            set(diagnostic),
            {
                "code",
                "severity",
                "phase",
                "message",
                "type",
                "filename",
                "line",
                "column",
                "source_line",
                "hint",
            },
        )
        self.assertEqual(diagnostic["code"], "AKU0002")
        self.assertEqual(diagnostic["filename"], str(bad))
        # A successful JSON check keeps the same schema.
        ok_result = self.run_cli("check", "--json", str(good))
        self.assertEqual(ok_result.returncode, 0, ok_result.stderr)
        ok_payload = json.loads(ok_result.stdout)
        self.assertEqual(
            ok_payload,
            {
                "ok": True,
                "files_checked": 1,
                "error_count": 0,
                "passed": [str(good)],
                "diagnostics": [],
            },
        )

    def test_translate_stdlib_imports_without_execution(self) -> None:
        path = self.write_ak(
            "translate.ak",
            "soo_geli stdlib.json as j\n"
            "soo_geli stdlib.xisaab\n"
            "soo_geli stdlib.fayl\n"
            "daabac(j.stringify(j.parse('[1]')))\n"
            "daabac(xisaab.sqrt(16))\n",
        )
        result = self.run_cli("translate", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            result.stdout,
            "import stdlib.json as j\n"
            "import stdlib.xisaab\n"
            "import stdlib.fayl\n"
            "print(j.stringify(j.parse('[1]')))\n"
            "print(xisaab.sqrt(16))\n",
        )

    def test_run_stdlib_script_preserves_stdout_and_stderr(self) -> None:
        path = self.write_ak(
            "run_std.ak",
            "soo_geli stdlib.xisaab as x\n"
            "soo_geli stdlib.waqti as w\n"
            "soo_geli stdlib.json as j\n"
            "daabac(x.sqrt(16), w.diff('2026-12-27', '2026-12-28'), "
            "j.stringify(j.parse('[1, 2]')))\n",
        )
        result = self.run_cli("run", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "4.0 86400 [1, 2]\n")
        self.assertEqual(result.stderr, "")
        traced = self.run_cli("run", "--trace", str(path))
        self.assertEqual(traced.returncode, 0, traced.stderr)
        self.assertEqual(traced.stdout, result.stdout)
        lines = traced.stderr.splitlines()
        self.assertTrue(lines)
        self.assertTrue(all(line.startswith("TRACE ") for line in lines), lines)
        self.assertTrue(any(line.startswith("TRACE call ") for line in lines))
        self.assertTrue(any(line.startswith("TRACE line ") for line in lines))
        self.assertTrue(any(line.startswith("TRACE return ") for line in lines))
        self.assertIn(str(path), lines[0])
        self.assertNotIn("TRACE ", traced.stdout)

    def test_run_stdlib_script_reads_stdin_and_writes_stdout(self) -> None:
        path = self.write_ak(
            "stdin.ak",
            "soo_geli stdlib.json as j\n"
            "xog = j.parse(input())\n"
            "daabac(j.stringify(xog))\n",
        )
        for module in (False, True):
            with self.subTest(module=module):
                result = self.run_cli(
                    "run",
                    str(path),
                    input_text='{"a": [1, 2]}\n',
                    module=module,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, '{"a": [1, 2]}\n')
                self.assertEqual(result.stderr, "")

    def test_run_stdlib_examples(self) -> None:
        expected = {
            "math.ak": (
                "PI: 3.141592653589793\n"
                "E: 2.718281828459045\n"
                "TAU: 6.283185307179586\n"
                "sqrt(16): 4.0\n"
                "sqrt(2) ~: 1.4142\n"
                "floor(3.7): 3\n"
                "ceil(3.2): 4\n"
                "log10(1000): 3.0\n"
                "log2(8): 3.0\n"
                "exp(0): 1.0\n"
                "sin(0): 0.0\n"
                "cos(0): 1.0\n"
                "atan2(1, 1) ~: 0.7854\n"
                "degrees(PI): 180.0\n"
                "radians(180): 3.141592653589793\n"
                "isfinite(1.5): True\n"
                "isnan(nan): True\n"
                "isinf(inf): True\n"
                "isclose(1.0, 1.0 + 1e-10): True\n"
                "isclose(1.0, 1.1): False\n"
                "trunc(3.7): 3\n"
                "trunc(-3.7): -3\n"
                "gcd(48, 18): 6\n"
                "lcm(21, 6): 42\n"
                "hypot(3, 4): 5.0\n"
                "factorial(6): 720\n"
                "comb(5, 2): 10\n"
                "perm(5, 2): 20\n"
                "fsum([0.1] * 10): 1.0\n"
            ),
            "time.ak": (
                "2026-12-27\n"
                "2026-12-27 09:05:07 +03:00\n"
                "YYYY \\ 12\n"
                "add days: 2026-12-28T00:00:00+00:00\n"
                "add offset: 2026-12-27T03:32:03+02:00\n"
                "add negative: 2026-12-26T01:02:04+00:00\n"
                "diff days: 86400\n"
                "diff seconds: 1\n"
            ),
            "json.ak": (
                "magac: Aamu\n"
                "fasallo: [1, 2.5, True, None]\n"
                "len: 4\n"
                'stringify: {"magac": "Aamu", "fasallo": [1, 2.5, true, null], "ok": false}\n'
                "indent=2:\n"
                "{\n"
                '  "magac": "Aamu",\n'
                '  "fasallo": [\n'
                "    1,\n"
                "    2.5,\n"
                "    true,\n"
                "    null\n"
                "  ],\n"
                '  "ok": false\n'
                "}\n"
                "liiska: [1, 2, 3, 4]\n"
                "round-trip: True\n"
            ),
        }
        for name, output in expected.items():
            relative = f"examples/stdlib/{name}"
            with self.subTest(example=name):
                checked = self.run_cli("check", relative)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertEqual(checked.stdout, f"Waa sax: {relative}\n")
                self.assertEqual(checked.stderr, "")
                result = self.run_cli("run", relative)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, output)
                self.assertEqual(result.stderr, "")
                # -m akuupy entry point preserves the same output.
                module_result = self.run_cli("run", relative, module=True)
                self.assertEqual(module_result.returncode, 0, module_result.stderr)
                self.assertEqual(module_result.stdout, output)
                self.assertEqual(module_result.stderr, "")

    def test_cli_existing_limit_flags_apply_to_stdlib_results(self) -> None:
        path = self.write_ak(
            "limits.ak",
            "soo_geli stdlib.json as j\n"
            "daabac(j.stringify([1, 2]))\n",
        )
        exact = self.run_cli("run", str(path), "--max-sequence-length", "6")
        self.assertEqual(exact.returncode, 0, exact.stderr)
        self.assertEqual(exact.stdout, "[1, 2]\n")
        self.assertEqual(exact.stderr, "")
        too_small = self.run_cli("run", str(path), "--max-sequence-length", "5")
        self.assertEqual(too_small.returncode, 1)
        self.assertEqual(too_small.stdout, "")
        self.assertIn("ExecutionLimitError", too_small.stderr)
        self.assertIn("Khalad:", too_small.stderr)
        self.assertNotIn("Traceback (most recent call last)", too_small.stderr)
        traced = self.run_cli(
            "run", str(path), "--max-sequence-length", "5", "--trace"
        )
        self.assertEqual(traced.returncode, 1)
        self.assertEqual(traced.stdout, "")
        self.assertIn("TRACE exception", traced.stderr)
        self.assertIn("(ExecutionLimitError)", traced.stderr)

    def test_cli_catchable_stdlib_error_keeps_exit_code_zero(self) -> None:
        path = self.write_ak(
            "caught.ak",
            "soo_geli stdlib.json as j\n"
            "isku_day:\n"
            "    daabac(j.parse('{bad'))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('la qabtay', 'Traceback' in e.args[0])\n",
        )
        result = self.run_cli("run", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "la qabtay False\n")
        self.assertEqual(result.stderr, "")


# ---------------------------------------------------------------------------
# Deferred filesystem/network absence boundary
# ---------------------------------------------------------------------------


class V05DeferredAbsenceTests(V05TestCase):
    def test_stdlib_package_contains_only_approved_files(self) -> None:
        stdlib_dir = ROOT / "akuupy" / "_stdlib"
        self.assertEqual(
            sorted(path.name for path in stdlib_dir.glob("*.py")),
            [
                "__init__.py",
                "_policy.py",
                "json_support.py",
                "waqti.py",
                "xisaab.py",
            ],
        )
        for absent in ("fayl.py", "http.py", "_paths.py", "_io.py"):
            self.assertFalse((stdlib_dir / absent).exists(), absent)
        self.assertEqual(
            APPROVED_STDLIB_MODULES,
            frozenset({"stdlib.xisaab", "stdlib.waqti", "stdlib.json"}),
        )

    def test_no_file_policy_public_api_or_policy_fields(self) -> None:
        self.assertNotIn("FilePolicy", akuupy.__all__)
        self.assertFalse(hasattr(akuupy, "FilePolicy"))
        self.assertFalse(hasattr(policy_impl, "FilePolicy"))
        self.assertEqual(policy_impl.__all__, ["JsonPolicy", "StdlibPolicy"])
        self.assertIn("JsonPolicy", akuupy.__all__)
        self.assertIn("StdlibPolicy", akuupy.__all__)
        self.assertEqual(
            [field.name for field in dataclass_fields(JsonPolicy)],
            [
                "max_chars",
                "max_depth",
                "max_nodes",
                "max_string_length",
                "max_integer_digits",
            ],
        )
        self.assertEqual(
            [field.name for field in dataclass_fields(StdlibPolicy)],
            ["json", "clock"],
        )
        for forbidden in (
            "FilePolicy",
            "file_root",
            "allow_file",
            "allow_network",
            "network",
            "socket",
        ):
            self.assertFalse(hasattr(policy_impl, forbidden), forbidden)

    def test_stdlib_exports_exact_approved_surfaces(self) -> None:
        interpreter, _ = self.make_interpreter()
        expected = {
            "xisaab": {
                "PI",
                "E",
                "TAU",
                "sqrt",
                "floor",
                "ceil",
                "log",
                "log10",
                "log2",
                "exp",
                "sin",
                "cos",
                "tan",
                "asin",
                "acos",
                "atan",
                "atan2",
                "degrees",
                "radians",
                "isfinite",
                "isnan",
                "isinf",
                "isclose",
                "trunc",
                "gcd",
                "lcm",
                "hypot",
                "factorial",
                "comb",
                "perm",
                "fsum",
            },
            "waqti": {"now", "now_utc", "format", "add", "diff"},
            "json": {"parse", "stringify"},
        }
        for leaf, names in expected.items():
            with self.subTest(leaf=leaf):
                module = build_stdlib_module(interpreter, f"stdlib.{leaf}")
                self.assertIsNotNone(module)
                assert module is not None
                self.assertEqual(set(module.exports), names)
                for export_name, value in module.exports.items():
                    if leaf == "xisaab" and export_name in ("PI", "E", "TAU"):
                        self.assertIs(type(value), float)
                        continue
                    self.assertIsInstance(value, BuiltinFunction, export_name)
                    self.assertIs(type(value), BuiltinFunction)
        json_module = build_stdlib_module(interpreter, "stdlib.json")
        assert json_module is not None
        for absent in ("read", "write", "load", "loads", "dump", "dumps", "open"):
            self.assertNotIn(absent, json_module.exports)
        waqti_module = build_stdlib_module(interpreter, "stdlib.waqti")
        assert waqti_module is not None
        for absent in ("sleep", "time", "monotonic", "perf_counter"):
            self.assertNotIn(absent, waqti_module.exports)
        for unknown in (
            "stdlib",
            "stdlib.fayl",
            "stdlib.fayl.extra",
            "stdlib.http",
            "stdlib.http.client",
            "stdlib.other",
            "stdlib.json.read",
            "stdlib.xisaab.extra",
        ):
            with self.subTest(unknown=unknown):
                self.assertIsNone(build_stdlib_module(interpreter, unknown))

    def test_stdlib_sources_import_no_file_or_network_modules(self) -> None:
        stdlib_dir = ROOT / "akuupy" / "_stdlib"
        forbidden_roots = {
            "os",
            "io",
            "pathlib",
            "shutil",
            "socket",
            "ssl",
            "http",
            "urllib",
            "ftplib",
            "subprocess",
            "requests",
            "httpx",
            "tempfile",
            "glob",
            "sys",
        }
        for path in sorted(stdlib_dir.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(
                            alias.name.split(".")[0], forbidden_roots, path.name
                        )
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0:
                        self.assertNotIn(
                            (node.module or "").split(".")[0],
                            forbidden_roots,
                            path.name,
                        )
                elif isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        self.assertNotIn(
                            node.func.id,
                            {
                                "__import__",
                                "open",
                                "eval",
                                "exec",
                                "compile",
                            },
                            path.name,
                        )

    def test_akuupy_package_imports_no_network_modules(self) -> None:
        package_dir = ROOT / "akuupy"
        network_roots = {
            "socket",
            "ssl",
            "http",
            "urllib",
            "ftplib",
            "requests",
            "httpx",
            "asyncio",
        }
        for path in sorted(package_dir.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(
                            alias.name.split(".")[0], network_roots, str(path)
                        )
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0:
                        self.assertNotIn(
                            (node.module or "").split(".")[0],
                            network_roots,
                            str(path),
                        )

    def test_no_deferred_filesystem_or_network_symbols_in_package(self) -> None:
        package_dir = ROOT / "akuupy"
        forbidden_names = {
            "FilePolicy",
            "file_root",
            "allow_file",
            "allow_network",
        }
        for path in sorted(package_dir.rglob("*.py")):
            if path.name == "cli.py":
                # argparse parser construction uses add_argument legitimately;
                # its flag literals are checked separately in the CLI tests.
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Name):
                    self.assertNotIn(node.id, forbidden_names, str(path))
                elif isinstance(node, ast.Attribute):
                    self.assertNotIn(node.attr, forbidden_names, str(path))
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.assertNotIn(node.name, forbidden_names, str(path))
                    for arg in (
                        *node.args.posonlyargs,
                        *node.args.args,
                        *node.args.kwonlyargs,
                    ):
                        self.assertNotIn(arg.arg, forbidden_names, str(path))
            text = path.read_text(encoding="utf-8")
            for token in ("--file-root", "--allow-file", "--allow-network"):
                self.assertNotIn(token, text, str(path))
        test_dir = ROOT / "akuupy" / "_stdlib"
        for path in sorted(test_dir.glob("*.py")):
            text = path.read_text(encoding="utf-8")
            for token in ("FilePolicy", "file_root", "allow_file", "allow_network"):
                self.assertNotIn(token, text, str(path))

    def test_default_stdlib_operations_perform_no_file_or_network_io(self) -> None:
        import http.client
        import urllib.request

        fixed = datetime(
            2026, 12, 27, 12, 0, 0, 999999, tzinfo=timezone(timedelta(hours=3))
        )
        local_expected = _iso_from_datetime(fixed.astimezone())
        source = (
            "soo_geli stdlib.xisaab as x\n"
            "soo_geli stdlib.waqti as w\n"
            "soo_geli stdlib.json as j\n"
            "daabac(x.sqrt(16), x.floor(3.9))\n"
            "daabac(w.now())\n"
            "daabac(w.now_utc())\n"
            "daabac(w.format('2026-12-27T01:02:03+03:00', 'YYYY-MM-DD HH:mm:SS OFFSET'))\n"
            "daabac(w.add('2026-12-27', days=1))\n"
            "daabac(w.diff('2026-12-27', '2026-12-28'))\n"
            "daabac(j.stringify(j.parse('{\"a\": [1, 2]}')))\n"
        )
        # Construct the interpreter before installing I/O traps:
        # Interpreter.__init__ canonicalizes cwd, which calls os.stat on
        # Python 3.12. All stdlib imports/calls run under the traps.
        interpreter, stdout = self.make_interpreter(
            stdlib_policy=StdlibPolicy(clock=lambda: fixed),
        )
        stat_guard = _cwd_only_stat_guard()
        with contextlib.ExitStack() as stack:
            for target, name in (
                (builtins, "open"),
                (io, "open"),
                (os, "open"),
                (os, "listdir"),
                (os, "scandir"),
                (os, "system"),
                (socket, "socket"),
                (socket, "create_connection"),
                (socket, "fromfd"),
                (urllib.request, "urlopen"),
                (http.client, "HTTPConnection"),
                (http.client, "HTTPSConnection"),
            ):
                stack.enter_context(
                    mock.patch.object(
                        target,
                        name,
                        side_effect=AssertionError(f"{name} must not be called"),
                    )
                )
            stack.enter_context(
                mock.patch.object(os, "stat", side_effect=stat_guard)
            )
            interpreter.run(source, filename="<test>")
        output = stdout.getvalue()
        self.assertEqual(
            output,
            "4.0 3\n"
            f"{local_expected}\n"
            "2026-12-27T09:00:00+00:00\n"
            "2026-12-27 01:02:03 +03:00\n"
            "2026-12-28T00:00:00+00:00\n"
            "86400\n"
            '{"a": [1, 2]}\n',
        )

    def test_no_filesystem_or_network_module_exists_under_akuupy(self) -> None:
        package_dir = ROOT / "akuupy"
        names = {path.stem for path in package_dir.rglob("*.py")}
        for forbidden in (
            "fayl",
            "http",
            "_paths",
            "_io",
            "network",
            "socket",
        ):
            self.assertNotIn(forbidden, names)
        self.assertFalse((package_dir / "_stdlib" / "fayl.py").exists())
        self.assertFalse((package_dir / "_stdlib" / "http.py").exists())


if __name__ == "__main__":
    unittest.main()


