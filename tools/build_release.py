#!/usr/bin/env python3
"""Build a deterministic ``dist/AkuuPy-<version>.tar.gz`` from tracked files.

Only files tracked by git are included, rooted under ``AkuuPy-<version>/``.
Timestamps, ownership, and permissions are normalized so two builds of the
same commit produce byte-identical archives.  Requires a git checkout and no
third-party packages.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import re
import subprocess
import sys
import tarfile
from pathlib import Path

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
}
FORBIDDEN_SUFFIXES = (".pyc", ".pyo", ".pyd", ".so", ".dll", ".pem", ".key")


class BuildError(RuntimeError):
    pass


def read_version(root: Path) -> str:
    text = (root / "akuupy" / "keywords.py").read_text(encoding="utf-8")
    match = re.search(r'^AKUUPY_VERSION\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if match is None:
        raise BuildError("could not find AKUUPY_VERSION in akuupy/keywords.py")
    return match.group(1)


def tracked_files(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise BuildError(
            "git ls-files failed: "
            + result.stderr.decode("utf-8", errors="replace").strip()
        )
    names = [
        raw.decode("utf-8")
        for raw in result.stdout.split(b"\0")
        if raw
    ]
    if not names:
        raise BuildError("git ls-files returned no files")
    return sorted(names)


def validate_tracked(names: list[str]) -> None:
    problems: list[str] = []
    for name in names:
        parts = name.split("/")
        if name.startswith("/") or ".." in parts:
            problems.append(f"unsafe path: {name}")
        if any(part in FORBIDDEN_PARTS for part in parts):
            problems.append(f"forbidden directory: {name}")
        if name.endswith(FORBIDDEN_SUFFIXES):
            problems.append(f"forbidden file type: {name}")
    if problems:
        raise BuildError("; ".join(problems))


def build_archive(root: Path, output: Path) -> tuple[int, str]:
    root = root.resolve()
    version = read_version(root)
    names = tracked_files(root)
    validate_tracked(names)
    prefix = f"AkuuPy-{version}/"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as raw:
        with gzip.GzipFile(
            filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9
        ) as gz:
            with tarfile.open(
                fileobj=gz, mode="w", format=tarfile.PAX_FORMAT
            ) as archive:
                for name in names:
                    path = root / name
                    if not path.is_file():
                        raise BuildError(f"tracked file is missing: {name}")
                    data = path.read_bytes()
                    info = tarfile.TarInfo(prefix + name)
                    info.size = len(data)
                    info.mtime = 0
                    info.mode = 0o644
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    archive.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    return output.stat().st_size, digest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root (default: parent of tools/).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Archive path (default: <root>/dist/AkuuPy-<version>.tar.gz).",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        version = read_version(root)
        output = args.output or root / "dist" / f"AkuuPy-{version}.tar.gz"
        size, digest = build_archive(root, output)
    except (BuildError, OSError) as exc:
        print(f"Release archive build failed: {exc}", file=sys.stderr)
        return 1
    print(f"Built {output}")
    print(f"Size: {size} bytes")
    print(f"SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
