# AkuuPy 0.6.0 ("Language Conformance") — Implemented Plan and Release Record

- **Status:** Implemented and released on 2026-12-30.
- **Baseline:** AkuuPy 0.5.0 (`v0.5.0`, commit
  `820f10d4541e1869996eb0aed455288aa04446ec`).
- **Release version:** 0.6.0 (`AKUUPY_VERSION` and `akuupy.__version__`).
- **License:** MIT, Copyright (c) 2026 Akuu Developer.
- **Runtime dependencies:** none beyond the Python standard library.

This plan records the approved 0.6.0 scope (E1–E5), the explicitly rejected or
deferred scope, the security boundaries and limitations, and the verification
evidence collected for the release. It supersedes the preliminary
pending-approval notes for 0.6.0; the approval directive explicitly authorizes
all five workstreams, including all nine `stdlib.xisaab` additions.

---

## 1. Approved scope

### E1 — Exception causes and semantic conformance

Implemented:

- `tuur_qalad NewError("...") from cause` stores an explicit cause chain.
  Accepted causes are exception classes (instantiated with no arguments),
  exception instances, or `None`; any other value raises a catchable `TypeError`.
  `from None` clears the explicit cause.
- Uncaught errors with a cause render recursive
  `Khaladka asalka ah (direct cause):` blocks in the formatted message, and
  `Diagnostic.to_dict()` includes an optional `"cause"` object only when a
  cause exists. Rendering/attachment is bounded to 31 links with cycle
  protection.
- Bare `tuur_qalad` in an active handler still re-raises the active exception
  with its original frames. Bare `tuur_qalad` directly inside `ugu_dambayn`
  now re-raises the pending exception while `finally` executes, including when
  a `return`/`break`/`continue` was pending or an exception was unwinding.
  With no active exception it raises the controlled catchable `RuntimeError`.
- Uncatchable boundary errors (`SecurityError`, `ExecutionLimitError`) and
  static errors are never swallowed or replaced by `finally` handlers.
- Multi-line lambda and comprehension expressions refine the reported
  line/column to the failing sub-expression; historical loop traceback-line
  behavior is preserved.
- Host Python tracebacks and exception objects are never exposed; interpreter
  exception/frame/cause metadata stays internal and unreachable from `.ak`
  code.
- Documented semantic edge cases that match host Python:
  - a bare `raise` after an `except` block has ended has no active exception;
  - certain nested bare-`raise`-in-`finally` layouts that the host parser
    rejects remain syntax errors because the host grammar is used for parsing.

Tests: cause chain/cycle/depth cap/`from None`/type validation/diagnostics;
bare re-raise in `finally`, override/return, boundary preservation; multi-line
lambda/comprehension locations; CLI cause rendering.

### E2 — Safe comprehensions

Implemented:

- List `[expr for ...]`, set `{expr for ...}`, and dict
  `{key: value for ...}` comprehensions with:
  - multiple `for` clauses and `if` filters;
  - tuple/list unpacking targets, nested comprehensions, attribute/subscript
    assignment targets where Python permits them;
  - Python-like lexical scope: the first iterable is evaluated in the enclosing
    scope; loop variables are local to the comprehension and do not leak;
    class-body scope matches Python.
- Static AST validation and scope analysis cover every node in the
  comprehension; unsupported generator expressions and walrus filters remain
  rejected before execution.
- Each iteration/filter charges interpreter steps; `max_sequence_length`
  bounds result container growth; `max_steps`, `max_recursion_depth`, and
  integer limits apply; failures are atomic (no partially bound result).
- No host iterators, functions, or raw exceptions escape.

Explicitly not included: generator expressions (`(x for x in ...)`), `yield`,
async comprehensions.

### E3 — Lambda expressions

Implemented:

- Python-compatible `lambda` expressions with positional-only, defaults,
  `*args`, keyword-only, and `**kwargs` parameters.
- Lambdas evaluate to interpreter-owned `LambdaFunction` values — never host
  functions — and use the existing argument binder, closure environment,
  frame/recursion/step accounting, and callable validation.
- Closures, late binding, recursion, callbacks (`sorted`, `min`, `max`,
  `list.sort(key=...)`), and class/method attributes work through the existing
  invocation path.

Explicitly unchanged/rejected:

- The 21-keyword registry is unchanged; `lambda` is a Python grammar keyword
  handled by the validator/interpreter, not an AkuuPy keyword.
- Decorators, annotations, async lambdas, walrus, `yield`, and generator
  expressions remain statically rejected.
- Calling non-interpreter-owned callables remains impossible.

### E4 — `stdlib.xisaab` extension

Added exactly nine functions (existing 22 exports unchanged; 31 total):

| Function | Contract summary |
| --- | --- |
| `isclose(a, b, *, rel_tol=1e-09, abs_tol=0.0)` | Exact `int`/`float` operands (`bool` rejected); keyword-only nonnegative tolerances; host `math.isclose` semantics; sanitized host failures. |
| `trunc(x)` | Exact `int` returned unchanged after `max_integer_bits` check; finite `float` truncated toward zero; `nan` -> `ValueError`; `±inf` -> `OverflowError`; result bit check. |
| `gcd(a, b)` / `lcm(a, b)` | Exact non-bool `int` operands; negatives allowed; nonnegative results; input and result `max_integer_bits` checks; `lcm(0, x) == 0`. |
| `hypot(x, y)` | Exact `int`/`float` operands converted to binary64; IEEE/NaN/infinity semantics; finite-input binary64 overflow and huge-int conversion -> `OverflowError`. |
| `factorial(n)` | Exact non-bool `int` `n >= 0`; negatives -> `ValueError`; input/estimated/result bit checks; estimated bit cost charged to `max_steps`. |
| `comb(n, k)` / `perm(n, k)` | Exact non-bool nonnegative `int` arguments; `k > n` -> `0`; `k == 0` -> `1`; input, pre-estimated high/low result bits, and actual result checked against `max_integer_bits`; estimated bit cost charged to `max_steps` **before** calling host combinatorics. |
| `fsum(values)` | Controlled iterables only; exact non-bool `int`/`float` elements; iteration charges steps and enforces `max_sequence_length`; host `math.fsum` precision; mixed infinities -> `ValueError`; finite overflow/huge int conversion -> `OverflowError`; sanitized failures. |

All new host calls catch exceptions and sanitize them via controlled
`TypeError`/`ValueError`/`OverflowError` (catchable) or `ExecutionLimitError`
(uncatchable). `bool` is rejected as a number. `stdlib.waqti` and
`stdlib.json` exports and behavior are unchanged (`waqti`: 5 exports; `json`:
2 exports). Statistics helpers such as `mean`/`median` are not included.

### E5 — CI, benchmarks, and release engineering

Implemented:

- `.github/workflows/ci.yml`: matrix of Python 3.12, 3.13, 3.14 on
  `ubuntu-latest`, `windows-latest`, and `macos-latest`; runs the full unit
  test discovery, `tools/verify_examples.py`, archive build and
  `tools/verify_release.py`, and a benchmark smoke run.
- `tools/benchmarks.py`: stdlib-only benchmark harness whose workloads use only
  0.5.0-supported language features so the same script measures the extracted
  `v0.5.0` baseline and 0.6.0.
- `tools/verify_examples.py`: runs `check` on every bundled `.ak` example and
  runs every standalone runnable example through both CLI entries
  (`python main.py run` and `python -m akuupy run`), requiring byte-identical
  stdout; `examples/hello.ak` receives `Akuu\n` on stdin; the helper module
  `examples/modules/xisaab.ak` is checked but not executed.
- `tools/build_release.py`: deterministic `.tar.gz` builder using tracked git
  files, root prefix `AkuuPy-0.6.0/`, normalized metadata.
- `tools/verify_release.py`: archive structure/forbidden-file checks, tracked
  file parity, clean temporary extraction, import/version, both CLI entries,
  and full extracted test/example gates.
- `docs/RELEASE_CHECKLIST.md`: review, documentation, verification, commit/tag,
  archive, publish, and post-release checklist.
- No third-party runtime or tooling dependency was added; `requirements.txt`
  remains comment-only.

---

## 2. Explicitly rejected / deferred scope

The following remain unavailable in every partial or experimental form:

- Filesystem access and `stdlib.fayl`; `FilePolicy`; filesystem CLI flags.
- Networking and `stdlib.http`.
- `json.read` / `json.write` and any JSON file I/O; JSON-policy or clock CLI
  flags beyond the existing host-side `JsonPolicy`/`StdlibPolicy` dataclasses.
- Generators/`yield`/generator expressions; async/await and async
  comprehensions.
- `with`/context managers, decorators, annotations, metaclasses, descriptors,
  broad dunder dispatch, dynamic imports, host reflection, `eval`/`exec`.
- `isinstance` / `issubclass` (not added).
- Timezone databases, fractional-second extensions, statistics helpers, and
  other math modules.
- PyPI packaging/console entry points and third-party dependencies.
- Any new keyword, builtin, method allowlist entry, or exception class.

No change was made to the security architecture: token-aware translation →
host `ast.parse` → AST allowlist validation/scope analysis → custom tree-walk
interpreter.

---

## 3. Security boundaries and invariants

- Keywords: **21** (unchanged).
- Builtin whitelist: **25** names (unchanged).
- Built-in exception classes: **31** (unchanged).
- Exact-type method allowlists (unchanged): `str` 42, `list` 11, `tuple` 2,
  `dict` 10, `set` 17, `frozenset` 8.
- Approved stdlib leaves: exactly `stdlib.xisaab`, `stdlib.waqti`,
  `stdlib.json`. Imports of `stdlib.fayl`, `stdlib.http`, unknown/deferred
  `stdlib.*`, or `import os` raise catchable `AkuuRuntimeError` with
  `python_type="ModuleNotFoundError"` at runtime and never fall back to local
  files or expose host modules.
- Stdlib modules are read-only `AkuuModule` namespaces containing controlled
  `BuiltinFunction` wrappers/constants; mutation raises uncatchable
  `UnsupportedFeatureError`.
- Lambdas/comprehensions are interpreter-owned, AST-validated, scope-analyzed,
  and bounded by the same step, recursion, sequence, integer, and module-root
  limits as the rest of the language.
- `SecurityError` and `ExecutionLimitError` remain uncatchable by `.ak`
  handlers and cannot be swallowed/replaced by `finally`.
- `stdlib.xisaab` host calls are sanitized; no `xisaab` function raises
  `SecurityError`; no host traceback or raw exception message is exposed.
- New tests cover security boundaries, limit enforcement, malicious inputs,
  malformed syntax, resource abuse, deferred modules, and host-error
  sanitization.

---

## 4. Limitations and edge cases

- Exception cause chains render at most 31 links; longer chains are represented
  but formatting/diagnostics stop at the cap. Cycles are cut safely.
- `.args` remains available on caught exception instances as documented;
  `.__cause__`, traceback objects, and internal `_frames`/`_cause` fields are
  not public `.ak` attributes.
- Host Python 3.14 grammar dictates some nested bare-`raise`-in-`finally`
  forms and the absence of an active exception after an `except` block ends.
- Comprehension/lambda syntax remains a restricted subset; generator
  expressions, walrus, `yield`, async, decorators, and annotations are rejected
  statically with controlled diagnostics.
- `factorial`/`comb`/`perm` are intentionally bounded by `max_integer_bits` and
  step charging before host computation; they are not arbitrary-precision
  unlimited operations, and no new "no limit" mode exists.
- `fsum` accepts only iterables constructible in the controlled language and
  enforces `max_sequence_length`/step limits.
- AkuuPy is not an OS sandbox and ships no filesystem/network capability or
  sandbox claim.
- Cross-platform verification claims are limited to platforms where actual
  runs occurred; see evidence below.

---

## 5. Files changed (vs `v0.5.0`)

Core/runtime: `akuupy/interpreter.py`, `akuupy/_analysis.py`,
`akuupy/_runtime.py`, `akuupy/errors.py`, `akuupy/diagnostics.py`,
`akuupy/_stdlib/xisaab.py`, `akuupy/keywords.py`.

Tests and examples: `tests/test_v06_features.py` (54 tests, including local
module integration of imported lambdas/comprehensions and cross-module cause
frames),
`tests/test_v05_features.py`, `tests/test_v04_features.py`,
`tests/test_v03_features.py`, `tests/test_v02_features.py`,
`tests/test_interpreter.py`, `tests/test_cli.py`;
`examples/comprehensions.ak`, `examples/lambdas.ak`,
`examples/error_causes.ak`, `examples/stdlib/math.ak`.

Tooling/CI/docs: `.github/workflows/ci.yml`, `tools/benchmarks.py`,
`tools/verify_examples.py`, `tools/build_release.py`,
`tools/verify_release.py`, `docs/RELEASE_CHECKLIST.md`,
`docs/roadmap/AkuuPy-0.6.0-PLAN.md`, `README.md`, `CHANGELOG.md`,
`SECURITY.md`, `CONTRIBUTING.md`.

No third-party dependency was added.

---

## 6. Verification evidence

### Local tests and static checks

- Host: **Windows 11, CPython 3.14.2**, from the project root with
  `PYTHONDONTWRITEBYTECODE=1`.
- Full suite: **525 tests** — 15 translator, 56 interpreter, 43 CLI, 99 0.2.0,
  96 0.3.0, 50 0.4.0, 112 0.5.0, 54 0.6.0 — **passed**, zero failures, zero
  errors, zero skips (both in the working tree and in the clean extracted
  release archive; see release report for the final archive run).
- All **471** baseline 0.5.0 tests are retained. Four obsolete 0.2.0 test cases
  that asserted lambdas/comprehensions were rejected were updated to assert the
  now-supported controlled behavior with equivalent or stronger coverage of
  rejection, scope, limits, and security; version and exact export-set assertions
  were updated for 0.6.0. No security test was weakened; no test was deleted or
  skipped.
- `python -m compileall -q akuupy tests tools main.py` passes.
- `git diff --check` reports no whitespace errors.
- Example gate: `tools/verify_examples.py` — **20 files checked, 19 runnable**;
  all 19 standalone examples exited 0 through both `python main.py run` and
  `python -m akuupy run` with byte-identical stdout.
- CLI entries: `python main.py --version` and `python -m akuupy --version` both
  report `akuupy 0.6.0`.

### CI configuration and platform status

- `.github/workflows/ci.yml` defines Python 3.12, 3.13, and 3.14 across
  `ubuntu-latest`, `windows-latest`, and `macos-latest`, running test
  discovery, example verification, archive build/verification, and benchmark
  smoke.
- Local release verification was performed on **Windows 11 / CPython 3.14.2**
  only. No Linux, macOS, Python 3.12, or Python 3.13 result is claimed unless
  an actual CI run completes and is recorded in the release report. CI
  workflow validity was checked statically; workflow execution depends on the
  GitHub repository's Actions availability.

### Benchmarks

`tools/benchmarks.py --repeats 5` was run against the current 0.6.0 worktree
and an extracted `v0.5.0` archive on the same host using the same
0.5.0-compatible workloads. Timings on this shared Windows host were highly
variable between consecutive runs, so results are reported as observed ranges
rather than performance guarantees:

| Workload | 0.5.0 median ms (run A / run B) | 0.6.0 median ms (run A / run B) |
| --- | --- | --- |
| `class_methods` | 437.585 / 855.649 | 725.307 / 841.319 |
| `dict_loop` | 665.718 / 1507.288 | 710.310 / 576.810 |
| `exceptions` | 276.756 / 586.683 | 415.242 / 339.515 |
| `function_calls` | 124.794 / 730.765 | 191.608 / 187.913 |
| `list_build_sort` | 352.916 / 731.580 | 346.999 / 328.176 |
| `math_loop` | 239.944 / 345.826 | 308.862 / 221.365 |
| `numeric_loop` | 536.330 / 949.414 | 579.520 / 372.350 |
| `string_ops` | 136.954 / 287.019 | 317.661 / 137.902 |
| **Total median** | 2770.997 / 5994.224 | 3595.509 / 3005.350 |

All benchmark workloads produce their expected outputs and exit 0 on both
versions; no workload's language semantics changed between 0.5.0 and 0.6.0.
Run A showed a 0.6.0 total ~29.8% higher and run B showed ~49.9% lower on
shared hardware; no regression was isolated to a specific 0.6.0 feature, and
CI includes benchmark smoke to catch gross breakage rather than enforce tight
timing thresholds.

### Release archive and publication

Final archive, SHA-256, commit, tag, GitHub Release URL, and publication
verification are recorded in the release report and in the repository's
`v0.6.0` GitHub Release. The archive is built only from tracked files after the
release commit/tag and is verified from a clean temporary extraction.
