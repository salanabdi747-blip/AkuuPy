"""Tests for AkuuPy 0.2.0 features and regressions.

Covers lists (including ``sort()``), dictionaries, tuples, string methods,
functions, the Somali error-message contract, growth guards for the new
operations, and security boundaries.  The original 0.1.0 suites remain in
``test_translator.py``, ``test_interpreter.py``, and ``test_cli.py``.
"""

from __future__ import annotations

import io
import unittest

import akuupy
from akuupy import ExecutionLimits, Interpreter
from akuupy._builtins import BUILTIN_NAMES
from akuupy._runtime import _METHOD_ALLOWLIST, method_allowed
from akuupy.errors import (
    AkuuRuntimeError,
    AkuuSyntaxError,
    ExecutionLimitError,
    SecurityError,
    UnsupportedFeatureError,
)
from akuupy.keywords import AKUUPY_VERSION, TRANSLATION_MAP

SMALL_LIMITS = ExecutionLimits(
    max_steps=100_000,
    max_recursion_depth=50,
    max_sequence_length=20,
    max_integer_bits=64,
    max_power_exponent=10,
)


class V02TestCase(unittest.TestCase):
    def make_interpreter(
        self,
        *,
        stdin_text: str = "",
        limits: ExecutionLimits | None = None,
    ) -> tuple[Interpreter, io.StringIO]:
        stdout = io.StringIO()
        interpreter = Interpreter(
            stdin=io.StringIO(stdin_text), stdout=stdout, limits=limits
        )
        return interpreter, stdout

    def run_ak(
        self,
        source: str,
        *,
        stdin_text: str = "",
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
    ) -> str:
        interpreter, stdout = self.make_interpreter(
            stdin_text=stdin_text, limits=limits
        )
        interpreter.run(source, filename=filename)
        return stdout.getvalue()

    def error_from(
        self,
        source: str,
        error_type: type[Exception] = AkuuRuntimeError,
        *,
        limits: ExecutionLimits | None = None,
        filename: str = "<test>",
    ) -> tuple[Exception, Interpreter, str]:
        interpreter, _ = self.make_interpreter(limits=limits)
        with self.assertRaises(error_type) as caught:
            interpreter.run(source, filename=filename)
        error = caught.exception
        return error, interpreter, error.format()

    def assert_ak_error(
        self,
        source: str,
        error_type: type[Exception] = AkuuRuntimeError,
        *,
        python_type: str | None = None,
        contains: tuple[str, ...] = (),
        limits: ExecutionLimits | None = None,
    ) -> tuple[Exception, Interpreter]:
        error, interpreter, text = self.error_from(
            source, error_type, limits=limits
        )
        if python_type is not None:
            self.assertEqual(getattr(error, "python_type", None), python_type, text)
        for part in contains:
            self.assertIn(part, text)
        return error, interpreter

    def module_value(self, interpreter: Interpreter, name: str):
        assert interpreter.module_env is not None
        return interpreter.module_env.values[name]


# ---------------------------------------------------------------------------
# A. Lists
# ---------------------------------------------------------------------------


class ListFeatureTests(V02TestCase):
    def test_create_index_update_append_and_len(self) -> None:
        source = (
            'ardayda = ["Akuu", "Hodan", "Axmed"]\n'
            'ardayda.append("Maryan")\n'
            "daabac(ardayda)\n"
            "daabac(len(ardayda))\n"
            'daabac(ardayda[0], ardayda[-1])\n'
            'ardayda[1] = "Hodan C"\n'
            "daabac(ardayda[1])\n"
            'daabac(ardayda[99:200], ardayda[-2:])\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "['Akuu', 'Hodan', 'Axmed', 'Maryan']\n"
            "4\n"
            "Akuu Maryan\n"
            "Hodan C\n"
            "[] ['Axmed', 'Maryan']\n",
        )

    def test_append_extend_insert_remove_and_pop(self) -> None:
        source = (
            "x = []\n"
            "append_result = x.append(1)\n"
            "extend_result = x.extend([2, 3])\n"
            "insert_result = x.insert(0, 0)\n"
            'daabac(x, append_result, extend_result, insert_result)\n'
            "x.remove(2)\n"
            "daabac(x)\n"
            "daabac(x.pop(), x.pop(0), x)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[0, 1, 2, 3] None None None\n"
            "[0, 1, 3]\n"
            "3 0 [1]\n",
        )

    def test_reverse_count_index_copy_and_clear(self) -> None:
        source = (
            "x = [1, 2, 2, 3]\n"
            "x.reverse()\n"
            "daabac(x, x.count(2), x.index(2), x.index(2, 2))\n"
            "y = x.copy()\n"
            "x.clear()\n"
            "daabac(x, y)\n"
        )
        self.assertEqual(self.run_ak(source), "[3, 2, 2, 1] 2 1 2\n[] [3, 2, 2, 1]\n")

    def test_sort_default_reverse_and_returns_none(self) -> None:
        source = (
            'x = ["banana", "apple", "cherry"]\n'
            "result = x.sort()\n"
            "daabac(x, result)\n"
            "x.sort(reverse=Run)\n"
            "daabac(x)\n"
            "x.sort(reverse=Been)\n"
            "daabac(x)\n"
            "nums = [3, 1.5, 2, -4]\n"
            "nums.sort()\n"
            "daabac(nums)\n"
            "nums.sort(reverse=Run)\n"
            "daabac(nums)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "['apple', 'banana', 'cherry'] None\n"
            "['cherry', 'banana', 'apple']\n"
            "['apple', 'banana', 'cherry']\n"
            "[-4, 1.5, 2, 3]\n"
            "[3, 2, 1.5, -4]\n",
        )

    def test_sort_key_builtin_and_user_function(self) -> None:
        source = (
            "shaqo dherer(qoraal):\n"
            "    soo_celi len(qoraal)\n"
            "\n"
            'qoraalo = ["bbb", "a", "cc"]\n'
            "qoraalo.sort(key=dherer)\n"
            "daabac(qoraalo)\n"
            "qoraalo.sort(key=len, reverse=Run)\n"
            "daabac(qoraalo)\n"
            "daabac(sorted(qoraalo, key=dherer))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "['a', 'cc', 'bbb']\n"
            "['bbb', 'cc', 'a']\n"
            "['a', 'cc', 'bbb']\n",
        )

    def test_sort_key_accepts_builtin_and_bound_method(self) -> None:
        source = (
            "tirooyin = [10, 2, 1]\n"
            "tirooyin.sort(key=str)\n"
            "daabac(tirooyin)\n"
            'rows = [["b", "c"], ["a"], ["a", "b"]]\n'
            'rows.sort(key=" | ".join)\n'
            "daabac(rows)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[1, 10, 2]\n[['a'], ['a', 'b'], ['b', 'c']]\n",
        )

    def test_sort_key_no_argument_bound_method_fails_atomically(self) -> None:
        source = (
            'rows = [["b", "c"], ["a"], ["a", "b"]]\n'
            'rows.sort(key="x".lower)\n'
        )
        _, interpreter = self.assert_ak_error(
            source,
            python_type="TypeError",
            contains=(
                "Nooca xogta lama jaanqaadayo.",
                "Nooca xogta khaldan",
                "str.lower() takes no arguments",
                "rows.sort(key=\"x\".lower)",
            ),
        )
        self.assertEqual(
            self.module_value(interpreter, "rows"),
            [["b", "c"], ["a"], ["a", "b"]],
        )

    def test_sort_is_stable_for_equal_keys(self) -> None:
        source = (
            "shaqo lambar(x):\n"
            "    soo_celi x[1]\n"
            "\n"
            'x = [("b", 1), ("a", 1), ("c", 0), ("d", 1)]\n'
            "x.sort(key=lambar)\n"
            "daabac(x)\n"
            "x.sort(key=lambar, reverse=Run)\n"
            "daabac(x)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[('c', 0), ('b', 1), ('a', 1), ('d', 1)]\n"
            "[('b', 1), ('a', 1), ('d', 1), ('c', 0)]\n",
        )

    def test_sort_empty_list_and_empty_keyless_list(self) -> None:
        source = (
            "x = []\n"
            "x.sort()\n"
            "x.sort(key=len)\n"
            "x.sort(reverse=Run)\n"
            "daabac(x, len(x))\n"
        )
        self.assertEqual(self.run_ak(source), "[] 0\n")

    def test_sort_returns_early_for_none_and_truthy_reverse(self) -> None:
        source = (
            "x = [2, 1]\n"
            "x.sort(reverse=1)\n"
            "daabac(x)\n"
            "x.sort(reverse=0)\n"
            "daabac(x)\n"
        )
        self.assertEqual(self.run_ak(source), "[2, 1]\n[1, 2]\n")

    def test_sort_argument_errors(self) -> None:
        cases = (
            ("x = [2, 1]\nx.sort(Run)\n", "sort() ma qaato dood boos ah"),
            ("x = [2, 1]\nx.sort(reverse=Run, foo=1)\n", "sort() ma aqbalo doodda keyword ah 'foo'"),
            ("x = [2, 1]\nx.sort(key=5)\n", "sort() key waa inuu noqdaa shaqo la wici karo"),
            ("x = [2, 1]\nx.sort(key='len')\n", "sort() key waa inuu noqdaa shaqo la wici karo"),
        )
        for source, expected in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    python_type="TypeError",
                    contains=(
                        "Tirada arguments-ka sax ma aha." if "key=" not in source else "Nooca xogta lama jaanqaadayo.",
                        expected,
                    ),
                )

    def test_sort_key_arity_error_comes_from_user_function(self) -> None:
        source = (
            "shaqo laba(x, y):\n"
            "    soo_celi x\n"
            "\n"
            "x = [2, 1]\n"
            "x.sort(key=laba)\n"
        )
        _, interpreter = self.assert_ak_error(
            source,
            python_type="TypeError",
            contains=(
                "Tirada arguments-ka sax ma aha.",
                "laba()",
                "waxaa ka maqan dood boos ah: y",
            ),
        )
        self.assertEqual(self.module_value(interpreter, "x"), [2, 1])

    def test_sort_type_error_leaves_list_unchanged(self) -> None:
        source = 'x = [3, "a", 1]\nx.sort()\n'
        _, interpreter = self.assert_ak_error(
            source,
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.", "Nooca xogta khaldan"),
        )
        self.assertEqual(self.module_value(interpreter, "x"), [3, "a", 1])

    def test_sort_key_failure_leaves_list_unchanged(self) -> None:
        source = (
            "shaqo khalad(x):\n"
            "    haddii x == 2:\n"
            "        soo_celi 1 / 0\n"
            "    soo_celi x\n"
            "\n"
            "x = [3, 2, 1]\n"
            "x.sort(key=khalad)\n"
        )
        self.assert_ak_error(
            source,
            python_type="ZeroDivisionError",
            contains=("Qaybinta eber (0) lama sameyn karo.", "in khalad"),
        )

    def test_sort_key_failure_list_mutation_check(self) -> None:
        source = (
            "shaqo khalad(x):\n"
            "    haddii x == 2:\n"
            "        soo_celi 1 / 0\n"
            "    soo_celi x\n"
            "\n"
            "x = [3, 2, 1]\n"
            "x.sort(key=khalad)\n"
        )
        _, interpreter, _ = self.error_from(source)
        self.assertEqual(self.module_value(interpreter, "x"), [3, 2, 1])

    def test_iteration_aliasing_and_mutation(self) -> None:
        source = (
            "x = [3, 1, 2]\n"
            "alias = x\n"
            "copy = x.copy()\n"
            "x.sort()\n"
            "x.append(4)\n"
            "daabac(alias, copy, alias is x, copy is x)\n"
            "wadar = 0\n"
            "ku_celi n gudaha x:\n"
            "    wadar += n\n"
            "daabac(wadar)\n"
            "x.reverse()\n"
            "daabac(alias)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[1, 2, 3, 4] [3, 1, 2] True False\n"
            "10\n"
            "[4, 3, 2, 1]\n",
        )

    def test_empty_list_operations_and_errors(self) -> None:
        self.assertEqual(
            self.run_ak(
                "x = []\n"
                "daabac(len(x), x.count(1), x.copy(), 1 gudaha x)\n"
                "x.reverse()\n"
                "x.sort()\n"
                "daabac(x)\n"
            ),
            "0 0 [] False\n[]\n",
        )
        self.assert_ak_error(
            "x = []\nx.pop()\n",
            python_type="IndexError",
            contains=("Index-ka aad codsatay lama helin.", "pop from empty list"),
        )
        self.assert_ak_error(
            "x = []\nx.remove(1)\n",
            python_type="ValueError",
            contains=("Qiimaha la bixiyay khaldan",),
        )
        self.assert_ak_error(
            "x = []\ndaabac(x.index(1))\n",
            python_type="ValueError",
            contains=("Qiimaha la bixiyay khaldan",),
        )

    def test_invalid_list_indexes(self) -> None:
        cases = (
            ("x = [1, 2, 3]\ndaabac(x[5])\n", "list index out of range"),
            ("x = [1, 2, 3]\ndaabac(x[-4])\n", "list index out of range"),
            ("x = [1, 2, 3]\nx[5] = 9\n", "list assignment index out of range"),
            ("x = [1, 2, 3]\ndaabac(x.pop(3))\n", "pop index out of range"),
            ("x = [1]\ny = x.pop(0)\ndaabac(y)\n", None),
        )
        for source, detail in cases:
            with self.subTest(source=source):
                if detail is None:
                    self.assertEqual(self.run_ak(source), "1\n")
                else:
                    self.assert_ak_error(
                        source,
                        python_type="IndexError",
                        contains=(
                            "Index-ka aad codsatay lama helin.",
                            detail,
                            'File "<test>", line 2',
                        ),
                    )

    def test_list_slicing_assignment_and_delete(self) -> None:
        source = (
            "x = [1, 2, 3, 4, 5]\n"
            "daabac(x[1:4], x[::-1], x[::2], x[:0])\n"
            "x[1:3] = [20, 30, 40]\n"
            "daabac(x)\n"
            "x[1:4] = []\n"
            "daabac(x)\n"
            "x[1:1] = [7, 8]\n"
            "daabac(x)\n"
            "del x[0]\n"
            "del x[1:3]\n"
            "daabac(x)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[2, 3, 4] [5, 4, 3, 2, 1] [1, 3, 5] []\n"
            "[1, 20, 30, 40, 4, 5]\n"
            "[1, 4, 5]\n"
            "[1, 7, 8, 4, 5]\n"
            "[7, 5]\n",
        )

    def test_nested_lists_unpacking_and_swap(self) -> None:
        source = (
            "shax = [[1, 2, 3], [4, 5, 6]]\n"
            "shax[1][0] = 40\n"
            "shax.append([7, 8, 9])\n"
            "daabac(shax)\n"
            "daabac(shax[1][2], len(shax), len(shax[0]))\n"
            "a, b = [10, 20]\n"
            "a, b = b, a\n"
            "daabac(a, b)\n"
            "first, *rest = [1, 2, 3, 4]\n"
            "daabac(first, rest)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[[1, 2, 3], [40, 5, 6], [7, 8, 9]]\n"
            "6 3 3\n"
            "20 10\n"
            "1 [2, 3, 4]\n",
        )

    def test_large_list_within_default_limits(self) -> None:
        source = (
            "nums = list(range(5000))\n"
            "nums.sort(reverse=Run)\n"
            "daabac(len(nums), nums[0], nums[-1], sum(nums))\n"
            "daabac(nums[0:3], 0 gudaha nums, 5000 gudaha nums)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "5000 4999 0 12497500\n"
            "[4999, 4998, 4997] True False\n",
        )

    def test_list_growth_guards(self) -> None:
        cases = (
            "x = list(range(20))\nx.append(1)\n",
            "x = list(range(20))\nx.insert(0, 1)\n",
            "x = list(range(15))\nx.extend(range(10))\n",
            "x = list(range(15))\nx[0:0] = list(range(10))\n",
            "x = list(range(15))\nx += list(range(10))\n",
            "x = list(range(15))\ny = x + list(range(10))\n",
            "x = list(range(15))\ny = x * 3\n",
            "x = list(range(21))\n",
            "x = list(range(15))\nx.extend(range(1000))\n",
            "x = list(range(15))\nx[0:0] = range(1000)\n",
        )
        for source in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    python_type="ExecutionLimitError",
                    contains=("Xadka dhererka xogta (20) ayaa la gaaray.",),
                    limits=SMALL_LIMITS,
                )

    def test_list_updates_at_limit_that_do_not_grow_are_allowed(self) -> None:
        self.assertEqual(
            self.run_ak(
                "x = list(range(20))\n"
                "x[0] = 99\n"
                "x.extend([])\n"
                "x.sort()\n"
                "daabac(len(x), x[0], x[-1])\n",
                limits=SMALL_LIMITS,
            ),
            "20 1 99\n",
        )

    def test_append_and_pop_after_limit_error_leave_list_usable(self) -> None:
        source = (
            "x = list(range(20))\n"
            "x.pop()\n"
            "x.append(99)\n"
            "daabac(len(x), x[-1])\n"
        )
        self.assertEqual(self.run_ak(source, limits=SMALL_LIMITS), "20 99\n")


# ---------------------------------------------------------------------------
# B. Dictionaries
# ---------------------------------------------------------------------------


class DictionaryFeatureTests(V02TestCase):
    def test_create_read_update_and_add(self) -> None:
        source = (
            "arday = {\n"
            '    "magac": "Akuu",\n'
            '    "da": 20,\n'
            '    "dal": "Somalia",\n'
            "}\n"
            'daabac(arday["magac"])\n'
            'daabac(arday.get("dal"))\n'
            'arday["da"] = 21\n'
            'arday["xirfad"] = "Python"\n'
            "daabac(arday)\n"
            'daabac(arday.get("telefoon"), arday.get("telefoon", "lama hayo"))\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "Akuu\n"
            "Somalia\n"
            "{'magac': 'Akuu', 'da': 21, 'dal': 'Somalia', 'xirfad': 'Python'}\n"
            "None lama hayo\n",
        )

    def test_keys_values_items_views_are_live(self) -> None:
        source = (
            'd = {"a": 1, "b": 2}\n'
            "k = d.keys()\n"
            "v = d.values()\n"
            "it = d.items()\n"
            'd["c"] = 3\n'
            "daabac(len(k), list(k), len(v), list(v))\n"
            "daabac(len(it), list(it))\n"
            'daabac("a" gudaha k, "z" gudaha k, 2 gudaha v, ("b", 2) gudaha it)\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "3 ['a', 'b', 'c'] 3 [1, 2, 3]\n"
            "3 [('a', 1), ('b', 2), ('c', 3)]\n"
            "True False True True\n",
        )

    def test_iteration_over_dict_keys_and_items(self) -> None:
        source = (
            'd = {"x": 1, "y": 2}\n'
            "ku_celi key gudaha d:\n"
            '    daabac("key:", key)\n'
            "ku_celi key, value gudaha d.items():\n"
            '    daabac("item:", key, value)\n'
            'daabac(sorted(d.values(), reverse=Run))\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "key: x\nkey: y\nitem: x 1\nitem: y 2\n[2, 1]\n",
        )

    def test_safe_key_removal_pop_popitem_and_del(self) -> None:
        source = (
            'd = {"a": 1, "b": 2, "c": 3}\n'
            'daabac(d.pop("b"), d)\n'
            'daabac(d.pop("missing", "fallback"), d)\n'
            "daabac(d.popitem(), d)\n"
            'del d["a"]\n'
            "daabac(d, len(d))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "2 {'a': 1, 'c': 3}\n"
            "fallback {'a': 1, 'c': 3}\n"
            "('c', 3) {'a': 1}\n"
            "{} 0\n",
        )

    def test_missing_dictionary_keys_raise_somali_key_error(self) -> None:
        cases = (
            ('d = {"a": 1}\ndaabac(d["b"])\n', "Furaha 'b' lagama helin"),
            ('d = {"a": 1}\ndaabac(d.pop("b"))\n', "Furaha 'b' lagama helin"),
            ('d = {"a": 1}\ndel d["b"]\n', "Furaha 'b' lagama helin"),
            ('d = {"a": 1}\ndaabac(d.pop("b", 0))\n', None),
            ('d = {"a": 1}\ndaabac(d.get("b", 0))\n', None),
        )
        for source, expected in cases:
            with self.subTest(source=source):
                if expected is None:
                    self.assertEqual(self.run_ak(source), "0\n")
                else:
                    self.assert_ak_error(
                        source,
                        python_type="KeyError",
                        contains=(
                            "Dictionary key-ga lama helin.",
                            expected,
                            "dikshinarka",
                        ),
                    )

    def test_setdefault_and_update(self) -> None:
        source = (
            'd = {"a": 1}\n'
            'daabac(d.setdefault("a", 99), d.setdefault("b", 2), d)\n'
            'd.update({"c": 3})\n'
            'd.update([("d", 4), ("e", 5)])\n'
            "d.update(f=6)\n"
            "d.update()\n"
            "daabac(d)\n"
            'daabac(d.setdefault("f"))\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "1 2 {'a': 1, 'b': 2}\n"
            "{'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': 5, 'f': 6}\n"
            "6\n",
        )

    def test_membership_checks(self) -> None:
        source = (
            'd = {"magac": "Akuu", 1: "kowa", (2, 3): "labo"}\n'
            'daabac("magac" gudaha d, "dal" gudaha d, 1 gudaha d)\n'
            'daabac("dal" ma gudaha d, (2, 3) gudaha d, "kowa" gudaha d.values())\n'
        )
        self.assertEqual(
            self.run_ak(source), "True False True\nTrue True True\n"
        )

    def test_empty_dictionary_operations_and_errors(self) -> None:
        self.assertEqual(
            self.run_ak(
                "d = {}\n"
                "daabac(len(d), list(d.keys()), list(d.values()), list(d.items()))\n"
                'daabac(d.get("x"), d.get("x", 5), d.pop("x", 7), d)\n'
                "d.update({})\n"
                "daabac(d)\n"
            ),
            "0 [] [] []\nNone 5 7 {}\n{}\n",
        )
        self.assert_ak_error(
            "d = {}\ndaabac(d.pop('x'))\n",
            python_type="KeyError",
            contains=("Dictionary key-ga lama helin.", "Furaha 'x' lagama helin"),
        )
        self.assert_ak_error(
            "d = {}\nd.popitem()\n",
            python_type="KeyError",
            contains=("Dictionary key-ga lama helin.",),
        )

    def test_dictionary_type_errors(self) -> None:
        self.assert_ak_error(
            "d = {}\nd[[1]] = 2\n",
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.", "unhashable type: 'list'"),
        )
        self.assert_ak_error(
            "d = {}\ndaabac(d[[1]])\n",
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.", "unhashable type: 'list'"),
        )
        self.assert_ak_error(
            "d = {}\nd.update(5)\n",
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.", "not iterable"),
        )
        self.assert_ak_error(
            "d = {}\ndaabac(d.get([1], 'x'))\n",
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.",),
        )
        self.assert_ak_error(
            "d = {**5}\n",
            python_type="TypeError",
            contains=(
                "Nooca xogta lama jaanqaadayo.",
                "** unpacking wuxuu u baahan yahay dikshinar (dict).",
            ),
        )
        self.assert_ak_error(
            "d = dict([('a', 1), ('b',)])\n",
            python_type="ValueError",
            contains=("Qiimaha la bixiyay khaldan",),
        )

    def test_failed_update_does_not_partially_mutate(self) -> None:
        source = "d = {'a': 1}\nd.update([('b', 2), ('c',)])\n"
        _, interpreter, _ = self.error_from(source)
        self.assertEqual(self.module_value(interpreter, "d"), {"a": 1})

    def test_nested_dictionaries_and_tuple_keys(self) -> None:
        source = (
            "xogta = {\n"
            '    "arday": {"magac": "Hodan", "da": 22, "xirfado": ["Python", "AkuuPy"]},\n'
            '    "fasalka": "10A",\n'
            "}\n"
            'daabac(xogta["arday"]["magac"], xogta["arday"]["xirfado"][1], xogta["fasalka"])\n'
            'xogta["arday"]["da"] = 23\n'
            'xogta["arday"]["xirfado"].append("Math")\n'
            "daabac(xogta)\n"
            'daabac("da" gudaha xogta["arday"], "dal" gudaha xogta["arday"])\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "Hodan AkuuPy 10A\n"
            "{'arday': {'magac': 'Hodan', 'da': 23, 'xirfado': ['Python', 'AkuuPy', 'Math']}, 'fasalka': '10A'}\n"
            "True False\n",
        )

    def test_dictionary_merge_operator(self) -> None:
        source = (
            'a = {"x": 1, "y": 2}\n'
            'b = {"y": 3, "z": 4}\n'
            "daabac(a | b)\n"
            "daabac(a)\n"
            "a |= b\n"
            "daabac(a)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "{'x': 1, 'y': 3, 'z': 4}\n"
            "{'x': 1, 'y': 2}\n"
            "{'x': 1, 'y': 3, 'z': 4}\n",
        )

    def test_large_dictionary_within_default_limits(self) -> None:
        source = (
            "d = dict(zip(range(1000), range(1000)))\n"
            "daabac(len(d), d[0], d[999], sum(d.values()))\n"
            "d[1000] = 'kun'\n"
            "daabac(len(d), d[1000], 1000 gudaha d, 1001 gudaha d)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "1000 0 999 499500\n1001 kun True False\n",
        )

    def test_dictionary_growth_guards_and_atomic_failures(self) -> None:
        cases = (
            (
                "a = dict(zip(range(20), range(20)))\n"
                'a["cusub"] = 1\n'
            ),
            (
                "a = dict(zip(range(20), range(20)))\n"
                'a.update({"cusub": 1})\n'
            ),
            (
                "a = dict(zip(range(20), range(20)))\n"
                'a.setdefault("cusub", 1)\n'
            ),
            (
                "a = dict(zip(range(20), range(20)))\n"
                'b = a | {"cusub": 1}\n'
            ),
            (
                "a = dict(zip(range(20), range(20)))\n"
                'a |= {"cusub": 1}\n'
            ),
            (
                "a = dict(zip(range(20), range(20)))\n"
                'b = {**a, **{"cusub": 1}}\n'
            ),
            (
                "a = dict(zip(range(20), range(20)))\n"
                "b = dict(zip(range(10, 30), range(10, 30)))\n"
                "a.update(b)\n"
            ),
            "a = dict(zip(range(21), range(21)))\n",
        )
        for source in cases:
            with self.subTest(source=source):
                _, interpreter = self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    python_type="ExecutionLimitError",
                    contains=("Xadka dhererka xogta (20) ayaa la gaaray.",),
                    limits=SMALL_LIMITS,
                )
                if "a = dict(zip(range(20)" in source:
                    self.assertEqual(
                        len(self.module_value(interpreter, "a")), 20
                    )
                    self.assertNotIn(
                        "cusub", self.module_value(interpreter, "a")
                    )

    def test_dictionary_operations_at_limit_that_do_not_grow(self) -> None:
        source = (
            "a = dict(zip(range(20), range(20)))\n"
            "a.update(a)\n"
            "a.update({5: 'shan'})\n"
            "daabac(a.setdefault(5, 'badal'), len(a), a[5])\n"
            'daabac(a.get("aan jirin", "default"))\n'
        )
        self.assertEqual(
            self.run_ak(source, limits=SMALL_LIMITS), "shan 20 shan\ndefault\n"
        )

    def test_dictionary_views_are_not_subscriptable(self) -> None:
        self.assert_ak_error(
            'd = {"a": 1}\ndaabac(d.keys()[0])\n',
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.", "not subscriptable"),
        )


# ---------------------------------------------------------------------------
# C. Tuples
# ---------------------------------------------------------------------------


class TupleFeatureTests(V02TestCase):
    def test_create_index_slice_len_and_membership(self) -> None:
        source = (
            'midabada = ("casaan", "buluug", "cagaar", "jaalle")\n'
            "daabac(midabada[0], midabada[-1])\n"
            "daabac(midabada[1:3], midabada[::-1], midabada[1:4:2])\n"
            "daabac(len(midabada), 'buluug' gudaha midabada, 'madow' gudaha midabada)\n"
            "daabac(midabada.count('buluug'), midabada.index('cagaar'))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "casaan jaalle\n"
            "('buluug', 'cagaar') ('jaalle', 'cagaar', 'buluug', 'casaan') ('buluug', 'jaalle')\n"
            "4 True False\n"
            "1 2\n",
        )

    def test_iteration_and_unpacking(self) -> None:
        source = (
            'midabada = ("casaan", "buluug")\n'
            "ku_celi midab gudaha midabada:\n"
            '    daabac("midab:", midab)\n'
            "casaan, buluug = midabada\n"
            "daabac(casaan, buluug)\n"
            "first, *rest = (1, 2, 3, 4)\n"
            "daabac(first, rest)\n"
            "(a, b), c = ((1, 2), 3)\n"
            "daabac(a, b, c)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "midab: casaan\nmidab: buluug\n"
            "casaan buluug\n"
            "1 [2, 3, 4]\n"
            "1 2 3\n",
        )

    def test_empty_single_and_converted_tuples(self) -> None:
        source = (
            "madhan = ()\n"
            "hal = (1,)\n"
            "daabac(madhan, hal, len(madhan), len(hal), bool(madhan), 1 gudaha hal)\n"
            "daabac(tuple(), tuple([1, 2]), tuple(range(3)))\n"
            "daabac((1, 2) + (3,), (1, 2) * 2)\n"
            "daabac((1, 2) < (1, 3), (1, 2) == (1, 2), (1, 2) != (2, 1))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "() (1,) 0 1 False True\n"
            "() (1, 2) (0, 1, 2)\n"
            "(1, 2, 3) (1, 2, 1, 2)\n"
            "True True True\n",
        )

    def test_tuples_are_immutable(self) -> None:
        cases = (
            ("t = (1, 2)\nt[0] = 9\n", "TypeError", "does not support item assignment"),
            ("t = (1, 2, 3)\nt[0:2] = [9]\n", "TypeError", "does not support item assignment"),
            ("t = (1, 2)\ndel t[0]\n", "TypeError", "doesn't support item deletion"),
            ("t = (1, 2)\nt.append(3)\n", "AttributeError", "Sifada 'append' lagama helin nooca 'tuple'."),
            ("t = (1, 2)\nt.sort()\n", "AttributeError", "Sifada 'sort' lagama helin nooca 'tuple'."),
            ("t = (1, 2)\nt.remove(1)\n", "AttributeError", "Sifada 'remove' lagama helin nooca 'tuple'."),
            ("t = (1, 2)\nt.clear()\n", "AttributeError", "Sifada 'clear' lagama helin nooca 'tuple'."),
            ("t = (1, 2)\nt.reverse()\n", "AttributeError", "Sifada 'reverse' lagama helin nooca 'tuple'."),
        )
        for source, python_type, expected in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    python_type=python_type,
                    contains=(expected,),
                )

    def test_tuple_rebinding_is_not_mutation(self) -> None:
        source = (
            "t = (1, 2)\n"
            "alias = t\n"
            "t += (3,)\n"
            "daabac(t, alias, t is alias)\n"
        )
        self.assertEqual(self.run_ak(source), "(1, 2, 3) (1, 2) False\n")

    def test_tuple_containing_mutable_list(self) -> None:
        source = (
            't = ("Akuu", [1, 2])\n'
            "t[1].append(3)\n"
            "t[1].sort(reverse=Run)\n"
            "daabac(t, len(t))\n"
        )
        self.assertEqual(self.run_ak(source), "('Akuu', [3, 2, 1]) 2\n")

    def test_tuple_index_errors_and_slice_clipping(self) -> None:
        self.assertEqual(
            self.run_ak(
                "t = (1, 2, 3)\n"
                "daabac(t[5:100], t[-100:2], t[::-1])\n"
            ),
            "() (1, 2) (3, 2, 1)\n",
        )
        for source, detail in (
            ("t = (1, 2, 3)\ndaabac(t[5])\n", "tuple index out of range"),
            ("t = (1, 2, 3)\ndaabac(t[-4])\n", "tuple index out of range"),
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    python_type="IndexError",
                    contains=(
                        "Index-ka aad codsatay lama helin.",
                        detail,
                        'File "<test>", line 2',
                    ),
                )
        self.assert_ak_error(
            "t = (1, 2, 3)\ndaabac(t[::0])\n",
            python_type="ValueError",
            contains=("Qiimaha la bixiyay khaldan", "slice step cannot be zero"),
        )

    def test_tuples_as_dictionary_keys_and_set_members(self) -> None:
        source = (
            'd = {(1, 2): "a", ("x", "y"): "b"}\n'
            "daabac(d[(1, 2)], (1, 2) gudaha d)\n"
            "daabac((1, 2) gudaha {(1, 2), (3, 4)})\n"
        )
        self.assertEqual(self.run_ak(source), "a True\nTrue\n")
        self.assert_ak_error(
            'd = {([1], 2): "a"}\n',
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.", "unhashable type: 'list'"),
        )

    def test_nested_tuples(self) -> None:
        source = (
            "t = ((1, 2), (3, (4, 5)))\n"
            "daabac(t[0][1], t[1][1][0], len(t), len(t[1]))\n"
            "ku_celi item gudaha t:\n"
            "    daabac(item)\n"
        )
        self.assertEqual(
            self.run_ak(source), "2 4 2 2\n(1, 2)\n(3, (4, 5))\n"
        )

    def test_large_tuple_within_default_limits(self) -> None:
        source = (
            "t = tuple(range(5000))\n"
            "daabac(len(t), t[0], t[-1], t[10:13], 4999 gudaha t)\n"
        )
        self.assertEqual(
            self.run_ak(source), "5000 0 4999 (10, 11, 12) True\n"
        )

    def test_tuple_growth_guards(self) -> None:
        cases = (
            "t = tuple(range(21))\n",
            "t = (1,) * 21\n",
            "a = tuple(range(15))\nb = a + a\n",
            "a = tuple(range(15))\nb = tuple(list(a) + list(a))\n",
            "a = tuple(range(15))\nb = a * 2\n",
        )
        for source in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    python_type="ExecutionLimitError",
                    contains=("Xadka dhererka xogta (20) ayaa la gaaray.",),
                    limits=SMALL_LIMITS,
                )

    def test_tuple_method_whitelist_and_private_access(self) -> None:
        self.assertTrue(method_allowed((), "count"))
        self.assertTrue(method_allowed((), "index"))
        self.assertFalse(method_allowed((), "append"))
        self.assertFalse(method_allowed((), "__len__"))
        self.assert_ak_error(
            "t = (1, 2)\ndaabac(t.__class__)\n",
            SecurityError,
            contains=("private/dunder attributes",),
        )
        self.assert_ak_error(
            "t = (1, 2)\ndaabac(t.__len__())\n",
            SecurityError,
            contains=("private/dunder attributes",),
        )


# ---------------------------------------------------------------------------
# D. String operations
# ---------------------------------------------------------------------------


class StringOperationTests(V02TestCase):
    def test_upper_lower_strip_and_replace(self) -> None:
        source = (
            'magac = "  AKUU  "\n'
            'daabac("[" + magac.strip() + "]")\n'
            'daabac("[" + magac.lower() + "]")\n'
            'daabac("[" + magac.upper() + "]")\n'
            'daabac("[" + magac.replace("AKUU", "AkuuPy") + "]")\n'
            'daabac("[" + magac.lstrip() + "]", "[" + magac.rstrip() + "]")\n'
            'daabac("a-b-c".replace("-", "+"), "a-b-c".replace("-", "+", 1))\n'
            'daabac("[" + magac + "]")\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "[AKUU]\n[  akuu  ]\n[  AKUU  ]\n[  AkuuPy  ]\n"
            "[AKUU  ] [  AKUU]\n"
            "a+b+c a+b-c\n"
            "[  AKUU  ]\n",
        )

    def test_split_and_join(self) -> None:
        source = (
            'daabac("  Akuu   Hodan  ".split())\n'
            'daabac("a,b,,c".split(","))\n'
            'daabac("a,b,c".split(",", 1))\n'
            'daabac("line1\\nline2\\nline3".splitlines())\n'
            'daabac("-".join(["a", "b", "c"]), " ".join(("Akuu", "Py")))\n'
            'daabac("".split(), "".split(","), "x".join([]))\n'
            'daabac(",".join(reversed(["a", "b", "c"])))\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "['Akuu', 'Hodan']\n"
            "['a', 'b', '', 'c']\n"
            "['a', 'b,c']\n"
            "['line1', 'line2', 'line3']\n"
            "a-b-c Akuu Py\n"
            "[] [''] \n"
            "c,b,a\n",
        )

    def test_startswith_endswith_and_find(self) -> None:
        source = (
            'qoraal = "AkuuPy waa luuqad cusub"\n'
            'daabac(qoraal.startswith("Akuu"), qoraal.startswith("Py"))\n'
            'daabac(qoraal.endswith("cusub"), qoraal.endswith("Akuu"))\n'
            'daabac(qoraal.startswith("Py", 4), qoraal.endswith("Akuu", 0, 4))\n'
            'daabac(qoraal.startswith(("x", "Akuu")), qoraal.endswith(("x", "cusub")))\n'
            'daabac(qoraal.find("luuqad"), qoraal.find("Python"), qoraal.find("a", 8))\n'
            'daabac("abc".find("", 1), "abc".find("c", 0, 2))\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "True False\nTrue False\nTrue True\nTrue True\n"
            "11 -1 8\n1 -1\n",
        )

    def test_count_capitalize_and_title(self) -> None:
        source = (
            'daabac("banana".count("a"), "banana".count("na"), "aaa".count("aa"))\n'
            'daabac("akuuPY waa XIISO".capitalize(), "akuu py waa luuqad".title())\n'
            'daabac("".capitalize(), "".title(), "".count("a"), "".find("a"))\n'
            'daabac("AKUU".title(), "akuu-py".title())\n'
        )
        # "akuu-py".title() follows Python's behavior ("Akuu-Py").
        self.assertEqual(
            self.run_ak(source),
            "3 2 1\n"
            "Akuupy waa xiiso Akuu Py Waa Luuqad\n"
            "  0 -1\n"
            "Akuu Akuu-Py\n",
        )

    def test_slicing_concatenation_and_immutability(self) -> None:
        source = (
            's = "AkuuPy"\n'
            'daabac(s[::-1], s[1:5:2], s[-2:], s + " 0.2")\n'
            't = s.upper()\n'
            "daabac(s, t, s is t)\n"
        )
        self.assertEqual(
            self.run_ak(source), "yPuukA ku Py AkuuPy 0.2\nAkuuPy AKUUPY False\n"
        )
        for source in (
            's = "abc"\ns[0] = "x"\n',
            's = "abc"\ndel s[0]\n',
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    python_type="TypeError",
                    contains=(
                        "Nooca xogta lama jaanqaadayo.",
                        "Nooca xogta khaldan",
                        "support item",
                    ),
                )

    def test_empty_whitespace_somali_and_unicode_strings(self) -> None:
        source = (
            'daabac("[" + "   ".strip() + "]", "".upper(), "".lower())\n'
            'daabac("  Sal aan  ".strip().upper(), "AkuuPy".lower())\n'
            'daabac(len("Akuu\\u2713"), "Akuu\\u2713".startswith("Akuu"), "\\u2713" gudaha "Akuu\\u2713")\n'
            'daabac("  hodan  ali  ".title())\n'
            'daabac("   ".split(), " a ".split(" "))\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "[]  \nSAL AAN akuupy\n5 True True\n  Hodan  Ali  \n[] ['', 'a', '']\n",
        )

    def test_string_type_errors(self) -> None:
        cases = (
            ('daabac(",".join([1, 2]))\n', "TypeError", "Nooca xogta lama jaanqaadayo."),
            ('daabac("abc".split(""))\n', "ValueError", "Qiimaha la bixiyay khaldan"),
            ('daabac("abc"["x"])\n', "TypeError", "Nooca xogta lama jaanqaadayo."),
            ('daabac("a" + 1)\n', "TypeError", "Nooca xogta lama jaanqaadayo."),
            ('daabac("a" * "b")\n', "TypeError", "Nooca xogta lama jaanqaadayo."),
            ('daabac("abc"[10])\n', "IndexError", "Index-ka aad codsatay lama helin."),
            ('daabac("abc".count(1))\n', "TypeError", "Nooca xogta lama jaanqaadayo."),
            ('daabac("abc".split(5))\n', "TypeError", "Nooca xogta lama jaanqaadayo."),
            ('daabac("abc".upper(1))\n', "TypeError", "Nooca xogta lama jaanqaadayo."),
        )
        for source, python_type, expected in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source, python_type=python_type, contains=(expected,)
                )

    def test_string_size_guards(self) -> None:
        cases = (
            's = "ab" * 11\n',
            's = "a" * 10\ns = s + "b" * 11\n',
            's = ",".join(["aaaaa", "bbbbb", "ccccc", "ddddd"])\n',
            's = ("a" * 11).replace("a", "bb")\n',
            's = "abc".center(21)\n',
            's = "abc".ljust(21)\n',
            's = "abc".rjust(21)\n',
            's = "abc".zfill(21)\n',
            's = "a\\tb".expandtabs(20)\n',
            's = "abc".split("")\n',
            's = "abc" * "x"\n',
        )
        for source in cases[:-2]:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    python_type="ExecutionLimitError",
                    contains=("Xadka dhererka xogta (20) ayaa la gaaray.",),
                    limits=SMALL_LIMITS,
                )
        self.assert_ak_error(
            cases[-2], python_type="ValueError", limits=SMALL_LIMITS
        )
        self.assert_ak_error(
            cases[-1], python_type="TypeError", limits=SMALL_LIMITS
        )

    def test_string_methods_at_limit_and_boundaries(self) -> None:
        source = (
            's = "a" * 10\n'
            "daabac(len(s), len(s.replace('a', 'b')), len(s.upper()))\n"
            'daabac("x".center(20) == "x".center(20), len("x".zfill(20)))\n'
        )
        self.assertEqual(
            self.run_ak(source, limits=SMALL_LIMITS),
            "10 10 10\nTrue 20\n",
        )


# ---------------------------------------------------------------------------
# E. Functions
# ---------------------------------------------------------------------------


class FunctionFeatureTests(V02TestCase):
    def test_multiple_parameters_defaults_and_return(self) -> None:
        source = (
            "shaqo isku_dar(a, b):\n"
            "    soo_celi a + b\n"
            "\n"
            "natiijo = isku_dar(10, 20)\n"
            "daabac(natiijo)\n"
            "\n"
            'shaqo salaan(magac, erey = "Salaan"):\n'
            '    soo_celi erey + ", " + magac + "!"\n'
            "\n"
            'daabac(salaan("Akuu"))\n'
            'daabac(salaan("Hodan", "Waad ku mahadsan tahay"))\n'
            'daabac(salaan(erey = "Hi", magac = "Axmed"))\n'
            "\n"
            "shaqo cabbir(ballac, dherer = 1):\n"
            "    soo_celi ballac * dherer\n"
            "\n"
            "daabac(cabbir(4), cabbir(4, dherer = 3))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "30\n"
            "Salaan, Akuu!\n"
            "Waad ku mahadsan tahay, Hodan!\n"
            "Hi, Axmed!\n"
            "4 12\n",
        )

    def test_missing_return_gives_none_and_empty_return(self) -> None:
        source = (
            "shaqo waxba():\n"
            "    pass\n"
            "\n"
            "shaqo madhan():\n"
            "    soo_celi\n"
            "\n"
            "daabac(waxba(), madhan())\n"
        )
        self.assertEqual(self.run_ak(source), "None None\n")

    def test_local_global_and_nonlocal_scope(self) -> None:
        source = (
            "tirada = 0\n"
            "\n"
            "shaqo kordhi():\n"
            "    global tirada\n"
            "    tirada += 1\n"
            "    soo_celi tirada\n"
            "\n"
            "shaqo maxalli():\n"
            "    tirada = 100\n"
            "    soo_celi tirada\n"
            "\n"
            "daabac(kordhi(), kordhi(), maxalli(), tirada)\n"
            "\n"
            "shaqo bannaanka():\n"
            "    xisaab = 0\n"
            "    shaqo kordhi_xisaab():\n"
            "        nonlocal xisaab\n"
            "        xisaab += 5\n"
            "        soo_celi xisaab\n"
            "    kordhi_xisaab()\n"
            "    kordhi_xisaab()\n"
            "    soo_celi xisaab\n"
            "\n"
            "daabac(bannaanka())\n"
        )
        self.assertEqual(self.run_ak(source), "1 2 100 2\n10\n")

    def test_recursive_functions_within_limits(self) -> None:
        source = (
            "shaqo factorial(n):\n"
            "    haddii n <= 1:\n"
            "        soo_celi 1\n"
            "    soo_celi n * factorial(n - 1)\n"
            "\n"
            "shaqo wadar(xs):\n"
            "    haddii len(xs) == 0:\n"
            "        soo_celi 0\n"
            "    soo_celi xs[0] + wadar(xs[1:])\n"
            "\n"
            "daabac(factorial(5), factorial(10))\n"
            "daabac(wadar([1, 2, 3, 4, 5]))\n"
            "daabac(wadar(list(range(15))))\n"
        )
        self.assertEqual(
            self.run_ak(source, limits=SMALL_LIMITS),
            "120 3628800\n15\n105\n",
        )

    def test_recursion_limit_is_enforced_and_somali(self) -> None:
        source = (
            "shaqo f(n):\n"
            "    soo_celi f(n + 1)\n"
            "f(0)\n"
        )
        self.assert_ak_error(
            source,
            ExecutionLimitError,
            python_type="ExecutionLimitError",
            contains=(
                "Xadka recursion-ka (5) ayaa la gaaray.",
                "in f",
            ),
            limits=ExecutionLimits(max_recursion_depth=5),
        )

    def test_argument_count_errors_are_clear(self) -> None:
        header = (
            "shaqo f(a, b = 2, *, c = 3):\n"
            "    soo_celi a + b + c\n"
            "\n"
        )
        cases = (
            ("f()\n", "f() waxaa ka maqan dood boos ah: a."),
            ("f(1, 2, 3)\n", "f() wuxuu qaataa ugu badnaan 2 dood oo boos ah, laakiin 3 ayaa la bixiyay."),
            ("f(1, c = 3, d = 4)\n", "f() ma aqbalo doodda keyword ah 'd'."),
            ("f(1, a = 2)\n", "f() waxaa loo helay qiime laba jeer doodda 'a'."),
        )
        for call, expected in cases:
            with self.subTest(call=call):
                error, _ = self.assert_ak_error(
                    header + call,
                    python_type="TypeError",
                    contains=(
                        "Tirada arguments-ka sax ma aha.",
                        expected,
                        'File "<test>", line 1, in f',
                        "f(a, b = 2, *, c = 3):",
                    ),
                )
                self.assertEqual(error.python_type, "TypeError")

    def test_keyword_only_and_positional_only_errors(self) -> None:
        self.assert_ak_error(
            "shaqo g(*, c):\n"
            "    soo_celi c\n"
            "g()\n",
            python_type="TypeError",
            contains=(
                "Tirada arguments-ka sax ma aha.",
                "g() waxaa ka maqan dood keyword-only ah: c.",
            ),
        )
        self.assert_ak_error(
            "shaqo h(a, /, b):\n"
            "    soo_celi a + b\n"
            "h(a = 1, b = 2)\n",
            python_type="TypeError",
            contains=(
                "Tirada arguments-ka sax ma aha.",
                "h() ma aqbalo doodda keyword ah 'a'.",
            ),
        )
        self.assertEqual(
            self.run_ak(
                "shaqo h(a, /, b):\n"
                "    soo_celi a + b\n"
                "daabac(h(1, b = 2))\n"
            ),
            "3\n",
        )

    def test_duplicate_and_non_string_keyword_unpacking_errors(self) -> None:
        self.assert_ak_error(
            "shaqo f(a):\n"
            "    soo_celi a\n"
            "d = {'a': 1}\n"
            "f(**d, a = 2)\n",
            python_type="TypeError",
            contains=(
                "Tirada arguments-ka sax ma aha.",
                "Keyword argument 'a' waxaa la bixiyay laba jeer.",
            ),
        )
        self.assert_ak_error(
            "shaqo f(**kw):\n"
            "    soo_celi kw\n"
            "f(**{1: 'a'})\n",
            python_type="TypeError",
            contains=(
                "Nooca xogta lama jaanqaadayo.",
                "Magacyada keyword arguments waa inay xarfo (str) yihiin.",
            ),
        )
        self.assert_ak_error(
            "shaqo f(**kw):\n"
            "    soo_celi kw\n"
            "f(**5)\n",
            python_type="TypeError",
            contains=(
                "Nooca xogta lama jaanqaadayo.",
                "** unpacking wuxuu u baahan yahay dikshinar (dict).",
            ),
        )

    def test_non_callable_and_wrong_value_types(self) -> None:
        self.assert_ak_error(
            "x = 5\nx()\n",
            python_type="TypeError",
            contains=(
                "Nooca xogta lama jaanqaadayo.",
                "Qiimaha noociisu yahay 'int' lama wici karo (not callable).",
            ),
        )
        self.assert_ak_error(
            'x = "magac"\nx()\n',
            python_type="TypeError",
            contains=("Nooca xogta lama jaanqaadayo.", "lama wici karo"),
        )
        self.assertEqual(
            self.run_ak(
                "shaqo isku_dar(a, b):\n"
                "    soo_celi a + b\n"
                'daabac(isku_dar("10", "20"))\n'
            ),
            "1020\n",
        )
        self.assert_ak_error(
            "shaqo isku_dar(a, b):\n"
            "    soo_celi a + b\n"
            "isku_dar(1, 'a')\n",
            python_type="TypeError",
            contains=(
                "Nooca xogta lama jaanqaadayo.",
                "Nooca xogta khaldan",
                "in isku_dar",
            ),
        )

    def test_functions_with_collections_arguments_and_mutation(self) -> None:
        source = (
            "shaqo kudar(liiska, x):\n"
            "    liiska.append(x)\n"
            "\n"
            "shaqo habee(liiska):\n"
            "    liiska.sort()\n"
            "    soo_celi liiska.copy()\n"
            "\n"
            "shaqo cusboonaysii(d, key, value):\n"
            "    d[key] = value\n"
            "    soo_celi d\n"
            "\n"
            'ardayda = ["Akuu"]\n'
            'kudar(ardayda, "Hodan")\n'
            "daabac(ardayda)\n"
            "tirooyin = [3, 1, 2]\n"
            "habaysan = habee(tirooyin)\n"
            "daabac(tirooyin, habaysan, tirooyin is habaysan)\n"
            'xogta = {"a": 1}\n'
            'cusboonaysii(xogta, "b", 2)\n'
            "daabac(xogta)\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "['Akuu', 'Hodan']\n"
            "[1, 2, 3] [1, 2, 3] False\n"
            "{'a': 1, 'b': 2}\n",
        )

    def test_functions_returning_collections_and_defaults(self) -> None:
        source = (
            "shaqo samee_list(x = None):\n"
            "    haddii x is None:\n"
            "        soo_celi []\n"
            "    soo_celi [x, x * 2]\n"
            "\n"
            "shaqo samee_dict(k = 'a'):\n"
            "    soo_celi {k: k.upper()}\n"
            "\n"
            "shaqo samee_tuple(*items):\n"
            "    soo_celi items\n"
            "\n"
            "daabac(samee_list(), samee_list(3))\n"
            "daabac(samee_dict(), samee_dict('b'))\n"
            "daabac(samee_tuple(), samee_tuple(1, 2))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[] [3, 6]\n{'a': 'A'} {'b': 'B'}\n() (1, 2)\n",
        )

    def test_recursion_building_a_list(self) -> None:
        source = (
            "shaqo kordhi(liiska, n):\n"
            "    haddii n == 0:\n"
            "        soo_celi liiska\n"
            "    liiska.append(n)\n"
            "    soo_celi kordhi(liiska, n - 1)\n"
            "\n"
            "daabac(kordhi([], 5))\n"
        )
        self.assertEqual(self.run_ak(source), "[5, 4, 3, 2, 1]\n")


# ---------------------------------------------------------------------------
# F. Somali error messages
# ---------------------------------------------------------------------------


class SomaliErrorMessageTests(V02TestCase):
    def test_variable_not_existing_message(self) -> None:
        error, _ = self.assert_ak_error(
            "magac = 1\ndaabac(magac_aan_jirin)\n",
            python_type="NameError",
            contains=(
                "Variable aan jirin.",
                "Magac 'magac_aan_jirin' lama aqoonsan.",
                "File \"<test>\", line 2, in <module>",
                "daabac(magac_aan_jirin)",
            ),
        )
        self.assertIsInstance(error, AkuuRuntimeError)
        frames = error.frames
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].lineno, 2)
        self.assertEqual(frames[0].name, "<module>")
        self.assertEqual(frames[0].source_line, "daabac(magac_aan_jirin)")

    def test_index_error_message_and_context(self) -> None:
        for source, expected_detail in (
            ("daabac([1, 2][5])\n", "list index out of range"),
            ("daabac((1, 2)[5])\n", "tuple index out of range"),
            ('daabac("abc"[5])\n', "string index out of range"),
            ("x = []\ndaabac(x.pop())\n", "pop from empty list"),
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    python_type="IndexError",
                    contains=(
                        "Index-ka aad codsatay lama helin.",
                        expected_detail,
                        "(IndexError)",
                        "File \"<test>\", line ",
                    ),
                )

    def test_argument_count_message_for_builtins_and_calls(self) -> None:
        cases = (
            "daabac(len())\n",
            "daabac(len([1], [2]))\n",
            "daabac(int('10', 2, 3))\n",
            "daabac(float(1, 2))\n",
            "daabac(bool(1, 2))\n",
            "daabac(str(1, 2, 3, 4))\n",
            "daabac(round(1.5, 1, ndigits=1))\n",
            "daabac(sum([1], 0, start=0))\n",
            "daabac(enumerate([1], 0, start=0))\n",
            "daabac(sorted([1], key=len, reverse=Run, bogus=1))\n",
            "x = [1]\nx.sort(Run)\n",
            "shaqo f(a):\n    soo_celi a\nf()\n",
            "shaqo f(a):\n    soo_celi a\nf(1, 2)\n",
            "shaqo f(a):\n    soo_celi a\nf(b=1)\n",
        )
        for source in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    python_type="TypeError",
                    contains=("Tirada arguments-ka sax ma aha.", "(TypeError)"),
                )

    def test_type_error_message_for_core_operations(self) -> None:
        self.assert_ak_error(
            'daabac(1 + "a")\n',
            python_type="TypeError",
            contains=(
                "Nooca xogta lama jaanqaadayo.",
                "Nooca xogta khaldan: unsupported operand type(s)",
            ),
        )
        cases = (
            "daabac(len(5))\n",
            "daabac(list(5))\n",
            "daabac(tuple(5))\n",
            'daabac(range("a"))\n',
            "daabac(print(1, sep=2))\n",
            "daabac(print(1, end=2))\n",
            'daabac("".join([1]))\n',
            "d = {}\nd.update(5)\n",
            "x = 5\nx()\n",
        )
        for source in cases:
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    python_type="TypeError",
                    contains=("Nooca xogta lama jaanqaadayo.",),
                )

    def test_dictionary_key_error_message(self) -> None:
        self.assert_ak_error(
            'd = {"a": 1}\ndaabac(d["b"])\n',
            python_type="KeyError",
            contains=(
                "Dictionary key-ga lama helin.",
                "Furaha 'b' lagama helin dikshinarka.",
                "(KeyError)",
                'File "<test>", line 2, in <module>',
                'daabac(d["b"])',
            ),
        )
        self.assertEqual(
            self.run_ak('d = {"a": 1}\ndaabac(d.pop("b", 0))\n'), "0\n"
        )
        self.assert_ak_error(
            "s = {1}\ns.remove(2)\n",
            python_type="KeyError",
            contains=("Key-ga lama helin set-ka: 2.", "(KeyError)"),
        )

    def test_runtime_error_has_somali_stack_with_functions(self) -> None:
        source = (
            "shaqo qaybi(a, b):\n"
            "    soo_celi a / b\n"
            "\n"
            "shaqo xisaabi(x):\n"
            "    soo_celi qaybi(x, 0)\n"
            "\n"
            "xisaabi(10)\n"
        )
        error, _ = self.assert_ak_error(
            source,
            python_type="ZeroDivisionError",
            contains=(
                "Qaybinta eber (0) lama sameyn karo.",
                'File "<test>", line 7, in <module>',
                "xisaabi(10)",
                'File "<test>", line 5, in xisaabi',
                "soo_celi qaybi(x, 0)",
                'File "<test>", line 2, in qaybi',
                "soo_celi a / b",
            ),
        )
        self.assertEqual(
            [frame.name for frame in error.frames],
            ["<module>", "xisaabi", "qaybi"],
        )

    def test_static_errors_keep_original_line_and_caret(self) -> None:
        error, _ = self.assert_ak_error(
            'magac = "Akuu"\nhaddii Run\n    daabac(magac)\n',
            error_type=AkuuSyntaxError,
            contains=(
                "Qaab-dhismeed khaldan",
                'File "<test>", line 2',
                "haddii Run",
                "^",
            ),
        )
        self.assertEqual(error.lineno, 2)

    def test_unrecognized_attribute_is_somali_attribute_error(self) -> None:
        self.assert_ak_error(
            "x = [1, 2]\ndaabac(x.missing)\n",
            python_type="AttributeError",
            contains=(
                "Sifada 'missing' lagama helin nooca 'list'.",
                "(AttributeError)",
                'File "<test>", line 2, in <module>',
            ),
        )


# ---------------------------------------------------------------------------
# Security, limits, and regressions
# ---------------------------------------------------------------------------


class V02SecurityTests(V02TestCase):
    def test_method_allowlists_are_exact_and_narrow(self) -> None:
        self.assertEqual(
            _METHOD_ALLOWLIST[str],
            frozenset(
                {
                    "capitalize", "casefold", "center", "count", "endswith",
                    "expandtabs", "find", "index", "isalnum", "isalpha",
                    "isascii", "isdecimal", "isdigit", "isidentifier", "islower",
                    "isnumeric", "isprintable", "isspace", "istitle", "isupper",
                    "join", "ljust", "lower", "lstrip", "partition",
                    "removeprefix", "removesuffix", "replace", "rfind", "rindex",
                    "rjust", "rpartition", "rsplit", "rstrip", "split",
                    "splitlines", "startswith", "strip", "swapcase", "title",
                    "upper", "zfill",
                }
            ),
        )
        self.assertEqual(
            _METHOD_ALLOWLIST[list],
            frozenset(
                {
                    "append", "clear", "copy", "count", "extend", "index",
                    "insert", "pop", "remove", "reverse", "sort",
                }
            ),
        )
        self.assertEqual(_METHOD_ALLOWLIST[tuple], frozenset({"count", "index"}))
        self.assertEqual(
            _METHOD_ALLOWLIST[dict],
            frozenset(
                {
                    "clear", "copy", "get", "items", "keys", "pop", "popitem",
                    "setdefault", "update", "values",
                }
            ),
        )
        self.assertEqual(
            _METHOD_ALLOWLIST[set],
            frozenset(
                {
                    "add", "clear", "copy", "difference", "difference_update",
                    "discard", "intersection", "intersection_update",
                    "isdisjoint", "issubset", "issuperset", "pop", "remove",
                    "symmetric_difference", "symmetric_difference_update",
                    "union", "update",
                }
            ),
        )
        self.assertEqual(
            _METHOD_ALLOWLIST[frozenset],
            frozenset(
                {
                    "copy", "difference", "intersection", "isdisjoint",
                    "issubset", "issuperset", "symmetric_difference", "union",
                }
            ),
        )
        self.assertEqual(set(_METHOD_ALLOWLIST), {str, list, tuple, dict, set, frozenset})

    def test_method_allowlist_rejects_forbidden_and_private_names(self) -> None:
        for obj in ([], (), {}, set(), "abc", 1, 1.5, True, None, b"bytes"):
            for name in (
                "__class__", "__dict__", "__getattr__", "__len__", "_private",
                "format", "format_map", "fromkeys", "append", "sort", "update",
            ):
                with self.subTest(obj=type(obj).__name__, name=name):
                    if name == "append" and isinstance(obj, list):
                        continue
                    if name == "sort" and isinstance(obj, list):
                        continue
                    if name == "update" and isinstance(obj, (dict, set)):
                        continue
                    self.assertFalse(method_allowed(obj, name))
        self.assertTrue(method_allowed([], "sort"))
        self.assertTrue(method_allowed({}, "update"))
        self.assertTrue(method_allowed(set(), "remove"))

    def test_private_and_dunder_access_is_rejected_statically_for_new_types(self) -> None:
        for source in (
            "x = [].__class__\n",
            "x = {}.__class__\n",
            "x = ().__class__\n",
            'x = "".__class__\n',
            "x = {1}.__class__\n",
            "x = [1].sort.__self__\n",
            'x = "abc".upper.__globals__\n',
            "d = {}\nx = d.update.__call__\n",
            "d = {}\nx = d.keys().__class__\n",
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    SecurityError,
                    contains=("private/dunder attributes",),
                )

    def test_lambda_and_comprehension_keys_use_controlled_callables(self) -> None:
        # 0.6.0 deliberately adds interpreter-owned lambdas and collection
        # comprehensions.  These formerly rejected 0.2.0 spellings now route
        # through the same controlled key-callable path as named functions.
        self.assertEqual(
            self.run_ak("x = [1, 2]\nx.sort(key=lambda v: -v)\ndaabac(x)\n"),
            "[2, 1]\n",
        )
        self.assertEqual(
            self.run_ak("x = [3, 1, 2]\ndaabac(sorted([v * 2 for v in x]))\n"),
            "[2, 4, 6]\n",
        )

    def test_key_arguments_must_be_wrapped_callables(self) -> None:
        for source, label in (
            ("x = [1, 2]\nx.sort(key=1)\n", "sort() key"),
            ('daabac(sorted([1, 2], key="len"))\n', "sorted() key"),
            ("daabac(min([1, 2], key=[]))\n", "min() key"),
            ("daabac(max([1, 2], key=None))\n", "max() key"),
        ):
            with self.subTest(source=source):
                if "key=None" in source:
                    self.assertEqual(self.run_ak(source), "2\n")
                else:
                    self.assert_ak_error(
                        source,
                        python_type="TypeError",
                        contains=(
                            "Nooca xogta lama jaanqaadayo.",
                            label,
                            "waa inuu noqdaa shaqo la wici karo",
                        ),
                    )
        self.assertEqual(
            self.run_ak(
                'daabac(sorted(["bbb", "a", "cc"], key=len))\n'
                'daabac(min(["bbb", "a", "cc"], key=len))\n'
                'daabac(max(["bbb", "a", "cc"], key=len))\n'
            ),
            "['a', 'cc', 'bbb']\na\nbbb\n",
        )

    def test_dict_keys_view_is_inert(self) -> None:
        self.assert_ak_error(
            'd = {"a": 1}\nk = d.keys()\ndaabac(k.__class__)\n',
            SecurityError,
            contains=("private/dunder attributes",),
        )
        self.assert_ak_error(
            'd = {"a": 1}\nk = d.keys()\ndaabac(k.append(1))\n',
            python_type="AttributeError",
            contains=("lagama helin nooca 'dict_keys'",),
        )
        self.assertEqual(
            self.run_ak(
                'd = {"a": 1}\nk = d.keys()\n'
                'daabac(len(k), list(k), "a" gudaha k)\n'
            ),
            "1 ['a'] True\n",
        )

    def test_no_host_execution_or_reflection_helpers_exist(self) -> None:
        for name in (
            "eval", "exec", "compile", "open", "getattr", "setattr", "delattr",
            "hasattr", "globals", "locals", "vars", "dir", "type", "object",
            "__import__", "importlib", "os", "sys", "breakpoint",
            "frozenset", "bytes", "memoryview", "iter", "next",
        ):
            with self.subTest(name=name):
                self.assert_ak_error(
                    f"daabac({name})\n",
                    python_type="NameError",
                    contains=("Variable aan jirin.", f"Magac '{name}' lama aqoonsan."),
                )
        self.assertNotIn("eval", BUILTIN_NAMES)
        self.assertNotIn("exec", BUILTIN_NAMES)
        self.assertNotIn("compile", BUILTIN_NAMES)
        self.assertEqual(len(BUILTIN_NAMES), 25)

    def test_attribute_assignment_still_rejected_for_collection_helpers(self) -> None:
        for source in (
            "x = [1]\nx.sort = 5\n",
            'd = {}\nd.get = 5\n',
            "x = [1]\ndel x.sort\n",
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    UnsupportedFeatureError,
                    contains=("attribute assignment/deletion",),
                )

    def test_guard_errors_do_not_partially_mutate_sets(self) -> None:
        for source, expected in (
            (
                "s = set(range(15))\ns.update(range(15, 30))\n",
                set(range(15)),
            ),
            (
                "s = set(range(15))\ns.symmetric_difference_update(range(15, 30))\n",
                set(range(15)),
            ),
            (
                "s = set(range(20))\ns.update(range(20, 22))\n",
                set(range(20)),
            ),
        ):
            with self.subTest(source=source):
                _, interpreter = self.assert_ak_error(
                    source,
                    ExecutionLimitError,
                    contains=("Xadka dhererka xogta (20) ayaa la gaaray.",),
                    limits=SMALL_LIMITS,
                )
                self.assertEqual(self.module_value(interpreter, "s"), expected)

    def test_inplace_set_methods_mutate_aliases_and_respect_limits(self) -> None:
        source = (
            "s = {1, 2}\nalias = s\n"
            "s.update([2, 3], [4])\n"
            "daabac(sorted(alias), alias is s)\n"
            "s.difference_update([1])\n"
            "s.intersection_update([2, 3, 9])\n"
            "daabac(sorted(s))\n"
            "s.symmetric_difference_update([3, 5])\n"
            "daabac(sorted(s))\n"
            "daabac(sorted(s.union([7])), sorted(s.difference([2])), sorted(s.intersection([2, 9])))\n"
        )
        self.assertEqual(
            self.run_ak(source),
            "[1, 2, 3, 4] True\n[2, 3]\n[2, 5]\n[2, 5, 7] [5] [2]\n",
        )
        self.assert_ak_error(
            "s = set(range(15))\ns.update(range(15, 30))\n",
            ExecutionLimitError,
            contains=("Xadka dhererka xogta (20) ayaa la gaaray.",),
            limits=SMALL_LIMITS,
        )
        self.assertEqual(
            self.run_ak(
                "s = set(range(20))\ns.update(range(20))\n"
                "s.intersection_update(range(20))\n"
                "daabac(len(s))\n",
                limits=SMALL_LIMITS,
            ),
            "20\n",
        )

    def test_limits_still_apply_to_new_operations(self) -> None:
        self.assert_ak_error(
            "shaqo key(x):\n"
            "    soo_celi x\n"
            "x = [3, 1, 2]\n"
            "x.sort(key=key)\n",
            ExecutionLimitError,
            contains=(
                "Xadka tallaabooyinka fulinta (15) ayaa la gaaray.",
                'File "<test>", line 4, in <module>',
                "x.sort(key=key)",
            ),
            limits=ExecutionLimits(max_steps=15),
        )
        self.assert_ak_error(
            "daabac(10 ** 100000)\n",
            ExecutionLimitError,
            contains=("Xadka exponent-ka power-ka",),
        )
        self.assert_ak_error(
            "d = dict(zip(range(10), range(10)))\ndaabac(len(d))\n",
            ExecutionLimitError,
            contains=("Xadka dhererka xogta (5) ayaa la gaaray.",),
            limits=ExecutionLimits(max_sequence_length=5),
        )


class V02RegressionTests(V02TestCase):
    def test_version_is_0_4_0_everywhere(self) -> None:
        self.assertEqual(AKUUPY_VERSION, "0.6.1")
        self.assertEqual(akuupy.__version__, "0.6.1")

    def test_keyword_registry_has_0_3_additions(self) -> None:
        self.assertEqual(len(TRANSLATION_MAP), 21)
        self.assertEqual(TRANSLATION_MAP["daabac"], "print")
        self.assertEqual(TRANSLATION_MAP["haddii_kale_haddii"], "elif")
        self.assertEqual(TRANSLATION_MAP["Run"], "True")
        self.assertEqual(TRANSLATION_MAP["fasal"], "class")
        self.assertEqual(TRANSLATION_MAP["isku_day"], "try")
        self.assertEqual(TRANSLATION_MAP["haddii_qalad_dhaco"], "except")
        self.assertEqual(TRANSLATION_MAP["ugu_dambayn"], "finally")
        self.assertEqual(TRANSLATION_MAP["tuur_qalad"], "raise")
        self.assertEqual(TRANSLATION_MAP["soo_geli"], "import")

    def test_builtin_names_are_unchanged(self) -> None:
        self.assertEqual(
            BUILTIN_NAMES,
            (
                "print", "input", "len", "range", "int", "float", "str",
                "bool", "list", "tuple", "dict", "set", "abs", "round", "chr",
                "ord", "any", "all", "sum", "min", "max", "sorted", "reversed",
                "enumerate", "zip",
            ),
        )

    def test_v01_programs_still_run(self) -> None:
        source = (
            'magac = "Akuu"\n'
            'haddii magac == "Akuu":\n'
            '    daabac("Soo dhawoow!")\n'
            "haddii_kale:\n"
            '    daabac("Lama aqoonsan")\n'
            "\n"
            "shaqo fib(n):\n"
            "    haddii n < 2:\n"
            "        soo_celi n\n"
            "    soo_celi fib(n - 1) + fib(n - 2)\n"
            "\n"
            "natiijo = []\n"
            "ku_celi i gudaha range(8):\n"
            "    natiijo.append(fib(i))\n"
            "daabac(natiijo)\n"
            "\n"
            'daabac(f"qiimaha: {1 + 2 haddii Run haddii_kale 0}")\n'
        )
        self.assertEqual(
            self.run_ak(source),
            "Soo dhawoow!\n"
            "[0, 1, 1, 2, 3, 5, 8, 13]\n"
            "qiimaha: 3\n",
        )

    def test_unsupported_features_remain_rejected(self) -> None:
        for source, feature in (
            ("from os import path\n", "import"),
            ("x = (i for i in range(3))\n", "generator expression"),
            ("async def f():\n    pass\n", "async"),
            ("with x:\n    pass\n", "with"),
            ("def f() -> int:\n    return 1\n", "type annotations"),
            ("@decorator\ndef f():\n    pass\n", "decorators"),
        ):
            with self.subTest(source=source):
                self.assert_ak_error(
                    source,
                    UnsupportedFeatureError,
                    contains=("Maanta lama taageero:",),
                )

    def test_interpreter_reuse_with_v02_features(self) -> None:
        interpreter, stdout = self.make_interpreter()
        interpreter.run('x = [3, 1, 2]\nx.sort()\ndaabac(x)\n')
        self.assertIsNotNone(interpreter.module_env)
        self.assertEqual(interpreter.module_env.values["x"], [1, 2, 3])
        interpreter.run('d = {"a": 1}\ndaabac(d.get("a"))\n')
        self.assertEqual(stdout.getvalue(), "[1, 2, 3]\n1\n")
        self.assertNotIn("x", interpreter.module_env.values)
        self.assertEqual(interpreter.module_env.values["d"], {"a": 1})

    def test_check_does_not_execute_new_features(self) -> None:
        interpreter, stdout = self.make_interpreter()
        interpreter.check(
            'x = [1]\nx.sort()\ndaabac("MA DHACIN")\n'
        )
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("x.sort()", interpreter.translated_source)


if __name__ == "__main__":
    unittest.main()
