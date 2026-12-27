"""Command-line interface for AkuuPy.

Commands
--------
``akuupy run FILE``        translate, validate, and execute a ``.ak`` file
``akuupy translate FILE``  print the translated Python source
``akuupy check FILE``      translate/validate/analyze without executing
``akuupy keywords``         list the Somali keyword registry

The same CLI is available as ``python -m akuupy ...`` and ``python main.py ...``
from the project root.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .diagnostics import Diagnostic, diagnostic_from_error, diagnostic_from_os_error
from .errors import AkuuError
from .interpreter import Interpreter
from .keywords import AKUUPY_VERSION, KEYWORD_SPECS
from ._runtime import ExecutionLimits
from .tracing import TraceEvent
from .translator import translate_with_details


def _positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"'{text}' ma aha tiro sax ah (integer).") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError("Qiimuhu waa inuu ka weyn yahay 0.")
    return value


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="akuupy",
        description=(
            f"AkuuPy {AKUUPY_VERSION} — luuqad barnaamijeed Somali/English ah oo "
            "Python ku salaysan (token-aware translator + safe AST interpreter)."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"akuupy {AKUUPY_VERSION}",
    )
    subparsers = parser.add_subparsers(
        dest="command", required=True, metavar="<command>"
    )

    run_parser = subparsers.add_parser(
        "run", help="Fuli (execute) fayl .ak ah.", description="Translate, validate, and execute an AkuuPy file."
    )
    run_parser.add_argument("file", help="Faylka .ak ee la fulinayo (UTF-8).")
    run_parser.add_argument(
        "--module-root",
        default=None,
        metavar="DIR",
        help=(
            "Daaqadda la oggolaaday ee module-yada .ak (default: daaqadda "
            "faylka la fulinayo)."
        ),
    )
    run_parser.add_argument(
        "--max-steps",
        type=_positive_int,
        default=None,
        metavar="N",
        help="Xadka tallaabooyinka fulinta (default: 1000000).",
    )
    run_parser.add_argument(
        "--max-recursion",
        type=_positive_int,
        default=None,
        metavar="N",
        help="Xadka recursion-ka shaqooyinka (default: 100).",
    )
    run_parser.add_argument(
        "--max-sequence-length",
        type=_positive_int,
        default=None,
        metavar="N",
        help="Xadka dhererka xogta (str/list/tuple/dict/set; default: 1000000).",
    )
    run_parser.add_argument(
        "--max-integer-bits",
        type=_positive_int,
        default=None,
        metavar="N",
        help="Xadka cabbirka tirooyinka saxda ah (bits; default: 1000000).",
    )
    run_parser.add_argument(
        "--max-power-exponent",
        type=_positive_int,
        default=None,
        metavar="N",
        help="Xadka exponent-ka ** (default: 10000).",
    )
    run_parser.add_argument(
        "--show-translation",
        action="store_true",
        help="Soo bandhig Python-ka la turjumay ka dib fulinta.",
    )
    run_parser.add_argument(
        "--trace",
        action="store_true",
        help=(
            "Daabac dhacdooyinka fulinta (call/line/return/exception) stderr-ka "
            "iyo khadka .ak ee asalka ah."
        ),
    )
    run_parser.set_defaults(handler=_cmd_run)

    translate_parser = subparsers.add_parser(
        "translate",
        help="Turjum (translate) fayl .ak ah oo u soo bandhig Python-ka.",
        description="Print the translated Python source for an AkuuPy file.",
    )
    translate_parser.add_argument("file", help="Faylka .ak ee la turjumayo (UTF-8).")
    translate_parser.set_defaults(handler=_cmd_translate)

    check_parser = subparsers.add_parser(
        "check",
        help="Hubi qaab-dhismeedka iyo amniga fayl .ak ah (ma fuliyo).",
        description=(
            "Translate, parse, validate, and analyze one or more AkuuPy files "
            "without executing them."
        ),
    )
    check_parser.add_argument(
        "files",
        nargs="+",
        metavar="file",
        help="Faylka .ak ee la hubinayo (UTF-8); mid ama ka badan.",
    )
    check_parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help=(
            "Soo bandhig diagnostics qaab JSON ah (waxaa ku jira khadadka "
            "source-ka ee faylasha la hubiyay)."
        ),
    )
    check_parser.set_defaults(handler=_cmd_check)

    keywords_parser = subparsers.add_parser(
        "keywords",
        help="Liiska keyword-yada AkuuPy iyo Python-ka u dhigma.",
        description="List all AkuuPy keywords and their Python equivalents.",
    )
    keywords_parser.set_defaults(handler=_cmd_keywords)

    return parser


def _read_source(path_text: str) -> str:
    # Decode bytes directly so line endings (LF/CRLF) are preserved exactly.
    return Path(path_text).read_bytes().decode("utf-8-sig")


def _write_stdout_exact(text: str) -> None:
    """Write *text* to stdout without newline translation.

    ``sys.stdout`` in text mode converts ``\\n`` to ``\\r\\n`` on Windows, which
    would turn CRLF line endings into ``\\r\\r\\n`` and alter LF-only translated
    output.  Writing through the underlying binary buffer keeps the translated
    source byte-faithful; in-process streams such as ``io.StringIO`` (which
    have no ``buffer``) fall back to normal text writes.
    """

    stream = sys.stdout
    buffer = getattr(stream, "buffer", None)
    if buffer is None:
        stream.write(text)
        return
    stream.flush()
    buffer.write(text.encode("utf-8"))
    buffer.flush()


def _trace_printer(event: TraceEvent) -> None:
    """Write one trace event to stderr without touching program stdout."""

    print(event.format(), file=sys.stderr)


def _cmd_run(args: argparse.Namespace) -> int:
    limits_values: dict[str, int] = {}
    for argument_name, field_name in (
        ("max_steps", "max_steps"),
        ("max_recursion", "max_recursion_depth"),
        ("max_sequence_length", "max_sequence_length"),
        ("max_integer_bits", "max_integer_bits"),
        ("max_power_exponent", "max_power_exponent"),
    ):
        value = getattr(args, argument_name)
        if value is not None:
            limits_values[field_name] = value

    source = _read_source(args.file)
    module_root = (
        Path(args.module_root).resolve()
        if args.module_root is not None
        else Path(args.file).resolve().parent
    )
    interpreter = Interpreter(
        limits=ExecutionLimits(**limits_values),
        module_root=module_root,
        trace_hook=_trace_printer if args.trace else None,
    )
    interpreter.run(source, filename=args.file)

    if args.show_translation:
        footer = (
            "\n--- Qoraalka Python-ka ee la turjumay (translated Python) ---\n"
        )
        if not interpreter.translated_source.endswith("\n"):
            footer += "\n"
        _write_stdout_exact(footer + interpreter.translated_source)
    return 0


def _cmd_translate(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    result = translate_with_details(source, filename=args.file)
    _write_stdout_exact(result.translated)
    return 0


def _check_file(filename: str) -> None:
    source = _read_source(filename)
    interpreter = Interpreter()
    interpreter.check(source, filename=filename)


def _cmd_check(args: argparse.Namespace) -> int:
    if getattr(args, "json_output", False):
        passed: list[str] = []
        diagnostics: list[Diagnostic] = []
        for filename in args.files:
            try:
                _check_file(filename)
            except AkuuError as exc:
                diagnostics.append(diagnostic_from_error(exc))
            except (OSError, UnicodeDecodeError) as exc:
                diagnostics.append(diagnostic_from_os_error(exc, filename))
            else:
                passed.append(filename)
        payload = {
            "ok": not diagnostics,
            "files_checked": len(args.files),
            "error_count": len(diagnostics),
            "passed": passed,
            "diagnostics": [item.to_dict() for item in diagnostics],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if diagnostics else 0

    failed = False
    for filename in args.files:
        try:
            _check_file(filename)
        except AkuuError as exc:
            print(exc.format(), file=sys.stderr)
            failed = True
        except (OSError, UnicodeDecodeError) as exc:
            print(
                f"Khalad fayl: lama akhri karo '{filename}': {exc}",
                file=sys.stderr,
            )
            failed = True
        else:
            print(f"Waa sax: {filename}")
    return 1 if failed else 0


def _cmd_keywords(args: argparse.Namespace) -> int:
    headers = ("Keyword", "Python", "Category", "Sharraxaad")
    rows = [
        (spec.akuu, spec.python, spec.category, spec.description)
        for spec in KEYWORD_SPECS
    ]
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        for index in range(3)
    ]
    header_line = (
        f"{headers[0]:<{widths[0]}}  {headers[1]:<{widths[1]}}  "
        f"{headers[2]:<{widths[2]}}  {headers[3]}"
    )
    print(header_line)
    print("-" * len(header_line))
    for akuu, python, category, description in rows:
        print(
            f"{akuu:<{widths[0]}}  {python:<{widths[1]}}  "
            f"{category:<{widths[2]}}  {description}"
        )
    return 0


def _prefer_utf8_stdio() -> None:
    """Use UTF-8 for redirected stdio so Somali/diacritic text is not garbled.

    On Windows, redirected stdout/stderr default to the legacy ANSI code page
    unless Python is in UTF-8 mode.  AkuuPy source files are UTF-8 and the
    examples/comments contain non-ASCII characters, so the CLI asks Python's
    text streams to use UTF-8 when they are not already doing so.  Console
    streams and in-process StringIO replacements are left untouched.
    """

    for stream in (sys.stdin, sys.stdout, sys.stderr):
        encoding = getattr(stream, "encoding", None)
        if not encoding or encoding.lower().replace("_", "-") in ("utf-8", "utf8"):
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def main(argv: Sequence[str] | None = None) -> int:
    """Run the AkuuPy CLI and return a process exit code."""

    _prefer_utf8_stdio()
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except BrokenPipeError:
        return 0
    except AkuuError as exc:
        print(exc.format(), file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        target = getattr(args, "file", None)
        if target is None:
            target = ", ".join(getattr(args, "files", ()) or ())
        print(f"Khalad fayl: lama akhri karo '{target}': {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nWaa la joojiyay (KeyboardInterrupt).", file=sys.stderr)
        return 130


__all__ = ["main"]
