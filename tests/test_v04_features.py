"""Tests for AkuuPy 0.4.0: developer tools, diagnostics, and tracing.

The 0.1.0-0.3.0 suites remain in ``test_translator.py``,
``test_interpreter.py``, ``test_cli.py``, ``test_v02_features.py``, and
``test_v03_features.py``.  This file adds dedicated coverage for error
codes/hints, structured diagnostics, multi-file/JSON checking, and the
opt-in execution trace API and CLI flag.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import FrozenInstanceError
from pathlib import Path

import akuupy
from akuupy import (
    DIAGNOSTIC_CODES,
    Diagnostic,
    ExecutionLimits,
    Interpreter,
    RuntimeFrame,
    TraceEvent,
    diagnostic_from_error,
    diagnostic_from_os_error,
    run,
    run_file,
)
from akuupy._builtins import BUILTIN_NAMES
from akuupy._runtime import _METHOD_ALLOWLIST
from akuupy.cli import main
from akuupy.errors import (
    AkuuError,
    AkuuRuntimeError,
    AkuuSyntaxError,
    ExecutionLimitError,
    SecurityError,
    TranslationError,
    UnsupportedFeatureError,
)
from akuupy.keywords import AKUUPY_VERSION, KEYWORD_SPECS

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "main.py"


def run_main(
    *args: str,
    input_text: str | None = None,
    cwd: Path = ROOT,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        cwd=str(cwd),
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
    )


def run_module(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "akuupy", *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
    )


class V04TestCase(unittest.TestCase):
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
        trace_hook=None,
    ) -> tuple[Interpreter, io.StringIO]:
        stdout = io.StringIO()
        interpreter = Interpreter(
            stdin=io.StringIO(""),
            stdout=stdout,
            limits=limits,
            module_root=module_root,
            trace_hook=trace_hook,
        )
        return interpreter, stdout

    def assert_ak_error(
        self,
        source: str,
        error_type: type[BaseException],
        *,
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
    ) -> BaseException:
        interpreter, _ = self.make_interpreter(limits=limits)
        with self.assertRaises(error_type) as caught:
            interpreter.run(source, filename=filename)
        return caught.exception


# ---------------------------------------------------------------------------
# A. Version, public API, and preserved security invariants
# ---------------------------------------------------------------------------


class V04VersionAndApiTests(V04TestCase):
    def test_version_is_0_5_0_everywhere(self) -> None:
        self.assertEqual(AKUUPY_VERSION, "0.6.0")
        self.assertEqual(akuupy.__version__, "0.6.0")
        self.assertEqual(len(KEYWORD_SPECS), 21)

    def test_cli_version_entry_points(self) -> None:
        for runner in (run_main, run_module):
            with self.subTest(runner=runner.__name__):
                result = runner("--version")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "akuupy 0.6.0\n")
                self.assertEqual(result.stderr, "")

    def test_developer_tool_public_exports(self) -> None:
        expected = {
            "DIAGNOSTIC_CODES",
            "Diagnostic",
            "TraceEvent",
            "diagnostic_from_error",
            "diagnostic_from_os_error",
        }
        self.assertTrue(expected.issubset(set(akuupy.__all__)))
        for name in expected:
            self.assertTrue(hasattr(akuupy, name), name)

    def test_existing_security_allowlists_are_unchanged(self) -> None:
        self.assertEqual(len(BUILTIN_NAMES), 25)
        self.assertEqual(
            set(_METHOD_ALLOWLIST),
            {str, list, tuple, dict, set, frozenset},
        )
        for name in ("eval", "exec", "compile", "open", "getattr", "setattr"):
            self.assertNotIn(name, BUILTIN_NAMES)
            self.assertNotIn(name, _METHOD_ALLOWLIST[str])


# ---------------------------------------------------------------------------
# B. Error codes, phases, hints, and formatting
# ---------------------------------------------------------------------------


class V04ErrorMetadataTests(V04TestCase):
    def test_error_code_phase_and_type_table(self) -> None:
        cases = [
            (AkuuError("x"), "AKU0000", "runtime", "AkuuError", None),
            (TranslationError("x"), "AKU0001", "translation", "TranslationError", True),
            (AkuuSyntaxError("x"), "AKU0002", "syntax", "SyntaxError", None),
            (
                UnsupportedFeatureError("feature"),
                "AKU0003",
                "validation",
                "UnsupportedFeatureError",
                True,
            ),
            (SecurityError("x"), "AKU0004", "security", "SecurityError", True),
            (
                ExecutionLimitError("x"),
                "AKU0005",
                "limit",
                "ExecutionLimitError",
                True,
            ),
            (
                AkuuRuntimeError("x", python_type="NameError"),
                "AKU0100",
                "runtime",
                "NameError",
                True,
            ),
        ]
        for error, code, phase, type_name, has_hint in cases:
            with self.subTest(error=type(error).__name__):
                self.assertEqual(error.code, code)
                self.assertEqual(error.phase, phase)
                diagnostic = error.to_diagnostic()
                self.assertEqual(diagnostic.code, code)
                self.assertEqual(diagnostic.phase, phase)
                self.assertEqual(diagnostic.exception_type, type_name)
                if has_hint is True:
                    self.assertTrue(error.hint)
                else:
                    self.assertIsNone(error.hint)

    def test_translation_error_has_code_and_hint(self) -> None:
        error = self.assert_ak_error(
            'daabac("hello)\n', TranslationError, filename="broken.ak"
        )
        self.assertEqual(error.code, "AKU0001")
        self.assertEqual(error.phase, "translation")
        self.assertIn("xargaha (quotes)", error.hint)
        text = error.format()
        self.assertIn("Khalad turjumaad (TranslationError)", text)
        self.assertIn("Tilmaam (hint):", text)

    def test_syntax_error_hint_for_missing_colon(self) -> None:
        error = self.assert_ak_error(
            'haddii Run\n    daabac("x")\n',
            AkuuSyntaxError,
            filename="colon.ak",
        )
        self.assertNotIsInstance(error, UnsupportedFeatureError)
        self.assertEqual(error.code, "AKU0002")
        self.assertEqual(error.phase, "syntax")
        self.assertIn("Ku dar ':'", error.hint)
        text = error.format()
        lines = text.splitlines()
        self.assertIn("haddii Run", text)
        self.assertTrue(any(line.strip() == "^" for line in lines))
        self.assertTrue(lines[-1].startswith("  Tilmaam (hint): "))

    def test_syntax_error_hint_for_invalid_syntax(self) -> None:
        error = self.assert_ak_error("x = \n", AkuuSyntaxError)
        self.assertEqual(error.code, "AKU0002")
        self.assertIn("qaab-dhismeedka bayaanka", error.hint)
        self.assertIn("Tilmaam (hint):", error.format())

    def test_unsupported_feature_has_code_and_hint(self) -> None:
        error = self.assert_ak_error(
            "from os import path\n", UnsupportedFeatureError
        )
        self.assertEqual(error.feature, "import")
        self.assertEqual(error.code, "AKU0003")
        self.assertEqual(error.phase, "validation")
        self.assertIn("AkuuPy 0.6.0", error.hint)
        self.assertIn("'Language supported in 0.6'", error.hint)
        self.assertIn("Maanta lama taageero: import.", error.format())

    def test_security_error_has_code_and_hint(self) -> None:
        error = self.assert_ak_error("daabac(().__class__)\n", SecurityError)
        self.assertEqual(error.code, "AKU0004")
        self.assertEqual(error.phase, "security")
        self.assertIn("private/dunder", error.hint)
        text = error.format()
        self.assertIn("Tilmaam (hint):", text)
        self.assertIn("().__class__", text)

    def test_execution_limit_has_code_and_hint(self) -> None:
        error = self.assert_ak_error(
            "x = 0\ninta Run:\n    x += 1\n",
            ExecutionLimitError,
            limits=ExecutionLimits(max_steps=20),
        )
        self.assertEqual(error.code, "AKU0005")
        self.assertEqual(error.phase, "limit")
        self.assertIn("--max-", error.hint)
        self.assertIn("Tilmaam (hint):", error.format())

    def test_runtime_hints_for_common_failures(self) -> None:
        cases = [
            ("daabac(aan_jirin)\n", "NameError", "magacu sax yahay"),
            ("x = 1 / 0\n", "ZeroDivisionError", "qaybiyaha"),
            ('daabac("Akuu" + 1)\n', "TypeError", "nooca xogta"),
            ('daabac(int("abc"))\n', "ValueError", "qiimaha la bixiyay"),
            ("daabac([1][4])\n", "IndexError", "index-ku"),
            ('daabac({"a": 1}["b"])\n', "KeyError", "furaha dict-ka"),
            ('daabac("x".nope())\n', "AttributeError", "sifada ama method-ka"),
            ("assert Been\n", "AssertionError", "assert"),
        ]
        for source, python_type, hint_fragment in cases:
            with self.subTest(python_type=python_type):
                error = self.assert_ak_error(source, AkuuRuntimeError)
                self.assertEqual(error.python_type, python_type)
                self.assertEqual(error.code, "AKU0100")
                self.assertIn(hint_fragment, error.hint)
                text = error.format()
                self.assertIn("Tilmaam (hint):", text)
                self.assertTrue(text.startswith("Khalad: "))

    def test_custom_exception_has_no_generic_runtime_hint(self) -> None:
        source = (
            "fasal MyError(Exception):\n"
            "    pass\n"
            'tuur_qalad MyError("boom")\n'
        )
        error = self.assert_ak_error(source, AkuuRuntimeError)
        self.assertEqual(error.python_type, "MyError")
        self.assertIsNone(error.hint)
        self.assertNotIn("Tilmaam (hint):", error.format())

    def test_hint_can_be_overridden_or_disabled(self) -> None:
        custom = AkuuRuntimeError(
            "boom", python_type="NameError", hint="custom hint"
        )
        self.assertEqual(custom.hint, "custom hint")
        self.assertIn("Tilmaam (hint): custom hint", custom.format())
        disabled = AkuuSyntaxError("bad", hint="")
        self.assertEqual(disabled.hint, "")
        self.assertNotIn("Tilmaam (hint):", disabled.format())

    def test_error_format_keeps_title_and_str_delegation(self) -> None:
        error = AkuuError("boom")
        self.assertEqual(error.format(), "Khalad: boom")
        self.assertEqual(str(error), error.format())


# ---------------------------------------------------------------------------
# C. Structured diagnostics
# ---------------------------------------------------------------------------


class V04DiagnosticTests(V04TestCase):
    def test_diagnostic_codes_registry(self) -> None:
        self.assertEqual(
            DIAGNOSTIC_CODES,
            {
                "AkuuError": "AKU0000",
                "TranslationError": "AKU0001",
                "AkuuSyntaxError": "AKU0002",
                "UnsupportedFeatureError": "AKU0003",
                "SecurityError": "AKU0004",
                "ExecutionLimitError": "AKU0005",
                "AkuuRuntimeError": "AKU0100",
                "FileError": "AKU0103",
            },
        )

    def test_syntax_diagnostic_dict_and_json(self) -> None:
        error = self.assert_ak_error(
            'haddii Run\n    daabac("x")\n',
            AkuuSyntaxError,
            filename="demo.ak",
        )
        diagnostic = error.to_diagnostic()
        self.assertIsInstance(diagnostic, Diagnostic)
        self.assertEqual(diagnostic, diagnostic_from_error(error))
        data = diagnostic.to_dict()
        self.assertEqual(
            set(data),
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
        self.assertEqual(data["code"], "AKU0002")
        self.assertEqual(data["severity"], "error")
        self.assertEqual(data["phase"], "syntax")
        self.assertEqual(data["type"], "SyntaxError")
        self.assertEqual(data["filename"], "demo.ak")
        self.assertEqual(data["line"], 1)
        self.assertEqual(data["column"], 10)
        self.assertEqual(data["source_line"], "haddii Run")
        self.assertIn("Ku dar ':'", data["hint"])
        self.assertNotIn("stack", data)
        round_trip = json.loads(json.dumps(data, ensure_ascii=False))
        self.assertEqual(round_trip, data)

    def test_runtime_diagnostic_stack_and_columns(self) -> None:
        source = (
            "shaqo qaybi(a, b):\n"
            "    soo_celi a / b\n"
            "qaybi(1, 0)\n"
        )
        error = self.assert_ak_error(
            source, AkuuRuntimeError, filename="qaybi.ak"
        )
        diagnostic = diagnostic_from_error(error)
        data = diagnostic.to_dict()
        self.assertEqual(data["code"], "AKU0100")
        self.assertEqual(data["phase"], "runtime")
        self.assertEqual(data["type"], "ZeroDivisionError")
        self.assertIsNone(data["line"])
        self.assertIsNone(data["column"])
        self.assertEqual(len(data["stack"]), 2)
        module_frame, function_frame = error.frames
        self.assertEqual(module_frame.name, "<module>")
        self.assertEqual(module_frame.lineno, 3)
        self.assertEqual(module_frame.filename, "qaybi.ak")
        self.assertEqual(module_frame.source_line, "qaybi(1, 0)")
        self.assertIsNotNone(module_frame.column)
        self.assertEqual(function_frame.name, "qaybi")
        self.assertEqual(function_frame.lineno, 2)
        self.assertEqual(function_frame.source_line, "    soo_celi a / b")
        self.assertEqual(function_frame.column, len("    soo_celi a / "))
        for entry in data["stack"]:
            self.assertEqual(
                set(entry),
                {"function", "filename", "line", "column", "source_line"},
            )
        self.assertEqual(data["stack"][0]["function"], "<module>")
        self.assertEqual(data["stack"][1]["line"], 2)
        self.assertEqual(
            data["stack"][1]["column"], len("    soo_celi a / ")
        )
        json.dumps(data, ensure_ascii=False)

    def test_runtime_format_prints_relative_caret_for_indented_line(self) -> None:
        source = "shaqo qaybi(a, b):\n    soo_celi a / b\nqaybi(1, 0)\n"
        error = self.assert_ak_error(source, AkuuRuntimeError)
        function_frame = error.frames[-1]
        caret_column = function_frame.column
        self.assertEqual(caret_column, len("    soo_celi a / "))
        lines = error.format().splitlines()
        expected_caret = " " * caret_column + "^"
        self.assertIn(expected_caret, lines)
        source_index = lines.index("    soo_celi a / b")
        self.assertEqual(lines[source_index + 1], expected_caret)

    def test_security_diagnostic_fields(self) -> None:
        error = self.assert_ak_error(
            "daabac(().__class__)\n", SecurityError, filename="dunder.ak"
        )
        data = diagnostic_from_error(error).to_dict()
        self.assertEqual(data["code"], "AKU0004")
        self.assertEqual(data["phase"], "security")
        self.assertEqual(data["type"], "SecurityError")
        self.assertEqual(data["filename"], "dunder.ak")
        self.assertEqual(data["line"], 1)
        self.assertEqual(data["column"], 7)
        self.assertEqual(data["source_line"], "daabac(().__class__)")
        self.assertTrue(data["hint"])
        self.assertNotIn("stack", data)
        json.dumps(data, ensure_ascii=False)

    def test_runtime_custom_exception_diagnostic_stack(self) -> None:
        source = (
            "fasal MyError(Exception):\n"
            "    pass\n"
            "shaqo f():\n"
            '    tuur_qalad MyError("boom")\n'
            "f()\n"
        )
        error = self.assert_ak_error(source, AkuuRuntimeError)
        diagnostic = diagnostic_from_error(error)
        self.assertEqual(diagnostic.exception_type, "MyError")
        self.assertIsNone(diagnostic.hint)
        data = diagnostic.to_dict()
        self.assertEqual(data["type"], "MyError")
        self.assertEqual(data["stack"][-1]["function"], "f")
        self.assertEqual(data["stack"][-1]["line"], 4)

    def test_diagnostic_from_os_error_file_not_found(self) -> None:
        error = FileNotFoundError("missing file")
        diagnostic = diagnostic_from_os_error(error, "missing.ak")
        data = diagnostic.to_dict()
        self.assertEqual(data["code"], "AKU0103")
        self.assertEqual(data["phase"], "io")
        self.assertEqual(data["type"], "FileNotFoundError")
        self.assertEqual(data["filename"], "missing.ak")
        self.assertIn("missing.ak", data["message"])
        self.assertIn("UTF-8", data["hint"])
        self.assertIsNone(data["line"])
        self.assertNotIn("stack", data)

    def test_diagnostic_from_os_error_unicode_decode(self) -> None:
        error = UnicodeDecodeError(
            "utf-8", b"\xff", 0, 1, "invalid start byte"
        )
        diagnostic = diagnostic_from_os_error(error, "bad.ak")
        data = diagnostic.to_dict()
        self.assertEqual(data["code"], "AKU0103")
        self.assertEqual(data["phase"], "io")
        self.assertEqual(data["type"], "UnicodeDecodeError")
        self.assertEqual(data["filename"], "bad.ak")
        self.assertIn("bad.ak", data["message"])
        self.assertTrue(data["hint"])

    def test_diagnostic_defaults_and_stack_serialization(self) -> None:
        frame = RuntimeFrame(
            name="f",
            lineno=2,
            filename="x.ak",
            source_line="    soo_celi 1 / 0",
            column=17,
        )
        diagnostic = Diagnostic(
            code="AKU0100",
            phase="runtime",
            message="boom",
            exception_type="ZeroDivisionError",
            stack=(frame,),
        )
        data = diagnostic.to_dict()
        self.assertEqual(data["severity"], "error")
        self.assertEqual(data["stack"], [
            {
                "function": "f",
                "filename": "x.ak",
                "line": 2,
                "column": 17,
                "source_line": "    soo_celi 1 / 0",
            }
        ])
        empty = Diagnostic(
            code="AKU0000", phase="runtime", message="x", exception_type="AkuuError"
        )
        self.assertNotIn("stack", empty.to_dict())
        self.assertEqual(empty.to_dict()["filename"], None)


# ---------------------------------------------------------------------------
# D. CLI check: multi-file and JSON diagnostics
# ---------------------------------------------------------------------------


class V04CheckCliTests(V04TestCase):
    def test_check_single_file_default_output_unchanged(self) -> None:
        path = self.write_ak(
            "ok.ak", 'daabac("MA FULIN")\nx = 1 / 0\n'
        )
        result = run_main("check", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f"Waa sax: {path}\n")
        self.assertEqual(result.stderr, "")
        self.assertNotIn("MA FULIN", result.stdout)

    def test_check_multiple_files_all_pass_and_do_not_execute(self) -> None:
        first = self.write_ak("first.ak", 'daabac("MA FULIN 1")\n')
        second = self.write_ak(
            "second.ak", 'daabac("MA FULIN 2")\nx = 1 / 0\n'
        )
        result = run_main("check", str(first), str(second))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            f"Waa sax: {first}\nWaa sax: {second}\n",
        )
        self.assertEqual(result.stderr, "")
        self.assertNotIn("MA FULIN", result.stdout)

    def test_check_multiple_files_reports_every_failure_and_continues(self) -> None:
        good1 = self.write_ak("good1.ak", 'daabac("ok")\n')
        bad_syntax = self.write_ak(
            "bad_syntax.ak", 'haddii Run\n    daabac("x")\n'
        )
        bad_unsupported = self.write_ak(
            "bad_unsupported.ak", "from os import path\n"
        )
        good2 = self.write_ak("good2.ak", "x = 1 + 2\n")
        result = run_main(
            "check",
            str(good1),
            str(bad_syntax),
            str(bad_unsupported),
            str(good2),
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stdout,
            f"Waa sax: {good1}\nWaa sax: {good2}\n",
        )
        self.assertIn("Khalad qaab-dhismeed (SyntaxError)", result.stderr)
        self.assertIn("UnsupportedFeatureError", result.stderr)
        self.assertIn("Tilmaam (hint):", result.stderr)
        self.assertIn(str(bad_syntax), result.stderr)
        self.assertIn(str(bad_unsupported), result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)

    def test_check_multiple_files_missing_and_invalid_utf8_errors(self) -> None:
        good = self.write_ak("good.ak", "x = 1\n")
        bad_utf8 = self.tempdir / "bad_utf8.ak"
        bad_utf8.write_bytes(b"\xff\xfe\x00")
        missing = self.tempdir / "missing.ak"
        result = run_main(
            "check", str(good), str(bad_utf8), str(missing)
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, f"Waa sax: {good}\n")
        self.assertIn("Khalad fayl: lama akhri karo", result.stderr)
        self.assertIn(str(bad_utf8), result.stderr)
        self.assertIn(str(missing), result.stderr)

    def test_check_json_success_payload(self) -> None:
        first = self.write_ak("first.ak", 'daabac("MA FULIN")\n')
        second = self.write_ak("second.ak", "x = 1\n")
        result = run_main(
            "check", "--json", str(first), str(second)
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertNotIn("MA FULIN", result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(
            payload,
            {
                "ok": True,
                "files_checked": 2,
                "error_count": 0,
                "passed": [str(first), str(second)],
                "diagnostics": [],
            },
        )

    def test_check_json_reports_mixed_diagnostics(self) -> None:
        good = self.write_ak("good.ak", "x = 1\n")
        bad = self.write_ak(
            "bad.ak", 'haddii Run\n    daabac("x")\n'
        )
        missing = self.tempdir / "missing.ak"
        result = run_main(
            "check", "--json", str(good), str(bad), str(missing)
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertIn("Qaab-dhismeed", result.stdout)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["files_checked"], 3)
        self.assertEqual(payload["error_count"], 2)
        self.assertEqual(payload["passed"], [str(good)])
        syntax, io_error = payload["diagnostics"]
        self.assertEqual(syntax["code"], "AKU0002")
        self.assertEqual(syntax["severity"], "error")
        self.assertEqual(syntax["phase"], "syntax")
        self.assertEqual(syntax["type"], "SyntaxError")
        self.assertEqual(syntax["filename"], str(bad))
        self.assertEqual(syntax["line"], 1)
        self.assertEqual(syntax["column"], 10)
        self.assertEqual(syntax["source_line"], "haddii Run")
        self.assertIn("Ku dar ':'", syntax["hint"])
        self.assertNotIn("stack", syntax)
        self.assertEqual(io_error["code"], "AKU0103")
        self.assertEqual(io_error["phase"], "io")
        self.assertEqual(io_error["type"], "FileNotFoundError")
        self.assertEqual(io_error["filename"], str(missing))
        self.assertIsNone(io_error["line"])
        self.assertIsNone(io_error["column"])
        self.assertIsNone(io_error["source_line"])
        self.assertIn("UTF-8", io_error["hint"])

    def test_check_json_unsupported_and_security_diagnostics(self) -> None:
        unsupported = self.write_ak(
            "unsupported.ak", "from os import path\n"
        )
        security = self.write_ak("security.ak", "daabac(().__class__)\n")
        result = run_main(
            "check", "--json", str(unsupported), str(security)
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["error_count"], 2)
        unsupported_diag, security_diag = payload["diagnostics"]
        self.assertEqual(unsupported_diag["code"], "AKU0003")
        self.assertEqual(unsupported_diag["phase"], "validation")
        self.assertEqual(unsupported_diag["type"], "UnsupportedFeatureError")
        self.assertIn("AkuuPy 0.6.0", unsupported_diag["hint"])
        self.assertEqual(security_diag["code"], "AKU0004")
        self.assertEqual(security_diag["phase"], "security")
        self.assertEqual(security_diag["type"], "SecurityError")
        self.assertTrue(security_diag["hint"])
        self.assertNotIn("stack", security_diag)

    def test_check_json_invalid_utf8_diagnostic(self) -> None:
        bad_utf8 = self.tempdir / "bad_utf8.ak"
        bad_utf8.write_bytes(b"\xff\xfe\x00")
        result = run_main("check", "--json", str(bad_utf8))
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["error_count"], 1)
        diagnostic = payload["diagnostics"][0]
        self.assertEqual(diagnostic["code"], "AKU0103")
        self.assertEqual(diagnostic["phase"], "io")
        self.assertEqual(diagnostic["type"], "UnicodeDecodeError")
        self.assertEqual(diagnostic["filename"], str(bad_utf8))
        self.assertTrue(diagnostic["hint"])

    def test_check_never_loads_imported_modules_in_plain_and_json_modes(self) -> None:
        self.write_ak("helper.ak", 'haddii Run\n    daabac("bad")\n')
        main_file = self.write_ak("main.ak", "soo_geli helper\n")
        plain = run_main("check", str(main_file))
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertEqual(plain.stdout, f"Waa sax: {main_file}\n")
        json_result = run_main("check", "--json", str(main_file))
        self.assertEqual(json_result.returncode, 0, json_result.stderr)
        self.assertTrue(json.loads(json_result.stdout)["ok"])

    def test_check_json_option_before_and_after_files(self) -> None:
        path = self.write_ak("ok.ak", "x = 1\n")
        for args in (
            ("check", "--json", str(path)),
            ("check", str(path), "--json"),
        ):
            with self.subTest(args=args):
                result = run_main(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(json.loads(result.stdout)["ok"])

    def test_in_process_check_exit_codes_and_json_output(self) -> None:
        good = self.write_ak("good.ak", "x = 1\n")
        bad = self.write_ak("bad.ak", 'haddii Run\n    daabac("x")\n')
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["check", "--json", str(good), str(bad)])
        self.assertEqual(code, 1)
        self.assertEqual(stderr.getvalue(), "")
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["passed"], [str(good)])
        self.assertEqual(payload["error_count"], 1)
        self.assertEqual(payload["diagnostics"][0]["code"], "AKU0002")


# ---------------------------------------------------------------------------
# E. TraceEvent and Interpreter trace API
# ---------------------------------------------------------------------------


class V04TraceEventTests(V04TestCase):
    def test_trace_event_format_and_dict(self) -> None:
        event = TraceEvent(
            kind="line",
            filename="demo.ak",
            lineno=3,
            function="shaqo",
            source_line="    soo_celi a + 1\n",
            column=4,
            depth=2,
        )
        self.assertEqual(
            event.format(),
            "TRACE line demo.ak:3 depth=2 shaqo: soo_celi a + 1",
        )
        self.assertEqual(
            event.to_dict(),
            {
                "kind": "line",
                "filename": "demo.ak",
                "line": 3,
                "column": 4,
                "function": "shaqo",
                "depth": 2,
                "detail": None,
                "source_line": "    soo_celi a + 1\n",
            },
        )
        exception_event = TraceEvent(
            kind="exception",
            filename="demo.ak",
            lineno=2,
            function="f",
            source_line="    tuur_qalad ValueError()",
            detail="ValueError",
        )
        self.assertEqual(
            exception_event.format(),
            "TRACE exception demo.ak:2 depth=1 f (ValueError): "
            "tuur_qalad ValueError()",
        )
        call_event = TraceEvent(
            kind="call", filename="demo.ak", lineno=1, function="<module>"
        )
        self.assertEqual(
            call_event.format(), "TRACE call demo.ak:1 depth=1 <module>"
        )
        with self.assertRaises(FrozenInstanceError):
            event.kind = "return"  # type: ignore[misc]

    def test_trace_hook_must_be_callable(self) -> None:
        with self.assertRaisesRegex(TypeError, "trace_hook must be callable"):
            Interpreter(trace_hook=123)  # type: ignore[arg-type]
        events: list[TraceEvent] = []
        hook = events.append
        interpreter = Interpreter(trace_hook=hook)
        self.assertIs(interpreter.trace_hook, hook)
        self.assertIsNone(Interpreter().trace_hook)

    def test_trace_events_for_calls_lines_and_returns(self) -> None:
        source = (
            "shaqo labanlaab(x):\n"
            "    soo_celi x * 2\n"
            "\n"
            'daabac("Natiijo:", labanlaab(21))\n'
        )
        events: list[TraceEvent] = []
        interpreter, stdout = self.make_interpreter(
            trace_hook=events.append
        )
        interpreter.run(source, filename="trace.ak")
        self.assertEqual(stdout.getvalue(), "Natiijo: 42\n")
        summary = [
            (event.kind, event.function, event.depth, event.lineno)
            for event in events
        ]
        self.assertEqual(
            summary,
            [
                ("call", "<module>", 1, 1),
                ("line", "<module>", 1, 1),
                ("line", "<module>", 1, 4),
                ("call", "labanlaab", 2, 1),
                ("line", "labanlaab", 2, 2),
                ("return", "labanlaab", 2, 2),
                ("return", "<module>", 1, 4),
            ],
        )
        for event in events:
            self.assertEqual(event.filename, "trace.ak")
            self.assertTrue(event.source_line)
            if event.kind == "line":
                self.assertIsNotNone(event.column)
        self.assertIn("shaqo labanlaab(x):", events[0].source_line)
        self.assertEqual(events[-1].source_line, "daabac(\"Natiijo:\", labanlaab(21))")

    def test_trace_line_events_follow_executed_control_flow(self) -> None:
        source = (
            "haddii Been:\n"
            '    daabac("MA DHACO")\n'
            "haddii_kale:\n"
            '    daabac("DHACAY")\n'
        )
        events: list[TraceEvent] = []
        interpreter, stdout = self.make_interpreter(
            trace_hook=events.append
        )
        interpreter.run(source, filename="flow.ak")
        self.assertEqual(stdout.getvalue(), "DHACAY\n")
        traced_lines = [
            event.lineno for event in events if event.kind == "line"
        ]
        self.assertEqual(traced_lines, [1, 4])
        self.assertNotIn(2, traced_lines)
        self.assertNotIn("MA DHACO", "\n".join(e.format() for e in events))

    def test_trace_exception_event_for_runtime_failure(self) -> None:
        events: list[TraceEvent] = []
        interpreter, stdout = self.make_interpreter(
            trace_hook=events.append
        )
        with self.assertRaises(AkuuRuntimeError) as caught:
            interpreter.run("x = 1 / 0\n", filename="err.ak")
        self.assertEqual(caught.exception.python_type, "ZeroDivisionError")
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(events[-1].kind, "exception")
        self.assertEqual(events[-1].detail, "ZeroDivisionError")
        self.assertEqual(events[-1].function, "<module>")
        self.assertEqual(events[-1].lineno, 1)
        self.assertEqual(events[-1].source_line, "x = 1 / 0")
        self.assertIn(
            "TRACE exception err.ak:1 depth=1 <module> (ZeroDivisionError): "
            "x = 1 / 0",
            [event.format() for event in events],
        )

    def test_trace_exception_event_for_user_raise(self) -> None:
        source = (
            "fasal MyError(Exception):\n"
            "    pass\n"
            "shaqo f():\n"
            '    tuur_qalad MyError("boom")\n'
            "f()\n"
        )
        events: list[TraceEvent] = []
        interpreter, _ = self.make_interpreter(trace_hook=events.append)
        with self.assertRaises(AkuuRuntimeError) as caught:
            interpreter.run(source, filename="raise.ak")
        self.assertEqual(caught.exception.python_type, "MyError")
        exception_events = [e for e in events if e.kind == "exception"]
        self.assertEqual(len(exception_events), 1)
        event = exception_events[0]
        self.assertEqual(event.detail, "MyError")
        self.assertEqual(event.function, "f")
        self.assertEqual(event.depth, 2)
        self.assertEqual(event.lineno, 4)
        self.assertEqual(event.source_line, '    tuur_qalad MyError("boom")')

    def test_trace_events_include_imported_module(self) -> None:
        helper = self.write_ak(
            "helper.ak",
            "shaqo labanlaab(x):\n    soo_celi x * 2\n",
        )
        main_file = self.write_ak(
            "main.ak",
            "soo_geli helper\ndaabac(helper.labanlaab(21))\n",
        )
        events: list[TraceEvent] = []
        stdout = io.StringIO()
        interpreter = Interpreter(
            stdout=stdout,
            trace_hook=events.append,
            module_root=self.tempdir,
        )
        interpreter.run_file(main_file)
        self.assertEqual(stdout.getvalue(), "42\n")
        helper_events = [e for e in events if e.filename == str(helper)]
        self.assertTrue(helper_events)
        self.assertTrue(any(e.kind == "line" for e in helper_events))
        imported_call = next(
            e for e in helper_events if e.kind == "call" and e.function == "labanlaab"
        )
        self.assertEqual(imported_call.depth, 2)
        self.assertEqual(imported_call.lineno, 1)
        self.assertTrue(
            any(
                e.kind == "return" and e.function == "labanlaab"
                for e in helper_events
            )
        )
        main_events = [e for e in events if e.filename == str(main_file)]
        self.assertTrue(any(e.function == "<module>" and e.depth == 1 for e in main_events))

    def test_run_and_run_file_forward_trace_hook(self) -> None:
        events: list[TraceEvent] = []
        run(
            'daabac("A")\n',
            filename="one.ak",
            stdout=io.StringIO(),
            trace_hook=events.append,
        )
        self.assertTrue(events)
        self.assertTrue(all(e.filename == "one.ak" for e in events))
        path = self.write_ak("two.ak", 'daabac("B")\n')
        file_events: list[TraceEvent] = []
        stdout = io.StringIO()
        run_file(path, stdout=stdout, trace_hook=file_events.append)
        self.assertEqual(stdout.getvalue(), "B\n")
        self.assertTrue(any(e.filename == str(path) for e in file_events))

    def test_trace_hook_is_not_exposed_to_program_namespace(self) -> None:
        events: list[TraceEvent] = []
        interpreter, _ = self.make_interpreter(trace_hook=events.append)
        with self.assertRaises(AkuuRuntimeError) as caught:
            interpreter.run("daabac(trace_hook)\n", filename="sec.ak")
        self.assertEqual(caught.exception.python_type, "NameError")
        self.assertTrue(any(e.kind == "exception" for e in events))


# ---------------------------------------------------------------------------
# F. CLI run --trace and help text
# ---------------------------------------------------------------------------


class V04TraceCliTests(V04TestCase):
    def test_run_trace_writes_events_to_stderr_and_preserves_stdout(self) -> None:
        path = self.write_ak(
            "trace.ak",
            "shaqo labanlaab(x):\n"
            "    soo_celi x * 2\n"
            'daabac("Natiijo:", labanlaab(21))\n',
        )
        result = run_main("run", str(path), "--trace")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Natiijo: 42\n")
        self.assertNotIn("TRACE ", result.stdout)
        lines = result.stderr.splitlines()
        self.assertTrue(lines)
        self.assertTrue(all(line.startswith("TRACE ") for line in lines), lines)
        self.assertTrue(any("TRACE call " in line for line in lines))
        self.assertTrue(any("TRACE line " in line for line in lines))
        self.assertTrue(any("TRACE return " in line for line in lines))
        self.assertTrue(any("depth=2 labanlaab" in line for line in lines))
        self.assertTrue(any("soo_celi x * 2" in line for line in lines))
        self.assertIn(str(path), lines[0])

    def test_run_without_trace_leaves_stderr_empty(self) -> None:
        path = self.write_ak("plain.ak", 'daabac("Salaan")\n')
        result = run_main("run", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Salaan\n")
        self.assertEqual(result.stderr, "")

    def test_run_trace_includes_exception_and_error_on_failure(self) -> None:
        path = self.write_ak(
            "fail.ak", 'daabac("ka hor")\nx = 1 / 0\n'
        )
        result = run_main("run", str(path), "--trace")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "ka hor\n")
        self.assertIn("TRACE exception", result.stderr)
        self.assertIn("(ZeroDivisionError)", result.stderr)
        self.assertIn("x = 1 / 0", result.stderr)
        self.assertIn("Khalad: Qaybinta eber (0) lama sameyn karo.", result.stderr)
        self.assertIn("Tilmaam (hint):", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)

    def test_run_trace_imported_module_frames(self) -> None:
        helper = self.write_ak(
            "helper.ak",
            "shaqo labanlaab(x):\n    soo_celi x * 2\n",
        )
        main_file = self.write_ak(
            "main.ak",
            "soo_geli helper\ndaabac(helper.labanlaab(21))\n",
        )
        result = run_main(
            "run", str(main_file), "--trace", cwd=self.tempdir
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "42\n")
        self.assertIn(str(helper), result.stderr)
        self.assertTrue(
            any(
                "TRACE line" in line and str(main_file) in line
                for line in result.stderr.splitlines()
            )
        )

    def test_run_trace_with_step_limit_emits_limit_exception(self) -> None:
        path = self.write_ak(
            "loop.ak", "x = 0\ninta Run:\n    x += 1\n"
        )
        result = run_main(
            "run", str(path), "--trace", "--max-steps", "20"
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("TRACE exception", result.stderr)
        self.assertIn("(ExecutionLimitError)", result.stderr)
        self.assertIn("Xadka tallaabooyinka fulinta", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)

    def test_help_lists_developer_options(self) -> None:
        run_help = run_main("run", "--help")
        self.assertEqual(run_help.returncode, 0, run_help.stderr)
        self.assertIn("--trace", run_help.stdout)
        check_help = run_main("check", "--help")
        self.assertEqual(check_help.returncode, 0, check_help.stderr)
        self.assertIn("--json", check_help.stdout)
        self.assertIn("file", check_help.stdout)


if __name__ == "__main__":
    unittest.main()
