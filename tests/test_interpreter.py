"""Tests for the AkuuPy AST interpreter, scopes, limits, and error messages."""

from __future__ import annotations

import io
import unittest

from akuupy import ExecutionLimits, Interpreter, run
from akuupy._analysis import SourceMap
from akuupy.errors import (
    AkuuRuntimeError,
    AkuuSyntaxError,
    ExecutionLimitError,
    SecurityError,
    TranslationError,
    UnsupportedFeatureError,
)
from akuupy.translator import translate_with_details


def execute(
    source: str,
    *,
    stdin_text: str = "",
    limits: ExecutionLimits | None = None,
    filename: str = "<test>",
) -> str:
    stdout = io.StringIO()
    Interpreter(
        stdin=io.StringIO(stdin_text), stdout=stdout, limits=limits
    ).run(source, filename=filename)
    return stdout.getvalue()


class InterpreterTestCase(unittest.TestCase):
    def run_ak(
        self,
        source: str,
        *,
        stdin_text: str = "",
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
    ) -> str:
        return execute(
            source, stdin_text=stdin_text, limits=limits, filename=filename
        )

    def assert_ak_error(
        self,
        source: str,
        error_type: type[Exception] = AkuuRuntimeError,
        *,
        python_type: str | None = None,
        contains: tuple[str, ...] = (),
        stdin_text: str = "",
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
    ):
        with self.assertRaises(error_type) as caught:
            execute(
                source,
                stdin_text=stdin_text,
                limits=limits,
                filename=filename,
            )
        error = caught.exception
        text = error.format()
        if python_type is not None:
            self.assertEqual(getattr(error, "python_type", None), python_type, text)
        for part in contains:
            self.assertIn(part, text)
        return error


class InterpreterLanguageTests(InterpreterTestCase):
    def test_readme_example(self) -> None:
        source = (
            'magac = "Akuu"\n'
            "\n"
            'haddii magac == "Akuu":\n'
            '    daabac("Soo dhawoow!")\n'
            "haddii_kale:\n"
            '    daabac("Lama aqoonsan")\n'
        )
        self.assertEqual(self.run_ak(source), "Soo dhawoow!\n")

    def test_print_input_and_keyword_arguments(self) -> None:
        source = (
            'magac = geli("Magacaaga: ")\n'
            'daabac("Salaan,", magac, sep=" ", end="!\\n")\n'
            'daabac("A", "B", sep="-")\n'
        )
        self.assertEqual(
            self.run_ak(source, stdin_text="Ayaan\n"),
            "Magacaaga: Salaan, Ayaan!\nA-B\n",
        )

    def test_english_only_python_subset_runs(self) -> None:
        source = (
            "def greet(name):\n"
            '    return f"Hello, {name}!"\n'
            "\n"
            "if True and not False:\n"
            '    print(greet("Python"))\n'
        )
        self.assertEqual(self.run_ak(source), "Hello, Python!\n")

    def test_mixed_somali_and_english_keywords(self) -> None:
        source = (
            "def salaam(magac, x=Run):\n"
            "    if magac iyo x:\n"
            '        daabac("Salaan, " + magac)\n'
            "        return Been\n"
            "    soo_celi Run\n"
            "\n"
            'salaam("Akuu")\n'
        )
        self.assertEqual(self.run_ak(source), "Salaan, Akuu\n")

    def test_somali_boolean_keywords_and_operators(self) -> None:
        source = "daabac(Run iyo Been, Run ama Been, ma Been, Run iyo ma Been)\n"
        self.assertEqual(self.run_ak(source), "False True True True\n")

    def test_arithmetic_precedence_and_bitwise_operators(self) -> None:
        source = (
            "daabac(2 + 3 * 4, 2 ** 3 ** 2, 7 // 2, -7 // 2, 7 % 3, 10 / 4)\n"
            "daabac(1 << 3, 32 >> 2, 15 & 6, 8 | 3, 10 ^ 3)\n"
        )
        self.assertEqual(self.run_ak(source), "14 512 3 -4 1 2.5\n8 8 6 11 9\n")

    def test_chained_comparisons_membership_and_identity(self) -> None:
        source = (
            'daabac(1 < 2 < 3, 3 in [1, 2, 3], "a" in "cat")\n'
            'daabac(1 is not None, "x" not in "abc", 2 == 2 != 3)\n'
        )
        self.assertEqual(self.run_ak(source), "True True True\nTrue True True\n")

    def test_conditional_branches(self) -> None:
        for score, expected in ((95, "A+"), (82, "A"), (61, "B"), (10, "F")):
            with self.subTest(score=score):
                source = (
                    f"dhibco = {score}\n"
                    "haddii dhibco >= 90:\n"
                    '    daabac("A+")\n'
                    "haddii_kale_haddii dhibco >= 80:\n"
                    '    daabac("A")\n'
                    "haddii_kale_haddii dhibco >= 60 iyo ma (dhibco < 0):\n"
                    '    daabac("B")\n'
                    "haddii_kale:\n"
                    '    daabac("F")\n'
                )
                self.assertEqual(self.run_ak(source), expected + "\n")

    def test_ternary_short_circuit_and_truthiness(self) -> None:
        source = (
            "x = 1 if Run else 2\n"
            "y = 0 ama 5\n"
            "z = 3 iyo 0\n"
            'daabac(x, y, z, bool([]), bool([0]))\n'
        )
        self.assertEqual(self.run_ak(source), "1 5 0 False True\n")

    def test_while_loop_break_continue_and_else(self) -> None:
        source = (
            "x = 0\n"
            "wadar = 0\n"
            "inta x < 5:\n"
            "    x += 1\n"
            "    haddii x == 2:\n"
            "        continue\n"
            "    haddii x == 5:\n"
            "        break\n"
            "    wadar += x\n"
            "haddii_kale:\n"
            '    daabac("wareegga else waa la dhaafay")\n'
            'daabac("wadar:", wadar)\n'
            "\n"
            "n = 0\n"
            "inta n < 2:\n"
            "    n += 1\n"
            "haddii_kale:\n"
            '    daabac("else waa la fuliyay")\n'
        )
        self.assertEqual(
            self.run_ak(source), "wadar: 8\nelse waa la fuliyay\n"
        )

    def test_for_loop_else_nested_loops_and_unpacking_target(self) -> None:
        source = (
            "ku_celi x gudaha range(3):\n"
            "    daabac(x)\n"
            "haddii_kale:\n"
            '    daabac("dhammaad")\n'
            "\n"
            "ku_celi x gudaha range(5):\n"
            "    haddii x == 2:\n"
            "        break\n"
            "haddii_kale:\n"
            '    daabac("lama fulin")\n'
            "\n"
            "ku_celi a, b gudaha [(1, 2), (3, 4)]:\n"
            "    ku_celi i gudaha range(2):\n"
            "        haddii i == 0:\n"
            "            break\n"
            '        daabac("lama arkin")\n'
            "    daabac(a + b)\n"
        )
        self.assertEqual(self.run_ak(source), "0\n1\n2\ndhammaad\n3\n7\n")

    def test_functions_defaults_varargs_kwonly_and_kwargs(self) -> None:
        source = (
            "shaqo f(a, /, b=2, *args, c, d=4, **kw):\n"
            "    soo_celi (a, b, args, c, d, kw)\n"
            "\n"
            "daabac(f(1, 3, 5, 6, c=7, x=8))\n"
            "daabac(f(1, c=9))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "(1, 3, (5, 6), 7, 4, {'x': 8})\n"
            "(1, 2, (), 9, 4, {})\n",
        )

    def test_starred_call_and_dict_unpacking(self) -> None:
        source = (
            "shaqo f(a, b, c, d=0):\n"
            "    soo_celi a + b + c + d\n"
            "args = [1, 2]\n"
            "kwargs = {'c': 3, 'd': 4}\n"
            "daabac(f(*args, **kwargs))\n"
            "daabac([0, *args, 3], (0, *args), {*args, 2})\n"
            "daabac({**{'a': 1}, 'b': 2})\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "10\n[0, 1, 2, 3] (0, 1, 2) {1, 2}\n{'a': 1, 'b': 2}\n",
        )

    def test_defaults_are_evaluated_at_definition_time(self) -> None:
        source = (
            "x = 10\n"
            "shaqo f(a=x):\n"
            "    soo_celi a\n"
            "x = 20\n"
            "daabac(f())\n"
        )
        self.assertEqual(self.run_ak(source), "10\n")

    def test_closure_nonlocal_and_global(self) -> None:
        source = (
            'x = "global"\n'
            'g = "bilow"\n'
            "shaqo dibadda():\n"
            "    x = 0\n"
            "    shaqo kordhi():\n"
            "        nonlocal x\n"
            "        global g\n"
            "        x += 1\n"
            '        g = "la beddelay"\n'
            "        soo_celi x\n"
            "    kordhi()\n"
            "    kordhi()\n"
            "    soo_celi x\n"
            "daabac(dibadda(), g, x)\n"
        )
        self.assertEqual(self.run_ak(source), "2 la beddelay global\n")

    def test_multiple_closures_keep_separate_state(self) -> None:
        source = (
            "shaqo tirin():\n"
            "    x = 0\n"
            "    shaqo kordhi():\n"
            "        nonlocal x\n"
            "        x += 1\n"
            "        soo_celi x\n"
            "    soo_celi kordhi\n"
            "t1 = tirin()\n"
            "t2 = tirin()\n"
            "daabac(t1(), t1(), t2(), t1())\n"
        )
        self.assertEqual(self.run_ak(source), "1 2 1 3\n")

    def test_recursion(self) -> None:
        source = (
            "shaqo taro(n):\n"
            "    haddii n <= 1:\n"
            "        soo_celi 1\n"
            "    soo_celi n * taro(n - 1)\n"
            "\n"
            "shaqo fib(n):\n"
            "    haddii n < 2:\n"
            "        soo_celi n\n"
            "    soo_celi fib(n - 1) + fib(n - 2)\n"
            "\n"
            "daabac(taro(5), fib(10))\n"
        )
        self.assertEqual(self.run_ak(source), "120 55\n")

    def test_assignment_unpacking_augassign_and_delete(self) -> None:
        source = (
            "a = b = 3\n"
            "a, b = b, a + 1\n"
            "first, *middle, last = [1, 2, 3, 4, 5]\n"
            'head, *tail = "abc"\n'
            "data = [1, 2, 3, 4]\n"
            "data[1:3] = [20, 30, 40]\n"
            "del data[0]\n"
            'd = {"n": 1}\n'
            'd["n"] += 4\n'
            "nums = [1, 2]\n"
            "i = 0\n"
            "nums[i] *= 3\n"
            "i += 1\n"
            "nums[i] -= 1\n"
            "daabac(a, b, first, middle, last, head, tail)\n"
            "daabac(data, d, nums)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "3 4 1 [2, 3, 4] 5 a ['b', 'c']\n"
            "[20, 30, 40, 4] {'n': 5} [3, 1]\n",
        )

    def test_collections_methods_and_slicing(self) -> None:
        source = (
            "nums = [3, 1, 2]\n"
            "nums.append(4)\n"
            "nums.insert(0, 0)\n"
            "last = nums.pop()\n"
            "nums.remove(2)\n"
            "nums.reverse()\n"
            'd = {"a": 1, "b": 2}\n'
            'd["c"] = 3\n'
            "keys = sorted(d.keys())\n"
            "vals = list(d.values())\n"
            "items = sorted(d.items())\n"
            "s = {1, 2, 2, 3}\n"
            "s.add(4)\n"
            "s.discard(1)\n"
            "t = (1, 2, 3)\n"
            'daabac(nums, last, d.get("z", 9), keys, vals, items)\n'
            "daabac(sorted(s), t[0], t[-1], t[1:], nums[::-1])\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[1, 3, 0] 4 9 ['a', 'b', 'c'] [1, 2, 3] "
            "[('a', 1), ('b', 2), ('c', 3)]\n"
            "[2, 3, 4] 1 3 (2, 3) [0, 3, 1]\n",
        )

    def test_string_methods_and_join_guards(self) -> None:
        source = (
            'qoraal = "  Hello World  "\n'
            'daabac(qoraal.strip().lower().replace("world", "AkuuPy"))\n'
            'daabac("-".join(["a", "b", "c"]), "abc".startswith("a"))\n'
            'daabac("a,b,c".split(","), "abc".upper(), "x".center(5, "*"))\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "hello AkuuPy\na-b-c True\n['a', 'b', 'c'] ABC **x**\n",
        )

    def test_dict_and_set_iterable_methods(self) -> None:
        source = (
            'd = {"a": 1}\n'
            'd.update({"b": 2}, c=3)\n'
            "daabac(sorted(d.items()), d.get(\"b\"), d.pop(\"c\"))\n"
            "s = {1, 2}\n"
            "s.update([3, 4])\n"
            "daabac(sorted(s.union({5, 6})), sorted(s.difference({1})))\n"
            "daabac(sorted(s.intersection({2, 9})), sorted(s.symmetric_difference({1, 9})))\n"
            "daabac(s.isdisjoint({9}), s.issubset(range(1, 6)))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[('a', 1), ('b', 2), ('c', 3)] 2 3\n"
            "[1, 2, 3, 4, 5, 6] [2, 3, 4]\n"
            "[2] [2, 3, 4, 9]\n"
            "True True\n",
        )

    def test_fstrings_conversions_and_format_specs(self) -> None:
        source = (
            'magac = "Akuu"\n'
            "x = 7\n"
            'daabac(f"{magac.upper()}: {x:04d} {x!r} {x:>4} {{ok}}")\n'
            'daabac(f"{magac=} {x + 1}")\n'
        )
        self.assertEqual(
            self.run_ak(source), "AKUU: 0007 7    7 {ok}\nmagac='Akuu' 8\n"
        )

    def test_builtin_whitelist_behaviour(self) -> None:
        source = (
            'daabac(len("abc"), abs(-3), round(3.14159, 2), ord("A"), chr(65))\n'
            'daabac(int("42"), float("2.5"), str(12), bool(0), bool("x"))\n'
            "daabac(list(range(1, 5)), tuple([1, 2]), set([1, 2, 2]), dict(a=1))\n"
            "daabac(sum([1, 2, 3]), min(3, 1, 2), max([3, 1, 2]))\n"
            'daabac(sorted([3, 1, 2]), sorted(["aa", "b", "ccc"], key=len, reverse=Run))\n'
            "daabac(sum(range(5), start=10), min([], default=99), max([], default=-1))\n"
            "daabac(any([0, 1]), all([1, 2]), any([]), all([]))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "3 3 3.14 65 A\n"
            "42 2.5 12 False True\n"
            "[1, 2, 3, 4] (1, 2) {1, 2} {'a': 1}\n"
            "6 1 3\n"
            "[1, 2, 3] ['ccc', 'aa', 'b']\n"
            "20 99 -1\n"
            "True True False True\n",
        )

    def test_percent_formatting_supports_width_precision_and_mappings(self) -> None:
        source = (
            'daabac("%s: %04d %-5s %%" % ("Akuu", 7, "ok"))\n'
            'daabac("%(magac)s waa %(da)0.1f" % {"magac": "AkuuPy", "da": 1.25})\n'
            'daabac("%*d" % (5, 42), "%.2f" % 3.14159)\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "Akuu: 0007 ok    %\nAkuuPy waa 1.2\n   42 3.14\n",
        )

    def test_enumerate_zip_reversed_and_keyword_key_functions(self) -> None:
        source = (
            'daabac(list(enumerate(["a", "b"], start=1)))\n'
            "daabac(list(zip([1, 2], [3, 4])))\n"
            "daabac(list(reversed([1, 2, 3])))\n"
            "shaqo labanlaab(x):\n"
            "    soo_celi x * 2\n"
            "daabac(sorted([3, 1, 2], key=labanlaab))\n"
            "daabac(min([3, 1, 2], key=labanlaab), max([3, 1, 2], key=labanlaab))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[(1, 'a'), (2, 'b')]\n[(1, 3), (2, 4)]\n[3, 2, 1]\n"
            "[1, 2, 3]\n1 3\n",
        )

    def test_assert_pass_and_argument_errors(self) -> None:
        source = (
            "x = 5\n"
            "assert x == 5\n"
            'assert x > 0, "x waa inuu toganaadaa"\n'
            "pass\n"
            'daabac("ok")\n'
        )
        self.assertEqual(self.run_ak(source), "ok\n")

        self.assert_ak_error(
            'assert 1 == 2, "waa khalad"\n',
            python_type="AssertionError",
            contains=("waa khalad",),
        )

    def test_print_file_objects_are_not_supported(self) -> None:
        self.assert_ak_error(
            'daabac("x", file=None)\n',
            python_type="TypeError",
            contains=("ma aqbalo doodda keyword", "file"),
        )

    def test_interpreter_exposes_translated_source_and_steps(self) -> None:
        stdout = io.StringIO()
        interpreter = Interpreter(stdin=io.StringIO(""), stdout=stdout)
        interpreter.run("x = 1\ndaabac(x)\n", filename="first.ak")
        self.assertEqual(interpreter.translated_source, "x = 1\nprint(x)\n")
        self.assertGreater(interpreter.steps, 0)

    def test_interpreter_reuse_does_not_leak_globals(self) -> None:
        stdout = io.StringIO()
        interpreter = Interpreter(stdin=io.StringIO(""), stdout=stdout)
        interpreter.run("x = 1\n", filename="first.ak")
        first_steps = interpreter.steps
        with self.assertRaises(AkuuRuntimeError) as caught:
            interpreter.run("daabac(x)\n", filename="second.ak")
        self.assertEqual(caught.exception.python_type, "NameError")
        self.assertLessEqual(interpreter.steps, first_steps + 10)

    def test_module_level_run_helper(self) -> None:
        stdout = io.StringIO()
        run('daabac("Akuu")\n', stdout=stdout)
        self.assertEqual(stdout.getvalue(), "Akuu\n")

class InterpreterErrorTests(InterpreterTestCase):
    def test_name_error_has_somali_message_and_location(self) -> None:
        self.assert_ak_error(
            "daabac(magac_aan_jirin)\n",
            python_type="NameError",
            contains=(
                "Magac 'magac_aan_jirin' lama aqoonsan.",
                'File "<test>", line 1, in <module>',
                "daabac(magac_aan_jirin)",
            ),
        )

    def test_zero_division_has_somali_message_and_stack(self) -> None:
        source = (
            "shaqo gud_shaqo():\n"
            "    soo_celi 1 / 0\n"
            "\n"
            "shaqo dibadda():\n"
            "    soo_celi gud_shaqo()\n"
            "\n"
            "dibadda()\n"
        )
        error = self.assert_ak_error(
            source,
            python_type="ZeroDivisionError",
            contains=(
                "Qaybinta eber (0) lama sameyn karo.",
                'line 7, in <module>',
                'line 5, in dibadda',
                'line 2, in gud_shaqo',
            ),
            filename="demo.ak",
        )
        self.assertEqual(len(error.frames), 3)
        self.assertIn('File "demo.ak", line 2, in gud_shaqo', error.format())

    def test_type_index_key_value_errors_are_wrapped(self) -> None:
        cases = [
            ('daabac(1 + "a")\n', "TypeError", "Nooca xogta khaldan"),
            ("daabac([1][5])\n", "IndexError", "Tilmaamuhu wuu ka baxsan yahay xadka"),
            ('daabac({"a": 1}["b"])\n', "KeyError", "Furaha 'b' lagama helin"),
            ('daabac(int("ma aha tiro"))\n', "ValueError", "Qiimaha la bixiyay khaldan"),
            ("x = 5\nx()\n", "TypeError", "lama wici karo"),
        ]
        for source, python_type, message in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source, python_type=python_type, contains=(message,)
                )

    def test_input_eof_is_reported_in_somali(self) -> None:
        self.assert_ak_error(
            "geli()\n",
            python_type="EOFError",
            contains=("Input-ka wuu dhammaaday",),
            stdin_text="",
        )

    def test_function_argument_errors(self) -> None:
        cases = [
            ("shaqo f(a):\n    pass\nf()\n", "waxaa ka maqan dood boos ah"),
            ("shaqo f(a):\n    pass\nf(1, 2)\n", "ugu badnaan 1 dood oo boos ah"),
            ("shaqo f(a):\n    pass\nf(b=1)\n", "ma aqbalo doodda keyword ah 'b'"),
            ("shaqo f(a):\n    pass\nf(1, a=2)\n", "waxaa loo helay qiime laba jeer"),
            ("shaqo f(a):\n    pass\nf(a=1, a=2)\n", "waxaa la bixiyay laba jeer"),
            ("shaqo f(*, a):\n    pass\nf()\n", "waxaa ka maqan dood keyword-only ah: a"),
            ("shaqo f(a, /):\n    pass\nf(a=1)\n", "ma aqbalo doodda keyword ah 'a'"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source, python_type="TypeError", contains=(message,)
                )

    def test_syntax_error_points_to_original_somali_source(self) -> None:
        error = self.assert_ak_error(
            'haddii Run\n    daabac("x")\n',
            AkuuSyntaxError,
            contains=(
                "Qaab-dhismeed khaldan",
                "expected ':'",
                'File "<test>", line 1',
                "    haddii Run",
            ),
        )
        self.assertEqual(error.lineno, 1)
        self.assertEqual(error.source_line, "haddii Run")
        self.assertIsNotNone(error.column)
        self.assertIn("^", error.format())

    def test_source_map_maps_columns_after_long_and_short_keywords(self) -> None:
        short = translate_with_details('daabac("a" 1)\n')
        short_map = SourceMap(short)
        # "daabac" (6 chars) becomes "print" (5 chars), so translated col 6
        # (the opening quote) is original col 7.
        self.assertEqual(short_map.map_column(1, 6), 7)

        long = translate_with_details("haddii_kale_haddii Run iyo Been\n")
        long_map = SourceMap(long)
        # "haddii_kale_haddii" (18 chars) -> "elif" (4), "Run" -> "True" (+1),
        # "iyo" -> "and" (same), and "Been" -> "False" (+1).
        self.assertEqual(long_map.map_column(1, 0), 0)
        self.assertEqual(long_map.map_column(1, 4), 18)  # space after elif
        self.assertEqual(long_map.map_column(1, 5), 19)  # start of True/Run
        self.assertEqual(long_map.map_column(1, 9), 22)  # space after True/Run
        self.assertEqual(long_map.map_column(1, 13), 26)  # space after and/iyo
        self.assertEqual(long_map.map_column(1, 14), 27)  # start of False/Been

    def test_unsupported_python_features_are_rejected_statically(self) -> None:
        cases = [
            ("from os import path\n", "import"),
            ("f = lambda x: x\n", "lambda"),
            ("x = [i for i in range(3)]\n", "list comprehension"),
            ("x = {i for i in range(3)}\n", "set comprehension"),
            ("x = {i: i for i in range(3)}\n", "dict comprehension"),
            ("x = (i for i in range(3))\n", "generator expression"),
            ("with x:\n    pass\n", "with"),
            ("async def f():\n    pass\n", "async function"),
            ("def f(x: int):\n    pass\n", "type annotations"),
            ("def f() -> int:\n    pass\n", "return type annotations"),
            ("@deco\ndef f():\n    pass\n", "decorators"),
            ("x: int = 1\n", "annotated assignment"),
            ("x = b'abc'\n", "bytes"),
            ("x = 1j\n", "complex"),
            ("x = ...\n", "ellipsis"),
            ("x = a @ b\n", "operator @"),
        ]
        for source, label in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    UnsupportedFeatureError,
                    contains=("Maanta lama taageero", label, 'line 1'),
                )

    def test_private_and_dunder_attributes_are_blocked(self) -> None:
        for expression in ("().__class__", "x.__dict__", '"a".__class__'):
            with self.subTest(expression=expression):
                source = f"x = {{}}\ndaabac({expression})\n"
                error = self.assert_ak_error(
                    source,
                    SecurityError,
                    contains=(
                        "sifooyinka gaarka ah",
                        "SecurityError",
                        'File "<test>", line 2',
                    ),
                )
                self.assertEqual(error.lineno, 2)
                self.assertIn("^", error.format())

    def test_attribute_assignment_and_deletion_are_rejected(self) -> None:
        self.assert_ak_error(
            "x = 1\nx.real = 2\n",
            UnsupportedFeatureError,
            contains=("attribute assignment/deletion", 'line 2'),
        )
        self.assert_ak_error(
            "x = 1\ndel x.real\n",
            UnsupportedFeatureError,
            contains=("attribute assignment/deletion", 'line 2'),
        )

    def test_eval_exec_and_other_host_capabilities_are_unavailable(self) -> None:
        calls = {
            "eval": 'eval("1+1")',
            "exec": 'exec("x=1")',
            "compile": 'compile("1", "x", "eval")',
            "open": 'open("README.md")',
            "__import__": '__import__("os")',
            "getattr": 'getattr(1, "real")',
            "globals": "globals()",
            "locals": "locals()",
            "type": "type(1)",
            "object": "object()",
        }
        for name, call in calls.items():
            with self.subTest(name=name):
                self.assert_ak_error(
                    f"daabac({call})\n",
                    python_type="NameError",
                    contains=(f"Magac '{name}' lama aqoonsan.",),
                )

    def test_string_format_attribute_is_not_exposed(self) -> None:
        self.assert_ak_error(
            'daabac("{0.__class__}".format(1))\n',
            python_type="AttributeError",
            contains=("Sifada 'format' lagama helin",),
        )
        self.assert_ak_error(
            'daabac("{x}".format_map({"x": 1}))\n',
            python_type="AttributeError",
            contains=("Sifada 'format_map' lagama helin",),
        )

    def test_top_level_control_flow_and_target_shape_errors(self) -> None:
        cases = [
            ("break\n", "'break' waa inuu ku jiraa wareeg"),
            ("continue\n", "'continue' waa inuu ku jiraa wareeg"),
            ("return 1\n", "'return' waa inuu ku jiraa shaqo"),
            ("nonlocal x\n", "'nonlocal' waa inuu ku jiraa shaqo"),
            ("a, *b, *c = [1, 2, 3]\n", "Hal xiddig (*) oo keliya"),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source, AkuuSyntaxError, contains=(message, 'line 1')
                )


class InterpreterScopeTests(InterpreterTestCase):
    def test_unbound_local_variable(self) -> None:
        source = (
            "x = 10\n"
            "shaqo f():\n"
            "    daabac(x)\n"
            "    x = 1\n"
            "f()\n"
        )
        self.assert_ak_error(
            source,
            python_type="UnboundLocalError",
            contains=(
                "Doorsoomaha maxalliga ah 'x'",
                'line 5, in <module>',
                'line 3, in f',
            ),
        )

    def test_unbound_free_variable_does_not_fall_back_to_global(self) -> None:
        source = (
            "x = 99\n"
            "shaqo dibadda():\n"
            "    shaqo gud_shaqo():\n"
            "        soo_celi x\n"
            "    daabac(gud_shaqo())\n"
            "    x = 1\n"
            "dibadda()\n"
        )
        self.assert_ak_error(
            source,
            python_type="NameError",
            contains=(
                "Doorsoomaha xiran (free variable) 'x' wali lama xidhin.",
                'in gud_shaqo',
            ),
        )

    def test_nonlocal_binds_nearest_enclosing_scope(self) -> None:
        source = (
            "shaqo dibadda():\n"
            "    x = 1\n"
            "    shaqo dhexe():\n"
            "        nonlocal x\n"
            "        x = 2\n"
            "        shaqo gud_shaqo():\n"
            "            nonlocal x\n"
            "            x += 10\n"
            "        gud_shaqo()\n"
            "    dhexe()\n"
            "    soo_celi x\n"
            "daabac(dibadda())\n"
        )
        self.assertEqual(self.run_ak(source), "12\n")

    def test_scope_declaration_errors(self) -> None:
        cases = [
            (
                "shaqo f(a, a):\n    pass\n",
                "Doodda 'a' laba jeer ayaa lagu qeexay",
            ),
            (
                "shaqo f(*a, **a):\n    pass\n",
                "Doodda 'a' laba jeer ayaa lagu qeexay",
            ),
            (
                "shaqo f(x):\n    global x\n",
                "Doodda 'x' laguma wada isticmaali karo 'global'",
            ),
            (
                "shaqo f(x):\n    nonlocal x\n",
                "Doodda 'x' laguma wada isticmaali karo 'nonlocal'",
            ),
            (
                "shaqo f():\n    global x\n    nonlocal x\n",
                "laguma wada isticmaali karo 'global' iyo 'nonlocal'",
            ),
            (
                "shaqo f():\n    nonlocal x\n",
                "'nonlocal x' waa inuu jiraa doorsoome maxalli ah",
            ),
            (
                "shaqo dibadda():\n    shaqo gud_shaqo():\n        nonlocal x\n",
                "'nonlocal x' waa inuu jiraa doorsoome maxalli ah",
            ),
        ]
        for source, message in cases:
            with self.subTest(source=source):
                self.assert_ak_error(source, AkuuSyntaxError, contains=(message,))

    def test_deleting_unbound_local_is_an_error(self) -> None:
        source = "shaqo f():\n    del x\nf()\n"
        self.assert_ak_error(
            source,
            python_type="UnboundLocalError",
            contains=("lama tirtiri karo", "'x'"),
        )


class InterpreterLimitTests(InterpreterTestCase):
    def test_execution_limits_validation(self) -> None:
        for kwargs in (
            {"max_steps": 0},
            {"max_steps": -5},
            {"max_steps": True},
            {"max_recursion_depth": 0},
            {"max_sequence_length": 0},
            {"max_integer_bits": -1},
            {"max_power_exponent": 0},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    ExecutionLimits(**kwargs)

    def test_infinite_loop_is_stopped_by_step_limit(self) -> None:
        limits = ExecutionLimits(max_steps=150)
        error = self.assert_ak_error(
            "x = 0\ninta Run:\n    x += 1\n",
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=(
                "Xadka tallaabooyinka fulinta (150) ayaa la gaaray.",
                "line 3, in <module>",
            ),
            limits=limits,
        )
        self.assertEqual(error.frames[0].name, "<module>")

    def test_recursion_limit_and_traceback_truncation(self) -> None:
        limits = ExecutionLimits(max_recursion_depth=20)
        source = "shaqo taro(n):\n    soo_celi taro(n + 1)\ntaro(0)\n"
        error = self.assert_ak_error(
            source,
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=(
                "Xadka recursion-ka (20) ayaa la gaaray.",
                "frames oo dhexe ayaa la dhaafay",
                'line 3, in <module>',
                'in taro',
            ),
            limits=limits,
        )
        self.assertEqual(len(error.frames), 20)
        self.assertLess(error.format().count('File "<test>"'), 15)

    def test_power_exponent_and_integer_bit_limits(self) -> None:
        exponent_limits = ExecutionLimits(max_power_exponent=5)
        self.assert_ak_error(
            "x = 2 ** 6\n",
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=("Xadka exponent-ka power-ka (5)",),
            limits=exponent_limits,
        )

        bit_limits = ExecutionLimits(max_power_exponent=100, max_integer_bits=64)
        self.assert_ak_error(
            "x = 2 ** 70\n",
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=("Xadka cabbirka tirooyinka (64 bits)",),
            limits=bit_limits,
        )
        self.assert_ak_error(
            "x = 15 << 1000\n",
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=("Xadka cabbirka tirooyinka (64 bits)",),
            limits=bit_limits,
        )
        self.assert_ak_error(
            "x = 2\ny = 1\nku_celi i gudaha range(70):\n    y *= 2\n",
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=("Xadka cabbirka tirooyinka (64 bits)",),
            limits=bit_limits,
        )

    def test_default_power_limit_stops_huge_exponent(self) -> None:
        self.assert_ak_error(
            "x = 10 ** 1000000\n",
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=("Xadka exponent-ka power-ka (10000)",),
        )

    def test_sequence_length_limits(self) -> None:
        limits = ExecutionLimits(
            max_sequence_length=20, max_steps=5000, max_integer_bits=64
        )
        cases = [
            '"a" * 21\n',
            "[0] * 21\n",
            "(1,) * 21\n",
            "list(range(1000))\n",
            "x = []\nx.extend(range(1000000))\n",
            "s = set()\ns.update(range(1000000))\n",
            'f"{1:>21}"\n',
            '"a".center(21)\n',
            '"a".zfill(21)\n',
            '"a".replace("a", "bbbbbbbbbbbbbbbbbbbbb")\n',
            "x = [*range(1000)]\n",
            "x = []\ninta len(x) < 25:\n    x.append(1)\n",
            "x = [0]\ninta len(x) < 25:\n    x.insert(0, 1)\n",
            "x = set()\ninta len(x) < 25:\n    x.add(len(x))\n",
            "x = {}\nku_celi i gudaha range(25):\n    x[i] = i\n",
            "x = [0] * 3\nx[0:0] = range(1000)\n",
            "x = [0] * 3\nx[0:0] += [0] * 20\n",
            '"%25d" % 1\n',
            '"%.25f" % 1.5\n',
            '"%*d" % (1000, 1)\n',
            '"%*d" % (-1000, 1)\n',
        ]
        for source in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    python_type="ExecutionLimitError",
                    contains=("Xadka dhererka xogta (20)",),
                    limits=limits,
                )

    def test_updates_at_limit_that_do_not_grow_are_allowed(self) -> None:
        limits = ExecutionLimits(
            max_steps=500,
            max_sequence_length=3,
            max_integer_bits=64,
            max_power_exponent=10,
        )
        source = (
            "nums = [1, 2, 3]\n"
            "nums[1] = 20\n"
            "d = {'a': 1, 'b': 2, 'c': 3}\n"
            "d['a'] = 10\n"
            "d.setdefault('a', 99)\n"
            "s = {1, 2, 3}\n"
            "s.add(1)\n"
            "x = [1, 2, 3]\n"
            "x[0:3] = (7, 8, 9)\n"
            "daabac(nums, d['a'], len(d), len(s), x)\n"
        )
        self.assertEqual(
            self.run_ak(source, limits=limits), "[1, 20, 3] 10 3 3 [7, 8, 9]\n"
        )

    def test_limits_allow_programs_within_bounds(self) -> None:
        limits = ExecutionLimits(
            max_steps=500,
            max_recursion_depth=20,
            max_sequence_length=30,
            max_integer_bits=64,
            max_power_exponent=10,
        )
        source = (
            "shaqo taro(n):\n"
            "    haddii n <= 1:\n"
            "        soo_celi 1\n"
            "    soo_celi n * taro(n - 1)\n"
            'daabac(taro(5), "a" * 20, len(list(range(20))), 2 ** 10)\n'
        )
        self.assertEqual(self.run_ak(source, limits=limits), "120 " + "a" * 20 + " 20 1024\n")
