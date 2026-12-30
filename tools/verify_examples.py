#!/usr/bin/env python3
"""Verify every AkuuPy example with ``check`` and both CLI entry points.

All ``examples/**/*.ak`` files are statically checked.  Every example except
helper modules listed in ``EXCLUDED_RUNNABLE`` is then executed twice:

* ``python main.py run <file>``
* ``python -m akuupy run <file>``

Both invocations must exit 0 and produce byte-identical stdout.  The script is
stdlib-only and works from a repository checkout or an extracted release
archive (pass ``--root`` to point at the archive root).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

# Helper modules imported by another example, not standalone programs.
EXCLUDED_RUNNABLE = {"examples/modules/xisaab.ak"}


class VerificationError(RuntimeError):
    pass


def _run(
    root: Path,
    args: list[str],
    *,
    input_bytes: bytes = b"",
) -> subprocess.CompletedProcess[bytes]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, *args],
        cwd=str(root),
        env=env,
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def _display(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").strip()


def verify_examples(root: Path) -> tuple[int, int]:
    root = root.resolve()
    main_py = root / "main.py"
    examples_dir = root / "examples"
    if not main_py.is_file():
        raise VerificationError(f"main.py not found under {root}")
    if not examples_dir.is_dir():
        raise VerificationError(f"examples/ directory not found under {root}")

    files = sorted(examples_dir.rglob("*.ak"))
    if not files:
        raise VerificationError("no .ak example files found")

    relative = [path.relative_to(root).as_posix() for path in files]
    checked = _run(root, ["main.py", "check", *relative])
    if checked.returncode != 0:
        raise VerificationError(
            "example check failed:\n"
            f"{_display(checked.stdout)}\n{_display(checked.stderr)}"
        )

    runnable = [
        rel for rel in relative if rel not in EXCLUDED_RUNNABLE
    ]
    for rel in runnable:
        # hello.ak reads one name; extra stdin is ignored by other examples.
        stdin_bytes = b"Akuu\n"
        first = _run(root, ["main.py", "run", rel], input_bytes=stdin_bytes)
        if first.returncode != 0:
            raise VerificationError(
                f"`python main.py run {rel}` failed ({first.returncode}):\n"
                f"{_display(first.stdout)}\n{_display(first.stderr)}"
            )
        second = _run(
            root, ["-m", "akuupy", "run", rel], input_bytes=stdin_bytes
        )
        if second.returncode != 0:
            raise VerificationError(
                f"`python -m akuupy run {rel}` failed ({second.returncode}):\n"
                f"{_display(second.stdout)}\n{_display(second.stderr)}"
            )
        if first.stdout != second.stdout:
            raise VerificationError(
                f"CLI entries produced different stdout for {rel}"
            )
    return len(files), len(runnable)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Project or extracted-archive root (default: repository root).",
    )
    args = parser.parse_args(argv)
    try:
        checked, ran = verify_examples(args.root)
    except VerificationError as exc:
        print(f"Example verification failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Examples verified: {checked} files checked, {ran} runnable examples "
        "executed through both CLI entries with identical stdout."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
