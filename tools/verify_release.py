#!/usr/bin/env python3
"""Verify a built AkuuPy release archive without third-party dependencies.

Checks include:

* gzip/tar readability and a single ``AkuuPy-<version>/`` root;
* only regular files and directories (no links or devices) and safe paths;
* no ``.git``, caches, bytecode, build output, or private-key material;
* required release files are present;
* when run in a git checkout, the archive file list matches tracked files;
* clean extraction into a temporary directory, followed by an import/version
  check, both CLI entry points, the full test suite, and example verification
  (the latter two can be skipped with ``--skip-tests``/``--skip-examples``).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

FORBIDDEN_PARTS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".venv",
    "venv",
    ".env",
}
FORBIDDEN_SUFFIXES = (".pyc", ".pyo", ".pyd", ".so", ".dll", ".pem", ".key")

REQUIRED_FILES = (
    "main.py",
    "akuupy/__init__.py",
    "akuupy/keywords.py",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "docs/RELEASE_CHECKLIST.md",
    "docs/roadmap/AkuuPy-0.6.0-PLAN.md",
    "docs/roadmap/AkuuPy-0.6.1-PLAN.md",
    "tests/__init__.py",
    "tests/test_v06_features.py",
    ".github/workflows/ci.yml",
    "tools/benchmarks.py",
    "tools/build_release.py",
    "tools/verify_examples.py",
    "tools/verify_release.py",
    "examples/hello.ak",
)


class VerificationError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_version(root: Path) -> str:
    text = (root / "akuupy" / "keywords.py").read_text(encoding="utf-8")
    match = re.search(
        r'^AKUUPY_VERSION\s*=\s*"([^"]+)"', text, re.MULTILINE
    )
    if match is None:
        raise VerificationError("could not read AKUUPY_VERSION")
    return match.group(1)


def _check_member(name: str, version: str) -> str:
    prefix = f"AkuuPy-{version}/"
    pure = PurePosixPath(name)
    if pure.is_absolute() or ".." in pure.parts:
        raise VerificationError(f"unsafe archive path: {name!r}")
    if not name.startswith(prefix):
        raise VerificationError(f"archive entry outside root: {name!r}")
    relative = name[len(prefix):]
    if not relative:
        raise VerificationError("archive contains an empty-root file")
    parts = relative.split("/")
    if any(part in FORBIDDEN_PARTS for part in parts):
        raise VerificationError(f"forbidden archive path: {name!r}")
    if relative.endswith(FORBIDDEN_SUFFIXES) or relative.endswith(
        ".env"
    ) or parts[-1].startswith(".env."):
        raise VerificationError(f"forbidden archive file: {name!r}")
    return relative


def _git_tracked(root: Path) -> set[str] | None:
    if not (root / ".git").exists():
        return None
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        return None
    return {
        raw.decode("utf-8")
        for raw in result.stdout.split(b"\0")
        if raw
    }


def inspect_archive(
    archive: Path, version: str, root: Path, compare_git: bool
) -> list[str]:
    if not archive.is_file():
        raise VerificationError(f"archive not found: {archive}")
    prefix = f"AkuuPy-{version}/"
    files: list[str] = []
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        if not members:
            raise VerificationError("archive is empty")
        for member in members:
            if not (member.isfile() or member.isdir()):
                raise VerificationError(
                    f"unsupported archive member type: {member.name!r}"
                )
            relative = _check_member(member.name, version)
            if member.isdir():
                continue
            if member.size < 0:
                raise VerificationError(f"negative size: {member.name!r}")
            files.append(relative)
    if len(files) != len(set(files)):
        raise VerificationError("archive contains duplicate file entries")
    file_set = set(files)
    missing = sorted(set(REQUIRED_FILES) - file_set)
    if missing:
        raise VerificationError(
            "archive is missing required files: " + ", ".join(missing)
        )
    if compare_git:
        tracked = _git_tracked(root)
        if tracked is not None:
            missing_from_archive = sorted(tracked - file_set)
            extra_in_archive = sorted(file_set - tracked)
            if missing_from_archive or extra_in_archive:
                details = []
                if missing_from_archive:
                    details.append(
                        "tracked but not archived: "
                        + ", ".join(missing_from_archive)
                    )
                if extra_in_archive:
                    details.append(
                        "archived but not tracked: "
                        + ", ".join(extra_in_archive)
                    )
                raise VerificationError("; ".join(details))
    return sorted(files)


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _run(
    cwd: Path, args: list[str], *, timeout: int = 1800
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=str(cwd),
        env=_subprocess_env(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _must_run(
    cwd: Path,
    args: list[str],
    label: str,
    *,
    quiet: bool = False,
    combine_stderr: bool = False,
) -> str:
    result = _run(cwd, args)
    if result.returncode != 0:
        raise VerificationError(
            f"{label} failed (exit {result.returncode}):\n"
            f"{result.stdout[-4000:]}\n{result.stderr[-4000:]}"
        )
    if combine_stderr:
        return result.stdout + result.stderr
    if quiet:
        lines = [line for line in result.stdout.splitlines() if line.strip()]
        return lines[-1] if lines else ""
    return result.stdout


def verify_extracted(
    extracted: Path,
    version: str,
    *,
    skip_tests: bool,
    skip_examples: bool,
) -> dict[str, object]:
    main_py = extracted / "main.py"
    if not main_py.is_file():
        raise VerificationError(f"main.py missing in extracted root {extracted}")

    version_check = _must_run(
        extracted,
        [
            "-c",
            "import akuupy, sys; "
            f"assert akuupy.__version__ == {version!r}, akuupy.__version__; "
            "print(akuupy.__version__)",
        ],
        "extracted import/version check",
        quiet=True,
    )
    if version_check.strip() != version:
        raise VerificationError(
            f"extracted version mismatch: {version_check!r} != {version!r}"
        )

    for entry in (["main.py", "--version"], ["-m", "akuupy", "--version"]):
        output = _must_run(
            extracted, entry, f"CLI {' '.join(entry)}", quiet=True
        )
        if version not in output:
            raise VerificationError(
                f"CLI version output missing {version}: {output!r}"
            )

    summary: dict[str, object] = {"version": version_check.strip()}
    if not skip_tests:
        output = _must_run(
            extracted,
            ["-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
            "extracted test suite",
            combine_stderr=True,
        )
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        tail = " | ".join(lines[-3:]) if lines else ""
        summary["tests"] = tail
        if "OK" not in output:
            raise VerificationError(
                f"test suite did not report OK:\n{output[-2000:]}"
            )
    if not skip_examples:
        output = _must_run(
            extracted,
            ["tools/verify_examples.py", "--root", str(extracted)],
            "extracted example verification",
            quiet=True,
        )
        summary["examples"] = output.strip()
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root used to read the version and tracked files.",
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=None,
        help="Archive path (default: <root>/dist/AkuuPy-<version>.tar.gz).",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip the full test suite in the extracted archive.",
    )
    parser.add_argument(
        "--skip-examples",
        action="store_true",
        help="Skip example verification in the extracted archive.",
    )
    parser.add_argument(
        "--no-git-compare",
        action="store_true",
        help="Do not compare archive members with git ls-files.",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        version = read_version(root)
        archive = (
            args.archive
            or root / "dist" / f"AkuuPy-{version}.tar.gz"
        ).resolve()
        files = inspect_archive(
            archive, version, root, not args.no_git_compare
        )
        size = archive.stat().st_size
        digest = sha256_file(archive)
        temp_parent = Path(
            os.environ.get("TEMP") or tempfile.gettempdir()
        ) / "opencode"
        temp_parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix="akuupy-release-verify-", dir=str(temp_parent)
        ) as temp:
            extracted_root = Path(temp) / f"AkuuPy-{version}"
            with tarfile.open(archive, "r:gz") as tar:
                tar.extractall(temp, filter="data")
            if not extracted_root.is_dir():
                raise VerificationError(
                    f"expected extracted root {extracted_root} not found"
                )
            results = verify_extracted(
                extracted_root,
                version,
                skip_tests=args.skip_tests,
                skip_examples=args.skip_examples,
            )
    except (
        VerificationError,
        OSError,
        tarfile.TarError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"Release verification failed: {exc}", file=sys.stderr)
        return 1

    print("Release archive verified.")
    print(f"Archive: {archive}")
    print(f"Size: {size} bytes")
    print(f"SHA-256: {digest}")
    print(f"Files: {len(files)} (all rooted under AkuuPy-{version}/)")
    print(f"Extracted import/version: {results['version']}")
    if "tests" in results:
        print(f"Extracted test suite: {results['tests']}")
    if "examples" in results:
        print(f"Extracted examples: {results['examples']}")
    if args.skip_tests or args.skip_examples:
        print(
            "Skipped: "
            + ", ".join(
                item
                for item, skipped in (
                    ("tests", args.skip_tests),
                    ("examples", args.skip_examples),
                )
                if skipped
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
