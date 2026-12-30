"""Tests for AkuuPy 0.6.0 language and stdlib additions.

Coverage is grouped by the approved 0.6.0 scope:

* E1 — exception causes, bare re-raise in ``finally``, and diagnostic locations.
* E2 — list/set/dict comprehensions, scoping, limits, and rejection paths.
* E3 — interpreter-owned ``lambda`` expressions, closures, and limits.
* E4 — the nine ``stdlib.xisaab`` additions and their resource boundaries.
* E5 — version/registry contracts, local module integration, and repository
  quality-gate assets.
"""

from __future__ import annotations

import io
import json
import math
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import akuupy
from akuupy import ExecutionLimits, Interpreter
from akuupy._builtins import BUILTIN_NAMES
from akuupy._runtime import BuiltinFunction, LambdaFunction, _METHOD_ALLOWLIST
from akuupy._stdlib import APPROVED_STDLIB_MODULES, build_stdlib_module
from akuupy.errors import (
    AkuuError,
    AkuuRuntimeError,
    AkuuSyntaxError,
    ExecutionLimitError,
    SecurityError,
    UnsupportedFeatureError,
)
from akuupy.keywords import AKUUPY_VERSION, KEYWORD_SPECS, KEYWORDS

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "main.py"


def run_main(*args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        cwd=str(ROOT),
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
    )


class V06TestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tempdir.cleanup)
        # Resolve once so path-alias platforms compare canonical runtime paths.
        self.tempdir = Path(self._tempdir.name).resolve()

    def write_ak(self, relative: str, source: str) -> Path:
        path = self.tempdir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source.encode("utf-8"))
        return path

    def make_interpreter(
        self, *, limits: ExecutionLimits | None = None, stdin_text: str = ""
    ) -> tuple[Interpreter, io.StringIO]:
        stdout = io.StringIO()
        interpreter = Interpreter(
            stdin=io.StringIO(stdin_text),
            stdout=stdout,
            limits=limits,
        )
        return interpreter, stdout

    def run_ak(
        self,
        source: str,
        *,
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
    ) -> str:
        interpreter, stdout = self.make_interpreter(limits=limits)
        interpreter.run(source, filename=filename)
        return stdout.getvalue()

    def run_error(
        self, source: str, *, limits: ExecutionLimits | None = None
    ) -> tuple[BaseException, str]:
        interpreter, stdout = self.make_interpreter(limits=limits)
        with self.assertRaises(BaseException) as caught:
            interpreter.run(source, filename="<test>")
        return caught.exception, stdout.getvalue()

    def assert_ak_error(
        self,
        source: str,
        error_type: type[BaseException],
        *,
        python_type: str | None = None,
        contains: tuple[str, ...] = (),
        limits: ExecutionLimits | None = None,
    ) -> BaseException:
        interpreter, _ = self.make_interpreter(limits=limits)
        with self.assertRaises(error_type) as caught:
            interpreter.run(source, filename="<test>")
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
        function_name: str,
        *args: object,
        kwargs: dict[str, object] | None = None,
        limits: ExecutionLimits | None = None,
    ) -> object:
        interpreter, _ = self.make_interpreter(limits=limits)
        module = build_stdlib_module(interpreter, "stdlib.xisaab")
        self.assertIsNotNone(module)
        assert module is not None
        func = module.exports[function_name]
        self.assertIsInstance(func, BuiltinFunction)
        return interpreter._invoke(func, list(args), dict(kwargs or {}))

    def assert_stdlib_error(
        self,
        function_name: str,
        args: tuple[object, ...],
        error_type: type[BaseException],
        *,
        python_type: str | None = None,
        kwargs: dict[str, object] | None = None,
        limits: ExecutionLimits | None = None,
        contains: tuple[str, ...] = (),
    ) -> BaseException:
        with self.assertRaises(error_type) as caught:
            self.stdlib_call(
                function_name,
                *args,
                kwargs=kwargs,
                limits=limits,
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


# ---------------------------------------------------------------------------
# E1 — exception causes, finally, and error locations
# ---------------------------------------------------------------------------


class V06ExceptionTests(V06TestCase):
    def test_explicit_cause_chain_format_and_diagnostic(self) -> None:
        source = (
            "isku_day:\n"
            "    tuur_qalad TypeError('asalka')\n"
            "haddii_qalad_dhaco TypeError as low:\n"
            "    isku_day:\n"
            "        tuur_qalad KeyError('dhexe') from low\n"
            "    haddii_qalad_dhaco KeyError as mid:\n"
            "        tuur_qalad ValueError('sare') from mid\n"
        )
        interpreter, _ = self.make_interpreter()
        with self.assertRaises(AkuuRuntimeError) as caught:
            interpreter.run(source, filename="<test>")
        error = caught.exception
        text = error.format()
        self.assertTrue(text.startswith("Khalad: sare (ValueError)"))
        self.assertEqual(text.count("Khaladka asalka ah (direct cause):"), 2)
        self.assertIn("Khalad: dhexe (KeyError)", text)
        self.assertIn("Khalad: asalka (TypeError)", text)
        self.assertIn("tuur_qalad ValueError('sare') from mid", text)
        self.assertNotIn("Traceback (most recent call last)", text)

        assert error.cause is not None
        self.assertEqual(error.cause.python_type, "KeyError")
        assert error.cause.cause is not None
        self.assertEqual(error.cause.cause.python_type, "TypeError")
        diagnostic = error.to_diagnostic().to_dict()
        json.dumps(diagnostic)
        self.assertEqual(diagnostic["type"], "ValueError")
        self.assertEqual(diagnostic["cause"]["type"], "KeyError")
        self.assertEqual(diagnostic["cause"]["cause"]["type"], "TypeError")
        self.assertEqual(
            diagnostic["cause"]["stack"][-1]["line"],
            5,
        )
        self.assertEqual(
            diagnostic["cause"]["cause"]["stack"][-1]["line"],
            2,
        )

    def test_diagnostic_omits_cause_key_when_not_present(self) -> None:
        interpreter, _ = self.make_interpreter()
        with self.assertRaises(AkuuRuntimeError) as caught:
            interpreter.run("tuur_qalad ValueError('x')\n", filename="<test>")
        diagnostic = caught.exception.to_diagnostic().to_dict()
        self.assertNotIn("cause", diagnostic)

    def test_from_none_clears_cause_and_raise_reexports_preserve_cause(self) -> None:
        source = (
            "isku_day:\n"
            "    tuur_qalad TypeError('asalka')\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError('sare') from e\n"
            "    haddii_qalad_dhaco ValueError as outer:\n"
            "        tuur_qalad outer\n"
        )
        error = self.assert_ak_error(source, AkuuRuntimeError)
        assert isinstance(error, AkuuRuntimeError)
        self.assertIsNotNone(error.cause)
        self.assertIn("Khaladka asalka ah (direct cause):", error.format())

        no_cause = self.assert_ak_error(
            "isku_day:\n"
            "    tuur_qalad TypeError('asalka')\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    tuur_qalad ValueError('sare') from e\n",
            AkuuRuntimeError,
        )
        assert isinstance(no_cause, AkuuRuntimeError)
        self.assertIsNotNone(no_cause.cause)

        suppressed_source = (
            "isku_day:\n"
            "    tuur_qalad TypeError('asalka')\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError('sare') from e\n"
            "    haddii_qalad_dhaco ValueError as outer:\n"
            "        tuur_qalad outer from None\n"
        )
        suppressed = self.assert_ak_error(suppressed_source, AkuuRuntimeError)
        assert isinstance(suppressed, AkuuRuntimeError)
        self.assertIsNone(suppressed.cause)
        self.assertNotIn("Khaladka asalka ah", suppressed.format())

    def test_raising_exception_class_cause_and_context_frames(self) -> None:
        source = (
            "shaqo hoose():\n"
            "    tuur_qalad KeyError('hoose')\n"
            "shaqo sare():\n"
            "    isku_day:\n"
            "        hoose()\n"
            "    haddii_qalad_dhaco KeyError as e:\n"
            "        tuur_qalad ValueError('sare') from e\n"
            "sare()\n"
        )
        error = self.assert_ak_error(source, AkuuRuntimeError)
        assert isinstance(error, AkuuRuntimeError)
        text = error.format()
        self.assertEqual(text.count("Khaladka asalka ah (direct cause):"), 1)
        self.assertIn("Khalad: hoose (KeyError)", text)
        self.assertIn("line 2, in hoose", text)
        self.assertIn("line 5, in sare", text)
        self.assertIn("line 8, in <module>", text)

        class_cause = self.assert_ak_error(
            "tuur_qalad ValueError('sare') from KeyError\n",
            AkuuRuntimeError,
        )
        assert isinstance(class_cause, AkuuRuntimeError)
        self.assertIsNotNone(class_cause.cause)
        assert class_cause.cause is not None
        self.assertEqual(class_cause.cause.python_type, "KeyError")

    def test_cause_cycles_and_deep_chains_are_bounded(self) -> None:
        cycle = self.assert_ak_error(
            "isku_day:\n"
            "    tuur_qalad ValueError('x')\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    tuur_qalad e from e\n",
            AkuuRuntimeError,
        )
        assert isinstance(cycle, AkuuRuntimeError)
        self.assertIsNone(cycle.cause)
        self.assertNotIn("Khaladka asalka ah", cycle.format())
        self.assertNotIn("cause", cycle.to_diagnostic().to_dict())

        deep = self.assert_ak_error(
            "prev = None\n"
            "i = 0\n"
            "inta i < 40:\n"
            "    isku_day:\n"
            "        haddii prev is None:\n"
            "            tuur_qalad ValueError('0')\n"
            "        haddii_kale:\n"
            "            tuur_qalad ValueError('d') from prev\n"
            "    haddii_qalad_dhaco ValueError as e:\n"
            "        prev = e\n"
            "    i += 1\n"
            "tuur_qalad prev\n",
            AkuuRuntimeError,
        )
        assert isinstance(deep, AkuuRuntimeError)
        text = deep.format()
        self.assertEqual(text.count("Khaladka asalka ah (direct cause):"), 31)
        diagnostic = deep.to_diagnostic().to_dict()
        depth = 0
        current = diagnostic
        while "cause" in current:
            depth += 1
            current = current["cause"]
        self.assertEqual(depth, 31)
        json.dumps(diagnostic)

    def test_cause_validation_is_catchable_type_error(self) -> None:
        for expression in (
            "tuur_qalad ValueError('x') from 5",
            "tuur_qalad ValueError('x') from 'cause'",
            "tuur_qalad ValueError('x') from str",
            "tuur_qalad 5",
            "tuur_qalad ValueError('x') from True",
        ):
            with self.subTest(expression=expression):
                source = (
                    "isku_day:\n"
                    f"    {expression}\n"
                    "haddii_qalad_dhaco TypeError:\n"
                    "    daabac('caught')\n"
                )
                self.assertEqual(self.run_ak(source), "caught\n")

    def test_bare_raise_without_active_exception_is_runtime_error(self) -> None:
        self.assert_ak_error(
            "tuur_qalad\n",
            AkuuRuntimeError,
            python_type="RuntimeError",
            contains=("Ma jiro khalad firfircoon",),
        )

    def test_bare_reraise_in_finally_preserves_pending_exception(self) -> None:
        source = (
            "shaqo f():\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError('asalka')\n"
            "    ugu_dambayn:\n"
            "        daabac('finally')\n"
            "        tuur_qalad\n"
            "f()\n"
        )
        error, output = self.run_error(source)
        self.assertEqual(output, "finally\n")
        self.assertIsInstance(error, AkuuRuntimeError)
        assert isinstance(error, AkuuRuntimeError)
        self.assertEqual(error.python_type, "ValueError")
        self.assertEqual(error.message, "asalka")
        assert error.frames
        self.assertEqual(error.frames[-1].name, "f")
        self.assertEqual(error.frames[-1].lineno, 3)
        self.assertIn("line 3, in f", error.format())

        caught_source = (
            "isku_day:\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError('asalka')\n"
            "    ugu_dambayn:\n"
            "        daabac('finally')\n"
            "        tuur_qalad\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac('outer', e.args[0])\n"
        )
        self.assertEqual(self.run_ak(caught_source), "finally\nouter asalka\n")

    def test_finally_override_and_bare_raise_after_handler(self) -> None:
        override = self.assert_ak_error(
            "isku_day:\n"
            "    tuur_qalad ValueError('asalka')\n"
            "ugu_dambayn:\n"
            "    tuur_qalad KeyError('cusp')\n",
            AkuuRuntimeError,
            python_type="KeyError",
            contains=("cusp",),
        )
        assert isinstance(override, AkuuRuntimeError)
        self.assertIsNone(override.cause)

        returned = self.run_ak(
            "shaqo f():\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError('x')\n"
            "    ugu_dambayn:\n"
            "        soo_celi 42\n"
            "daabac(f())\n"
        )
        self.assertEqual(returned, "42\n")

        self.assert_ak_error(
            "isku_day:\n"
            "    tuur_qalad ValueError('x')\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac('handler')\n"
            "ugu_dambayn:\n"
            "    daabac('finally')\n"
            "    tuur_qalad\n",
            AkuuRuntimeError,
            python_type="RuntimeError",
            contains=("Ma jiro khalad firfircoon",),
        )

    def test_boundary_limits_are_not_caught_or_replaced_by_finally(self) -> None:
        source = (
            "isku_day:\n"
            "    isku_day:\n"
            "        x = 10 ** 100000\n"
            "    ugu_dambayn:\n"
            "        daabac('inner finally')\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n"
        )
        error, output = self.run_error(source)
        self.assertEqual(output, "inner finally\n")
        self.assertIsInstance(error, ExecutionLimitError)

        replaced_source = (
            "isku_day:\n"
            "    x = 10 ** 100000\n"
            "ugu_dambayn:\n"
            "    tuur_qalad ValueError('cusp')\n"
        )
        error2, _ = self.run_error(replaced_source)
        self.assertIsInstance(error2, ExecutionLimitError)

    def test_multiline_lambda_and_comprehension_error_locations(self) -> None:
        lambda_source = (
            "g = lambda x: (\n"
            "    x\n"
            "    +\n"
            "    (x / 0)\n"
            ")\n"
            "g(1)\n"
        )
        error, _ = self.run_error(lambda_source)
        assert isinstance(error, AkuuRuntimeError)
        assert error.frames
        self.assertEqual(error.frames[-1].name, "<lambda>")
        self.assertEqual(error.frames[-1].lineno, 4)
        self.assertIn("(x / 0)", error.frames[-1].source_line)
        self.assertIn("^", error.format())

        comp_source = (
            "res = [\n"
            "    x\n"
            "    for x in range(3)\n"
            "    if x > 1 and (\n"
            "        1 / 0\n"
            "    )\n"
            "]\n"
        )
        error2, _ = self.run_error(comp_source)
        assert isinstance(error2, AkuuRuntimeError)
        assert error2.frames
        self.assertEqual(error2.frames[-1].lineno, 5)
        self.assertIn("1 / 0", error2.frames[-1].source_line)
        self.assertIn("^", error2.format())

        element_source = (
            "res = {\n"
            "    x: x / 0\n"
            "    for x in range(2)\n"
            "}\n"
        )
        error3, _ = self.run_error(element_source)
        assert isinstance(error3, AkuuRuntimeError)
        assert error3.frames
        self.assertEqual(error3.frames[-1].lineno, 2)
        self.assertIn("x: x / 0", error3.frames[-1].source_line)

    def test_cli_formats_cause_chain_without_host_traceback(self) -> None:
        path = self.write_ak(
            "cause.ak",
            "shaqo hoose():\n"
            "    tuur_qalad KeyError('asalka')\n"
            "hoose()\n",
        )
        # Make the program fail with an explicit cause after catching.
        path = self.write_ak(
            "cause.ak",
            "shaqo hoose():\n"
            "    tuur_qalad KeyError('asalka')\n"
            "isku_day:\n"
            "    hoose()\n"
            "haddii_qalad_dhaco KeyError as e:\n"
            "    tuur_qalad ValueError('sare') from e\n",
        )
        result = run_main("run", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Khalad: sare (ValueError)", result.stderr)
        self.assertIn("Khaladka asalka ah (direct cause):", result.stderr)
        self.assertIn("Khalad: asalka (KeyError)", result.stderr)
        self.assertIn("tuur_qalad ValueError('sare') from e", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)


class V06ModuleIntegrationTests(V06TestCase):
    def test_imported_module_lambda_comprehension_and_cause_frames(self) -> None:
        self.write_ak(
            "helper.ak",
            "shaqo samee(n):\n"
            "    soo_celi lambda x: [x * i for i in range(n)]\n"
            "shaqo khalad():\n"
            "    tuur_qalad KeyError('asalka')\n",
        )
        main = self.write_ak(
            "main.ak",
            "soo_geli helper\n"
            "f = helper.samee(4)\n"
            "daabac(f(3))\n"
            "daabac([x for x in range(3) if x > 0])\n"
            "isku_day:\n"
            "    helper.khalad()\n"
            "haddii_qalad_dhaco KeyError as e:\n"
            "    tuur_qalad ValueError('sare') from e\n",
        )
        stdout = io.StringIO()
        interpreter = Interpreter(stdout=stdout, module_root=self.tempdir)
        with self.assertRaises(AkuuRuntimeError) as caught:
            interpreter.run_file(main)
        self.assertEqual(stdout.getvalue(), "[0, 3, 6, 9]\n[1, 2]\n")
        error = caught.exception
        text = error.format()
        self.assertIn("Khalad: sare (ValueError)", text)
        self.assertIn("Khaladka asalka ah (direct cause):", text)
        self.assertIn("Khalad: asalka (KeyError)", text)
        self.assertIn("helper.ak", text)
        self.assertIn("tuur_qalad KeyError('asalka')", text)
        self.assertNotIn("Traceback (most recent call last)", text)


# ---------------------------------------------------------------------------
# E2 — comprehensions
# ---------------------------------------------------------------------------


class V06ComprehensionTests(V06TestCase):
    def test_basic_list_set_and_dict_comprehensions(self) -> None:
        source = (
            "daabac([x * 2 for x in range(5)])\n"
            "daabac({x % 3 for x in range(10)})\n"
            "daabac({x: x * x for x in range(4)})\n"
            "daabac([x for x in range(10) if x % 2 == 0 if x > 4])\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[0, 2, 4, 6, 8]\n"
            "{0, 1, 2}\n"
            "{0: 0, 1: 1, 2: 4, 3: 9}\n"
            "[6, 8]\n",
        )

    def test_multiple_for_clauses_filters_and_evaluation_order(self) -> None:
        source = (
            "log = []\n"
            "shaqo rec(tag, value):\n"
            "    log.append(tag)\n"
            "    soo_celi value\n"
            "res = [x * 10 + y for x in rec('outer', [1, 2]) "
            "if rec('if1', x > 0) for y in rec('inner', [3, 4]) "
            "if rec('if2', y % 2 == 1)]\n"
            "daabac(res)\n"
            "daabac(log)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[13, 23]\n"
            "['outer', 'if1', 'inner', 'if2', 'if2', "
            "'if1', 'inner', 'if2', 'if2']\n",
        )

    def test_unpacking_targets_and_nested_comprehensions(self) -> None:
        source = (
            "pairs = [(1, 2), (3, 4), (5, 6)]\n"
            "daabac([a + b for a, b in pairs])\n"
            "daabac([{k: v} for k, v in [('a', 1), ('b', 2)]])\n"
            "daabac([[y for y in range(x)] for x in range(3)])\n"
            "daabac([(x, y) for x, y in [(1, 2)] for z in [0] if z == 0])\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[3, 7, 11]\n"
            "[{'a': 1}, {'b': 2}]\n"
            "[[], [0], [0, 1]]\n"
            "[(1, 2)]\n",
        )

    def test_no_loop_variable_leakage_and_shadowing(self) -> None:
        source = (
            "i = 7\n"
            "res = [i for i in range(3)]\n"
            "daabac(res, i)\n"
            "x = 100\n"
            "daabac([x + 1 for x in [10, 20]], x)\n"
            "shaqo f():\n"
            "    j = 9\n"
            "    r = [j for j in range(2)]\n"
            "    x = 5\n"
            "    inner = [x for x in range(2)]\n"
            "    soo_celi r, j, inner, x\n"
            "daabac(f())\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[0, 1, 2] 7\n"
            "[11, 21] 100\n"
            "([0, 1], 9, [0, 1], 5)\n",
        )
        interpreter, _ = self.make_interpreter()
        interpreter.run("res = [item for item in range(3)]\n", filename="<test>")
        self.assertEqual(interpreter.module_env.values["res"], [0, 1, 2])  # type: ignore[union-attr]
        self.assertNotIn("item", interpreter.module_env.values)  # type: ignore[union-attr]

    def test_comprehension_scope_shared_late_binding_and_first_iterable(self) -> None:
        source = (
            "fs = [lambda: i for i in range(3)]\n"
            "daabac([f() for f in fs])\n"
            "fs2 = [lambda i=i: i for i in range(3)]\n"
            "daabac([f() for f in fs2])\n"
            "x = 1\n"
            "daabac([x + 1 for x in [10, 20]], x)\n"
            "shaqo make(n):\n"
            "    base = 10\n"
            "    return [lambda y: base + y + i for i in range(n)]\n"
            "g = make(2)\n"
            "daabac(g[0](1), g[1](1))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[2, 2, 2]\n"
            "[0, 1, 2]\n"
            "[11, 21] 1\n"
            "12 12\n",
        )

    def test_comprehension_inside_class_body_matches_python_scope(self) -> None:
        source = (
            "fasal A:\n"
            "    x = 3\n"
            "    y = [i * 2 for i in range(x)]\n"
            "daabac(A.y)\n"
        )
        self.assertEqual(self.run_ak(source), "[0, 2, 4]\n")
        self.assert_ak_error(
            "fasal A:\n"
            "    x = 3\n"
            "    y = [x for _ in range(1)]\n",
            AkuuRuntimeError,
            python_type="NameError",
        )

    def test_attribute_and_subscript_targets_resolve_enclosing_names(self) -> None:
        source = (
            "shaqo f():\n"
            "    box = [0]\n"
            "    res = [box[0] * 2 for box[0] in [1, 2, 3]]\n"
            "    soo_celi res, box[0]\n"
            "daabac(f())\n"
            "fasal Box:\n"
            "    shaqo __init__(self):\n"
            "        self.value = 0\n"
            "shaqo g():\n"
            "    b = Box()\n"
            "    res = [b.value * 2 for b.value in [1, 2, 3]]\n"
            "    soo_celi res, b.value\n"
            "daabac(g())\n"
        )
        self.assertEqual(self.run_ak(source), "([2, 4, 6], 3)\n([2, 4, 6], 3)\n")

    def test_comprehension_steps_are_charged_and_limited(self) -> None:
        source = "[x for x in range(5)]\n"
        interpreter, _ = self.make_interpreter()
        interpreter.run(source, filename="<test>")
        steps = interpreter.steps
        self.assertGreaterEqual(steps, 10)
        self.assertEqual(
            self.run_ak(source, limits=ExecutionLimits(max_steps=steps)),
            "",
        )
        self.assert_ak_error(
            source,
            ExecutionLimitError,
            limits=ExecutionLimits(max_steps=steps - 1),
        )
        longer, _ = self.make_interpreter()
        longer.run("[x for x in range(10)]\n", filename="<test>")
        self.assertGreaterEqual(longer.steps - steps, 10)

    def test_sequence_limits_apply_to_list_set_and_dict_results(self) -> None:
        self.assert_ak_error(
            "x = [1 for i in range(11)]\n",
            ExecutionLimitError,
            limits=ExecutionLimits(max_sequence_length=10),
        )
        self.assertEqual(
            self.run_ak(
                "daabac(len({x % 2 for x in range(20)}), "
                "{x % 2: x for x in range(20)}[1])\n",
                limits=ExecutionLimits(max_sequence_length=2),
            ),
            "2 19\n",
        )
        self.assert_ak_error(
            "d = {x % 2: x for x in range(20)}\n",
            ExecutionLimitError,
            limits=ExecutionLimits(max_sequence_length=1),
        )
        self.assertEqual(
            self.run_ak(
                "daabac({i for i in range(1)})\n",
                limits=ExecutionLimits(max_sequence_length=1),
            ),
            "{0}\n",
        )

    def test_comprehension_failure_is_atomic_and_uncatchable(self) -> None:
        interpreter, _ = self.make_interpreter(
            limits=ExecutionLimits(max_sequence_length=3)
        )
        with self.assertRaises(ExecutionLimitError):
            interpreter.run("res = [x for x in range(4)]\n", filename="<test>")
        self.assertNotIn("res", interpreter.module_env.values)  # type: ignore[union-attr]

        self.assert_ak_error(
            "isku_day:\n"
            "    x = [1 for i in range(100)]\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n",
            ExecutionLimitError,
            limits=ExecutionLimits(max_steps=20),
        )

    def test_comprehension_recursion_limit_is_uncatchable(self) -> None:
        self.assert_ak_error(
            "shaqo f(n):\n"
            "    soo_celi [f(n + 1) for _ in range(1)][0]\n"
            "f(0)\n",
            ExecutionLimitError,
            limits=ExecutionLimits(max_recursion_depth=5),
            contains=("Xadka recursion-ka (5)",),
        )

    def test_comprehension_runtime_errors_are_controlled(self) -> None:
        for expression, python_type in (
            ("{x for x in [[1], [2]]}", "TypeError"),
            ("{[x]: x for x in range(2)}", "TypeError"),
            ("[x for x in 5]", "TypeError"),
        ):
            with self.subTest(expression=expression):
                error = self.assert_ak_error(
                    f"res = {expression}\n",
                    AkuuRuntimeError,
                    python_type=python_type,
                )
                self.assertNotIn("Traceback (most recent call last)", error.format())

    def test_unsupported_comprehension_forms_are_rejected_statically(self) -> None:
        cases = (
            ("x = (i for i in range(3))\n", "generator expression"),
            ("x = [i for i in range(3) if (j := i)]\n", "walrus operator"),
            ("x = {i for i in range(3) if (j := i)}\n", "walrus operator"),
            ("x = {i: i for i in range(3) if (j := i)}\n", "walrus operator"),
        )
        for source, label in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    UnsupportedFeatureError,
                    contains=("Maanta lama taageero", label),
                )
        self.assert_ak_error(
            "x = [i for i in range(3) if i.__class__]\n",
            SecurityError,
            contains=("private/dunder",),
        )
        with self.assertRaises(AkuuSyntaxError):
            self.run_ak("x = [i for 1 in range(3)]\n")


# ---------------------------------------------------------------------------
# E3 — lambdas
# ---------------------------------------------------------------------------


class V06LambdaTests(V06TestCase):
    def test_lambda_basic_immediate_and_argument_forms(self) -> None:
        source = (
            "daabac((lambda x: x + 1)(4))\n"
            "daabac((lambda: 7)())\n"
            "daabac((lambda *a, **k: (a, k))(1, 2, x=3))\n"
            "daabac((lambda a, b=2, *args, c=3, **kw: (a, b, args, c, kw))"
            "(1, 5, 6, 7, c=8, d=9))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "5\n7\n((1, 2), {'x': 3})\n(1, 5, (6, 7), 8, {'d': 9})\n",
        )

    def test_lambda_defaults_are_evaluated_once_and_posonly_works(self) -> None:
        source = (
            "x = 1\n"
            "g = lambda a, b=x, /, c=3, *, d=4: (a, b, c, d)\n"
            "x = 2\n"
            "daabac(g(10), g(10, 20, 30, d=40))\n"
            "count = [0]\n"
            "shaqo nextv():\n"
            "    count[0] += 1\n"
            "    soo_celi count[0]\n"
            "h = lambda v=nextv(): v\n"
            "daabac(h(), h(), count[0])\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "(10, 1, 3, 4) (10, 20, 30, 40)\n1 1 1\n",
        )

    def test_lambda_closure_late_binding_and_nonlocal_mutation(self) -> None:
        source = (
            "shaqo make():\n"
            "    x = 1\n"
            "    shaqo bump():\n"
            "        nonlocal x\n"
            "        x += 1\n"
            "    g = lambda: (bump(), x)[1]\n"
            "    soo_celi g\n"
            "h = make()\n"
            "daabac(h(), h(), h())\n"
            "fs = []\n"
            "ku_celi i gudaha range(3):\n"
            "    fs.append(lambda: i)\n"
            "daabac([f() for f in fs])\n"
        )
        self.assertEqual(self.run_ak(source), "2 3 4\n[2, 2, 2]\n")

    def test_lambda_callback_apis_and_key_errors(self) -> None:
        source = (
            "data = [(1, 'b'), (3, 'a'), (2, 'c')]\n"
            "daabac(sorted(data, key=lambda p: p[0]))\n"
            "daabac(sorted(data, key=lambda p: p[1]))\n"
            "daabac(min(data, key=lambda p: p[0])[0])\n"
            "daabac(max(data, key=lambda p: p[0])[0])\n"
            "x = [1, 2, 3]\n"
            "x.sort(key=lambda v: -v)\n"
            "daabac(x)\n"
            "isku_day:\n"
            "    sorted([1, 2], key=lambda v: [v] if v == 1 else v)\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac('bad key comparison')\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[(1, 'b'), (2, 'c'), (3, 'a')]\n"
            "[(3, 'a'), (1, 'b'), (2, 'c')]\n"
            "1\n3\n"
            "[3, 2, 1]\n"
            "bad key comparison\n",
        )

    def test_lambda_in_class_and_method_attributes(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo __init__(self, n):\n"
            "        self.n = n\n"
            "        self.double = lambda: self.n * 2\n"
            "    f = lambda self: 7\n"
            "    g = [lambda self: 9][0]\n"
            "a = A(6)\n"
            "daabac(a.double(), a.f(), A.f(a), a.g(), A.g(a))\n"
        )
        self.assertEqual(self.run_ak(source), "12 7 7 9 9\n")

    def test_lambda_is_interpreter_owned_controlled_callable(self) -> None:
        interpreter, stdout = self.make_interpreter()
        interpreter.run("g = lambda x: x + 1\ndaabac(g, str(g))\n", filename="<test>")
        self.assertEqual(stdout.getvalue(), "<shaqo <lambda>> <shaqo <lambda>>\n")
        value = interpreter.module_env.values["g"]  # type: ignore[union-attr]
        self.assertIsInstance(value, LambdaFunction)
        self.assertNotIsInstance(value, types.FunctionType)
        self.assertNotIsInstance(value, BuiltinFunction)

    def test_lambda_recursion_and_step_limits(self) -> None:
        source = (
            "fact = lambda n: 1 if n <= 1 else n * fact(n - 1)\n"
            "daabac(fact(5))\n"
        )
        self.assertEqual(self.run_ak(source), "120\n")
        self.assert_ak_error(
            "f = lambda n: 1 if n <= 0 else f(n - 1)\nf(100)\n",
            ExecutionLimitError,
            limits=ExecutionLimits(max_recursion_depth=8),
            contains=("Xadka recursion-ka (8)", "<lambda>"),
        )
        self.assert_ak_error(
            "f = lambda x: x + 1\n"
            "i = 0\n"
            "inta i < 100:\n"
            "    i = f(i)\n",
            ExecutionLimitError,
            limits=ExecutionLimits(max_steps=30),
        )

    def test_lambda_binding_errors_are_controlled(self) -> None:
        cases = (
            ("g = lambda a, b=2: a + b\ng()\n", "waxaa ka maqan dood boos ah: a"),
            ("g = lambda a, b=2: a + b\ng(1, 2, 3)\n", "ugu badnaan 2 dood oo boos ah"),
            ("g = lambda a, b=2: a + b\ng(1, a=2)\n", "laba jeer doodda 'a'"),
            ("g = lambda a: a\ng(b=1)\n", "ma aqbalo doodda keyword ah 'b'"),
            ("g = lambda *, x: x\ng()\n", "ka maqan dood keyword-only ah: x"),
            ("g = lambda a, /, b: (a, b)\ng(a=1, b=2)\n", "keyword ah 'a'"),
            ("g = lambda x: x\ng(1, y=2)\n", "keyword ah 'y'"),
        )
        for source, fragment in cases:
            with self.subTest(fragment=fragment):
                error = self.assert_ak_error(
                    source,
                    AkuuRuntimeError,
                    python_type="TypeError",
                    contains=("<lambda>()", fragment),
                )
                self.assertNotIn("Traceback (most recent call last)", error.format())

    def test_lambda_multiline_traceback_and_callable_security(self) -> None:
        error = self.assert_ak_error(
            "g = lambda x: (\n"
            "    x + 1\n"
            "    +\n"
            "    (x / 0)\n"
            ")\n"
            "g(1)\n",
            AkuuRuntimeError,
            python_type="ZeroDivisionError",
        )
        text = error.format()
        for fragment in ("<lambda>", "line 4, in <lambda>", "(x / 0)", "^"):
            self.assertIn(fragment, text)
        self.assertNotIn("Traceback (most recent call last)", text)

        for source, error_type, fragment in (
            ("g = lambda x: x.__class__\n", SecurityError, "private/dunder"),
            ("g = lambda x: (y := x)\n", UnsupportedFeatureError, "walrus operator"),
            ("g = lambda: (yield 1)\n", UnsupportedFeatureError, "yield"),
            (
                "g = lambda: (i for i in range(3))\n",
                UnsupportedFeatureError,
                "generator expression",
            ),
        ):
            with self.subTest(source=source):
                self.assert_ak_error(source, error_type, contains=(fragment,))


# ---------------------------------------------------------------------------
# E4 — stdlib.xisaab additions
# ---------------------------------------------------------------------------


class V06XisaabTests(V06TestCase):
    def test_new_xisaab_exports_are_controlled_builtins(self) -> None:
        interpreter, _ = self.make_interpreter()
        module = build_stdlib_module(interpreter, "stdlib.xisaab")
        assert module is not None
        new_names = {
            "isclose",
            "trunc",
            "gcd",
            "lcm",
            "hypot",
            "factorial",
            "comb",
            "perm",
            "fsum",
        }
        for name in new_names:
            with self.subTest(name=name):
                value = module.exports[name]
                self.assertIs(type(value), BuiltinFunction)
                self.assertIs(value.impl.__self__ if hasattr(value.impl, "__self__") else module, module)
                self.assertNotIsInstance(value, types.FunctionType)

    def test_isclose_known_values_and_special_numbers(self) -> None:
        cases = [
            ((1.0, 1.0), {}, True),
            ((1.0, 1.1), {}, False),
            ((1.0, 1.0000000001), {}, True),
            ((1.0, 1.1), {"abs_tol": 0.2}, True),
            ((1.0, 1.1), {"rel_tol": 0.2}, True),
            ((float("inf"), float("inf")), {}, True),
            ((float("inf"), float("-inf")), {}, False),
            ((float("nan"), float("nan")), {}, False),
            ((1.0, 1.0), {"rel_tol": 0.0, "abs_tol": 0.0}, True),
            ((1.0, 1.0), {"abs_tol": float("nan")}, True),
        ]
        for args, kwargs, expected in cases:
            with self.subTest(args=args, kwargs=kwargs):
                self.assertEqual(
                    self.stdlib_call("isclose", *args, kwargs=kwargs),
                    expected,
                )
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.xisaab as x\n"
                "daabac(x.isclose(1.0, 1.0), x.isclose(1.0, 1.1), "
                "x.isclose(1.0, 1.1, abs_tol=0.2))\n"
            ),
            "True False True\n",
        )

    def test_trunc_gcd_lcm_hypot_known_values(self) -> None:
        self.assertEqual(self.stdlib_call("trunc", 3.7), 3)
        self.assertEqual(self.stdlib_call("trunc", -3.7), -3)
        self.assertEqual(self.stdlib_call("trunc", 5), 5)
        self.assertEqual(self.stdlib_call("trunc", -0.0), 0)
        self.assertEqual(self.stdlib_call("gcd", -4, 6), 2)
        self.assertEqual(self.stdlib_call("gcd", 0, 0), 0)
        self.assertEqual(self.stdlib_call("gcd", 48, 18), 6)
        self.assertEqual(self.stdlib_call("lcm", -4, 6), 12)
        self.assertEqual(self.stdlib_call("lcm", 0, 6), 0)
        self.assertEqual(self.stdlib_call("lcm", 21, 6), 42)
        self.assertEqual(self.stdlib_call("hypot", 3, 4), 5.0)
        self.assertEqual(
            self.stdlib_call("hypot", 1e308, 1e308),
            math.hypot(1e308, 1e308),
        )
        self.assertTrue(math.isnan(self.stdlib_call("hypot", float("nan"), 1)))
        self.assertEqual(
            self.stdlib_call("hypot", float("nan"), float("inf")),
            float("inf"),
        )
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.xisaab as x\n"
                "daabac(x.trunc(-3.7), x.gcd(-4, 6), x.lcm(-4, 6), x.hypot(3, 4))\n"
            ),
            "-3 2 12 5.0\n",
        )

    def test_factorial_comb_perm_known_values(self) -> None:
        for n, expected in ((0, 1), (1, 1), (5, 120), (20, math.factorial(20))):
            self.assertEqual(self.stdlib_call("factorial", n), expected)
        comb_cases = [
            (5, 2, 10),
            (5, 6, 0),
            (5, 0, 1),
            (5, 5, 1),
            (100, 50, math.comb(100, 50)),
        ]
        for n, k, expected in comb_cases:
            with self.subTest(kind="comb", n=n, k=k):
                self.assertEqual(self.stdlib_call("comb", n, k), expected)
        perm_cases = [
            (5, 2, 20),
            (5, 6, 0),
            (5, 0, 1),
            (5, 5, 120),
            (50, 25, math.perm(50, 25)),
        ]
        for n, k, expected in perm_cases:
            with self.subTest(kind="perm", n=n, k=k):
                self.assertEqual(self.stdlib_call("perm", n, k), expected)
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.xisaab as x\n"
                "daabac(x.factorial(0), x.factorial(10), x.comb(5, 2), "
                "x.comb(5, 6), x.perm(5, 2), x.perm(5, 6))\n"
            ),
            "1 3628800 10 0 20 0\n",
        )

    def test_fsum_precision_and_iterables(self) -> None:
        cases = [
            ([], 0.0),
            ([1, 2.5, 3], 6.5),
            ([1e100, 1.0, -1e100], 1.0),
            ([0.1] * 10, math.fsum([0.1] * 10)),
            ((1, 2, 3), 6.0),
            (range(10), 45.0),
            ([float("nan")], None),
            ([float("inf"), 1.0], float("inf")),
        ]
        for values, expected in cases:
            with self.subTest(values=repr(values)[:40]):
                result = self.stdlib_call("fsum", values)
                if expected is None:
                    self.assertTrue(math.isnan(result))  # type: ignore[arg-type]
                else:
                    self.assertEqual(result, expected)
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.xisaab as x\n"
                "daabac(x.fsum([1e100, 1.0, -1e100]), x.fsum((1, 2, 3)), "
                "x.fsum([]))\n"
            ),
            "1.0 6.0 0.0\n",
        )

    def test_domain_and_overflow_errors_for_new_functions(self) -> None:
        cases = [
            ("isclose", (1.0, 2.0), {"rel_tol": -1.0}, "ValueError"),
            ("isclose", (1.0, 2.0), {"abs_tol": -0.1}, "ValueError"),
            ("trunc", (float("nan"),), {}, "ValueError"),
            ("trunc", (float("inf"),), {}, "OverflowError"),
            ("trunc", (float("-inf"),), {}, "OverflowError"),
            ("hypot", (1.7e308, 1.7e308), {}, "OverflowError"),
            ("hypot", (10**400, 1), {}, "OverflowError"),
            ("factorial", (-1,), {}, "ValueError"),
            ("comb", (-1, 2), {}, "ValueError"),
            ("comb", (2, -1), {}, "ValueError"),
            ("perm", (-1, 2), {}, "ValueError"),
            ("perm", (2, -1), {}, "ValueError"),
            ("fsum", ([float("inf"), float("-inf")],), {}, "ValueError"),
            ("fsum", ([1e308, 1e308],), {}, "OverflowError"),
            ("fsum", ([10**400],), {}, "OverflowError"),
        ]
        for name, args, kwargs, python_type in cases:
            with self.subTest(name=name, args=args, kwargs=kwargs):
                error = self.assert_stdlib_error(
                    name,
                    args,
                    AkuuRuntimeError,
                    python_type=python_type,
                    kwargs=kwargs,
                )
                self.assertNotIn("Traceback (most recent call last)", error.format())
                caught = (
                    "soo_geli stdlib.xisaab as x\n"
                    "isku_day:\n"
                    f"    x.{name}(*{list(args)!r}, **{kwargs!r})\n"
                    "haddii_qalad_dhaco Exception:\n"
                    "    daabac('caught')\n"
                )
                # Use an AkuuPy-safe direct call spelling instead of **kwargs
                # repr (which contains Python-only None/True spellings).
                if kwargs:
                    call = f"x.{name}({args[0]!r}, {args[1]!r}, " + ", ".join(
                        f"{key}={value!r}" for key, value in kwargs.items()
                    ) + ")"
                else:
                    call = f"x.{name}(" + ", ".join(self._ak_literal(a) for a in args) + ")"
                caught = (
                    "soo_geli stdlib.xisaab as x\n"
                    "isku_day:\n"
                    f"    {call}\n"
                    "haddii_qalad_dhaco Exception:\n"
                    "    daabac('caught')\n"
                )
                self.assertEqual(self.run_ak(caught), "caught\n")

    @staticmethod
    def _ak_literal(value: object) -> str:
        if isinstance(value, float):
            if math.isnan(value):
                return "float('nan')"
            if math.isinf(value):
                return "float('inf')" if value > 0 else "float('-inf')"
            return repr(value)
        return repr(value)

    def test_rejected_types_for_numeric_functions(self) -> None:
        bad_values = ("True", "False", "'x'", "[1]", "{'a': 1}", "None")
        numeric_multi = (("isclose", 2), ("hypot", 2))
        for name, count in numeric_multi:
            for bad in bad_values:
                for position in range(count):
                    args = ["1"] * count
                    args[position] = bad
                    with self.subTest(name=name, args=args):
                        self.assert_ak_error(
                            "soo_geli stdlib.xisaab as x\n"
                            f"daabac(x.{name}({', '.join(args)}))\n",
                            AkuuRuntimeError,
                            python_type="TypeError",
                        )
        for bad in bad_values:
            with self.subTest(name="trunc", bad=bad):
                self.assert_ak_error(
                    "soo_geli stdlib.xisaab as x\n"
                    f"daabac(x.trunc({bad}))\n",
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
        for bad in ("True", "False", "'x'", "{'a': 1}", "None"):
            with self.subTest(name="fsum", bad=bad):
                self.assert_ak_error(
                    "soo_geli stdlib.xisaab as x\n"
                    f"daabac(x.fsum({bad}))\n",
                    AkuuRuntimeError,
                    python_type="TypeError",
                )
        self.assert_ak_error(
            "soo_geli stdlib.xisaab as x\n"
            "daabac(x.fsum([1, True]))\n",
            AkuuRuntimeError,
            python_type="TypeError",
        )
        self.assert_ak_error(
            "soo_geli stdlib.xisaab as x\n"
            "daabac(x.fsum([1, None]))\n",
            AkuuRuntimeError,
            python_type="TypeError",
        )
        self.assert_ak_error(
            "soo_geli stdlib.xisaab as x\n"
            "daabac(x.fsum('abc'))\n",
            AkuuRuntimeError,
            python_type="TypeError",
        )

    def test_exact_int_functions_reject_float_and_bool(self) -> None:
        exact_cases = (
            ("gcd", 2),
            ("lcm", 2),
            ("factorial", 1),
            ("comb", 2),
            ("perm", 2),
        )
        bad_values = (True, False, 2.0, "2", None, [2])
        for name, count in exact_cases:
            for bad in bad_values:
                for position in range(count):
                    args = [2] * count
                    args[position] = bad
                    with self.subTest(name=name, args=args):
                        self.assert_stdlib_error(
                            name,
                            tuple(args),
                            AkuuRuntimeError,
                            python_type="TypeError",
                        )

    def test_wrong_arity_and_keyword_rules(self) -> None:
        arity_cases = {
            "isclose": [(), (1,), (1, 2, 3)],
            "trunc": [(), (1, 2)],
            "gcd": [(), (1,), (1, 2, 3)],
            "lcm": [(), (1,), (1, 2, 3)],
            "hypot": [(), (1,), (1, 2, 3)],
            "factorial": [(), (1, 2)],
            "comb": [(), (1,), (1, 2, 3)],
            "perm": [(), (1,), (1, 2, 3)],
            "fsum": [(), ([1], [2])],
        }
        for name, arg_lists in arity_cases.items():
            for args in arg_lists:
                with self.subTest(name=name, args=args):
                    self.assert_stdlib_error(
                        name, args, AkuuRuntimeError, python_type="TypeError"
                    )
        for name, args, kwargs in (
            ("isclose", (1, 2), {"extra": 1}),
            ("isclose", (1, 2), {"rel_tol": True}),
            ("isclose", (1, 2), {"abs_tol": False}),
            ("trunc", (), {"value": 1}),
            ("gcd", (), {"a": 1, "b": 2}),
            ("factorial", (), {"n": 3}),
            ("comb", (), {"n": 5, "k": 2}),
            ("fsum", (), {"values": [1]}),
        ):
            with self.subTest(name=name, kwargs=kwargs):
                self.assert_stdlib_error(
                    name,
                    args,
                    AkuuRuntimeError,
                    python_type="TypeError",
                    kwargs=kwargs,
                )
        self.assert_ak_error(
            "soo_geli stdlib.xisaab as x\n"
            "daabac(x.isclose(1.0, 1.0, 0.1))\n",
            AkuuRuntimeError,
            python_type="TypeError",
        )
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.xisaab as x\n"
                "daabac(x.isclose(1.0, 1.1, rel_tol=0.2, abs_tol=0.0))\n"
            ),
            "True\n",
        )

    def test_result_bit_limits_are_uncatchable(self) -> None:
        limits = ExecutionLimits(max_integer_bits=64)
        cases = [
            ("trunc", (1e30,), {}),
            ("factorial", (30,), {}),
            ("comb", (100, 50), {}),
            ("perm", (30, 15), {}),
            ("lcm", ((1 << 40), (1 << 40) + 1), {}),
        ]
        for name, args, kwargs in cases:
            with self.subTest(name=name):
                self.assert_stdlib_error(
                    name,
                    args,
                    ExecutionLimitError,
                    limits=limits,
                    kwargs=kwargs,
                )
        for name, args in (
            ("gcd", (1 << 70, 2)),
            ("lcm", (0, 1 << 70)),
            ("factorial", (1 << 70,)),
            ("comb", (1 << 70, 2)),
            ("perm", (1 << 70, 2)),
        ):
            with self.subTest(name=name, stage="input"):
                self.assert_stdlib_error(name, args, ExecutionLimitError, limits=limits)
        self.assertEqual(
            self.stdlib_call("lcm", 12, 18, limits=limits),
            36,
        )
        self.assertEqual(
            self.stdlib_call("comb", 10, 5, limits=limits),
            252,
        )
        self.assert_ak_error(
            "soo_geli stdlib.xisaab as x\n"
            "isku_day:\n"
            "    daabac(x.factorial(30))\n"
            "haddii_qalad_dhaco ExecutionLimitError:\n"
            "    daabac('must not catch')\n",
            ExecutionLimitError,
            limits=limits,
        )

    def test_combinatoric_prechecks_avoid_host_cpu_and_allocation(self) -> None:
        with mock.patch.object(
            math, "factorial", side_effect=AssertionError("host factorial called")
        ):
            self.assert_stdlib_error(
                "factorial",
                (100_000,),
                ExecutionLimitError,
                contains=("bits",),
            )
        with mock.patch.object(
            math, "comb", side_effect=AssertionError("host comb called")
        ):
            self.assert_stdlib_error(
                "comb",
                (200_000, 100_000),
                ExecutionLimitError,
                contains=("tallaabooyinka",),
            )
            self.assert_stdlib_error(
                "comb",
                (2_000_000, 1_000_000),
                ExecutionLimitError,
                contains=("bits",),
            )
        with mock.patch.object(
            math, "perm", side_effect=AssertionError("host perm called")
        ):
            self.assert_stdlib_error(
                "perm",
                (200_000, 100_000),
                ExecutionLimitError,
                contains=("bits",),
            )
        self.assert_stdlib_error(
            "factorial",
            (10**400,),
            ExecutionLimitError,
            contains=("bits",),
        )

    def test_fsum_sequence_and_step_limits(self) -> None:
        self.assert_stdlib_error(
            "fsum",
            (range(6),),
            ExecutionLimitError,
            limits=ExecutionLimits(max_sequence_length=5),
        )
        self.assertEqual(
            self.stdlib_call(
                "fsum",
                range(5),
                limits=ExecutionLimits(max_sequence_length=5),
            ),
            10.0,
        )
        self.assert_stdlib_error(
            "fsum",
            (range(100),),
            ExecutionLimitError,
            limits=ExecutionLimits(max_steps=20),
        )
        self.assertEqual(
            self.run_ak(
                "soo_geli stdlib.xisaab as x\n"
                "daabac(x.fsum([1, 2, 3]), x.fsum(range(5)))\n",
                limits=ExecutionLimits(max_sequence_length=5),
            ),
            "6.0 10.0\n",
        )

    def test_host_failures_are_sanitized_for_every_new_function(self) -> None:
        host_names = {
            "isclose": "isclose",
            "trunc": "trunc",
            "gcd": "gcd",
            "lcm": "gcd",
            "hypot": "hypot",
            "factorial": "factorial",
            "comb": "comb",
            "perm": "perm",
            "fsum": "fsum",
        }
        calls: dict[str, tuple[tuple[object, ...], dict[str, object]]] = {
            "isclose": ((1.0, 1.0), {}),
            "trunc": ((1.5,), {}),
            "gcd": ((4, 6), {}),
            "lcm": ((4, 6), {}),
            "hypot": ((3, 4), {}),
            "factorial": ((5,), {}),
            "comb": ((5, 2), {}),
            "perm": ((5, 2), {}),
            "fsum": (([1, 2],), {}),
        }
        secret = "SUPER-SECRET-HOST-DETAIL-42"
        for name, host_name in host_names.items():
            args, kwargs = calls[name]
            for exc in (
                ValueError(secret),
                OverflowError(secret),
                RuntimeError(secret),
                TypeError(secret),
            ):
                with self.subTest(name=name, host_exc=type(exc).__name__):
                    with mock.patch.object(math, host_name, side_effect=exc):
                        error = self.assert_stdlib_error(
                            name,
                            args,
                            AkuuRuntimeError,
                            kwargs=kwargs,
                        )
                    self.assertNotIn("SECRET", error.message)  # type: ignore[attr-defined]
                    self.assertNotIn("SECRET", error.format())
                    self.assertNotIsInstance(error, SecurityError)
                    self.assertNotIsInstance(error, ExecutionLimitError)

    def test_nan_and_infinity_table_for_new_functions(self) -> None:
        source = (
            "soo_geli stdlib.xisaab as x\n"
            "nan = float('nan')\n"
            "inf = float('inf')\n"
            "ninf = float('-inf')\n"
            "daabac(x.isclose(inf, inf), x.isclose(inf, ninf), "
            "x.isclose(nan, nan))\n"
            "daabac(x.isnan(x.hypot(nan, 1)), x.isnan(x.hypot(1, nan)), "
            "x.isinf(x.hypot(inf, nan)), x.isinf(x.hypot(nan, inf)))\n"
            "daabac(x.isnan(x.fsum([nan, 1.0])), x.isinf(x.fsum([inf, 1.0])))\n"
            "isku_day:\n"
            "    x.hypot(1.7e308, 1.7e308)\n"
            "haddii_qalad_dhaco OverflowError:\n"
            "    daabac('hypot overflow')\n"
            "isku_day:\n"
            "    x.fsum([inf, ninf])\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac('fsum mixed infinity')\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "True False False\n"
            "True True True True\n"
            "True True\n"
            "hypot overflow\n"
            "fsum mixed infinity\n",
        )


# ---------------------------------------------------------------------------
# E5 / 0.6.0 contracts and repository quality gates
# ---------------------------------------------------------------------------


class V06ContractTests(V06TestCase):
    def test_version_is_0_6_1_and_hints_reference_0_6(self) -> None:
        self.assertEqual(AKUUPY_VERSION, "0.6.1")
        self.assertEqual(akuupy.__version__, "0.6.1")
        error = self.assert_ak_error(
            "x = (i for i in range(3))\n",
            UnsupportedFeatureError,
            contains=("AkuuPy 0.6.1", "Language supported in 0.6"),
        )
        assert error.hint is not None
        self.assertIn("AkuuPy 0.6.1", error.hint)

    def test_keyword_builtin_and_method_registries_unchanged(self) -> None:
        self.assertEqual(len(KEYWORD_SPECS), 21)
        self.assertEqual(len(KEYWORDS), 21)
        self.assertNotIn("lambda", KEYWORDS)
        self.assertEqual(
            set(BUILTIN_NAMES),
            {
                "print",
                "input",
                "len",
                "range",
                "int",
                "float",
                "str",
                "bool",
                "list",
                "tuple",
                "dict",
                "set",
                "abs",
                "round",
                "chr",
                "ord",
                "any",
                "all",
                "sum",
                "min",
                "max",
                "sorted",
                "reversed",
                "enumerate",
                "zip",
            },
        )
        sizes = {
            str: 42,
            list: 11,
            tuple: 2,
            dict: 10,
            set: 17,
            frozenset: 8,
        }
        for typ, expected_size in sizes.items():
            with self.subTest(type=typ.__name__):
                self.assertEqual(len(_METHOD_ALLOWLIST[typ]), expected_size)
                self.assertNotIn("__class__", _METHOD_ALLOWLIST[typ])

    def test_stdlib_surface_and_deferred_capabilities_unchanged(self) -> None:
        self.assertEqual(
            APPROVED_STDLIB_MODULES,
            frozenset({"stdlib.xisaab", "stdlib.waqti", "stdlib.json"}),
        )
        for leaf in ("waqti", "json"):
            interpreter, _ = self.make_interpreter()
            module = build_stdlib_module(interpreter, f"stdlib.{leaf}")
            assert module is not None
            if leaf == "waqti":
                self.assertEqual(
                    set(module.exports),
                    {"now", "now_utc", "format", "add", "diff"},
                )
            else:
                self.assertEqual(set(module.exports), {"parse", "stringify"})
        for source in (
            "soo_geli stdlib.fayl\n",
            "soo_geli stdlib.http\n",
            "import os\n",
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source, AkuuRuntimeError, python_type="ModuleNotFoundError"
                )
        self.assert_ak_error("x = b'bytes'\n", AkuuSyntaxError)
        self.assertEqual(self.run_ak("x = {1, 2}\ndaabac(x)\n"), "{1, 2}\n")
        interpreter, _ = self.make_interpreter()
        interpreter.run("x = {i: i for i in range(2)}\n", filename="<test>")
        self.assertEqual(
            interpreter.module_env.values["x"], {0: 0, 1: 1}  # type: ignore[union-attr]
        )

    def test_unsupported_language_features_remain_rejected(self) -> None:
        cases = (
            ("x = (i for i in range(3))\n", "generator expression"),
            ("with x:\n    pass\n", "with"),
            ("async def f():\n    pass\n", "async function"),
            ("@deco\ndef f():\n    pass\n", "decorators"),
            ("x = (y := 1)\n", "walrus operator"),
            ("def f():\n    yield 1\n", "yield"),
            ("x: int = 1\n", "annotated assignment"),
        )
        for source, label in cases:
            with self.subTest(label=label):
                self.assert_ak_error(
                    source,
                    UnsupportedFeatureError,
                    contains=("Maanta lama taageero", label),
                )

    def test_quality_gate_assets_exist_and_ci_covers_supported_matrix(self) -> None:
        workflow = ROOT / ".github" / "workflows" / "ci.yml"
        self.assertTrue(workflow.is_file(), workflow)
        text = workflow.read_text(encoding="utf-8")
        for python_version in ("3.12", "3.13", "3.14"):
            self.assertIn(python_version, text)
        for runner in ("ubuntu-latest", "windows-latest", "macos-latest"):
            self.assertIn(runner, text)
        self.assertIn("unittest discover", text)
        self.assertIn("tools/verify_examples.py", text)
        self.assertIn("tools/verify_release.py", text)
        for relative in (
            "tools/benchmarks.py",
            "tools/verify_examples.py",
            "tools/verify_release.py",
            "docs/RELEASE_CHECKLIST.md",
        ):
            with self.subTest(relative=relative):
                self.assertTrue((ROOT / relative).is_file(), relative)


if __name__ == "__main__":
    unittest.main()
