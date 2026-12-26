"""Tests for the token-aware AkuuPy translator."""

from __future__ import annotations

import unittest

from akuupy.errors import TranslationError
from akuupy.keywords import KEYWORDS, TRANSLATION_MAP
from akuupy.translator import translate, translate_with_details


class TranslatorKeywordTests(unittest.TestCase):
    def test_every_registered_keyword_translates_in_context(self) -> None:
        cases = [
            ('daabac("x")', 'print("x")'),
            ('geli("x")', 'input("x")'),
            ("haddii x:\n    pass\n", "if x:\n    pass\n"),
            ("haddii x:\n    pass\nhaddii_kale:\n    pass\n", "if x:\n    pass\nelse:\n    pass\n"),
            ("haddii x:\n    pass\nhaddii_kale_haddii y:\n    pass\n", "if x:\n    pass\nelif y:\n    pass\n"),
            ("inta x:\n    pass\n", "while x:\n    pass\n"),
            ("ku_celi x gudaha y:\n    pass\n", "for x in y:\n    pass\n"),
            ("shaqo f():\n    pass\n", "def f():\n    pass\n"),
            ("shaqo f():\n    soo_celi 1\n", "def f():\n    return 1\n"),
            ("x = Run\n", "x = True\n"),
            ("x = Been\n", "x = False\n"),
            ("x = a iyo b\n", "x = a and b\n"),
            ("x = a ama b\n", "x = a or b\n"),
            ("x = ma a\n", "x = not a\n"),
            ("fasal A:\n    pass\n", "class A:\n    pass\n"),
            ("isku_day:\n    pass\nhaddii_qalad_dhaco:\n    pass\n", "try:\n    pass\nexcept:\n    pass\n"),
            ("isku_day:\n    pass\nugu_dambayn:\n    pass\n", "try:\n    pass\nfinally:\n    pass\n"),
            ("tuur_qalad ValueError('x')\n", "raise ValueError('x')\n"),
            ("soo_geli xisaab\n", "import xisaab\n"),
        ]
        self.assertEqual(set(TRANSLATION_MAP), set(KEYWORDS))
        covered = {"daabac", "geli", "haddii", "haddii_kale", "haddii_kale_haddii",
                   "inta", "ku_celi", "gudaha", "shaqo", "soo_celi", "Run", "Been",
                   "iyo", "ama", "ma", "fasal", "isku_day", "haddii_qalad_dhaco",
                   "ugu_dambayn", "tuur_qalad", "soo_geli"}
        self.assertEqual(covered, set(KEYWORDS))
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(translate(source), expected)

    def test_readme_example(self) -> None:
        source = (
            'magac = "Akuu"\n'
            "\n"
            'haddii magac == "Akuu":\n'
            '    daabac("Soo dhawoow!")\n'
            "haddii_kale:\n"
            '    daabac("Lama aqoonsan")\n'
        )
        expected = (
            'magac = "Akuu"\n'
            "\n"
            'if magac == "Akuu":\n'
            '    print("Soo dhawoow!")\n'
            "else:\n"
            '    print("Lama aqoonsan")\n'
        )
        self.assertEqual(translate(source), expected)


class TranslatorSafetyTests(unittest.TestCase):
    def test_strings_and_comments_are_never_rewritten(self) -> None:
        source = (
            '# haddii daabac("Run") iyo "ma"\n'
            'cabbir = "haddii_kale ma daabac, Run iyo Been"\n'
            "x = 'shaqo soo_celi geli'\n"
        )
        result = translate_with_details(source)
        self.assertEqual(result.translated, source)
        self.assertEqual(result.replacements, ())
        self.assertFalse(result.changed)

    def test_attribute_names_after_dot_are_preserved(self) -> None:
        source = "x = obj.ma iyo obj . daabac\n"
        expected = "x = obj.ma and obj . daabac\n"
        self.assertEqual(translate(source), expected)

    def test_fstring_text_is_preserved_but_expressions_are_translated(self) -> None:
        source = 'daabac(f"daabac {magac} iyo {daabac(magac)} {obj.ma}")\n'
        expected = 'print(f"daabac {magac} iyo {print(magac)} {obj.ma}")\n'
        self.assertEqual(translate(source), expected)

    def test_substrings_of_identifiers_are_not_changed(self) -> None:
        source = "haddii_kale_haddii_2 = daabacdaabac + maalin + inta_yar\n"
        self.assertEqual(translate(source), source)

    def test_mixed_somali_and_english_keywords(self) -> None:
        source = (
            "def salaam(magac, x = Run):\n"
            "    if magac iyo x:\n"
            "        daabac('Salaan')\n"
            "    else:\n"
            "        return Been\n"
        )
        expected = (
            "def salaam(magac, x = True):\n"
            "    if magac and x:\n"
            "        print('Salaan')\n"
            "    else:\n"
            "        return False\n"
        )
        self.assertEqual(translate(source), expected)

    def test_indentation_and_crlf_line_endings_are_preserved(self) -> None:
        source = "haddii Run:\r\n\tdaabac('x')  # haddii\r\n\tma Been\r\n"
        expected = "if True:\r\n\tprint('x')  # haddii\r\n\tnot False\r\n"
        self.assertEqual(translate(source), expected)

    def test_blank_lines_leading_whitespace_and_no_final_newline(self) -> None:
        source = "   \n\t# comment\nhaddii Run:\n    daabac('ok')"
        expected = "   \n\t# comment\nif True:\n    print('ok')"
        self.assertEqual(translate(source), expected)


class TranslatorMetadataTests(unittest.TestCase):
    def test_replacement_metadata_matches_tokens(self) -> None:
        source = "haddii Run:\n    daabac('x')\n"
        result = translate_with_details(source, filename="demo.ak")
        self.assertTrue(result.changed)
        self.assertEqual(result.replacement_count, 3)
        self.assertEqual(result.filename, "demo.ak")
        self.assertEqual(
            [(r.akuu, r.python, r.lineno, r.column) for r in result.replacements],
            [("haddii", "if", 1, 0), ("Run", "True", 1, 7), ("daabac", "print", 2, 4)],
        )
        self.assertEqual(result.original, source)

    def test_multiline_strings_keep_line_numbering(self) -> None:
        source = 'qoraal = """haddii\nRun\n"""\nhaddii Run:\n    daabac(qoraal)\n'
        expected = 'qoraal = """haddii\nRun\n"""\nif True:\n    print(qoraal)\n'
        result = translate_with_details(source)
        self.assertEqual(result.translated, expected)
        self.assertEqual([r.lineno for r in result.replacements], [4, 4, 5])

    def test_empty_source(self) -> None:
        result = translate_with_details("")
        self.assertEqual(result.translated, "")
        self.assertFalse(result.changed)

    def test_non_string_input_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            translate(None)  # type: ignore[arg-type]


class TranslatorErrorTests(unittest.TestCase):
    def test_unterminated_string_reports_original_source(self) -> None:
        with self.assertRaises(TranslationError) as caught:
            translate('daabac("hello)\n', filename="broken.ak")
        error = caught.exception
        self.assertEqual(error.filename, "broken.ak")
        self.assertEqual(error.lineno, 1)
        self.assertIn('File "broken.ak", line 1', error.format())
        self.assertIn("Lambarrada", error.format())
        self.assertIn('daabac("hello)', error.format())

    def test_bad_indentation_reports_line(self) -> None:
        source = "haddii Run:\n  daabac(1)\n daabac(2)\n"
        with self.assertRaises(TranslationError) as caught:
            translate(source, filename="indent.ak")
        error = caught.exception
        self.assertEqual(error.lineno, 3)
        self.assertEqual(error.source_line, " daabac(2)")
        self.assertEqual(error.column, 10)


if __name__ == "__main__":
    unittest.main()
