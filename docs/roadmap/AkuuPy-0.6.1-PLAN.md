# AkuuPy 0.6.1 — Maintenance Release Plan and Record

- **Status:** Implemented and released on 2026-12-30.
- **Release type:** Maintenance release of the 0.6.0 ("Language Conformance")
  line; no new production functionality and no performance claims.
- **Baseline:** AkuuPy 0.6.0, release commit
  `2de04e2ad97ad21739991bf00d1ce63b6f87bc24`, immutable tag `v0.6.0`.
- **Pre-release main baseline:**
  `5dbdc65c63c6c9cbcf8d4c4907ae65fe4ef18dd4`, containing test-only portability
  commits `33c262b` and `5dbdc65`.
- **Release version:** 0.6.1 (`AKUUPY_VERSION` and `akuupy.__version__`).
- **License:** MIT, Copyright (c) 2026 Akuu Developer.
- **Runtime dependencies:** none beyond the Python standard library.

This document records the approved 0.6.1 maintenance scope, included fixes,
explicit non-changes, security invariants, and release gates. The final CI run
URL, archive size, SHA-256, and publication metadata are recorded in the
`v0.6.1` GitHub Release notes and the release report; they cannot be embedded
in this committed file without changing the commit and archive they describe.

---

## 1. Purpose and approved scope

AkuuPy 0.6.0 was published with test files that failed on some runner path
aliases and on CPython 3.12. Two test-only fixes landed on `main` after the
0.6.0 tag:

- `33c262b` — resolve temporary test roots so canonical runtime paths match
  Windows short-path aliases (`RUNNER~1`) and macOS `/var` → `/private/var`;
  construct the interpreter and stdlib module before installing I/O traps so
  CPython 3.12 working-directory canonicalization does not trigger the traps.
- `5dbdc65` — replace the unconditional `os.stat` trap with a cwd-only guard
  that permits only current-directory canonicalization while rejecting every
  other `stat` call.

AkuuPy 0.6.1 incorporates both fixes into one clean release commit, tag, and
archive and adds an exact-commit CI gate before publication.

Permitted and included changes:

- Version metadata for 0.6.1.
- Changelog, README, security, contributing, release-checklist, and roadmap
  documentation updates.
- Version metadata assertions and version-test names updated for 0.6.1.
- The existing test-only portability fixes from `33c262b` and `5dbdc65`.
- `tools/verify_release.py` required-file list updated to require this 0.6.1
  plan and the existing release assets.

Explicitly not included:

- No new language features, keywords, grammar, builtins, exception classes, or
  method-allowlist entries.
- No new standard-library modules or exports.
- No production interpreter or stdlib behavior changes.
- No new dependency, package, or build backend.
- No security-boundary relaxation.
- No changes to the immutable `v0.6.0` tag, archive, or GitHub Release.

---

## 2. Compatibility and security invariants

The 0.6.1 release preserves:

- Token-aware translation → host `ast.parse` → AST allowlist validation and
  scope analysis → custom tree-walk interpreter.
- Exactly **21** keywords.
- Exactly **25** whitelisted builtin names.
- Exactly **31** builtin exception classes.
- Exact-type method allowlists: `str` 42, `list` 11, `tuple` 2, `dict` 10,
  `set` 17, `frozenset` 8.
- Exactly three approved stdlib leaves: `stdlib.xisaab` (31 exports),
  `stdlib.waqti` (5 exports), and pure in-memory `stdlib.json` (2 exports);
  namespaces remain read-only.
- Uncatchable `SecurityError`, `ExecutionLimitError`, static validation, and
  unsupported-feature boundary errors.
- Controlled runtime values, no raw host callables/modules/classes, no host
  reflection, no unrestricted `eval`/`exec`, and no dynamic imports.
- No filesystem, network, subprocess, environment, or new host capability.
- `isinstance`/`issubclass`, `stdlib.fayl`, `stdlib.http`,
  `json.read`/`json.write`, `FilePolicy`, generators/`yield`, async/await,
  `with`, decorators, annotations, metaclasses, descriptors, broad dunder
  dispatch, timezone databases, statistics helpers, and PyPI packaging remain
  absent or deferred.

---

## 3. Release commit contents

Core version metadata only:

- `akuupy/keywords.py`: `AKUUPY_VERSION = "0.6.1"`.
- `akuupy/errors.py`: unsupported-feature hint references `AkuuPy 0.6.1`;
  `Language supported in 0.6` remains unchanged.
- `akuupy/interpreter.py`: deferred/unknown stdlib error message references
  `AkuuPy 0.6.1`.

Tests:

- `tests/test_v03_features.py`, `tests/test_v04_features.py`,
  `tests/test_v05_features.py`, `tests/test_v06_features.py`: the portability
  fixes from `33c262b`/`5dbdc65` are present in the release commit.
- `tests/test_cli.py`, `tests/test_v02_features.py`,
  `tests/test_v03_features.py`, `tests/test_v04_features.py`,
  `tests/test_v05_features.py`, `tests/test_v06_features.py`: current-version
  and hint assertions updated to `0.6.1`; version-test names updated where
  they stated the previous release number.
- No test was removed, skipped, or weakened; the total remains **525** tests
  (15 translator, 56 interpreter, 43 CLI, 99 0.2.0, 96 0.3.0, 50 0.4.0, 112
  0.5.0, 54 0.6.0).

Examples and production implementation files are unchanged.

Tooling and documentation:

- `.github/workflows/ci.yml`: unchanged matrix (Ubuntu, Windows, macOS ×
  Python 3.12, 3.13, 3.14) and gates.
- `tools/verify_release.py`: requires `docs/roadmap/AkuuPy-0.6.1-PLAN.md`.
- `README.md`, `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`,
  `docs/RELEASE_CHECKLIST.md`: updated for 0.6.1 and the exact-commit CI gate.

---

## 4. Release gates and verification evidence

### Local gates

Run on Windows 11 with CPython 3.14.2 from the repository root with
`PYTHONDONTWRITEBYTECODE=1`:

- `python -m compileall -q akuupy tests tools main.py` — passes.
- Full suite: **525 tests**, zero failures, zero errors, zero skips.
- Security/regression tests: included in the full 525-test run.
- Examples: **20** files checked, **19** standalone runnable examples pass
  through both CLI entries with byte-identical stdout.
- Both CLI entries report `akuupy 0.6.1`.
- `git diff --check` — no whitespace errors.
- Deterministic archive built from the exact release commit and verified twice
  with the same SHA-256.

### Exact-commit CI gate

The release commit must pass all nine jobs before `v0.6.1` is created:

| Operating system | Python 3.12 | Python 3.13 | Python 3.14 |
| --- | --- | --- | --- |
| Ubuntu | Required | Required | Required |
| Windows | Required | Required | Required |
| macOS | Required | Required | Required |

Each job runs the full test suite, both-CLI example verification, archive
build, archive structure/clean-extraction smoke, and benchmark smoke. Any
failure is fixed within approved scope and the full matrix is rerun on the new
ultimate release commit. No tag or release is created while any required job
is pending or failing, and no test-only commits are made after publication.

### Archive integrity

- `tools/build_release.py` builds `dist/AkuuPy-0.6.1.tar.gz` deterministically
  from git-tracked files at the verified tagged commit under the root
  `AkuuPy-0.6.1/`.
- `tools/verify_release.py` checks structure/forbidden files, tracked-file
  parity, clean extraction, import/version `0.6.1`, both CLI entries, the full
  extracted 525-test suite, and extracted examples.
- The archive contains the corrected portability tests and 0.6.1 metadata.
- Archive size and SHA-256 are reported in the GitHub Release notes and final
  release report and independently verified against the published asset.

### Publication

- `v0.6.1` is an annotated tag on the exact verified release commit.
- The GitHub Release is published (not draft or prerelease) with
  `AkuuPy-0.6.1.tar.gz` attached and the SHA-256 in its notes.
- The existing `v0.6.0` tag, release, and asset are not modified or replaced.

---

## 5. Known limitations

- 0.6.1 changes no production behavior; all 0.6.0 language/stdlib limitations
  remain as documented in the README and `AkuuPy-0.6.0-PLAN.md`.
- Test fixes are limited to portability of temporary-root canonicalization and
  cwd-only `os.stat` handling on Python 3.12; no security guard was removed.
- Benchmark smoke is unchanged and is not a performance gate; 0.6.1 makes no
  performance claims.
- AkuuPy remains not an OS sandbox and ships no filesystem or network
  capability.
