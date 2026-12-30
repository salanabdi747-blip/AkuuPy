"""Tests for AkuuPy 0.3.0: classes, exceptions, modules, and security.

The 0.1.0/0.2.0 suites remain in ``test_translator.py``,
``test_interpreter.py``, ``test_cli.py``, and ``test_v02_features.py``.
This file adds dedicated coverage for the 0.3.0 language features.
"""

from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import akuupy
from akuupy import ExecutionLimits, Interpreter, run, run_file
from akuupy.errors import (
    AkuuRuntimeError,
    AkuuSyntaxError,
    ExecutionLimitError,
    SecurityError,
    UnsupportedFeatureError,
)
from akuupy.keywords import KEYWORD_SPECS, KEYWORDS, TRANSLATION_MAP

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


class V03TestCase(unittest.TestCase):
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
    ) -> tuple[Interpreter, io.StringIO]:
        stdout = io.StringIO()
        interpreter = Interpreter(
            stdin=io.StringIO(""),
            stdout=stdout,
            limits=limits,
            module_root=module_root,
        )
        return interpreter, stdout

    def run_ak(
        self,
        source: str,
        *,
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
        module_root: Path | None = None,
    ) -> str:
        interpreter, stdout = self.make_interpreter(
            limits=limits, module_root=module_root
        )
        interpreter.run(source, filename=filename)
        return stdout.getvalue()

    def run_file_ak(
        self,
        path: Path,
        *,
        limits: ExecutionLimits | None = None,
        module_root: Path | None = None,
    ) -> tuple[str, Interpreter]:
        interpreter, stdout = self.make_interpreter(
            limits=limits, module_root=module_root
        )
        interpreter.run_file(path)
        return stdout.getvalue(), interpreter

    def assert_ak_error(
        self,
        source: str,
        error_type: type[BaseException] = AkuuRuntimeError,
        *,
        python_type: str | None = None,
        contains: tuple[str, ...] = (),
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
        module_root: Path | None = None,
    ) -> tuple[BaseException, Interpreter]:
        interpreter, _ = self.make_interpreter(
            limits=limits, module_root=module_root
        )
        with self.assertRaises(error_type) as caught:
            interpreter.run(source, filename=filename)
        error = caught.exception
        text = error.format()
        if python_type is not None:
            self.assertEqual(getattr(error, "python_type", None), python_type, text)
        for part in contains:
            self.assertIn(part, text)
        return error, interpreter

    def assert_file_error(
        self,
        path: Path,
        error_type: type[BaseException] = AkuuRuntimeError,
        *,
        python_type: str | None = None,
        contains: tuple[str, ...] = (),
        limits: ExecutionLimits | None = None,
        module_root: Path | None = None,
    ) -> tuple[BaseException, Interpreter]:
        interpreter, _ = self.make_interpreter(
            limits=limits, module_root=module_root
        )
        with self.assertRaises(error_type) as caught:
            interpreter.run_file(path)
        error = caught.exception
        text = error.format()
        if python_type is not None:
            self.assertEqual(getattr(error, "python_type", None), python_type, text)
        for part in contains:
            self.assertIn(part, text)
        return error, interpreter


# ---------------------------------------------------------------------------
# A. Keyword registry and translation
# ---------------------------------------------------------------------------


class V03KeywordTests(V03TestCase):
    def test_release_version_and_all_21_keywords(self) -> None:
        self.assertEqual(akuupy.__version__, "0.6.0")
        self.assertEqual(len(KEYWORDS), 21)
        self.assertEqual(len(TRANSLATION_MAP), 21)
        self.assertEqual(len(KEYWORD_SPECS), 21)
        expected_new = {
            "fasal": "class",
            "isku_day": "try",
            "haddii_qalad_dhaco": "except",
            "ugu_dambayn": "finally",
            "tuur_qalad": "raise",
            "soo_geli": "import",
        }
        for akuu_word, python_word in expected_new.items():
            self.assertEqual(TRANSLATION_MAP[akuu_word], python_word)
            self.assertEqual(KEYWORDS[akuu_word].python, python_word)

    def test_original_15_keyword_mappings_are_preserved(self) -> None:
        original = {
            "daabac": "print",
            "geli": "input",
            "haddii": "if",
            "haddii_kale": "else",
            "haddii_kale_haddii": "elif",
            "inta": "while",
            "ku_celi": "for",
            "gudaha": "in",
            "shaqo": "def",
            "soo_celi": "return",
            "Run": "True",
            "Been": "False",
            "iyo": "and",
            "ama": "or",
            "ma": "not",
        }
        for akuu_word, python_word in original.items():
            self.assertEqual(TRANSLATION_MAP[akuu_word], python_word)

    def test_new_keywords_translate_in_context_and_leave_strings_alone(self) -> None:
        source = (
            'fasal Arday:\n'
            '    shaqo __init__(self, magac):\n'
            '        self.magac = magac\n'
            '\n'
            'isku_day:\n'
            '    soo_geli xisaab as x\n'
            '    tuur_qalad ValueError("fasal isku_day tuur_qalad")\n'
            'haddii_qalad_dhaco ValueError as e:\n'
            '    daabac(str(e))\n'
            'ugu_dambayn:\n'
            '    daabac("finally")\n'
        )
        translated = akuupy.translate(source)
        self.assertIn("class Arday:", translated)
        self.assertIn("try:", translated)
        self.assertIn("import xisaab as x", translated)
        self.assertIn("raise ValueError(", translated)
        self.assertIn("except ValueError as e:", translated)
        self.assertIn("finally:", translated)
        # Comments and string literals preserve the Somali words verbatim.
        self.assertIn('"fasal isku_day tuur_qalad"', translated)

    def test_keyword_collisions_are_absent_from_old_registry(self) -> None:
        new_words = set(TRANSLATION_MAP) - {
            "daabac", "geli", "haddii", "haddii_kale", "haddii_kale_haddii",
            "inta", "ku_celi", "gudaha", "shaqo", "soo_celi", "Run", "Been",
            "iyo", "ama", "ma",
        }
        self.assertEqual(
            new_words,
            {"fasal", "isku_day", "haddii_qalad_dhaco", "ugu_dambayn",
             "tuur_qalad", "soo_geli"},
        )
        # Suffixes of the new keywords are ordinary identifiers.
        self.assertEqual(
            self.run_ak(
                "fasal_x = 1\nisku_day_2 = 2\nsoo_geli_3 = 3\n"
                "daabac(fasal_x + isku_day_2 + soo_geli_3)\n"
            ),
            "6\n",
        )


# ---------------------------------------------------------------------------
# B. Classes, objects, attributes, methods
# ---------------------------------------------------------------------------


class V03ClassTests(V03TestCase):
    def test_readme_style_class_constructor_and_method(self) -> None:
        source = (
            "fasal Arday:\n"
            "    shaqo __init__(self, magac):\n"
            "        self.magac = magac\n"
            "\n"
            "    shaqo salaam(self):\n"
            '        daabac("Salaan", self.magac)\n'
            "\n"
            'arday = Arday("Akuu")\n'
            "arday.salaam()\n"
        )
        self.assertEqual(self.run_ak(source), "Salaan Akuu\n")

    def test_constructor_defaults_keyword_arguments_and_instance_isolation(self) -> None:
        source = (
            "fasal Arday:\n"
            '    dugsiga = "AkuuPy"\n'
            "    shaqo __init__(self, magac, fasalka=1):\n"
            "        self.magac = magac\n"
            "        self.fasalka = fasalka\n"
            "        self.xiisadaha = []\n"
            "    shaqo faahfaahin(self):\n"
            '        soo_celi f"{self.magac} fasalka {self.fasalka} ({self.dugsiga})"\n'
            'a = Arday("Akuu")\n'
            'b = Arday(magac="Hodan", fasalka=5)\n'
            "a.xiisadaha.append(1)\n"
            "daabac(a.faahfaahin())\n"
            "daabac(b.faahfaahin())\n"
            "daabac(a.xiisadaha, b.xiisadaha)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "Akuu fasalka 1 (AkuuPy)\n"
            "Hodan fasalka 5 (AkuuPy)\n"
            "[1] []\n",
        )

    def test_class_attributes_shared_until_instance_shadows_them(self) -> None:
        source = (
            "fasal Xayawaan:\n"
            '    nooc = "xayawaan"\n'
            "    calaamado = []\n"
            "a = Xayawaan()\n"
            "b = Xayawaan()\n"
            "a.calaamado.append(1)\n"
            'a.nooc = "gaar"\n'
            "daabac(Xayawaan.nooc, a.nooc, b.nooc)\n"
            "daabac(Xayawaan.calaamado, b.calaamado, a.calaamado is Xayawaan.calaamado)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "xayawaan gaar xayawaan\n[1] [1] True\n",
        )

    def test_class_attributes_can_be_updated_and_deleted_via_class(self) -> None:
        source = (
            "fasal Tirsi:\n"
            "    tiro = 2\n"
            "Tirsi.tiro += 3\n"
            "Tirsi.cusub = 10\n"
            "daabac(Tirsi.tiro, Tirsi.cusub)\n"
            "del Tirsi.cusub\n"
            "daabac(Tirsi.tiro)\n"
        )
        self.assertEqual(self.run_ak(source), "5 10\n5\n")

    def test_instance_attribute_assignment_augassign_and_deletion(self) -> None:
        source = (
            "fasal Box:\n"
            "    shaqo __init__(self):\n"
            "        self.x = 1\n"
            "        self.y = 2\n"
            "b = Box()\n"
            "b.x += 4\n"
            "b.x *= 2\n"
            "b.z = 7\n"
            "daabac(b.x, b.y, b.z)\n"
            "del b.y\n"
            "b.z -= 2\n"
            "daabac(b.x, b.z)\n"
        )
        self.assertEqual(self.run_ak(source), "10 2 7\n10 5\n")

    def test_methods_can_call_other_methods_and_be_passed_as_callbacks(self) -> None:
        # Comprehensions are intentionally unavailable; build the output list
        # using an explicit loop instead.
        source = (
            "fasal Qof:\n"
            "    shaqo __init__(self, magac, da):\n"
            "        self.magac = magac\n"
            "        self.da = da\n"
            "    shaqo da_daabac(self):\n"
            "        soo_celi self.da\n"
            "    shaqo sheeg(self):\n"
            '        soo_celi self.magac + ":" + str(self.da)\n'
            'p1 = Qof("A", 30)\n'
            'p2 = Qof("B", 20)\n'
            'p3 = Qof("C", 40)\n'
            "dadka = [p1, p2, p3]\n"
            "dadka.sort(key=Qof.da_daabac)\n"
            "natiijo = []\n"
            "ku_celi p gudaha dadka:\n"
            "    natiijo.append(p.sheeg())\n"
            "daabac(natiijo)\n"
            "daabac(p2.da_daabac())\n"
        )
        self.assertEqual(self.run_ak(source), "['B:20', 'A:30', 'C:40']\n20\n")

    def test_method_can_read_module_global_but_not_class_namespace_as_closure(self) -> None:
        source = (
            "x = 100\n"
            "fasal A:\n"
            "    x = 5\n"
            "    shaqo module_x(self):\n"
            "        soo_celi x\n"
            "    shaqo class_x(self):\n"
            "        soo_celi self.x\n"
            "a = A()\n"
            "daabac(a.module_x(), a.class_x(), A.x)\n"
        )
        self.assertEqual(self.run_ak(source), "100 5 5\n")

    def test_class_body_python_style_fallback_and_local_names(self) -> None:
        source = (
            "x = 10\n"
            "fasal A:\n"
            "    y = x + 1\n"
            "    x = 20\n"
            "    z = x + y\n"
            "daabac(A.x, A.y, A.z)\n"
        )
        self.assertEqual(self.run_ak(source), "20 11 31\n")

    def test_nested_class_in_function_captures_closure_but_not_own_class_scope(self) -> None:
        source = (
            "shaqo samee():\n"
            "    salaan = \"Salaan\"\n"
            "    fasal Qof:\n"
            "        magac = \"Akuu\"\n"
            "        shaqo hadal(self):\n"
            "            soo_celi salaan + \" \" + self.magac\n"
            "        shaqo magac_gaar(self):\n"
            "            soo_celi self.magac\n"
            "    soo_celi Qof\n"
            "Q = samee()\n"
            "q = Q()\n"
            "daabac(q.hadal(), q.magac_gaar(), Q.magac)\n"
        )
        self.assertEqual(self.run_ak(source), "Salaan Akuu Akuu Akuu\n")

    def test_unbound_method_call_via_class(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo __init__(self, x):\n"
            "        self.x = x\n"
            "    shaqo labanlaab(self):\n"
            "        soo_celi self.x * 2\n"
            "a = A(21)\n"
            "daabac(A.labanlaab(a))\n"
        )
        self.assertEqual(self.run_ak(source), "42\n")

    def test_default_object_string_forms(self) -> None:
        source = (
            "fasal Qof:\n"
            "    pass\n"
            "q = Qof()\n"
            "daabac(q)\n"
            "daabac(str(q))\n"
            "daabac(f\"{q}\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "<Qof object>\n<Qof object>\n<Qof object>\n",
        )

    def test_unknown_instance_or_class_attribute_is_catchable_attribute_error(self) -> None:
        source = (
            "fasal A:\n"
            "    pass\n"
            "a = A()\n"
            "isku_day:\n"
            "    daabac(a.missing)\n"
            "haddii_qalad_dhaco AttributeError as e:\n"
            "    daabac(e.args[0])\n"
            "isku_day:\n"
            "    daabac(A.missing)\n"
            "haddii_qalad_dhaco AttributeError as e:\n"
            "    daabac(e.args[0])\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "Sifada 'missing' lagama helin nooca 'A'.\n"
            "Sifada 'missing' lagama helin fasal-ka 'A'.\n",
        )

    def test_deleting_inherited_or_missing_instance_attribute_is_an_error(self) -> None:
        source = (
            "fasal A:\n"
            "    x = 1\n"
            "a = A()\n"
            "isku_day:\n"
            "    del a.x\n"
            "haddii_qalad_dhaco AttributeError as e:\n"
            "    daabac(\"class attr\", \"fasal-ka\" in e.args[0])\n"
            "isku_day:\n"
            "    del a.nope\n"
            "haddii_qalad_dhaco AttributeError:\n"
            "    daabac(\"missing\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "class attr True\nmissing\n",
        )

    def test_constructor_return_value_and_argument_errors(self) -> None:
        source = (
            "fasal NoInit:\n"
            "    pass\n"
            "fasal BadInit:\n"
            "    shaqo __init__(self, x):\n"
            "        self.x = x\n"
            "        soo_celi x\n"
            "isku_day:\n"
            "    NoInit(1)\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"noinit\", \"ma qaato dood\" in e.args[0])\n"
            "isku_day:\n"
            "    BadInit(1)\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"badinit\", \"None\" in e.args[0])\n"
            "isku_day:\n"
            "    BadInit()\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"missing\", \"Tirada arguments-ka sax ma aha.\" in e.args[0])\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "noinit True\nbadinit True\nmissing True\n",
        )

    def test_invalid_bases_duplicate_bases_and_mro_conflicts_are_type_errors(self) -> None:
        source = (
            "isku_day:\n"
            "    fasal Bad(5):\n"
            "        pass\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"base\", \"fasal AkuuPy\" in e.args[0])\n"
            "fasal A:\n"
            "    pass\n"
            "isku_day:\n"
            "    fasal Dup(A, A):\n"
            "        pass\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"dup\", \"laba jeer\" in e.args[0])\n"
            "fasal B(A):\n"
            "    pass\n"
            "fasal C(A):\n"
            "    pass\n"
            "fasal D(B, C):\n"
            "    pass\n"
            "fasal E(C, B):\n"
            "    pass\n"
            "isku_day:\n"
            "    fasal F(D, E):\n"
            "        pass\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"mro\", \"MRO\" in e.args[0])\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "base True\ndup True\nmro True\n",
        )

    def test_exception_in_class_body_leaves_class_unbound(self) -> None:
        source = (
            "isku_day:\n"
            "    fasal Broken:\n"
            "        tuur_qalad ValueError(\"class body\")\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"caught\", e)\n"
            "isku_day:\n"
            "    daabac(Broken)\n"
            "haddii_qalad_dhaco NameError:\n"
            "    daabac(\"unbound\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "caught class body\nunbound\n",
        )

    def test_instance_and_class_attribute_growth_is_limited(self) -> None:
        limits = ExecutionLimits(max_sequence_length=2)
        self.assert_ak_error(
            "fasal A:\n"
            "    shaqo __init__(self):\n"
            "        self.a = 1\n"
            "        self.b = 2\n"
            "        self.c = 3\n"
            "A()\n",
            ExecutionLimitError,
            contains=("Xadka dhererka xogta (2) ayaa la gaaray.",),
            limits=limits,
        )
        self.assert_ak_error(
            "fasal A:\n"
            "    a = 1\n"
            "    b = 2\n"
            "A.c = 3\n",
            ExecutionLimitError,
            contains=("Xadka dhererka xogta (2) ayaa la gaaray.",),
            limits=limits,
        )

    def test_instance_method_traceback_has_original_source_line(self) -> None:
        source = (
            "fasal Bangi:\n"
            "    shaqo qaado(self, qadar):\n"
            "        tuur_qalad ValueError(\"lacag ku filan ma jirto\")\n"
            "Bangi().qaado(10)\n"
        )
        error, _ = self.assert_ak_error(
            source,
            python_type="ValueError",
            contains=(
                "lacag ku filan ma jirto",
                'File "<test>", line 4, in <module>',
                'File "<test>", line 3, in qaado',
                "Bangi().qaado(10)",
                'tuur_qalad ValueError("lacag ku filan ma jirto")',
            ),
        )
        self.assertEqual(error.frames[-1].name, "qaado")
        self.assertEqual(error.frames[-1].lineno, 3)


# ---------------------------------------------------------------------------
# C. Inheritance and super()
# ---------------------------------------------------------------------------


class V03InheritanceTests(V03TestCase):
    def test_single_inheritance_override_and_super_method(self) -> None:
        source = (
            "fasal Xayawaan:\n"
            '    nooc = "xayawaan"\n'
            "    shaqo __init__(self, magac):\n"
            "        self.magac = magac\n"
            "    shaqo hadal(self):\n"
            '        soo_celi f"{self.magac} waa {self.nooc}"\n'
            "fasal Bisad(Xayawaan):\n"
            '    nooc = "bisad"\n'
            "    shaqo __init__(self, magac, cod):\n"
            "        super().__init__(magac)\n"
            "        self.cod = cod\n"
            "    shaqo hadal(self):\n"
            '        soo_celi super().hadal() + " (" + self.cod + ")"\n'
            'x = Xayawaan("Xayawaan")\n'
            'b = Bisad("Mimi", "miyaw")\n'
            "daabac(x.hadal())\n"
            "daabac(b.hadal())\n"
            "daabac(b.magac, b.nooc, Xayawaan.nooc, Bisad.nooc)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "Xayawaan waa xayawaan\n"
            "Mimi waa bisad (miyaw)\n"
            "Mimi bisad xayawaan bisad\n",
        )

    def test_cooperative_constructor_chain_over_three_levels(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo __init__(self, x):\n"
            "        self.a = x\n"
            "fasal B(A):\n"
            "    shaqo __init__(self, x, y):\n"
            "        super().__init__(x)\n"
            "        self.b = y\n"
            "fasal C(B):\n"
            "    shaqo __init__(self, x, y, z):\n"
            "        super().__init__(x, y)\n"
            "        self.c = z\n"
            'c = C("a", "b", "c")\n'
            "daabac(c.a, c.b, c.c)\n"
        )
        self.assertEqual(self.run_ak(source), "a b c\n")

    def test_multiple_inheritance_uses_c3_mro_and_cooperative_super(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo m(self):\n"
            '        soo_celi "A"\n'
            "fasal B(A):\n"
            "    shaqo m(self):\n"
            '        soo_celi "B>" + super().m()\n'
            "fasal C(A):\n"
            "    shaqo m(self):\n"
            '        soo_celi "C>" + super().m()\n'
            "fasal D(B, C):\n"
            "    shaqo m(self):\n"
            '        soo_celi "D>" + super().m()\n'
            "daabac(D().m())\n"
            "daabac(super(B, D()).m())\n"
            "daabac(super(C, D()).m())\n"
            "fasal E(B, C):\n"
            "    pass\n"
            "daabac(E().m())\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "D>B>C>A\nC>A\nA\nB>C>A\n",
        )

    def test_multiple_inheritance_cooperative_init_sets_all_attributes(self) -> None:
        source = (
            "fasal Base:\n"
            "    shaqo __init__(self, magac):\n"
            "        self.magac = magac\n"
            "fasal B(Base):\n"
            "    shaqo __init__(self, magac):\n"
            "        super().__init__(magac)\n"
            "        self.b = Run\n"
            "fasal C(Base):\n"
            "    shaqo __init__(self, magac):\n"
            "        super().__init__(magac)\n"
            "        self.c = Run\n"
            "fasal D(B, C):\n"
            "    shaqo __init__(self, magac):\n"
            "        super().__init__(magac)\n"
            "        self.d = Run\n"
            'x = D("Akuu")\n'
            "daabac(x.magac, x.b, x.c, x.d)\n"
        )
        self.assertEqual(self.run_ak(source), "Akuu True True True\n")

    def test_super_forms_and_argument_errors(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo m(self):\n"
            '        soo_celi "A"\n'
            "fasal B(A):\n"
            "    shaqo m(self):\n"
            "        soo_celi super().m()\n"
            "isku_day:\n"
            "    super()\n"
            "haddii_qalad_dhaco RuntimeError:\n"
            "    daabac(\"outside\")\n"
            "isku_day:\n"
            "    super(1, 2)\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac(\"bad args\")\n"
            "isku_day:\n"
            "    super(A, 5)\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac(\"bad instance\")\n"
            "isku_day:\n"
            "    super(B, A()).m()\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac(\"bad mro\")\n"
            "daabac(super(B, B()).m())\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "outside\nbad args\nbad instance\nbad mro\nA\n",
        )

    def test_super_builtin_is_available_but_not_in_old_builtin_list(self) -> None:
        from akuupy._builtins import BUILTIN_NAMES, make_extra_builtins

        self.assertNotIn("super", BUILTIN_NAMES)
        self.assertIn("super", make_extra_builtins())
        self.assertEqual(self.run_ak("daabac(super)\n"), "<shaqo builtin super>\n")

    def test_inherited_method_not_overridden_uses_dynamic_mro(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo who(self):\n"
            '        soo_celi "A"\n'
            "fasal B(A):\n"
            "    shaqo who(self):\n"
            '        soo_celi "B>" + super().who()\n'
            "fasal C(A):\n"
            "    shaqo who(self):\n"
            '        soo_celi "C>" + super().who()\n'
            "fasal D(B, C):\n"
            "    pass\n"
            "daabac(D().who())\n"
        )
        self.assertEqual(self.run_ak(source), "B>C>A\n")

    def test_inherited_constructor_used_when_subclass_has_none(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo __init__(self, x):\n"
            "        self.x = x\n"
            "fasal B(A):\n"
            "    pass\n"
            "b = B(9)\n"
            "daabac(b.x)\n"
        )
        self.assertEqual(self.run_ak(source), "9\n")


# ---------------------------------------------------------------------------
# D. Exceptions
# ---------------------------------------------------------------------------


class V03ExceptionTests(V03TestCase):
    def test_basic_try_except_finally_and_exception_value(self) -> None:
        source = (
            "shaqo parse(text):\n"
            "    soo_celi int(text)\n"
            "isku_day:\n"
            "    daabac(parse(\"12\"))\n"
            "    daabac(parse(\"abc\"))\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"caught\")\n"
            "    daabac(e.args[0] == str(e), len(e.args))\n"
            "ugu_dambayn:\n"
            "    daabac(\"finally\")\n"
            "daabac(\"after\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "12\ncaught\nTrue 1\nfinally\nafter\n",
        )

    def test_multiple_handlers_first_match_subclass_and_tuple(self) -> None:
        source = (
            "fasal AppError(Exception):\n"
            "    pass\n"
            "fasal NotFound(AppError):\n"
            "    pass\n"
            "shaqo try_raise(value):\n"
            "    isku_day:\n"
            "        tuur_qalad value\n"
            "    haddii_qalad_dhaco NotFound:\n"
            "        soo_celi \"notfound\"\n"
            "    haddii_qalad_dhaco AppError:\n"
            "        soo_celi \"app\"\n"
            "    haddii_qalad_dhaco Exception:\n"
            "        soo_celi \"other\"\n"
            "daabac(try_raise(NotFound(\"x\")))\n"
            "daabac(try_raise(AppError(\"x\")))\n"
            "isku_day:\n"
            "    tuur_qalad KeyError(\"k\")\n"
            "haddii_qalad_dhaco (ValueError, KeyError) as e:\n"
            "    daabac(\"tuple\", e.args)\n"
            "isku_day:\n"
            "    tuur_qalad TypeError(\"t\")\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac(\"wrong\")\n"
            "haddii_qalad_dhaco:\n"
            "    daabac(\"bare\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "notfound\napp\ntuple ('k',)\nbare\n",
        )

    def test_else_runs_only_without_exception_and_finally_always_runs(self) -> None:
        source = (
            "isku_day:\n"
            "    daabac(\"ok body\")\n"
            "haddii_qalad_dhaco:\n"
            "    daabac(\"handler\")\n"
            "haddii_kale:\n"
            "    daabac(\"else\")\n"
            "ugu_dambayn:\n"
            "    daabac(\"finally\")\n"
            "isku_day:\n"
            "    tuur_qalad ValueError(\"x\")\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac(\"caught\")\n"
            "haddii_kale:\n"
            "    daabac(\"WRONG ELSE\")\n"
            "ugu_dambayn:\n"
            "    daabac(\"finally 2\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "ok body\nelse\nfinally\ncaught\nfinally 2\n",
        )

    def test_custom_exception_hierarchy_init_args_and_attributes(self) -> None:
        source = (
            "fasal KhaladLacag(Exception):\n"
            "    shaqo __init__(self, fariin, lacagta=0):\n"
            "        super().__init__(fariin)\n"
            "        self.lacagta = lacagta\n"
            "fasal KhaladLacagYar(KhaladLacag):\n"
            "    shaqo __init__(self, lacagta):\n"
            '        super().__init__("lacag yar", lacagta)\n'
            "shaqo bixi(lacagta):\n"
            "    haddii lacagta < 10:\n"
            "        tuur_qalad KhaladLacagYar(lacagta)\n"
            "    tuur_qalad KhaladLacag(\"lacag ku filan ma jirto\", lacagta)\n"
            "isku_day:\n"
            "    bixi(3)\n"
            "haddii_qalad_dhaco KhaladLacagYar as e:\n"
            "    daabac(\"small\", e, e.args, e.lacagta)\n"
            "isku_day:\n"
            "    bixi(30)\n"
            "haddii_qalad_dhaco KhaladLacagYar:\n"
            "    daabac(\"wrong\")\n"
            "haddii_qalad_dhaco KhaladLacag as e:\n"
            "    daabac(\"base\", e, e.args, e.lacagta)\n"
            "isku_day:\n"
            "    bixi(99)\n"
            "haddii_qalad_dhaco Exception as e:\n"
            "    daabac(\"as Exception\", e)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "small lacag yar ('lacag yar',) 3\n"
            "base lacag ku filan ma jirto ('lacag ku filan ma jirto',) 30\n"
            "as Exception lacag ku filan ma jirto\n",
        )

    def test_builtin_exception_construction_args_and_strings(self) -> None:
        source = (
            'e = ValueError("x")\n'
            "daabac(e.args, str(e))\n"
            'm = ValueError("a", 2)\n'
            "daabac(m.args, str(m))\n"
            "z = ZeroDivisionError()\n"
            "daabac(z.args, str(z))\n"
            "daabac(ValueError(\"x\").args)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "('x',) x\n('a', 2) ('a', 2)\n() \n('x',)\n",
        )

    def test_raise_accepts_exception_instance_class_and_rejects_non_exceptions(self) -> None:
        source = (
            "fasal MyError(Exception):\n"
            "    pass\n"
            "isku_day:\n"
            "    tuur_qalad ValueError\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"class\", e.args)\n"
            "isku_day:\n"
            "    tuur_qalad MyError()\n"
            "haddii_qalad_dhaco MyError as e:\n"
            "    daabac(\"instance\", e.args)\n"
            "isku_day:\n"
            "    tuur_qalad 5\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac(\"bad value\")\n"
            "fasal NotError:\n"
            "    pass\n"
            "isku_day:\n"
            "    tuur_qalad NotError()\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac(\"not exception\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "class ()\ninstance ()\nbad value\nnot exception\n",
        )

    def test_handler_name_is_cleared_after_handler_like_python(self) -> None:
        source = (
            "isku_day:\n"
            "    tuur_qalad ValueError(\"x\")\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"inside\", e)\n"
            "isku_day:\n"
            "    daabac(e)\n"
            "haddii_qalad_dhaco NameError:\n"
            "    daabac(\"cleared\")\n"
            "shaqo f():\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError(\"y\")\n"
            "    haddii_qalad_dhaco ValueError as err:\n"
            "        daabac(\"fn inside\", err)\n"
            "    isku_day:\n"
            "        daabac(err)\n"
            "    haddii_qalad_dhaco UnboundLocalError:\n"
            "        daabac(\"fn cleared\")\n"
            "f()\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "inside x\ncleared\nfn inside y\nfn cleared\n",
        )

    def test_bare_raise_without_active_exception_is_catchable_runtime_error(self) -> None:
        source = (
            "isku_day:\n"
            "    tuur_qalad\n"
            "haddii_qalad_dhaco RuntimeError as e:\n"
            "    daabac(\"no active\", \"Ma jiro khalad firfircoon\" in e.args[0])\n"
        )
        self.assertEqual(self.run_ak(source), "no active True\n")

    def test_propagation_through_functions_and_bare_reraise(self) -> None:
        source = (
            "shaqo level3():\n"
            "    tuur_qalad ValueError(\"deep\")\n"
            "shaqo level2():\n"
            "    level3()\n"
            "shaqo level1():\n"
            "    level2()\n"
            "isku_day:\n"
            "    level1()\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"outer caught\", e, e.args)\n"
            "shaqo reraiser():\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError(\"again\")\n"
            "    haddii_qalad_dhaco ValueError:\n"
            "        daabac(\"inner caught\")\n"
            "        tuur_qalad\n"
            "isku_day:\n"
            "    reraiser()\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"reraised\", e)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "outer caught deep ('deep',)\ninner caught\nreraised again\n",
        )

    def test_cyclic_exception_message_cannot_leak_host_error(self) -> None:
        source = (
            'e = ValueError("x")\n'
            "e.args = (e,)\n"
            "tuur_qalad e\n"
        )
        error, _ = self.assert_ak_error(
            source,
            AkuuRuntimeError,
            python_type="ValueError",
            contains=("Khalad: ValueError (ValueError)", 'File "<test>", line 3'),
        )
        self.assertNotIn("RecursionError", error.format())

        # A raised exception can also be a missing dictionary key; formatting
        # the host KeyError must not recurse through the same cyclic message.
        key_source = (
            'e = ValueError("x")\n'
            "e.args = (e,)\n"
            "d = {}\n"
            "daabac(d[e])\n"
        )
        error, _ = self.assert_ak_error(
            key_source,
            AkuuRuntimeError,
            python_type="KeyError",
            contains=(
                "Dictionary key-ga lama helin.",
                'File "<test>", line 4',
            ),
        )
        self.assertNotIn("RecursionError", error.format())

    def test_uncaught_exception_has_full_stack_and_source_lines(self) -> None:
        source = (
            "fasal KhaladGaar(Exception):\n"
            "    pass\n"
            "shaqo level3():\n"
            "    tuur_qalad KhaladGaar(\"deep\")\n"
            "shaqo level2():\n"
            "    level3()\n"
            "shaqo level1():\n"
            "    level2()\n"
            "level1()\n"
        )
        error, _ = self.assert_ak_error(
            source,
            python_type="KhaladGaar",
            contains=(
                "Khalad: deep (KhaladGaar)",
                'File "<test>", line 9, in <module>',
                "level1()",
                'File "<test>", line 8, in level1',
                'File "<test>", line 6, in level2',
                'File "<test>", line 4, in level3',
                'tuur_qalad KhaladGaar("deep")',
            ),
        )
        self.assertEqual(
            [frame.name for frame in error.frames],
            ["<module>", "level1", "level2", "level3"],
        )
        self.assertEqual(
            [frame.lineno for frame in error.frames],
            [9, 8, 6, 4],
        )

    def test_bare_reraise_preserves_original_source_location(self) -> None:
        source = (
            "shaqo f():\n"
            "    isku_day:\n"
            "        x = 1 / 0\n"
            "    haddii_qalad_dhaco ZeroDivisionError:\n"
            "        tuur_qalad\n"
            "f()\n"
        )
        error, _ = self.assert_ak_error(
            source,
            python_type="ZeroDivisionError",
            contains=(
                'File "<test>", line 6, in <module>',
                'File "<test>", line 3, in f',
                "x = 1 / 0",
            ),
        )
        self.assertEqual(error.frames[-1].lineno, 3)

    def test_runtime_errors_are_catchable_by_class_hierarchy(self) -> None:
        source = (
            "isku_day:\n"
            "    x = 1 / 0\n"
            "haddii_qalad_dhaco ArithmeticError as e:\n"
            "    daabac(\"arith\", e.args[0] == \"Qaybinta eber (0) lama sameyn karo.\")\n"
            "isku_day:\n"
            "    x = [1][5]\n"
            "haddii_qalad_dhaco LookupError as e:\n"
            "    daabac(\"index\", e.args[0].startswith(\"Index-ka aad codsatay lama helin.\"))\n"
            "isku_day:\n"
            "    x = {\"a\": 1}[\"b\"]\n"
            "haddii_qalad_dhaco KeyError as e:\n"
            "    daabac(\"key\", e.args[0].startswith(\"Dictionary key-ga lama helin.\"))\n"
            "isku_day:\n"
            "    daabac(aan_jirin)\n"
            "haddii_qalad_dhaco NameError as e:\n"
            "    daabac(\"name\", \"aan_jirin\" in e.args[0])\n"
            "isku_day:\n"
            "    daabac(\"a\" + 1)\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"type\", \"Nooca xogta lama jaanqaadayo.\" in e.args[0])\n"
            "isku_day:\n"
            "    daabac(\"x\".nope)\n"
            "haddii_qalad_dhaco AttributeError:\n"
            "    daabac(\"attr\")\n"
            "isku_day:\n"
            "    assert Been\n"
            "haddii_qalad_dhaco AssertionError:\n"
            "    daabac(\"assert\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "arith True\nindex True\nkey True\nname True\ntype True\nattr\nassert\n",
        )

    def test_unbound_local_is_catchable_as_name_error(self) -> None:
        source = (
            "shaqo f():\n"
            "    y = x\n"
            "    x = 1\n"
            "isku_day:\n"
            "    f()\n"
            "haddii_qalad_dhaco NameError as e:\n"
            "    daabac(\"caught\", \"Doorsoomaha maxalliga ah\" in e.args[0])\n"
        )
        self.assertEqual(self.run_ak(source), "caught True\n")

    def test_finally_runs_on_return_and_can_override_it(self) -> None:
        source = (
            "shaqo f():\n"
            "    isku_day:\n"
            "        soo_celi 1\n"
            "    ugu_dambayn:\n"
            "        daabac(\"f finally\")\n"
            "shaqo g():\n"
            "    isku_day:\n"
            "        soo_celi 1\n"
            "    ugu_dambayn:\n"
            "        soo_celi 2\n"
            "daabac(f())\n"
            "daabac(g())\n"
        )
        self.assertEqual(self.run_ak(source), "f finally\n1\n2\n")

    def test_finally_runs_on_break_and_continue(self) -> None:
        source = (
            "i = 0\n"
            "inta i < 4:\n"
            "    i += 1\n"
            "    isku_day:\n"
            "        haddii i == 2:\n"
            "            continue\n"
            "        haddii i == 4:\n"
            "            break\n"
            "        daabac(\"body\", i)\n"
            "    ugu_dambayn:\n"
            "        daabac(\"fin\", i)\n"
            "daabac(\"after\", i)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "body 1\nfin 1\nfin 2\nbody 3\nfin 3\nfin 4\nafter 4\n",
        )

    def test_exception_in_finally_replaces_pending_exception(self) -> None:
        source = (
            "isku_day:\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError(\"first\")\n"
            "    ugu_dambayn:\n"
            "        tuur_qalad TypeError(\"second\")\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"second\", e)\n"
        )
        self.assertEqual(self.run_ak(source), "second second\n")

    def test_handler_raising_is_not_caught_by_sibling_handler(self) -> None:
        source = (
            "isku_day:\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError(\"a\")\n"
            "    haddii_qalad_dhaco ValueError:\n"
            "        daabac(\"inner handler\")\n"
            "        tuur_qalad TypeError(\"b\")\n"
            "    haddii_qalad_dhaco Exception:\n"
            "        daabac(\"WRONG\")\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"outer\", e)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "inner handler\nouter b\n",
        )

    def test_exception_in_else_is_not_caught_by_same_handlers(self) -> None:
        source = (
            "isku_day:\n"
            "    isku_day:\n"
            "        pass\n"
            "    haddii_qalad_dhaco ValueError:\n"
            "        daabac(\"WRONG\")\n"
            "    haddii_kale:\n"
            "        tuur_qalad ValueError(\"from else\")\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"outer\", e)\n"
        )
        self.assertEqual(self.run_ak(source), "outer from else\n")

    def test_raise_from_validates_cause_and_exception_still_caught(self) -> None:
        source = (
            "isku_day:\n"
            "    tuur_qalad ValueError(\"main\") from TypeError(\"cause\")\n"
            "haddii_qalad_dhaco ValueError as e:\n"
            "    daabac(\"raised\", e)\n"
            "isku_day:\n"
            "    tuur_qalad ValueError(\"main\") from 5\n"
            "haddii_qalad_dhaco TypeError:\n"
            "    daabac(\"bad cause\")\n"
        )
        self.assertEqual(self.run_ak(source), "raised main\nbad cause\n")

    def test_invalid_except_type_is_type_error(self) -> None:
        source = (
            "isku_day:\n"
            "    isku_day:\n"
            "        tuur_qalad ValueError(\"x\")\n"
            "    haddii_qalad_dhaco 5:\n"
            "        daabac(\"WRONG\")\n"
            "haddii_qalad_dhaco TypeError as e:\n"
            "    daabac(\"bad handler\", \"'except'\" in e.args[0])\n"
        )
        self.assertEqual(self.run_ak(source), "bad handler True\n")

    def test_exception_handling_ticks_and_respects_limits(self) -> None:
        self.assert_ak_error(
            "isku_day:\n"
            "    inta Run:\n"
            "        pass\n"
            "haddii_qalad_dhaco:\n"
            "    daabac(\"SHOULD NOT BE CAUGHT\")\n",
            ExecutionLimitError,
            contains=("Xadka tallaabooyinka fulinta (50) ayaa la gaaray.",),
            limits=ExecutionLimits(max_steps=50),
        )
        # Recursion through constructors is bounded as well.
        self.assert_ak_error(
            "fasal Node:\n"
            "    shaqo __init__(self, n):\n"
            "        self.child = Node(n + 1)\n"
            "Node(0)\n",
            ExecutionLimitError,
            contains=("Xadka recursion-ka (8) ayaa la gaaray.",),
            limits=ExecutionLimits(max_recursion_depth=8),
        )


# ---------------------------------------------------------------------------
# E. Local .ak module system
# ---------------------------------------------------------------------------


class V03ModuleTests(V03TestCase):
    def test_simple_import_namespace_functions_and_constants(self) -> None:
        write_ak = self.write_ak
        write_ak(
            "xisaab.ak",
            "PI = 3\n"
            "shaqo isku_dar(a, b):\n"
            "    soo_celi a + b\n"
            "shaqo labanlaab(x):\n"
            "    soo_celi x * 2\n",
        )
        main = write_ak(
            "main.ak",
            "soo_geli xisaab\n"
            "daabac(xisaab.PI)\n"
            "daabac(xisaab.isku_dar(10, 20))\n"
            "daabac(xisaab.labanlaab(21))\n",
        )
        output, interpreter = self.run_file_ak(main)
        self.assertEqual(output, "3\n30\n42\n")
        self.assertEqual(interpreter.module_root, None)
        self.assertEqual(
            set(interpreter.modules),
            {main.resolve(), (self.tempdir / "xisaab.ak").resolve()},
        )

    def test_module_cache_loads_once_and_returns_same_namespace(self) -> None:
        self.write_ak(
            "counter.ak",
            'daabac("loading counter")\n'
            "value = 0\n"
            "shaqo next_value():\n"
            "    global value\n"
            "    value += 1\n"
            "    soo_celi value\n"
            "fasal Mark:\n"
            "    pass\n",
        )
        main = self.write_ak(
            "main.ak",
            "soo_geli counter\n"
            "soo_geli counter as c2\n"
            "daabac(counter is c2)\n"
            "daabac(counter.next_value(), c2.next_value(), counter.value)\n"
            "daabac(counter.Mark is c2.Mark)\n",
        )
        output, interpreter = self.run_file_ak(main)
        self.assertEqual(
            output,
            "loading counter\nTrue\n1 2 2\nTrue\n",
        )
        self.assertEqual(len(interpreter.modules), 2)
        self.assertEqual(interpreter.modules[main.resolve()].state, "loaded")
        self.assertEqual(
            interpreter.modules[(self.tempdir / "counter.ak").resolve()].state,
            "loaded",
        )
        # ``modules`` returns a copy and cannot corrupt the interpreter cache.
        snapshot = interpreter.modules
        snapshot.clear()
        self.assertEqual(len(interpreter.modules), 2)

    def test_multiple_imports_and_aliases(self) -> None:
        self.write_ak("a.ak", "VALUE = \"A\"\n")
        self.write_ak("b.ak", "VALUE = \"B\"\n")
        main = self.write_ak(
            "main.ak",
            "soo_geli a, b as bee\n"
            "daabac(a.VALUE, bee.VALUE)\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "A B\n")

    def test_import_inside_function_is_local_to_that_function(self) -> None:
        self.write_ak(
            "helper.ak",
            "shaqo double(x):\n"
            "    soo_celi x * 2\n",
        )
        main = self.write_ak(
            "main.ak",
            "shaqo use_helper():\n"
            "    soo_geli helper\n"
            "    soo_celi helper.double(21)\n"
            "daabac(use_helper())\n"
            "isku_day:\n"
            "    daabac(helper)\n"
            "haddii_qalad_dhaco NameError:\n"
            "    daabac(\"not global\")\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "42\nnot global\n")

    def test_dotted_imports_create_nested_namespaces(self) -> None:
        self.write_ak(
            "pkg/util.ak",
            "shaqo double(x):\n"
            "    soo_celi x * 2\n",
        )
        self.write_ak(
            "pkg/inner/mod.ak",
            "soo_geli pkg.util\n"
            "shaqo run(x):\n"
            "    soo_celi pkg.util.double(x) + 1\n",
        )
        main = self.write_ak(
            "main.ak",
            "soo_geli pkg.inner.mod\n"
            "soo_geli pkg.inner.mod as m\n"
            "daabac(pkg.inner.mod.run(20))\n"
            "daabac(pkg.inner.mod is m)\n"
            "daabac(pkg.util.double(5))\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "41\nTrue\n10\n")

    def test_relative_resolution_prefers_importer_directory_then_root(self) -> None:
        self.write_ak("shared.ak", "SOURCE = \"root\"\n")
        self.write_ak("rootonly.ak", "VALUE = 7\n")
        self.write_ak("sub/shared.ak", "SOURCE = \"sub\"\n")
        self.write_ak("sub/helper.ak", "SOURCE = \"helper\"\n")
        main = self.write_ak(
            "sub/main.ak",
            "soo_geli shared\n"
            "soo_geli helper\n"
            "soo_geli rootonly\n"
            "daabac(shared.SOURCE, helper.SOURCE, rootonly.VALUE)\n",
        )
        # Without an explicit root, run_file approves only sub/; rootonly.ak
        # is outside the approved directory and is not found.
        with self.assertRaises(AkuuRuntimeError) as caught:
            self.run_file_ak(main)
        self.assertEqual(caught.exception.python_type, "ModuleNotFoundError")
        # With the project root approved, local files win and root fallback works.
        output, _ = self.run_file_ak(main, module_root=self.tempdir)
        self.assertEqual(output, "sub helper 7\n")

    def test_import_is_file_relative_inside_imported_module_functions(self) -> None:
        self.write_ak("pkg/__init__.ak", "")  # ordinary .ak files, unused marker
        self.write_ak("pkg/mathx.ak", "BASE = 100\n")
        self.write_ak(
            "pkg/worker.ak",
            "shaqo compute():\n"
            "    soo_geli mathx\n"
            "    soo_celi mathx.BASE + 1\n",
        )
        main = self.write_ak(
            "main.ak",
            "soo_geli pkg.worker\n"
            "daabac(pkg.worker.compute())\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "101\n")

    def test_module_can_export_classes_with_inheritance_and_super(self) -> None:
        self.write_ak(
            "models.ak",
            "fasal Qof:\n"
            "    shaqo __init__(self, magac):\n"
            "        self.magac = magac\n"
            "    shaqo salaan(self):\n"
            "        soo_celi \"Salaan \" + self.magac\n"
            "fasal Arday(Qof):\n"
            "    shaqo __init__(self, magac, fasalka):\n"
            "        super().__init__(magac)\n"
            "        self.fasalka = fasalka\n"
            "    shaqo salaan(self):\n"
            "        soo_celi super().salaan() + \" (\" + self.fasalka + \")\"\n",
        )
        main = self.write_ak(
            "main.ak",
            "soo_geli models\n"
            "a = models.Arday(\"Ayaan\", \"5A\")\n"
            "daabac(a.salaan())\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "Salaan Ayaan (5A)\n")

    def test_missing_module_is_catchable_and_never_uses_host_imports(self) -> None:
        main = self.write_ak(
            "main.ak",
            "isku_day:\n"
            "    soo_geli aan_jirin\n"
            "haddii_qalad_dhaco ModuleNotFoundError as e:\n"
            "    daabac(\"missing\", e.args[0].startswith(\"Module-ka 'aan_jirin' lama helin.\"))\n"
            "isku_day:\n"
            "    soo_geli os\n"
            "haddii_qalad_dhaco ImportError as e:\n"
            "    daabac(\"os blocked\", \"Module-ka 'os' lama helin\" in e.args[0])\n"
            "isku_day:\n"
            "    soo_geli sys\n"
            "haddii_qalad_dhaco ModuleNotFoundError:\n"
            "    daabac(\"sys blocked\")\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(
            output,
            "missing True\nos blocked True\nsys blocked\n",
        )

    def test_local_module_named_os_shadows_no_host_module_but_is_only_ak_code(self) -> None:
        self.write_ak("os.ak", "NAME = \"local os.ak\"\n")
        main = self.write_ak(
            "main.ak",
            "soo_geli os\n"
            "daabac(os.NAME)\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "local os.ak\n")

    def test_missing_module_uncaught_has_clear_error_and_import_location(self) -> None:
        main = self.write_ak(
            "main.ak",
            "soo_geli missing_mod\n",
        )
        error, _ = self.assert_file_error(
            main,
            python_type="ModuleNotFoundError",
            contains=(
                "Module-ka 'missing_mod' lama helin.",
                ".ak",
                f'File "{main}", line 1, in <module>',
                "soo_geli missing_mod",
            ),
        )
        self.assertEqual(error.frames[-1].filename, str(main))

    def test_circular_imports_direct_and_indirect_are_detected(self) -> None:
        self.write_ak("a.ak", "soo_geli b\n")
        self.write_ak("b.ak", "soo_geli a\n")
        main = self.write_ak(
            "main.ak",
            "isku_day:\n"
            "    soo_geli a\n"
            "haddii_qalad_dhaco ImportError as e:\n"
            "    daabac(\"cycle\", \"a -> b -> a\" in e.args[0])\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "cycle True\n")
        # Uncaught form includes the import chain and stack frames.
        uncaught = self.write_ak("uncaught.ak", "soo_geli a\n")
        error, _ = self.assert_file_error(
            uncaught,
            python_type="ImportError",
            contains=("a -> b -> a", f'File "{uncaught}"', "soo_geli a"),
        )
        self.assertEqual(error.frames[-1].name, "<module>")

    def test_direct_self_import_is_a_circular_import(self) -> None:
        main = self.write_ak(
            "selfmod.ak",
            "soo_geli selfmod\n",
        )
        error, _ = self.assert_file_error(
            main,
            python_type="ImportError",
            contains=("selfmod -> selfmod",),
        )
        self.assertEqual(error.frames[-1].filename, str(main))

    def test_failed_import_is_removed_from_cache_and_can_be_retried(self) -> None:
        bad = self.write_ak("bad.ak", "tuur_qalad ValueError(\"fail\")\n")
        main = self.write_ak(
            "main.ak",
            "isku_day:\n"
            "    soo_geli bad\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac(\"first\")\n"
            "isku_day:\n"
            "    soo_geli bad\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac(\"second\")\n",
        )
        output, interpreter = self.run_file_ak(main)
        self.assertEqual(output, "first\nsecond\n")
        self.assertNotIn(bad.resolve(), interpreter.modules)
        self.assertNotIn(bad.resolve(), interpreter.modules)

    def test_module_runtime_error_propagates_with_module_traceback(self) -> None:
        helper = self.write_ak(
            "helper.ak",
            "shaqo run():\n"
            "    tuur_qalad ValueError(\"module boom\")\n",
        )
        main = self.write_ak(
            "main.ak",
            "soo_geli helper\n"
            "helper.run()\n",
        )
        error, _ = self.assert_file_error(
            main,
            python_type="ValueError",
            contains=(
                "module boom",
                f'File "{main}", line 2, in <module>',
                f'File "{helper}", line 2, in run',
                'tuur_qalad ValueError("module boom")',
            ),
        )
        self.assertEqual(error.frames[-1].filename, str(helper))

    def test_module_static_errors_point_to_the_imported_file(self) -> None:
        badsyntax = self.write_ak("badsyntax.ak", "haddii Run\n    pass\n")
        main = self.write_ak("main.ak", "soo_geli badsyntax\n")
        error, _ = self.assert_file_error(
            main,
            AkuuSyntaxError,
            contains=("Qaab-dhismeed khaldan", str(badsyntax), "haddii Run"),
        )
        self.assertEqual(error.filename, str(badsyntax))

        badsecurity = self.write_ak("badsecurity.ak", "daabac(().__class__)\n")
        main2 = self.write_ak("main2.ak", "soo_geli badsecurity\n")
        error2, _ = self.assert_file_error(
            main2,
            SecurityError,
            contains=("SecurityError", str(badsecurity), "().__class__"),
        )
        self.assertEqual(error2.filename, str(badsecurity))

        badfeature = self.write_ak("badfeature.ak", "f = (x for x in range(3))\n")
        main3 = self.write_ak("main3.ak", "soo_geli badfeature\n")
        error3, _ = self.assert_file_error(
            main3,
            UnsupportedFeatureError,
            contains=("Maanta lama taageero: generator expression", str(badfeature)),
        )
        self.assertEqual(error3.filename, str(badfeature))

    def test_module_namespace_is_read_only_from_importing_code(self) -> None:
        self.write_ak("m.ak", "X = 1\n")
        main = self.write_ak(
            "main.ak",
            "soo_geli m\n"
            "m.X = 2\n",
        )
        self.assert_file_error(
            main,
            UnsupportedFeatureError,
            contains=("attribute assignment/deletion", "m.X = 2"),
        )

    def test_module_attributes_and_private_names_do_not_leak_internals(self) -> None:
        self.write_ak("m.ak", "X = 1\n")
        main = self.write_ak(
            "main.ak",
            "soo_geli m\n"
            "isku_day:\n"
            "    daabac(m.env)\n"
            "haddii_qalad_dhaco AttributeError as e:\n"
            "    daabac(\"no env\", \"module\" in e.args[0])\n"
            "isku_day:\n"
            "    daabac(m.path)\n"
            "haddii_qalad_dhaco AttributeError:\n"
            "    daabac(\"no path\")\n",
        )
        output, _ = self.run_file_ak(main)
        self.assertEqual(output, "no env True\nno path\n")

    def test_import_outside_configured_root_is_not_probed(self) -> None:
        outside = self.tempdir / "outside"
        outside.mkdir()
        (outside / "secret.ak").write_text("VALUE = 99\n", encoding="utf-8")
        outside_main = outside / "main.ak"
        outside_main.write_text("soo_geli secret\n", encoding="utf-8")
        approved = self.tempdir / "approved"
        approved.mkdir()
        error, _ = self.assert_file_error(
            outside_main,
            python_type="ModuleNotFoundError",
            contains=("Module-ka 'secret' lama helin",),
            module_root=approved,
        )
        # The error frame is in the outside entry file, but no module outside
        # the approved root was loaded or cached.
        self.assertEqual(error.frames[-1].filename, str(outside_main.resolve()))

    def test_path_escape_through_symlink_resolution_is_security_error(self) -> None:
        self.write_ak("evil.ak", "X = 1\n")
        main = self.write_ak(
            "main.ak",
            "isku_day:\n"
            "    soo_geli evil\n"
            "haddii_qalad_dhaco Exception:\n"
            "    daabac(\"SHOULD NOT CATCH\")\n",
        )
        outside = self.tempdir.parent / (self.tempdir.name + "_outside")
        outside.mkdir(exist_ok=True)
        self.addCleanup(lambda: outside.rmdir() if outside.exists() else None)

        original_resolve = Path.resolve

        def fake_resolve(path_self: Path, *args, **kwargs):
            if path_self.name == "evil.ak":
                return outside / "evil.ak"
            return original_resolve(path_self, *args, **kwargs)

        interpreter, stdout = self.make_interpreter(module_root=self.tempdir)
        with mock.patch.object(Path, "resolve", fake_resolve):
            with self.assertRaises(SecurityError) as caught:
                interpreter.run_file(main)
        text = caught.exception.format()
        self.assertIn("wuu ka baxayaa module root-ka", text)
        self.assertNotIn("SHOULD NOT CATCH", stdout.getvalue())
        self.assertNotIn("evil.ak", {p.name for p in interpreter.modules})

    def test_api_run_and_run_file_module_root_parameters(self) -> None:
        self.write_ak("rootonly.ak", "VALUE = 5\n")
        main = self.write_ak("sub/main.ak", "soo_geli rootonly\ndaabac(rootonly.VALUE)\n")
        stdout = io.StringIO()
        run_file(main, stdout=stdout, module_root=self.tempdir)
        self.assertEqual(stdout.getvalue(), "5\n")
        stdout2 = io.StringIO()
        run(main.read_text(encoding="utf-8"), filename=str(main), stdout=stdout2,
            module_root=self.tempdir)
        self.assertEqual(stdout2.getvalue(), "5\n")

    def test_interpreter_reuse_across_directories_and_runs_clears_modules(self) -> None:
        dir1 = self.tempdir / "one"
        dir2 = self.tempdir / "two"
        for directory, value in ((dir1, 1), (dir2, 2)):
            directory.mkdir()
            (directory / "m.ak").write_text(f"X = {value}\n", encoding="utf-8")
            (directory / "main.ak").write_text(
                "soo_geli m\ndaabac(m.X)\n", encoding="utf-8"
            )
        interpreter, stdout = self.make_interpreter()
        interpreter.run_file(dir1 / "main.ak")
        self.assertEqual(stdout.getvalue(), "1\n")
        self.assertEqual(len(interpreter.modules), 2)
        interpreter.run_file(dir2 / "main.ak")
        self.assertEqual(stdout.getvalue(), "1\n2\n")
        self.assertEqual(len(interpreter.modules), 2)
        self.assertIsNone(interpreter.module_root)
        interpreter.run("daabac(\"plain\")\n")
        self.assertEqual(stdout.getvalue(), "1\n2\nplain\n")
        self.assertEqual(len(interpreter.modules), 0)

    def test_check_accepts_import_without_loading_modules(self) -> None:
        interpreter, stdout = self.make_interpreter()
        interpreter.check(
            'soo_geli aan_jirin\ndaabac("MA FULIN")\n', filename="checkmod.ak"
        )
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("import aan_jirin", interpreter.translated_source)

    def test_check_reports_invalid_module_name_or_from_import(self) -> None:
        self.assert_ak_error(
            "from os import path\n",
            UnsupportedFeatureError,
            contains=("Maanta lama taageero: import",),
        )
        self.assert_ak_error(
            "soo_geli ..bad\n",
            AkuuSyntaxError,
        )


# ---------------------------------------------------------------------------
# F. Security and limits for the 0.3.0 features
# ---------------------------------------------------------------------------


class V03SecurityTests(V03TestCase):
    def test_private_and_dunder_access_blocked_on_instances_classes_modules(self) -> None:
        cases = (
            "fasal A:\n    pass\na = A()\ndaabac(a.__dict__)\n",
            "fasal A:\n    pass\ndaabac(A.__mro__)\n",
            "fasal A:\n    shaqo __init__(self):\n        self._secret = 1\n",
            "fasal A:\n    shaqo __init__(self):\n        self.__secret = 1\n",
            "fasal A:\n    pass\na = A()\ndaabac(a.__class__)\n",
            "fasal A:\n    shaqo m(self):\n        soo_celi super().__class__\nA().m()\n",
            "fasal A:\n    shaqo m(self):\n        soo_celi self.__init__\nA().m()\n",
            "fasal A:\n    shaqo __init__(self):\n        pass\ndaabac(A.__init__)\n",
        )
        for source in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    SecurityError,
                    contains=(
                        "private/dunder attributes",
                        "sifooyinka gaarka ah",
                        "SecurityError",
                    ),
                )

    def test_super_init_dunder_access_is_the_only_allowed_dunder(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo __init__(self, x):\n"
            "        self.x = x\n"
            "fasal B(A):\n"
            "    shaqo __init__(self, x):\n"
            "        super().__init__(x)\n"
            "daabac(B(4).x)\n"
        )
        self.assertEqual(self.run_ak(source), "4\n")

    def test_uncontrolled_attribute_assignment_deletion_still_rejected(self) -> None:
        for source in (
            "x = 1\nx.real = 2\n",
            "x = 1\ndel x.real\n",
            's = "a"\ns.foo = 1\n',
            "a = [1]\na.append = 2\n",
            "shaqo f():\n    pass\nf.x = 1\n",
            "ValueError.marker = 1\n",
            "del ValueError.args\n",
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    UnsupportedFeatureError,
                    contains=("attribute assignment/deletion",),
                )

    def test_uncontrolled_attribute_assignment_inside_try_is_not_catchable(self) -> None:
        source = (
            "isku_day:\n"
            "    x = 1\n"
            "    x.real = 2\n"
            "haddii_qalad_dhaco:\n"
            "    daabac(\"SHOULD NOT CATCH\")\n"
        )
        self.assert_ak_error(
            source,
            UnsupportedFeatureError,
            contains=("attribute assignment/deletion",),
        )

    def test_controlled_object_internals_are_not_attributes(self) -> None:
        source = (
            "fasal A:\n"
            "    shaqo __init__(self):\n"
            "        self.x = 1\n"
            "a = A()\n"
            "isku_day:\n"
            "    daabac(a.klass)\n"
            "haddii_qalad_dhaco AttributeError:\n"
            "    daabac(\"instance klass hidden\")\n"
            "isku_day:\n"
            "    daabac(a.attrs)\n"
            "haddii_qalad_dhaco AttributeError:\n"
            "    daabac(\"instance attrs hidden\")\n"
            "isku_day:\n"
            "    daabac(A.mro)\n"
            "haddii_qalad_dhaco AttributeError:\n"
            "    daabac(\"class mro hidden\")\n"
            "a.klass = \"not internal\"\n"
            "daabac(a.klass, a.x)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "instance klass hidden\ninstance attrs hidden\nclass mro hidden\n"
            "not internal 1\n",
        )

    def test_no_host_execution_reflection_or_import_helpers(self) -> None:
        sources = (
            'eval("1 + 1")\n',
            'exec("x = 1")\n',
            'compile("1", "<x>", "eval")\n',
            'open("x.txt")\n',
            "getattr(1, \"real\")\n",
            "setattr(1, \"x\", 2)\n",
            "hasattr(1, \"real\")\n",
            "type(1)\n",
            "object()\n",
            '__import__("os")\n',
            "globals()\n",
            "locals()\n",
            "vars()\n",
            "dir()\n",
            "__builtins__\n",
        )
        for source in sources:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    AkuuRuntimeError,
                    python_type="NameError",
                    contains=("NameError", "Variable aan jirin"),
                )

    def test_task_manager_futures_and_thread_escape_imports_are_not_available(self) -> None:
        # Names sometimes useful in sandbox-escape attempts do not exist.
        names = ("importlib", "subprocess", "socket", "pathlib", "builtins", "sys", "os")
        source = (
            "magacyo = [\"importlib\", \"subprocess\", \"socket\", \"pathlib\", "
            "\"builtins\", \"sys\", \"os\"]\n"
            "ku_celi magac gudaha magacyo:\n"
            "    isku_day:\n"
            "        soo_geli magac\n"
            "    haddii_qalad_dhaco ModuleNotFoundError:\n"
            "        daabac(magac, \"no module\")\n"
        )
        output = self.run_ak(source, module_root=self.tempdir)
        self.assertEqual(
            output,
            "".join(f"{name} no module\n" for name in names),
        )

    def test_import_names_are_static_module_names_not_variables(self) -> None:
        # ``import magac`` always means the local module file ``magac.ak``;
        # a variable with the same name is never interpreted as a module path.
        self.write_ak("magac.ak", "VALUE = 5\n")
        output = self.run_ak(
            'magac = "os"\nsoo_geli magac\ndaabac(magac.VALUE)\n',
            module_root=self.tempdir,
        )
        self.assertEqual(output, "5\n")
        self.assert_ak_error(
            'magac = "os"\nsoo_geli missing_mod\n',
            AkuuRuntimeError,
            python_type="ModuleNotFoundError",
            contains=("Module-ka 'missing_mod' lama helin",),
            module_root=self.tempdir,
        )

    def test_security_error_from_module_escape_is_not_catchable(self) -> None:
        self.write_ak("evil.ak", "X = 1\n")
        main = self.write_ak(
            "main.ak",
            "isku_day:\n"
            "    soo_geli evil\n"
            "haddii_qalad_dhaco SecurityError:\n"
            "    daabac(\"SHOULD NOT CATCH\")\n"
            "haddii_qalad_dhaco Exception:\n"
            "    daabac(\"SHOULD NOT CATCH EITHER\")\n",
        )
        outside = self.tempdir.parent / (self.tempdir.name + "_outside2")
        outside.mkdir(exist_ok=True)
        self.addCleanup(lambda: outside.rmdir() if outside.exists() else None)
        original_resolve = Path.resolve

        def fake_resolve(path_self: Path, *args, **kwargs):
            if path_self.name == "evil.ak":
                return outside / "evil.ak"
            return original_resolve(path_self, *args, **kwargs)

        interpreter, stdout = self.make_interpreter(module_root=self.tempdir)
        with mock.patch.object(Path, "resolve", fake_resolve):
            with self.assertRaises(SecurityError):
                interpreter.run_file(main)
        self.assertEqual(stdout.getvalue(), "")

    def test_limits_apply_to_classes_exceptions_modules_and_instances(self) -> None:
        # Step limit inside a method.
        self.assert_ak_error(
            "fasal A:\n"
            "    shaqo spin(self):\n"
            "        inta Run:\n"
            "            pass\n"
            "A().spin()\n",
            ExecutionLimitError,
            contains=("Xadka tallaabooyinka fulinta (40) ayaa la gaaray.",),
            limits=ExecutionLimits(max_steps=40),
        )
        # Class body execution counts against steps.
        self.assert_ak_error(
            "fasal A:\n"
            "    x = 1 + 2 + 3\n"
            "    y = x * 4\n",
            ExecutionLimitError,
            contains=("Xadka tallaabooyinka fulinta (4) ayaa la gaaray.",),
            limits=ExecutionLimits(max_steps=4),
        )
        # Recursion limit across imported modules / functions.
        self.write_ak("helper.ak", "shaqo f():\n    soo_celi f()\n")
        main = self.write_ak("main.ak", "soo_geli helper\nhelper.f()\n")
        self.assert_file_error(
            main,
            ExecutionLimitError,
            contains=("Xadka recursion-ka (6) ayaa la gaaray.", "helper.ak"),
            limits=ExecutionLimits(max_recursion_depth=6),
        )

    def test_string_limits_still_apply_in_new_constructs(self) -> None:
        self.assert_ak_error(
            "fasal A:\n"
            '    shaqo __init__(self):\n'
            '        self.s = "a" * 100\n'
            "A()\n",
            ExecutionLimitError,
            contains=("Xadka dhererka xogta (20) ayaa la gaaray.",),
            limits=ExecutionLimits(max_sequence_length=20),
        )

    def test_exception_handler_stack_does_not_leak_after_handled_error(self) -> None:
        source = (
            "isku_day:\n"
            "    tuur_qalad ValueError(\"handled\")\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac(\"handler\")\n"
            "isku_day:\n"
            "    tuur_qalad\n"
            "haddii_qalad_dhaco RuntimeError:\n"
            "    daabac(\"restored no active\")\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "handler\nrestored no active\n",
        )


# ---------------------------------------------------------------------------
# G. Compatibility, API, and examples
# ---------------------------------------------------------------------------


class V03CompatibilityTests(V03TestCase):
    def test_old_and_new_features_work_together(self) -> None:
        # Avoid comprehensions (not part of AkuuPy): use a loop to sum.
        source = (
            "fasal Arday:\n"
            "    shaqo __init__(self, magac, dhibco):\n"
            "        self.magac = magac\n"
            "        self.dhibco = dhibco\n"
            "    shaqo key(self):\n"
            "        soo_celi -self.dhibco\n"
            "ardayda = [Arday(\"A\", 70), Arday(\"B\", 95), Arday(\"C\", 80)]\n"
            "ardayda.sort(key=Arday.key)\n"
            "magacyo = []\n"
            "wadarta = 0\n"
            "ku_celi arday gudaha ardayda:\n"
            "    magacyo.append(arday.magac)\n"
            "    wadarta += arday.dhibco\n"
            "daabac(magacyo)\n"
            'daabac(" | ".join(magacyo))\n'
            "daabac(wadarta)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "['B', 'C', 'A']\nB | C | A\n245\n",
        )

    def test_interpreter_reuse_with_classes_and_exceptions_does_not_leak_names(self) -> None:
        interpreter, stdout = self.make_interpreter()
        interpreter.run(
            "fasal A:\n"
            "    shaqo __init__(self):\n"
            "        self.x = 1\n"
            "daabac(A().x)\n"
        )
        interpreter.run(
            "isku_day:\n"
            "    daabac(A)\n"
            "haddii_qalad_dhaco NameError:\n"
            "    daabac(\"class cleared\")\n"
        )
        self.assertEqual(stdout.getvalue(), "1\nclass cleared\n")

    def test_check_does_not_execute_classes_exceptions_or_imports(self) -> None:
        interpreter, stdout = self.make_interpreter()
        # A valid, executable program proves check() only performs static
        # analysis: nothing is printed and no module file is opened.
        source = (
            "fasal A:\n"
            "    shaqo m(self):\n"
            "        daabac(\"NEVER\")\n"
            "isku_day:\n"
            "    tuur_qalad ValueError(\"NEVER\")\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    soo_geli never_loaded\n"
            "A().m()\n"
        )
        interpreter.check(source, filename="check03.ak")
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("class A:", interpreter.translated_source)
        self.assertIn("import never_loaded", interpreter.translated_source)

    def test_cli_new_examples_exact_output(self) -> None:
        expected = {
            "classes.ak": (
                "Amina: $100\n"
                "Hodan: $50\n"
                "Bangi dhigo: 125\n"
                "Bangi qaado: 85\n"
                "Tirada bangiyada: 2\n"
                "Milkiilaha b1: Amina\n"
                "Khalad: lacag ku filan ma jirto\n"
            ),
            "inheritance.ak": (
                "Xayawaan waa xayawaan\n"
                "Mimi waa bisad - cod: miyaw\n"
                "Laacib waa ey daacad ah\n"
                "Bisad nooc: bisad | Xayawaan nooc: xayawaan\n"
                "b.magac: Mimi\n"
            ),
            "exceptions.ak": (
                "Qaybinta: 5.0\n"
                "Qabtay ZeroDivisionError: eber laguma qaybin karo\n"
                "ugu_dambayn 1 wuu shaqeeyay\n"
                "42\n"
                "Qabtay ValueError\n"
                "ugu_dambayn 2 wuu shaqeeyay\n"
                "Qabtay IndexError ama KeyError\n"
                "ugu_dambayn 3 wuu shaqeeyay\n"
                "Gudaha: waa la qabtay\n"
                "Gudaha: ugu_dambayn\n"
                "Dibadda: waa la qabtay: khalad gudaha ah\n"
                "Barnaamijku wuu dhammaaday\n"
            ),
            "custom_errors.ak": (
                "Haraaga: 70\n"
                "Yar: lacagta aad rabto waa yar tahay | lacagta: 28\n"
                "Waa la qabtay KhaladLacag: lacag ku filan ma jirto | lacagta: 100\n"
                "Dhamaad\n"
            ),
        }
        for name, output in expected.items():
            with self.subTest(example=name):
                result = run_main("run", f"examples/{name}")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, output)
                self.assertEqual(result.stderr, "")

    def test_cli_module_example_runs_and_checks(self) -> None:
        result = run_main("run", "examples/modules/main.ak")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "PI: 3.14159\n"
            "Isku dar 7 + 5: 12\n"
            "Kaladuwan 7 - 5: 2\n"
            "Labanlaab 21: 42\n"
            "Wareeg r=2: 12.56636\n",
        )
        self.assertEqual(result.stderr, "")
        for name in ("examples/modules/main.ak", "examples/modules/xisaab.ak"):
            with self.subTest(file=name):
                check = run_main("check", name)
                self.assertEqual(check.returncode, 0, check.stderr)
                self.assertEqual(check.stdout, f"Waa sax: {name}\n")

    def test_cli_check_and_translate_cover_new_keywords(self) -> None:
        path = self.write_ak(
            "new.ak",
            "fasal A:\n"
            "    shaqo m(self):\n"
            "        soo_celi 1\n"
            "isku_day:\n"
            "    tuur_qalad ValueError(\"x\")\n"
            "haddii_qalad_dhaco ValueError:\n"
            "    daabac(A().m())\n"
            "ugu_dambayn:\n"
            "    daabac(\"fin\")\n",
        )
        check = run_main("check", str(path))
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("Waa sax", check.stdout)
        translated = run_main("translate", str(path))
        self.assertEqual(translated.returncode, 0, translated.stderr)
        self.assertIn("class A:", translated.stdout)
        self.assertIn("raise ValueError(", translated.stdout)
        self.assertIn("finally:", translated.stdout)

    def test_cli_module_root_option_approves_project_directory(self) -> None:
        self.write_ak("rootonly.ak", "VALUE = 7\n")
        self.write_ak("sub/main.ak", "soo_geli rootonly\ndaabac(rootonly.VALUE)\n")
        # Without --module-root, the CLI approves only sub/, so rootonly.ak is
        # outside the approved directory.
        failed = run_main("run", "sub/main.ak", cwd=self.tempdir)
        self.assertEqual(failed.returncode, 1)
        self.assertEqual(failed.stdout, "")
        self.assertIn("Module-ka 'rootonly' lama helin", failed.stderr)
        self.assertIn("(ModuleNotFoundError)", failed.stderr)
        self.assertNotIn("Traceback", failed.stderr)
        # With an explicit project root, the import is allowed.
        ok = run_main(
            "run", "sub/main.ak", "--module-root", ".", cwd=self.tempdir
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(ok.stdout, "7\n")
        self.assertEqual(ok.stderr, "")

    def test_cli_uncaught_custom_exception_exits_1_with_traceback(self) -> None:
        path = self.write_ak(
            "custom_error.ak",
            "fasal KhaladGaar(Exception):\n"
            "    pass\n"
            "shaqo f():\n"
            "    tuur_qalad KhaladGaar(\"boom\")\n"
            "f()\n",
        )
        result = run_main("run", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Khalad: boom (KhaladGaar)", result.stderr)
        self.assertIn(f'File "{path}", line 5, in <module>', result.stderr)
        self.assertIn(f'File "{path}", line 4, in f', result.stderr)
        self.assertIn("tuur_qalad KhaladGaar", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)


if __name__ == "__main__":
    unittest.main()
