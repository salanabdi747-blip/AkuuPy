"""End-to-end tests for the AkuuPy CLI, entry points, and bundled examples."""

from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import tokenize
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from akuupy.cli import main
from akuupy.keywords import KEYWORD_SPECS, TRANSLATION_MAP

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "main.py"
EXAMPLES = ROOT / "examples"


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


def run_module(
    *args: str,
    input_text: str | None = None,
    cwd: Path = ROOT,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "akuupy", *args],
        cwd=str(cwd),
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
    )


class CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tempdir.cleanup)
        self.tempdir = Path(self._tempdir.name)

    def write_ak(self, name: str, source: str, *, newline: str = "\n") -> Path:
        path = self.tempdir / name
        data = source.replace("\n", newline).encode("utf-8")
        path.write_bytes(data)
        return path


class CliBasicsTests(CliTestCase):
    def test_version_flag(self) -> None:
        result = run_main("--version")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "akuupy 0.6.1\n")
        self.assertEqual(result.stderr, "")

    def test_no_arguments_shows_usage_and_exits_2(self) -> None:
        result = run_main()
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: akuupy", result.stderr)

    def test_help_lists_all_commands(self) -> None:
        result = run_main("--help")
        self.assertEqual(result.returncode, 0)
        for command in ("run", "translate", "check", "keywords"):
            self.assertIn(command, result.stdout)

    def test_keywords_lists_every_registered_keyword(self) -> None:
        result = run_main("keywords")
        self.assertEqual(result.returncode, 0, result.stderr)
        for spec in KEYWORD_SPECS:
            self.assertIn(spec.akuu, result.stdout)
            self.assertIn(spec.python, result.stdout)
        self.assertEqual(result.stderr, "")

    def test_in_process_main_returns_zero_and_writes_stdout(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(["keywords"])
        self.assertEqual(code, 0)
        self.assertIn("daabac", buffer.getvalue())


class CliExampleTests(CliTestCase):
    def test_run_conditions_example(self) -> None:
        result = run_main("run", "examples/conditions.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Dhibcaha: 84\n"
            "Grade-ka: A\n"
            "Waa lagu gudbay: True\n"
            "Grade wanaagsan: True\n"
            "Xaaladda: sax\n"
            "Haddii ... wuu shaqeeyaa.\n",
        )
        self.assertEqual(result.stderr, "")

    def test_run_loops_example(self) -> None:
        result = run_main("run", "examples/loops.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Wadarta 1..5: 15\n"
            "Qoraalku wuxuu leeyahay 6 xaraf.\n"
            "5! = 120\n"
            "Fibonacci(0..7): [0, 1, 1, 2, 3, 5, 8, 13]\n",
        )

    def test_run_collections_example(self) -> None:
        result = run_main("run", "examples/collections.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Ardayda: ['Akuu', 'Deeqa', 'Hodan', 'Axmed', 'Maryan', 'Cabdulle', 'Sagal']\n"
            "Tirada: 7\n"
            "Ardayga ugu horreeya: Akuu\n"
            "Ardayga ugu dambeeya: Sagal\n"
            "Ka dib beddelidda: AkuuPy\n"
            "La saaray: Sagal\n"
            "Ardayda hadda: ['AkuuPy', 'Deeqa', 'Hodan', 'Maryan', 'Cabdulle']\n"
            "Sort: [1, 2, 5, 7, 9]\n"
            "Sort (hoos): [9, 7, 5, 2, 1]\n"
            "Reverse: [1, 2, 5, 7, 9]\n"
            "Wadarta: 24\n"
            "Shax: [[1, 2], [3, 4, 5]]\n"
            "Qayb (slice 1:3): [2, 5]\n",
        )
        self.assertEqual(result.stderr, "")

    def test_run_dictionaries_example(self) -> None:
        result = run_main("run", "examples/dictionaries.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Magac: Akuu\n"
            "Dal: Somalia\n"
            "Telefoon (ma jiro): lama hayo\n"
            "Ka dib cusboonaysiin: {'magac': 'Akuu', 'da': 21, 'dal': 'Somalia', 'xirfad': ['Python', 'AkuuPy']}\n"
            "'magac' waa key: True\n"
            "'telefoon' waa key: False\n"
            "Keys: ['magac', 'da', 'dal', 'xirfad']\n"
            "Values: ['Akuu', 21, 'Somalia', ['Python', 'AkuuPy']]\n"
            " - magac = Akuu\n"
            " - da = 21\n"
            " - dal = Somalia\n"
            " - xirfad = ['Python', 'AkuuPy']\n"
            "Xirfad la tiray: True\n"
            "pop key aan jirin: lama helin\n"
            "Keys hadda: ['magac', 'dal']\n"
            "Ardayga 2aad: Hodan - fasalka 10A\n",
        )
        self.assertEqual(result.stderr, "")

    def test_run_tuples_example(self) -> None:
        result = run_main("run", "examples/tuples.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Midabka 1aad: casaan\n"
            "Midabka ugu dambeeya: cagaar\n"
            "Qayb (1:3): ('buluug', 'cagaar')\n"
            "Lambarrada: 3\n"
            "'buluug' waa midab: True\n"
            "'madow' waa midab: False\n"
            " - casaan\n"
            " - buluug\n"
            " - cagaar\n"
            "Kala furid: casaan buluug cagaar\n"
            "Tirada 1: 3\n"
            "Index-ka 4: 2\n"
            "Index-ka ugu horreeya ee 1: 1\n"
            "Xogta: ('Akuu', ['Python', 'AkuuPy', 'Somali'])\n"
            "Madhan: () | Hal: ('keliya',)\n",
        )
        self.assertEqual(result.stderr, "")

    def test_run_strings_example(self) -> None:
        result = run_main("run", "examples/strings.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Strip: AKUU\n"
            "Lower:   akuu  \n"
            "Upper:   AKUU  \n"
            "Replace:   AkuuPy  \n"
            "StartsWith 'Akuu': True\n"
            "EndsWith 'cusub': True\n"
            "Find 'luuqad': 11\n"
            "Find 'Python': -1\n"
            "Count 'a': 3\n"
            "Capitalize: Akuupy waa xiiso\n"
            "Title: Akuupy Waa Luuqad\n"
            "Split: ['AkuuPy', 'waa', 'luuqad', 'cusub']\n"
            "Join: AkuuPy | waa | luuqad | cusub\n"
            "Split comma: ['a', 'b', 'c']\n"
            "Nadiif: Hodan Ali\n"
            "Index 'w': 7\n",
        )
        self.assertEqual(result.stderr, "")

    def test_run_functions_example(self) -> None:
        result = run_main("run", "examples/functions.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "10 + 20 = 30\n"
            "Salaan, Akuu!\n"
            "Waad ku mahadsan tahay, Hodan!\n"
            "Cabbirka 4: 4\n"
            "Cabbirka 4 x 3: 12\n"
            "Natiijada shaqada: 42\n"
            "Natiijada bannaanka: 100\n"
            "Wicitaan 1: 1\n"
            "Wicitaan 2: 2\n"
            "5! = 120\n"
            "10! = 3628800\n"
            "Liiska: ['Akuu', 'Hodan']\n",
        )
        self.assertEqual(result.stderr, "")

    def test_every_bundled_example_passes_check(self) -> None:
        names = sorted(path.name for path in EXAMPLES.glob("*.ak"))
        self.assertEqual(
            names,
            [
                "classes.ak",
                "collections.ak",
                "comprehensions.ak",
                "conditions.ak",
                "custom_errors.ak",
                "dictionaries.ak",
                "error_causes.ak",
                "exceptions.ak",
                "functions.ak",
                "hello.ak",
                "inheritance.ak",
                "lambdas.ak",
                "loops.ak",
                "strings.ak",
                "tuples.ak",
            ],
        )
        for name in names:
            with self.subTest(example=name):
                result = run_main("check", f"examples/{name}")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f"Waa sax: examples/{name}\n")

    def test_run_hello_example_with_name(self) -> None:
        result = run_main(
            "run", "examples/hello.ak", input_text="Ayaan\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Magacaaga: Salaan, Ayaan! Ku soo dhawoow AkuuPy.\n"
            "Waxaad hadda ku qoraysaa barnaamijyo Somali-English ah.\n",
        )

    def test_run_hello_example_with_empty_name(self) -> None:
        result = run_main("run", "examples/hello.ak", input_text="\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "Magacaaga: Salaan, ! Ku soo dhawoow AkuuPy.\n"
            "Ma aad sheegin magac, laakiin wali waan ku salmaynaa, saaxiib.\n",
        )

    def test_hello_example_without_stdin_reports_eof(self) -> None:
        result = run_main("run", "examples/hello.ak", input_text="")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Input-ka wuu dhammaaday", result.stderr)
        self.assertIn("(EOFError)", result.stderr)
        self.assertIn("examples/hello.ak", result.stderr)

    def test_python_dash_m_entry_point_matches_main_py(self) -> None:
        via_main = run_main("run", "examples/conditions.ak")
        via_module = run_module("run", "examples/conditions.ak")
        self.assertEqual(via_module.returncode, 0, via_module.stderr)
        self.assertEqual(via_module.stdout, via_main.stdout)
        self.assertEqual(via_main.stdout.splitlines()[0], "Dhibcaha: 84")

    def test_examples_can_be_checked_from_another_working_directory(self) -> None:
        result = run_main(
            "check", str(EXAMPLES / "loops.ak"), cwd=self.tempdir
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Waa sax", result.stdout)


class CliTranslateAndCheckTests(CliTestCase):
    def test_translate_prints_python_and_keeps_strings_and_comments(self) -> None:
        result = run_main("translate", "examples/conditions.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("if dhibco >= 90:", result.stdout)
        self.assertIn("elif dhibco >= 80:", result.stdout)
        self.assertIn("else:", result.stdout)
        self.assertIn("# Shuruudo isku dhafan: iyo (and), ama (or), ma (not)", result.stdout)
        self.assertIn('grade = "A+"', result.stdout)
        self.assertIn('"Waa lagu gudbay:"', result.stdout)
        # Tokenize the output: no AkuuPy keyword may survive as a NAME token,
        # even though comments and string literals still contain the words.
        names = {
            token.string
            for token in tokenize.generate_tokens(io.StringIO(result.stdout).readline)
            if token.type == tokenize.NAME
        }
        self.assertEqual(names & set(TRANSLATION_MAP), set())
        self.assertIn("haddii_kale", result.stdout)  # kept inside a comment

    def test_translate_preserves_crlf_line_endings(self) -> None:
        path = self.write_ak(
            "crlf.ak",
            'haddii Run:\n    daabac("hi")\n',
            newline="\r\n",
        )
        result = subprocess.run(
            [sys.executable, str(MAIN), "translate", str(path)],
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(result.stdout, b'if True:\r\n    print("hi")\r\n')

    def test_translate_strips_utf8_bom(self) -> None:
        path = self.tempdir / "bom.ak"
        path.write_bytes(b'\xef\xbb\xbfdaabac("hi")\n')
        result = run_main("translate", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'print("hi")\n')

    def test_check_success_does_not_execute_the_program(self) -> None:
        path = self.write_ak(
            "ok.ak",
            'daabac("MA FULIN")\nx = 1 / 0\n',
        )
        result = run_main("check", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Waa sax", result.stdout)
        self.assertNotIn("MA FULIN", result.stdout)
        self.assertNotIn("ZeroDivisionError", result.stderr)

    def test_check_reports_syntax_error_with_original_location(self) -> None:
        path = self.write_ak("bad.ak", 'haddii Run\n    daabac("x")\n')
        result = run_main("check", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Khalad qaab-dhismeed (SyntaxError)", result.stderr)
        self.assertIn("haddii Run", result.stderr)
        self.assertIn("^", result.stderr)
        self.assertIn(path.name, result.stderr)

    def test_check_reports_unsupported_feature(self) -> None:
        path = self.write_ak("import.ak", "from os import path\n")
        result = run_main("check", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("UnsupportedFeatureError", result.stderr)
        self.assertIn("Maanta lama taageero: import.", result.stderr)

    def test_check_reports_dunder_attribute_as_security_error(self) -> None:
        path = self.write_ak("dunder.ak", "daabac(().__class__)\n")
        result = run_main("check", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("(SecurityError)", result.stderr)
        self.assertIn("^", result.stderr)

    def test_translate_reports_translation_error(self) -> None:
        path = self.write_ak("unterminated.ak", 'daabac("hello)\n')
        result = run_main("translate", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("TranslationError", result.stderr)


class CliRunErrorTests(CliTestCase):
    def test_run_syntax_error(self) -> None:
        path = self.write_ak(
            "syntax.ak", 'haddii Run:\n    daabac("a" 1)\n'
        )
        result = run_main("run", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Khalad qaab-dhismeed (SyntaxError)", result.stderr)
        self.assertIn('daabac("a" 1)', result.stderr)
        self.assertIn("^", result.stderr)

    def test_run_runtime_error_with_stack(self) -> None:
        path = self.write_ak(
            "runtime.ak",
            "shaqo qaybi(a, b):\n    soo_celi a / b\nqaybi(1, 0)\n",
        )
        result = run_main("run", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Khalad: Qaybinta eber (0) lama sameyn karo. (ZeroDivisionError)", result.stderr)
        self.assertIn(f'File "{path}", line 3, in <module>', result.stderr)
        self.assertIn(f'File "{path}", line 2, in qaybi', result.stderr)

    def test_run_and_translate_report_errors_without_python_traceback(self) -> None:
        path = self.write_ak("err.ak", "daabac(aan_jirin)\n")
        result = run_main("run", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("(NameError)", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)

    def test_run_reports_somali_error_categories(self) -> None:
        cases = (
            ("name.ak", "daabac(aan_jirin)\n", "Variable aan jirin."),
            (
                "index.ak",
                'ardayda = ["Akuu"]\ndaabac(ardayda[4])\n',
                "Index-ka aad codsatay lama helin.",
            ),
            (
                "key.ak",
                'arday = {"magac": "Akuu"}\ndaabac(arday["dal"])\n',
                "Dictionary key-ga lama helin.",
            ),
            (
                "type.ak",
                'daabac("Akuu" + 1)\n',
                "Nooca xogta lama jaanqaadayo.",
            ),
            (
                "args.ak",
                "shaqo isku_dar(a, b):\n    soo_celi a + b\nisku_dar(1)\n",
                "Tirada arguments-ka sax ma aha.",
            ),
        )
        for filename, source, expected in cases:
            with self.subTest(filename=filename):
                path = self.write_ak(filename, source)
                result = run_main("run", str(path))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn(expected, result.stderr)
                self.assertIn(f'File "{path}", line ', result.stderr)
                self.assertNotIn("Traceback (most recent call last)", result.stderr)
                self.assertNotIn('File "', result.stderr.replace(f'File "{path}"', ""))

    def test_sort_key_failure_in_cli_exits_1_with_somali_context(self) -> None:
        path = self.write_ak(
            "sortkey.ak",
            "shaqo key(x):\n    soo_celi x / 0\n\n"
            "x = [3, 1, 2]\nx.sort(key=key)\n",
        )
        result = run_main("run", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Qaybinta eber (0) lama sameyn karo.", result.stderr)
        self.assertIn("line 5, in <module>", result.stderr)
        self.assertIn("line 2, in key", result.stderr)
        self.assertIn("x.sort(key=key)", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)

    def test_missing_file_returns_exit_1(self) -> None:
        missing = self.tempdir / "missing.ak"
        for command in ("run", "translate", "check"):
            with self.subTest(command=command):
                result = run_main(command, str(missing))
                self.assertEqual(result.returncode, 1)
                self.assertIn("Khalad fayl: lama akhri karo", result.stderr)
                self.assertIn("missing.ak", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_missing_file_argument_exits_2(self) -> None:
        for command in ("run", "translate", "check"):
            with self.subTest(command=command):
                result = run_main(command)
                self.assertEqual(result.returncode, 2)
                self.assertIn("the following arguments are required: file", result.stderr)

    def test_limit_flags_are_forwarded_to_interpreter(self) -> None:
        path = self.write_ak("loop.ak", "x = 0\ninta Run:\n    x += 1\n")
        result = run_main("run", str(path), "--max-steps", "100")
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "Xadka tallaabooyinka fulinta (100) ayaa la gaaray.",
            result.stderr,
        )
        self.assertIn("(ExecutionLimitError)", result.stderr)

    def test_recursion_flag_is_forwarded(self) -> None:
        path = self.write_ak(
            "rec.ak", "shaqo f(n):\n    soo_celi f(n + 1)\nf(0)\n"
        )
        result = run_main("run", str(path), "--max-recursion", "12")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Xadka recursion-ka (12) ayaa la gaaray.", result.stderr)

    def test_sequence_and_power_flags_are_forwarded(self) -> None:
        path = self.write_ak("power.ak", 'x = "a" * 30\ny = 2 ** 9\n')
        result = run_main("run", str(path), "--max-sequence-length", "20")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Xadka dhererka xogta (20) ayaa la gaaray.", result.stderr)

        result = run_main("run", str(path), "--max-power-exponent", "8")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Xadka exponent-ka power-ka (8) ayaa la gaaray.", result.stderr)

        result = run_main(
            "run", str(path), "--max-power-exponent", "8", "--max-sequence-length", "40"
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Xadka exponent-ka power-ka (8)", result.stderr)

    def test_integer_bits_flag_is_forwarded(self) -> None:
        path = self.write_ak("bits.ak", "x = 1 << 70\n")
        result = run_main("run", str(path), "--max-integer-bits", "64")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Xadka cabbirka tirooyinka (64 bits) ayaa la gaaray.", result.stderr)

    def test_invalid_limit_values_exit_2(self) -> None:
        path = self.write_ak("ok.ak", 'daabac("hi")\n')
        for flag in (
            "--max-steps",
            "--max-recursion",
            "--max-sequence-length",
            "--max-integer-bits",
            "--max-power-exponent",
        ):
            for value in ("0", "-5", "abc"):
                with self.subTest(flag=flag, value=value):
                    result = run_main("run", str(path), flag, value)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")

    def test_program_can_still_run_within_custom_limits(self) -> None:
        path = self.write_ak(
            "within.ak",
            'shaqo taro(n):\n    haddii n <= 1:\n        soo_celi 1\n    soo_celi n * taro(n - 1)\ndaabac(taro(6))\n',
        )
        result = run_main(
            "run",
            str(path),
            "--max-steps",
            "5000",
            "--max-recursion",
            "20",
            "--max-sequence-length",
            "100",
            "--max-integer-bits",
            "64",
            "--max-power-exponent",
            "100",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "720\n")


class CliOutputTests(CliTestCase):
    def test_show_translation_prints_program_output_then_python(self) -> None:
        path = self.write_ak(
            "tr.ak", 'haddii Run:\n    daabac("Salaan")\nhaddii_kale:\n    daabac("Lama arkin")\n'
        )
        result = run_main("run", str(path), "--show-translation")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("Salaan\n"))
        self.assertIn("translated Python", result.stdout)
        self.assertIn('if True:\n    print("Salaan")\nelse:\n    print("Lama arkin")\n', result.stdout)

    def test_utf8_program_output_and_input_survive_pipes(self) -> None:
        path = self.write_ak(
            "utf8.ak",
            'magac = geli("Magacaaga: ")\ndaabac("Salaan —", magac, "✓")\n',
        )
        result = run_main("run", str(path), input_text="Ayaan\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Magacaaga: Salaan — Ayaan ✓\n")

    def test_translate_keeps_non_ascii_text(self) -> None:
        path = self.write_ak("utf8t.ak", 'daabac("Salaan — AkuuPy ✓")\n')
        result = run_main("translate", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'print("Salaan — AkuuPy ✓")\n')

    def test_in_process_main_check_returns_1_on_error(self) -> None:
        path = self.write_ak("bad.ak", "daabac(aan_jirin)\n")
        stderr = io.StringIO()
        stdout = io.StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["check", str(path)])
        self.assertEqual(code, 0)
        self.assertIn("Waa sax", stdout.getvalue())

        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["run", str(path)])
        self.assertEqual(code, 1)
        self.assertIn("(NameError)", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
