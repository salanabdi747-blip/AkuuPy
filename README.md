# AkuuPy 0.6.1

**AkuuPy** is a Somali/English mixed programming language toolchain built on
Python. You write `.ak` source files that mix Somali keywords (`daabac`,
`haddii`, `shaqo`, `fasal`, …) with ordinary Python keywords, syntax, and
identifiers. AkuuPy:

1. **Translates** the source with a token-aware translator (strings, comments,
   indentation, line endings, and normal Python are preserved).
2. **Validates** the translated program against a safe, documented language
   subset.
3. **Executes** it with its own AST-walking interpreter — it never calls
   `eval`, `exec`, or `compile` on user code, and it does not hand host
   builtins, modules, classes, or raw methods to user programs.

```akuupy
fasal Xayawaan:
    shaqo __init__(self, magac):
        self.magac = magac

    shaqo hadal(self):
        soo_celi self.magac + " wuu hadlayaa"

fasal Bisad(Xayawaan):
    shaqo hadal(self):
        soo_celi super().hadal() + " (miyaw)"

isku_day:
    daabac(Bisad("Mimi").hadal())
haddii_qalad_dhaco Exception as e:
    daabac("Khalad:", e)
```

```
Mimi wuu hadlayaa (miyaw)
```

AkuuPy **0.6.1** is a maintenance release of the **0.6.0** ("Language
Conformance") line, released on 2026-12-30. It changes **no production
language, standard-library, CLI, or runtime behavior**. It incorporates the
Windows/macOS path-alias and CPython 3.12 test-portability fixes into the
release commit and source archive, and requires all nine CI jobs to pass on
the exact release commit before tagging and publication. The 0.6.0 language
and library additions remain: exception-cause chaining and correct bare
re-raise in `finally`, safe list/set/dict comprehensions, interpreter-owned
`lambda` expressions, nine `stdlib.xisaab` functions (`isclose`, `trunc`,
`gcd`, `lcm`, `hypot`, `factorial`, `comb`, `perm`, `fsum`), and the release
quality gates (GitHub Actions CI, benchmarks, release checklist, deterministic
archive builder and verifier). It adds **no filesystem or network capability**
and preserves the 21 keywords, 25-name builtin whitelist, six-type method
allowlist, 31 exception classes, existing stdlib surfaces, resource limits,
developer tools, and security boundary. Generator expressions,
`yield`, `async`/`await`, `with`, decorators, annotations, dynamic imports,
host reflection, `eval`/`exec`, filesystem/network APIs, timezone databases,
and PyPI packaging remain unavailable.

---

## Contents

- [Release notes (0.6.1)](#release-notes-061)
- [Release notes (0.6.0)](#release-notes-060)
- [Release notes (0.5.0)](#release-notes-050)
- [Release notes (0.4.0)](#release-notes-040)
- [Release notes (0.3.0)](#release-notes-030)
- [Quick start](#quick-start)
- [Keywords](#keywords)
- [Language supported in 0.6](#language-supported-in-06)
- [Collections, strings, and functions](#collections-strings-and-functions)
- [Classes, objects, and inheritance](#classes-objects-and-inheritance)
- [Exceptions and custom errors](#exceptions-and-custom-errors)
- [Local `.ak` modules and import rules](#local-ak-modules-and-import-rules)
- [Standard library (`stdlib`)](#standard-library-stdlib)
- [Command-line interface](#command-line-interface)
- [Developer tools: diagnostics and tracing](#developer-tools-diagnostics-and-tracing)
- [Bundled examples](#bundled-examples)
- [Errors and diagnostics](#errors-and-diagnostics)
- [Architecture](#architecture)
- [Security model and execution boundary](#security-model-and-execution-boundary)
- [PyCharm setup](#pycharm-setup)
- [Running the tests](#running-the-tests)
- [Extending AkuuPy](#extending-akuupy)
- [Project layout](#project-layout)
- [Project documents](#project-documents)

---

## Release notes (0.6.1)

AkuuPy **0.6.1** was released on **2026-12-30** as a maintenance release of
0.6.0 focused on **cross-platform test portability and release integrity**.
It introduces no new production functionality and makes no performance claims.
It preserves the translator → allowlist validator/scope analyzer → custom
tree-walk interpreter pipeline, the 21 keywords, 25-name builtin whitelist, 31
builtin exception classes, exact-type method allowlists, read-only stdlib
modules, module-root confinement, CLI commands/flags, resource limits, and
security boundary. No third-party runtime dependency was added.

### Included portability and integrity fixes

- Temporary test roots are resolved before use so canonical runtime paths
  match on Windows short-path aliases (for example `RUNNER~1`) and macOS
  `/var` → `/private/var` aliases.
- The stdlib no-I/O tests construct the interpreter and module before
  installing I/O traps, so CPython 3.12 `Path.resolve()` during root setup is
  not mistaken for an unexpected `stat`; a cwd-only `os.stat` guard still
  rejects every other `stat`, file, and network call.
- The release gate requires all nine CI jobs on Ubuntu, Windows, and macOS
  (Python 3.12, 3.13, and 3.14) to pass against the exact release commit
  before `v0.6.1` is tagged. The deterministic archive is built from that
  verified, tagged commit; no post-release test-only commits are needed.

### Changed

- `AKUUPY_VERSION`, `akuupy.__version__`, both CLI `--version` outputs, and
  unsupported-feature hints report `0.6.1` (`AkuuPy 0.6.1`,
  `Language supported in 0.6`). Version assertions and version-test names were
  updated for 0.6.1; no test was deleted, skipped, or weakened.
- The release checklist, package metadata, changelog, README, and archive
  verifier were updated for the 0.6.1 maintenance release.

### Verification

- Complete suite: **525 tests** — 15 translator, 56 interpreter, 43 CLI, 99
  0.2.0, 96 0.3.0, 50 0.4.0, 112 0.5.0, and 54 0.6.0 feature tests — zero
  failures/errors/skips.
- **20** `.ak` example files checked; **19** standalone runnable examples pass
  through both CLI entries with byte-identical stdout.
- Clean extraction of the archive built from the tagged release commit passes
  the full suite, both CLI version checks, and example verification via
  `tools/verify_release.py`.
- CI matrix for the release commit: Ubuntu, Windows, and macOS × Python 3.12,
  3.13, and 3.14 (nine jobs). The CI run URL, archive size, and SHA-256 are
  recorded in the `v0.6.1` GitHub Release notes and the release report. The
  existing `v0.6.0` tag, archive, and release remain unchanged.

### Security and deferred scope

- **No filesystem, network, subprocess, environment, dynamic-import, host
  reflection, or `eval`/`exec` capability** was added. `stdlib.fayl`,
  `stdlib.http`, `json.read`/`json.write`, `FilePolicy`, and
  filesystem/network/policy/clock CLI flags remain absent.
- The 21 keywords, 25-name builtin whitelist, 31 exception classes, exact-type
  method allowlists, and three approved stdlib leaves are unchanged from
  0.6.0. Previously deferred features remain deferred.

---

## Release notes (0.6.0)

AkuuPy **0.6.0** ("Language Conformance") was released on **2026-12-30** as a
backward-compatible expansion of 0.5.0. It preserves the translator → allowlist
validator/scope analyzer → custom tree-walk interpreter pipeline, the 21
keywords, 25-name builtin whitelist, 31 built-in exception classes, exact-type
method allowlists, read-only stdlib modules, module-root confinement, CLI
commands/flags, and resource limits. No third-party runtime dependency was
added.

### Added

- **E1 — Exception causes and semantic conformance:**
  - `tuur_qalad NewError("sare") from cause` now stores and renders an explicit
    cause chain (class, instance, or `None`; other values raise catchable
    `TypeError`). Uncaught `AkuuRuntimeError` output appends
    `Khaladka asalka ah (direct cause):` blocks recursively, and
    `Diagnostic.to_dict()` includes an optional `"cause"` object only when a
    cause exists. Chains are bounded to 31 rendered links with cycle
    protection; raw host exceptions/tracebacks are never exposed.
  - Bare `tuur_qalad` inside an active handler keeps the active exception and
    its original frames. Bare `tuur_qalad` directly inside `ugu_dambayn` now
    re-raises the pending exception (including after `return`/`break`/`continue`
    control flow is pending), matching Python; with no active exception it
    raises catchable `RuntimeError`. Uncatchable boundary errors
    (`SecurityError`/`ExecutionLimitError`/static errors) are never swallowed
    or replaced by `finally`.
  - Multi-line lambda and comprehension expressions refine frame line/column
    to the failing sub-expression while preserving existing loop traceback
    line semantics.
- **E2 — Safe comprehensions:** list `[expr for ...]`, set `{expr for ...}`,
  and dict `{key: value for ...}` comprehensions with multiple `for` clauses,
  conditional filters, tuple/list unpacking targets, nested comprehensions,
  and Python-like lexical scope (no loop-variable leakage; the first iterable
  is evaluated in the enclosing scope; class-body scoping matches Python).
  Every AST node is validated; unsupported generator expressions and walrus
  filters remain rejected. Iterations charge interpreter steps,
  `max_sequence_length` bounds result growth, `max_steps`/`max_recursion_depth`
  are enforced, and failed comprehensions do not bind a partial result.
- **E3 — Lambda expressions:** Python-compatible `lambda` with positional-only,
  defaults, `*args`, keyword-only, and `**kwargs` parameters. Lambdas are
  interpreter-owned `LambdaFunction` values (never host functions), use the
  existing call/binding path, support closures, late binding, recursion,
  callbacks (`sorted`/`min`/`max`/`list.sort(key=...)`), and method binding.
  The 21-keyword registry is unchanged; decorators, annotations, async
  lambdas, walrus, `yield`, and generator expressions remain rejected.
- **E4 — `stdlib.xisaab` additions:** exactly nine new exports — `isclose`,
  `trunc`, `gcd`, `lcm`, `hypot`, `factorial`, `comb`, `perm`, and `fsum` —
  for 31 exports total. Exact `int`/`float` validation with `bool` rejection,
  keyword-only `isclose` tolerances, controlled domain/overflow/type errors
  with sanitized host failures, integer-bit checks, and combinatorial
  pre-estimation/step charging before host work. `stdlib.waqti` and
  `stdlib.json` surfaces are unchanged.
- **E5 — Release engineering:** `.github/workflows/ci.yml` (Python
  3.12/3.13/3.14 matrix on Ubuntu, Windows, and macOS running tests, examples,
  archive build/verification, and benchmark smoke); `tools/benchmarks.py`;
  `tools/verify_examples.py`; `tools/build_release.py` (deterministic archive
  from tracked files); `tools/verify_release.py` (structure, tracked-file
  parity, clean extraction, full tests, examples, CLI/version checks, SHA-256);
  and `docs/RELEASE_CHECKLIST.md`.
- **Tests:** `tests/test_v06_features.py` adds **54 test methods** covering
  E1–E4, local module integration of lambdas/comprehensions/cause frames, and
  0.6.0 contract/quality-gate assertions. The complete suite is
  **525 tests** (15 translator, 56 interpreter, 43 CLI, 99 0.2.0, 96 0.3.0,
  50 0.4.0, 112 0.5.0, 54 0.6.0), zero failures/errors/skips locally.
- **Examples:** new `examples/comprehensions.ak`, `examples/lambdas.ak`, and
  `examples/error_causes.ak`; `examples/stdlib/math.ak` demonstrates the nine
  new functions. All **20** `.ak` files pass `check`; all **19** standalone
  runnable programs pass through both CLI entries with identical stdout.

### Changed

- `AKUUPY_VERSION`, `akuupy.__version__`, both CLI `--version` outputs, and
  unsupported-feature hints report `0.6.0` (`AkuuPy 0.6.0`,
  `Language supported in 0.6`).
- Obsolete 0.2.0 tests that asserted lambda/comprehension rejection were
  updated to assert the now-supported controlled behavior, and a small number
  of obsolete version/export-set assertions were updated for 0.6.0. No old
  test was deleted, skipped, or weakened; all security-boundary tests remain.
- `AkuuInstance` now retains optional interpreter-owned exception frame/cause
  metadata (`_frames`, `_cause`); these remain internal and unreachable as
  public attributes from `.ak` code (dunder/private access stays blocked).

### Security and deferred scope

- **No filesystem or network capability** was added. `stdlib.fayl`,
  `stdlib.http`, `json.read`/`json.write`, `FilePolicy`, and
  filesystem/network/policy/clock CLI flags remain absent; unknown/deferred
  `stdlib.*` imports raise catchable `ModuleNotFoundError`.
- Comprehensions and lambdas do not bypass AST validation, scope analysis,
  step/recursion/sequence/integer limits, exact-type method allowlists, or
  read-only module rules. They introduce no host callable/module exposure,
  no new builtins, no new keywords, no new exception classes, and no change to
  `SecurityError`/`ExecutionLimitError` uncatchability.
- New `xisaab` functions return only controlled primitives and raise only
  controlled `TypeError`/`ValueError`/`OverflowError` (catchable) or
  `ExecutionLimitError` (uncatchable); host exception text is not exposed.
- Explicitly remains deferred: `yield`/generators, `async`/`await`, `with`,
  decorators, metaclasses, descriptors, broad dunder dispatch, dynamic
  imports, host reflection, `eval`/`exec`, timezone databases, statistics
  helpers, and PyPI packaging.

### Verification

- Local release host: **Windows 11, CPython 3.14.2**. Full local suite:
  **525 tests passed**, zero failures/errors/skips. Examples: 20 checked,
  19 runnable through both CLI entries with identical stdout. Archive
  verification and benchmarks are recorded in the release report and
  `docs/roadmap/AkuuPy-0.6.0-PLAN.md`.
- CI is configured for Python 3.12, 3.13, and 3.14 on `ubuntu-latest`,
  `windows-latest`, and `macos-latest`; only platforms with actual completed
  CI runs are claimed as verified. Local verification in this repository was
  on Windows/CPython 3.14.2.
- Benchmarks compare the 0.6.0 worktree against the extracted 0.5.0 tag using
  `tools/benchmarks.py`; results are noisy on shared hardware and are reported
  as observed rather than as hard guarantees (see the roadmap plan).

---

## Release notes (0.5.0)

AkuuPy **0.5.0** ("Standard Library") is a backward-compatible expansion of
0.4.0 under Revision 4 of the 0.5.0 plan. It preserves the language, 21
keywords, 25-name builtin whitelist, six exact-type method allowlists, 31
built-in exception classes, AST restrictions, developer tools, and local `.ak`
module behavior. AkuuPy 0.5.0 is distributed under the [MIT License](LICENSE).

### Added

- **Exactly three standard-library leaves** under the reserved virtual
  `stdlib` namespace:
  - `stdlib.xisaab` — `PI`, `E`, `TAU`, `sqrt`, `floor`, `ceil`, `log`,
    `log10`, `log2`, `exp`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`,
    `atan2`, `degrees`, `radians`, `isfinite`, `isnan`, `isinf`.
  - `stdlib.waqti` — `now`, `now_utc`, `format`, `add`, `diff` over strict
    ISO-8601 strings with second precision.
  - `stdlib.json` — strict, pure in-memory `parse` and bounded incremental
    `stringify`; no `read`, `write`, path, or file-handle API exists.
- **Host-side policy API:** frozen `JsonPolicy(max_chars=1_000_000,
  max_depth=64, max_nodes=100_000, max_string_length=1_000_000,
  max_integer_digits=4_300)` and `StdlibPolicy(json=..., clock=None)`, both
  exported from `akuupy`. `Interpreter(...)`, `run(...)`, and `run_file(...)`
  accept an optional `stdlib_policy=None` keyword; existing calls are
  unchanged. Policies are trusted embedder configuration, never writable from
  `.ak`; invalid values fail policy construction with host `ValueError` or
  `TypeError`.
- **Strict JSON parsing:** exact `str` input; `max_chars` checked before
  scanning; an authoritative iterative strict-grammar pre-scan before
  `json.loads` enforcing depth, value/key nodes, container lengths, decoded
  string/key lengths (escape- and Unicode-surrogate-aware), and integer
  decimal digits. Duplicate keys, non-finite constants/overflow, trailing data,
  and malformed syntax raise catchable `ValueError`. Integer parse/format is
  chunked and independent of host `sys.int_max_str_digits`. Post-parse
  validation is defense-in-depth only and is not claimed to prevent host
  allocations already made by `json.loads`.
- **Bounded JSON serialization:** exact supported types only
  (`None`, `bool`, `int`, finite `float`, `str`, `list`, `tuple`, and `dict`
  with exact `str` keys); `indent` is `None` or an exact non-bool `int` in
  `0..16`. A pre-emission validation pass checks cycles, depth, nodes,
  strings/keys, containers, digits, and integer bits before output. Bounded
  incremental escaping/emission checks the remaining budget
  (`min(max_chars, max_sequence_length)`) before every append and discards
  the partial buffer on overflow; no full `json.dumps` runs on a user value,
  string, or key and no unbounded escaped intermediate is built.
- **ISO time API:** strict date/date-time grammar, date-only and naive inputs
  interpreted as UTC, injected trusted clock via `StdlibPolicy(clock=...)`,
  `now()` = one clock read converted to host local time, `now_utc()` = the
  same instant in UTC, microseconds truncated; format tokens `YYYY`, `MM`,
  `DD`, `HH`, `mm`, `SS`, `OFFSET` with backslash literal escaping; exact
  integer `add(value, *, days=0, hours=0, minutes=0, seconds=0)` preserving the
  stated offset; `diff(a, b)` returns exact seconds `b - a`.
- **Standard-library examples:** `examples/stdlib/math.ak`,
  `examples/stdlib/time.ak`, and `examples/stdlib/json.ak` are deterministic,
  pure in-memory examples with no filesystem or network access.
- **Tests:** `tests/test_v05_features.py` adds **112 tests** covering the
  policy/namespace contract, all three modules, boundary/adversarial JSON
  cases, security/containment, CLI behavior, and deferred-absence checks. The
  complete suite is **471 tests** (15 translator, 56 interpreter, 43 CLI, 99
  0.2.0 features, 96 0.3.0 features, 50 0.4.0 features, and 112 0.5.0
  features), all passing.
- **Documentation:** README has the full 0.5.0 standard-library API, policy,
  resource-limit, error, and security documentation; `SECURITY.md`,
  `CONTRIBUTING.md`, `CHANGELOG.md`, and `requirements.txt` are updated for
  0.5.0; the roadmap plan records implementation status without changing the
  approved Revision 4 scope or decisions.

### Changed

- `AKUUPY_VERSION`, `akuupy.__version__`, `python main.py --version`, and
  `python -m akuupy --version` report `0.5.0`; error hints reference AkuuPy
  0.5.0.
- Only obsolete version/hint assertions in `tests/test_cli.py`,
  `tests/test_v02_features.py`, `tests/test_v03_features.py`, and
  `tests/test_v04_features.py` were updated for 0.5.0; no existing test was
  deleted, skipped, or weakened. The `tests/test_v04_features.py` version test
  was renamed `test_version_is_0_5_0_everywhere`; the older
  `tests/test_v02_features.py` method name `test_version_is_0_4_0_everywhere`
  was kept for history while its assertions now check `0.5.0`.
- CLI commands and flags are unchanged. There are no `--file-root`,
  `--allow-file`, `--allow-network`, JSON-policy, or clock options; `check`
  remains static-only and does not load stdlib or local imports, and
  `check --json` keeps its exact schema.

### Security and deferred scope

- **No filesystem capability and no network capability** are added in 0.5.0.
  There is no filesystem sandbox claim. `stdlib.fayl`, `stdlib.http`,
  `json.read`, `json.write`, `FilePolicy`, `_paths.py`/`_io.py`, and
  filesystem/network CLI flags are deferred entirely and are absent in every
  form. Importing `stdlib`, `stdlib.fayl` (or submodules), `stdlib.http` (or
  submodules), or any unknown `stdlib.*` name raises catchable
  `ModuleNotFoundError` when executed, never `SecurityError`, and never falls
  back to local files. Static `check` accepts valid dotted import syntax
  without loading imports.
- Standard-library module namespaces are read-only `AkuuModule` objects that
  expose only controlled `BuiltinFunction` wrappers and scalar constants. No
  host module, function, class, datetime, JSON object, file handle, or socket
  is reachable. Module attribute assignment/deletion raises the existing
  uncatchable `UnsupportedFeatureError` (`AKU0003`, `attribute
  assignment/deletion`). No approved stdlib function raises `SecurityError`.
- Resource-limit failures raise uncatchable `ExecutionLimitError`; catchable
  malformed/type/overflow/clock-contract errors use controlled sanitized
  messages and never raw host exception text. The interpreter keeps its
  existing 31 exception classes; no new keywords, builtins, method allowlist
  entries, AST nodes, or third-party dependencies were added.

### Compatibility

- Existing `.ak` programs that do not import `stdlib.*` keep their 0.4.0
  behavior. The `stdlib` root is reserved and takes precedence over local
  `stdlib.ak`/`stdlib/*` files; local modules such as
  `examples/modules/xisaab.ak` are unaffected. `StdlibPolicy()` defaults and
  `JsonPolicy` defaults are available to every new interpreter; existing
  `Interpreter`/`run`/`run_file` calls are backward compatible.
- The previously verified 0.4.0 baseline of 359 tests, 14 static example
  checks, and 13 runnable examples remains preserved; fresh 0.5.0 verification
  covers all 471 tests and all 17 bundled `.ak` files (16 standalone runnable
  programs plus the `examples/modules/xisaab.ak` helper).

---

## Release notes (0.4.0)

AkuuPy **0.4.0** focuses on developer tooling rather than language expansion.
It keeps the 0.3.0 translator, validator, scope analyzer, AST interpreter, and
sandbox boundary intact; no keywords, builtins, methods, or runtime semantics
were added or changed for `.ak` programs. AkuuPy 0.4.0 is released under the
MIT License.

### Error codes, phases, and hints

- Every `AkuuError` now exposes a stable `.code`, `.phase`, and `.hint`.
  `AkuuError.format()` appends `Tilmaam (hint): ...` when a hint is present.
- Stable diagnostic codes are `AKU0000` (base error), `AKU0001`
  (`TranslationError`), `AKU0002` (`SyntaxError`/`AkuuSyntaxError`), `AKU0003`
  (`UnsupportedFeatureError`), `AKU0004` (`SecurityError`), `AKU0005`
  (`ExecutionLimitError`), `AKU0100` (runtime errors, discriminated by their
  Python-style type), and `AKU0103` (file read/decoding errors).
- Hints cover translation/encoding problems, common syntax mistakes (missing
  `:`, invalid statement syntax), unsupported features, security restrictions,
  execution limits, and common runtime failures such as `NameError`,
  `ZeroDivisionError`, `TypeError`, `ValueError`, `IndexError`, `KeyError`,
  `AttributeError`, and `AssertionError`. Custom exception classes do not get a
  generic runtime hint.
- Hints can be overridden with `hint="..."` or disabled with `hint=""` when
  constructing an error.
- Runtime traceback frames now record an original-source `.column` and the
  formatted traceback prints a caret under that position when available.

### Structured diagnostics

- New public `Diagnostic` frozen dataclass with `.to_dict()` for stable,
  JSON-serializable diagnostics, plus `diagnostic_from_error(error)`,
  `diagnostic_from_os_error(error, filename)`, and `DIAGNOSTIC_CODES`.
  `AkuuError.to_diagnostic()` is the convenient per-error method.
- Diagnostic dictionaries include `code`, `severity`, `phase`, `message`,
  `type`, `filename`, `line`, `column`, `source_line`, and `hint`. Runtime
  errors with frames also include `stack`, a list of frame dictionaries with
  `function`, `filename`, `line`, `column`, and `source_line`. Only JSON
  primitives are stored; no raw host objects are exposed.
- `check` now accepts one or more files:
  `akuupy check FILE [FILE ...] [--json]`. It checks every file even after a
  failure and exits `1` if any file has an error.
- `check --json` prints one JSON document to stdout with `ok`,
  `files_checked`, `error_count`, `passed`, and `diagnostics`. File read and
  UTF-8 decoding failures are reported as `AKU0103` diagnostics. The default
  single-file human output (`Waa sax: FILE`) and the rule that `check` never
  executes programs or opens imported modules are unchanged.

### Execution tracing

- New public `TraceEvent` frozen dataclass and opt-in `trace_hook` parameter on
  `Interpreter(...)`, `run(...)`, and `run_file(...)`. With no hook installed,
  no trace events are constructed and execution behavior is unchanged.
- Events have `kind` (`call`, `line`, `return`, or `exception`), `filename`,
  `lineno`, `function`, `source_line`, `column`, `depth`, and `detail`, plus
  `.format()` and `.to_dict()`. Events use original `.ak` locations, include
  methods and imported module frames, and report runtime errors, limit errors,
  and `raise` statements as `exception` events.
- `run --trace` prints the same events to stderr while leaving program stdout
  untouched; normal errors still follow with their formatted diagnostic and
  exit code `1`.
- Tracing is a host-only API: it adds no `.ak` builtins, names, attributes, or
  host capabilities.

### Tests and compatibility

- New `tests/test_v04_features.py` adds **50 tests** in six groups: version/API
  exports, error metadata and hints, structured diagnostics, multi-file/JSON
  `check`, trace API, and `run --trace` CLI.
- The complete suite is **359 tests**, all passing: 15 translator, 56
  interpreter, 43 CLI, 99 0.2.0 features, 96 0.3.0 features, and 50 0.4.0
  features. Only obsolete version assertions in the older test files were
  updated from `0.3.0` to `0.4.0`; no test was deleted or weakened.
- Version is `0.4.0` in `akuupy/keywords.py` (`AKUUPY_VERSION`),
  `akuupy.__version__`, `python main.py --version`, `python -m akuupy
  --version`, and the `requirements.txt` note.
- `BUILTIN_NAMES` remains 25 names, `_METHOD_ALLOWLIST` remains the same six
  built-in types, and the 21 keyword mappings and 31 built-in exception classes
  are unchanged.

### License

- AkuuPy 0.4.0 is distributed under the [MIT License](LICENSE),
  Copyright (c) 2026 Akuu Developer. The `LICENSE` file is included in the
  source repository and release archives.

---

## Release notes (0.3.0)

AkuuPy **0.3.0** ("Advanced Language Development") expands the language without
rewriting the interpreter architecture. Translation, static validation, scope
analysis, and AST evaluation remain custom and sandboxed; no host `eval`,
`exec`, `compile`, or Python import machinery is used for `.ak` code.

### Classes, objects, and inheritance

- `fasal` / `class` defines user classes, with positional constructor arguments
  (`__init__`), class attributes, instance attributes, bound methods, and
  methods passed as callbacks.
- Single and multiple inheritance use **C3 linearization (MRO)**. Invalid base
  values, duplicate bases, and inconsistent MROs raise `TypeError`.
- `super()` (zero-argument inside a method) and explicit
  `super(Class, instance)` dispatch through the MRO. `super().__init__(...)` is
  the cooperative constructor form and the one permitted dunder attribute.
- Public attribute assignment, augmented assignment, and deletion work on
  controlled user instances and classes, with size limits and clean
  `AttributeError` diagnostics. Modules and built-in exception classes remain
  read-only.
- `super` is added to each interpreter's builtin namespace as a controlled
  helper. It is not part of the 25-name `BUILTIN_NAMES` whitelist.

### Exceptions

- `isku_day` / `try`, `haddii_qalad_dhaco` / `except`, `ugu_dambayn` /
  `finally`, and `tuur_qalad` / `raise` are supported, including multiple
  handlers, tuple handler types, binding with `as`, `try`/`except`/`else`/
  `finally`, nested handlers, propagation across functions, and bare re-raise.
- A controlled hierarchy of **31 built-in exception classes** is added per
  interpreter (from `BaseException` and `Exception` through `ValueError`,
  `TypeError`, `ImportError`, `ModuleNotFoundError`, `RuntimeError`, and
  others). They are not part of `BUILTIN_NAMES`.
- Runtime failures (for example division by zero, bad indexing, undefined
  names) are converted into language exception instances and can be caught by
  matching class or base class. `SecurityError`, `ExecutionLimitError`, static
  validation errors, and unsupported features remain deliberately uncatchable
  by `.ak` code.
- Custom exceptions are ordinary user classes derived from `Exception` (or
  another exception class), with custom `__init__` methods and attributes.
- Uncaught exceptions keep the Somali/English message plus original `.ak`
  filenames, line numbers, source lines, and the full AkuuPy stack. Bare
  re-raise preserves the original raise location.
- The handler variable in `except ... as name` is removed when the handler
  finishes, matching Python.

### Safe local `.ak` modules

- `soo_geli` / `import` loads only local UTF-8 `.ak` files from an approved
  **module root**. Import syntax supports aliases (`as`) and dotted
  package-like names (`pkg.mod`). `from ... import` remains unsupported.
- The default module root is the directory of the entry `.ak` file. The API
  accepts `module_root=...`; the CLI adds `--module-root DIR`.
- Resolution checks the importing file's directory (when it is inside the
  root), then the module root. Canonical paths are cached for one run; repeated
  imports return the same module namespace and execute the module once.
- Missing modules raise catchable `ModuleNotFoundError`. Circular imports raise
  catchable `ImportError` with the full cycle (`a -> b -> a`, including
  self-imports as `mod -> mod`). A failed import is evicted from the cache.
- Paths are validated as identifiers and resolved with `Path.resolve()` before
  loading; a resolved path outside the approved root raises uncatchable
  `SecurityError`. Python's `importlib`, `sys.path`, `os`, and host modules are
  never used: a local `os.ak` is just AkuuPy code, and `soo_geli os` without
  such a file raises `ModuleNotFoundError`.
- Module namespaces expose only public top-level values and nested loaded
  package namespaces. Importing code cannot rebind or delete module attributes
  and cannot reach loader internals or private names.

### Keywords, examples, tests, documentation

- Six new keywords — `fasal`, `isku_day`, `haddii_qalad_dhaco`,
  `ugu_dambayn`, `tuur_qalad`, `soo_geli` — for **21 keywords total**. The 15
  pre-0.3 keywords keep their exact mappings. New keyword suffixes such as
  `fasal_x` remain ordinary identifiers.
- Six new bundled example programs: `examples/classes.ak`,
  `examples/inheritance.ak`, `examples/exceptions.ak`,
  `examples/custom_errors.ak`, and the two-file `examples/modules/` example
  (`main.ak` plus `xisaab.ak`). All 14 bundled `.ak` files pass `check`, and all
  runnable examples were verified through the real CLI.
- New 0.3 coverage in `tests/test_v03_features.py` (**96 tests**, seven test
  groups): keywords/translation, classes/objects, inheritance/super,
  exceptions, modules, security/limits, and CLI/compatibility. The four
  pre-0.3 test modules contribute **213 tests**; the complete suite is
  **309 tests**, all passing.
- The 213 pre-0.3 tests still pass. A small number of obsolete 0.2-only
  assertions (version constant, 15-keyword registry size/set, expectations that
  `class`/`try`/`raise`/`import` are unsupported, the bundled example list, and
  tests that used `import os` as an unsupported-import example) were updated to
  the 0.3 contracts; the unsupported-import tests now use
  `from os import path`. No test was deleted and no test was weakened to hide a
  failure.
- Version is `0.3.0` in `akuupy/keywords.py` (`AKUUPY_VERSION`),
  `akuupy.__version__`, `python main.py --version`, and `requirements.txt`.
- README updated for 0.3.0: release notes, updated keyword/support tables,
  classes, inheritance, exceptions, modules, CLI `--module-root`, error
  reference, security architecture, limitations, examples, tests, and PyCharm
  setup.

### Compatibility

- All existing list, dictionary, tuple, string, function, control-flow,
  closure, scope, operator, builtin, method, error-message, and limit behavior
  is preserved. `BUILTIN_NAMES` remains exactly the same 25 names and
  `_METHOD_ALLOWLIST` remains limited to the same six built-in value types
  (`str`, `list`, `tuple`, `dict`, `set`, `frozenset`).
- Existing `.ak` programs that do not use a new keyword and do not trigger one
  of the newly documented errors produce the same results. Public attribute
  assignment on user objects is new; on built-in values, functions, modules,
  and built-in exception classes it is rejected.

---

## Quick start

### Installation

AkuuPy 0.6.1 was released on 2026-12-30 as source under the `v0.6.1` tag. The
source archive `AkuuPy-0.6.1.tar.gz` is attached to the GitHub Release. AkuuPy
is not published on PyPI and has no build step. Earlier `v0.6.0`, `v0.5.0`,
`v0.4.0`, and `v0.3.0` releases and source archives remain available.

1. Extract the release's `AkuuPy-0.6.1.tar.gz` archive (or use the `v0.6.1`
   source checkout). Open a terminal in the `AkuuPy-0.6.1` project root.
2. Install **Python 3.12 or newer**. Check it with `python --version` (on
   Windows, `py -3.12 --version` also works if you use the Python launcher).
   AkuuPy uses only the Python standard library; `requirements.txt` contains no
   third-party packages.
3. Optional: create and activate an isolated environment, then use that
   environment's `python` for the commands below.

   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Windows cmd:        .venv\Scripts\activate.bat
   # Linux/macOS:        source .venv/bin/activate
   ```

4. Verify the checkout and interpreter:

   ```bash
   python main.py --version                   # akuupy 0.6.1
   python -m unittest discover -s tests -t .  # 525 tests
   ```

`python -m pip install -r requirements.txt` is safe but optional: the file
contains comments only and installs nothing.

### Run the examples

From the `AkuuPy` project root:

```bash
# 0.1.0 basics
python main.py run examples/hello.ak
python main.py run examples/conditions.ak
python main.py run examples/loops.ak

# 0.2.0 collections, strings, functions
python main.py run examples/collections.ak
python main.py run examples/dictionaries.ak
python main.py run examples/tuples.ak
python main.py run examples/strings.ak
python main.py run examples/functions.ak

# 0.3.0 classes, exceptions, and local modules
python main.py run examples/classes.ak
python main.py run examples/inheritance.ak
python main.py run examples/exceptions.ak
python main.py run examples/custom_errors.ak
python main.py run examples/modules/main.ak

# New in 0.5.0 standard library (pure in-memory, no files)
python main.py run examples/stdlib/math.ak
python main.py run examples/stdlib/time.ak
python main.py run examples/stdlib/json.ak
```

`python -m akuupy ...` is equivalent to `python main.py ...`.

### First program

Save as `salaan.ak`:

```akuupy
fasal Salaan:
    shaqo __init__(self, magac):
        self.magac = magac

    shaqo hadal(self):
        soo_celi f"Salaan, {self.magac}!"

isku_day:
    daabac(Salaan("Akuu").hadal())
haddii_qalad_dhaco Exception as e:
    daabac("Khalad:", e)
```

```bash
python main.py run salaan.ak
```

Output:

```
Salaan, Akuu!
```

The translated Python form is:

```python
class Salaan:
    def __init__(self, magac):
        self.magac = magac

    def hadal(self):
        return f"Salaan, {self.magac}!"

try:
    print(Salaan("Akuu").hadal())
except Exception as e:
    print("Khalad:", e)
```

### Python API

```python
from akuupy import (
    ExecutionLimits,
    Interpreter,
    JsonPolicy,
    StdlibPolicy,
    run,
    run_file,
    translate,
)

translate('daabac("Salaan")')
# 'print("Salaan")'

run('daabac("Salaan")')          # prints: Salaan
run_file("examples/classes.ak")  # executes a .ak file

run_file("examples/modules/main.ak", module_root="examples/modules")

# Capture output, feed input, tighten limits, approve a module root:
import io

stdout = io.StringIO()
interpreter = Interpreter(
    stdin=io.StringIO("Ayaan\n"),
    stdout=stdout,
    limits=ExecutionLimits(max_steps=50_000, max_recursion_depth=50),
    module_root=".",
)
interpreter.run('magac = geli("Magacaaga: ")\ndaabac("Salaan,", magac)\n')
print(stdout.getvalue())          # Magacaaga: Salaan, Ayaan

# Check a program without executing it or loading imports:
Interpreter().check('soo_geli aan_jirin\n', filename="check.ak")

# Structured diagnostics and errors:
from akuupy import AkuuError, diagnostic_from_error

try:
    Interpreter().run('daabac(aan_jirin)\n', filename="demo.ak")
except AkuuError as error:
    print(error.code, error.phase, error.hint)
    data = diagnostic_from_error(error).to_dict()
    print(data["code"], data["message"])

# Opt-in tracing receives frozen TraceEvent records:
from akuupy import TraceEvent

events: list[TraceEvent] = []
run('daabac("Salaan")\n', filename="demo.ak", trace_hook=events.append)
print(events[0].kind, events[0].function, events[0].lineno)

# 0.5.0 host-side stdlib policy (trusted embedder configuration):
policy = StdlibPolicy(
    json=JsonPolicy(max_chars=100_000, max_depth=32),
    clock=None,
)
Interpreter(stdlib_policy=policy).run(
    'soo_geli stdlib.json as j\ndaabac(j.stringify(j.parse("[1, 2]")))\n'
)
```

Useful public names exported from `akuupy`:

| Name | Purpose |
| --- | --- |
| `translate(source, filename="<akuu>")` | Return translated Python source. |
| `translate_with_details(source, filename="<akuu>")` | Return a `TranslationResult` with replacement metadata. |
| `Interpreter(stdin=..., stdout=..., input_fn=..., limits=..., module_root=..., trace_hook=..., stdlib_policy=...)` | Reusable interpreter instance. `module_root` is `None` by default; when omitted, each run derives its approved root from the entry file, or the current directory for pseudo-filenames. `trace_hook` is an optional callable receiving `TraceEvent` objects. `stdlib_policy` is an optional `StdlibPolicy` (defaults to `StdlibPolicy()`); its read-only `interpreter.stdlib_policy` property is preserved across runs while per-run stdlib namespaces are rebuilt. |
| `interpreter.execute(source, filename="<akuu>")` / `.run(...)` | Translate, validate, analyze, and execute a string. Resets per-run state, including the module cache and exception stack. |
| `interpreter.run_file(path)` | Read a UTF-8 `.ak` file and execute it. The interpreter's configured `module_root` is left unchanged. |
| `interpreter.check(source, filename="<akuu>")` | Translate, parse, validate, and analyze without executing or loading modules. |
| `interpreter.modules` | Read-only snapshot (`dict` copy) of canonical module `Path -> record` entries for the current run. |
| `run(source, filename=..., *, stdin=None, stdout=None, input_fn=None, limits=None, module_root=None, trace_hook=None, stdlib_policy=None)` | One-shot string execution. |
| `run_file(path, *, stdin=None, stdout=None, input_fn=None, limits=None, module_root=None, trace_hook=None, stdlib_policy=None)` | One-shot file execution. |
| `ExecutionLimits(...)` | Resource limits (frozen dataclass). |
| `JsonPolicy`, `StdlibPolicy` | Frozen host-side 0.5.0 standard-library policy dataclasses; never exposed to or writable from `.ak`. |
| `KEYWORDS`, `KEYWORD_SPECS`, `TRANSLATION_MAP`, `PYTHON_TO_AKUU`, `AKUUPY_VERSION` | Read-only keyword registry and version. |
| `AkuuError`, `TranslationError`, `AkuuSyntaxError`, `UnsupportedFeatureError`, `AkuuRuntimeError`, `SecurityError`, `ExecutionLimitError`, `RuntimeFrame` | Error types. Every error also has `.code`, `.phase`, `.hint`, and `.to_diagnostic()`. |
| `Diagnostic`, `diagnostic_from_error`, `diagnostic_from_os_error`, `DIAGNOSTIC_CODES` | Structured, JSON-serializable diagnostics and stable code registry. |
| `TraceEvent` | Frozen execution trace event passed to `trace_hook`. |

`input_fn(prompt) -> str` lets an embedder replace `geli` input (for a GUI, test
harness, or notebook) instead of reading from `stdin`.

---

## Keywords

These are the **21 keywords** in AkuuPy 0.6.1. Only **exact `NAME` tokens** are
translated; the registry lives in `akuupy/keywords.py`.

| AkuuPy | Python | Category | Example |
| --- | --- | --- | --- |
| `daabac` | `print` | builtin | `daabac("Salaan")` |
| `geli` | `input` | builtin | `magac = geli("Magacaaga: ")` |
| `haddii` | `if` | conditional | `haddii dhibco >= 60:` |
| `haddii_kale` | `else` | conditional | `haddii_kale:` |
| `haddii_kale_haddii` | `elif` | conditional | `haddii_kale_haddii dhibco >= 80:` |
| `inta` | `while` | loop | `inta tiro < 10:` |
| `ku_celi` | `for` | loop | `ku_celi x gudaha range(5):` |
| `gudaha` | `in` | operator | `haddii "a" gudaha qoraal:` |
| `shaqo` | `def` | function | `shaqo salaam(magac):` |
| `soo_celi` | `return` | function | `soo_celi natiijo` |
| `Run` | `True` | constant | `waa_xiis = Run` |
| `Been` | `False` | constant | `waa_khalad = Been` |
| `iyo` | `and` | operator | `haddii x > 0 iyo x < 10:` |
| `ama` | `or` | operator | `haddii x == 0 ama x == 1:` |
| `ma` | `not` | operator | `haddii ma x:` |
| `fasal` | `class` | class | `fasal Arday:` |
| `isku_day` | `try` | exception | `isku_day:` |
| `haddii_qalad_dhaco` | `except` | exception | `haddii_qalad_dhaco ValueError as e:` |
| `ugu_dambayn` | `finally` | exception | `ugu_dambayn:` |
| `tuur_qalad` | `raise` | exception | `tuur_qalad ValueError("khalad")` |
| `soo_geli` | `import` | module | `soo_geli xisaab as x` |

### Translation rules

- The translator tokenizes the source with Python's `tokenize` module and
  rewrites only exact `NAME` tokens that match a registry keyword. It never
  does whole-string replacement, so:
  - **Strings are preserved:** `"fasal isku_day tuur_qalad"` stays as written.
  - **Comments are preserved:** `# haddii waa Somali` stays a comment.
  - **Identifiers are untouched:** `daabac_2`, `fasal_x`, `isku_day_2`, and
    `soo_geli_3` are ordinary identifiers.
  - **Indentation, blank lines, CRLF/LF line endings, non-ASCII text, and final
    newline presence/absence** are preserved byte-for-byte outside replaced
    keyword tokens.
- **Normal Python still works:** English keywords (`if`, `for`, `def`,
  `class`, `try`, `except`, `finally`, `raise`, `import`, `return`, `True`, …)
  and mixed Somali/English programs are accepted.
- **Attribute names after a dot are never translated:** `x.ma` or `obj.Run`
  keep their attribute spelling (they are ordinary attribute lookups at
  runtime).
- **F-strings:** literal text inside `f"…"` is preserved; replacement fields
  are translated, for example `f"{x haddii Run haddii_kale 0}"` becomes
  `f"{x if True else 0}"`. This relies on Python 3.12+ f-string tokenization.
- Keywords are **reserved** everywhere except after a dot. A parameter or
  keyword-argument name that is itself an AkuuPy keyword is translated and
  rejected; prefer names such as `magac`, `tiro`, `x`, `value`, or `e`.
  Builtin/method keyword names (`sep`, `end`, `key`, `reverse`, `default`,
  `start`, `ndigits`, `module_root`) do not clash.

---

## Language supported in 0.6

AkuuPy accepts a deliberately restricted subset of Python syntax and executes it
with its own evaluator.

### Supported

- **Literals and comprehensions:** integers, floats, strings
  (single/double/triple quoted, raw strings, f-strings with conversions and
  format specs), `Run`/`Been`/`True`/`False`, `None`, list `[...]`,
  tuple `(...)`, dict `{k: v}`, set `{a, b}`. Starred unpacking works in
  list/tuple/set/dict displays and calls. List `[expr for ...]`, set
  `{expr for ...}`, and dict `{key: value for ...}` comprehensions support
  multiple `for` clauses, `if` filters, unpacking targets, and nested
  comprehensions with Python-like lexical scope and no loop-variable leakage.
- **Lambda expressions:** `lambda params: expression` with positional-only,
  defaults, `*args`, keyword-only, and `**kwargs` parameters. Lambdas are
  interpreter-owned callables using the normal function call/closure path;
  they work as `key=` callbacks, in classes/methods, and recursively.
- **Operators:** `+ - * / // % **`, `<< >> & | ^`, unary `+ - ~`, `ma`/`not`,
  `iyo`/`and`, `ama`/`or` (short-circuiting), comparisons
  `== != < <= > >= is is not in not in` (including chained comparisons),
  indexing/slicing `x[i]`, `x[a:b:c]`, and the conditional expression
  `a haddii shuruud haddii_kale b`.
- **Statements:**
  - assignment (chained, tuple/list unpacking, one starred target, subscript
    and slice assignment), augmented assignment (`+=`, `*=`, `|=` …), `del` on
    names, subscripts, slices, tuple targets, and public attributes of
    controlled instances/classes, `assert`, `pass`;
  - `haddii` / `haddii_kale_haddii` / `haddii_kale` / `if`/`elif`/`else`;
  - `inta` / `while` and `ku_celi` / `for` (with optional `haddii_kale`/`else`
    blocks), `break`, `continue`;
  - `shaqo` / `def` functions with positional-only (`/`), defaults, `*args`,
    keyword-only parameters, `**kwargs`, `soo_celi`/`return`, recursion,
    closures, `global`, and `nonlocal`;
  - `fasal` / `class` definitions with single or multiple bases, class
    attributes, methods, and optional `__init__`;
  - `isku_day` / `try`, `haddii_qalad_dhaco` / `except` (bare, class, or tuple
    of classes, optional `as name`), `haddii_kale` / `else`, `ugu_dambayn` /
    `finally`, and `tuur_qalad` / `raise` (with optional `from`);
  - `soo_geli` / `import` of local `.ak` modules (aliases, dotted names, and
    multiple comma-separated modules) and the three approved built-in
    `stdlib.xisaab`/`stdlib.waqti`/`stdlib.json` leaves (see
    [Standard library (`stdlib`)](#standard-library-stdlib));
  - expression statements (bare calls).
- **Mixed keywords** in the same program, for example:

  ```akuupy
  shaqo salaam(magac, x = Run):
      haddii magac iyo x:
          daabac("Salaan, " + magac)
          soo_celi Been
      soo_celi Run

  daabac(salaam("Akuu"))   # Salaan, Akuu  /  False
  ```

### Builtin functions (25-name whitelist)

Only these 25 builtins are in `BUILTIN_NAMES`; no host builtin is exposed
directly:

`print` (`sep`, `end` only), `input` (optional prompt), `len`, `range`, `int`,
`float`, `str`, `bool`, `list`, `tuple`, `dict`, `set`, `abs`, `round`, `chr`,
`ord`, `any`, `all`, `sum`, `min`, `max`, `sorted`, `reversed`, `enumerate`,
`zip`.

Notes and intentional differences from full Python:

- `print` accepts only `sep` and `end` (no `file` or `flush`).
- `sorted` takes an iterable plus `key` and `reverse`; `min`/`max` take `key`
  and `default`; `sum` takes `start`; `enumerate` takes `start`; `round` takes
  `ndigits`.
- `enumerate`, `zip`, and `reversed` return lazy iterators that work with
  `ku_celi`/`for` or materialize through `list(...)`, `tuple(...)`, etc.
- `int`/`float`/`str`/`bool` validate their positional argument counts with
  the Somali arity message, then forward to the corresponding safe Python
  builtin; host errors are wrapped as AkuuPy errors.
- **Added per interpreter in 0.3.0 (unchanged in 0.4.0, 0.5.0, and 0.6.0), outside `BUILTIN_NAMES`:**
  - `super` — the controlled superclass proxy helper;
  - 31 built-in exception classes — from `BaseException` and `Exception` down
    to `ValueError`, `TypeError`, `ImportError`, `LookupError`, etc. (see
    [Built-in exception hierarchy](#built-in-exception-hierarchy)).
- **Standard library (introduced in 0.5.0; `xisaab` extended in 0.6.0):**
  `soo_geli stdlib.xisaab`, `soo_geli stdlib.waqti`, and
  `soo_geli stdlib.json` load read-only virtual namespaces. They add no builtin names to `BUILTIN_NAMES` and no `.ak`
  names unless imported. `soo_geli stdlib` alone and unknown/deferred
  `stdlib.*` names raise catchable `ModuleNotFoundError` at run time.
- `eval`, `exec`, `compile`, `open`, `getattr`, `setattr`, `hasattr`,
  `delattr`, `globals`, `locals`, `vars`, `dir`, `type`, `object`,
  `__import__`, `map`, `filter`, `iter`, `next`, `frozenset`, `bytes`, and
  every other Python builtin are **not available** (`NameError` with
  `Variable aan jirin.`).

### Methods on built-in values (allowlist)

Attribute access returns a callable wrapper only for a fixed allowlist of
non-private methods on the exact built-in types `str`, `list`, `tuple`,
`dict`, `set`, and `frozenset` (the full list is `_METHOD_ALLOWLIST` in
`akuupy/_runtime.py`). This is unchanged from 0.2.0:

- **str:** `capitalize`, `casefold`, `center`, `count`, `endswith`,
  `expandtabs`, `find`, `index`, `isalnum`, `isalpha`, `isascii`,
  `isdecimal`, `isdigit`, `isidentifier`, `islower`, `isnumeric`,
  `isprintable`, `isspace`, `istitle`, `isupper`, `join`, `ljust`, `lower`,
  `lstrip`, `partition`, `removeprefix`, `removesuffix`, `replace`, `rfind`,
  `rindex`, `rjust`, `rpartition`, `rsplit`, `rstrip`, `split`, `splitlines`,
  `startswith`, `strip`, `swapcase`, `title`, `upper`, `zfill`
  (notably **no** `format`, `format_map`, `translate`, `encode`, or `__*__`).
- **list:** `append`, `clear`, `copy`, `count`, `extend`, `index`, `insert`,
  `pop`, `remove`, `reverse`, `sort`.
- **tuple:** `count`, `index`.
- **dict:** `clear`, `copy`, `get`, `items`, `keys`, `pop`, `popitem`,
  `setdefault`, `update`, `values`.
- **set / frozenset:** `add` (set only), `clear` (set only), `copy`,
  `difference`, `difference_update` (set only), `discard` (set only),
  `intersection`, `intersection_update` (set only), `isdisjoint`, `issubset`,
  `issuperset`, `pop` (set only), `remove` (set only),
  `symmetric_difference`, `symmetric_difference_update` (set only), `union`,
  `update` (set only).

Any other attribute on a built-in value — including every name starting with
`_` — is rejected (`AttributeError` or `SecurityError`). Testing
`hasattr`/`getattr` is not possible because those builtins do not exist.

### Rejected features

The validator rejects these before execution begins, with
`UnsupportedFeatureError` (or `SecurityError` for private attributes, or an
`AkuuSyntaxError`/Python parse error for malformed syntax):

- `from ... import` (all forms), `import *`, relative imports (`from . import`),
  and module paths that are not dot-separated identifiers.
- Generator expressions `(x for x in ...)`; `yield` and `yield from`.
- `with`, `match`/`case`, walrus operator `:=`, matrix multiplication `@`.
- `async`/`await`, `async for`/`async with`, `yield`/`yield from`.
- decorators, type annotations, type comments, type parameters, type aliases.
- class keyword arguments (`metaclass=...`), starred bases, class decorators.
- `bytes`, `complex`, and `Ellipsis` (`...`) literals.
- private/dunder attribute access (`x.__class__`, `x._secret`, `A.__mro__`,
  `m.__dict__`), with the single controlled exception
  `super().__init__(...)`.
- public attribute assignment/deletion on anything except controlled AkuuPy
  instances and user-defined classes: built-in values, functions, modules,
  built-in exception classes, and raw wrappers are rejected. Modules and
  built-in exception classes are always read-only.
- `from __future__ import ...`, `global`/`nonlocal` misuse, multiple starred
  targets, and placement errors for `break`/`continue`/`return`/`nonlocal` are
  reported as static errors with a location in the original `.ak` file.

---

## Collections, strings, and functions

The 0.2.0 collection, string, and function behavior is preserved. This section
summarizes the contracts; every operation is still checked by the same
resource guards.

### Lists

Lists are ordered, mutable sequences created with `[...]` or `list(...)`.
They can hold any AkuuPy value, including instances, other lists, and
dictionaries; nested values are shared by reference, and `==` compares element
by element.

| Task | Syntax | Notes |
| --- | --- | --- |
| Create | `["Akuu", "Hodan"]`, `list(range(3))`, `[0] * 5` | Copy/allocation is size-guarded. |
| Read / update item | `x[0]`, `x[-1]`, `x[1] = v` | Out-of-range access raises `IndexError` with `Index-ka aad codsatay lama helin.` |
| Slice | `x[1:3]`, `x[::-1]`, `x[1:3] = [20]`, `del x[0:2]` | Slices copy; growth is checked against `max_sequence_length`. |
| Add | `append`, `extend`, `insert` | Return `None`; growth is checked. |
| Remove | `remove`, `pop`, `clear` | `remove` of missing value raises `ValueError`; `pop` on empty/bad index raises `IndexError`; `pop` takes at most one argument. |
| Reorder | `sort(...)`, `reverse()` | In place, return `None`. |
| Inspect / iterate | `len`, `count`, `index`, `copy`, `in`, `ku_celi` | `copy()` is shallow; `index` raises `ValueError` when absent. |
| Combine | `x + y`, `x * n` | Return new lists, size-guarded. |

`list.sort(*, key=None, reverse=False) -> None` is stable, keyword-only,
atomic on key/comparison failure, and accepts only `None` or a wrapped callable
(`shaqo`, whitelisted builtin, bound method) as `key`. Equal keys keep their
original order. Key calls run through the interpreter and consume steps.

```akuupy
tirooyin = [5, 2, 9, 1, 7]
tirooyin.sort()
tirooyin.reverse()
daabac(tirooyin)                     # [9, 7, 5, 2, 1]

shaqo dherer(qoraal):
    soo_celi len(qoraal)

magacyo = ["Akuu", "Hodan", "Deeqa"]
magacyo.sort(key=dherer)
daabac(magacyo)                      # ['Akuu', 'Hodan', 'Deeqa']
daabac(tirooyin[1:3], tirooyin[::-1])  # [7, 5] [1, 2, 5, 7, 9]
```

The full list example is `examples/collections.ak`.

### Dictionaries

Dictionaries map hashable keys to values and preserve insertion order.
Numbers, strings, booleans, `None`, and tuples of hashable values work as keys;
lists, dictionaries, and sets raise `TypeError` with
`Nooca xogta lama jaanqaadayo.` when used as keys.

| Task | Syntax | Notes |
| --- | --- | --- |
| Create | `{"magac": "Akuu"}`, `dict()`, `dict(pairs)`, `{**d1, **d2}` | `dict(...)` takes at most one positional argument plus keyword arguments. |
| Read | `d["magac"]`, `d.get(key)`, `d.get(key, default)` | Missing subscript raises `KeyError` with `Dictionary key-ga lama helin.`; `get` returns `None` or the default. |
| Update / add | `d["da"] = 21`, `d.update(...)`, `d.setdefault(key, default)` | `update` validates on a copy and commits atomically; growth is checked. |
| Remove | `pop(key[, default])`, `popitem()`, `del d[key]`, `clear()` | Missing keys raise the dictionary `KeyError` unless `pop` has a default. |
| Views | `keys()`, `values()`, `items()` | Live read-only views supporting `len`, `in`, iteration, `list(...)`; not subscriptable and expose no methods. |
| Query / merge | `len`, `key in d`, `==`, `d | other`, `d |= other`, `copy()` | `|` creates a new merged dict with right side winning; `copy()` is shallow. |
| Iterate | `ku_celi key gudaha d:`, `ku_celi k, v gudaha d.items():` | Plain iteration yields keys in insertion order. |

`dict.update` accepts zero or one positional argument plus keyword arguments,
checks `max_sequence_length` on a copy, and leaves the dictionary unchanged on
error. `dict.setdefault` checks growth before inserting. Live views cannot be
modified. Nested dictionaries are shared by reference.

```akuupy
arday = {"magac": "Akuu", "da": 20}
arday["da"] = 21
arday.update({"fasalka": "10A"})
daabac(arday.get("telefoon", "lama hayo"))   # lama hayo
daabac(list(arday.keys()))                    # ['magac', 'da', 'fasalka']
ku_celi key, qiime gudaha arday.items():
    daabac(" -", key, "=", qiime)
```

The full dictionary example is `examples/dictionaries.ak`.

### Tuples

Tuples are ordered, immutable sequences. `()` is empty and `("keliya",)` is a
one-element tuple. Indexing, slicing, `len`, membership, iteration, unpacking,
`count`, `index`, `+`, and `*` work as in Python. Item/slice assignment and
deletion raise `TypeError` with `Nooca xogta lama jaanqaadayo.`; mutating
methods are absent from the allowlist and raise `AttributeError`. A tuple can
contain mutable values (for example a list) whose contents can still change.

```akuupy
midabada = ("casaan", "buluug", "cagaar")
casaan, buluug, cagaar = midabada
daabac(midabada[1:3], len(midabada))    # ('buluug', 'cagaar') 3
xogta = ("Akuu", ["Python", "AkuuPy"])
xogta[1].append("Somali")
daabac(xogta)                           # ('Akuu', ['Python', 'AkuuPy', 'Somali'])
```

The full tuple example is `examples/tuples.ak`.

### Strings

Strings are immutable Unicode sequences. Indexing and slicing work as in
Python; out-of-range indexes raise `IndexError` with
`Index-ka aad codsatay lama helin.`; item assignment/deletion raises `TypeError`
with `Nooca xogta lama jaanqaadayo.`. Concatenation and repetition are
size-guarded. All methods return a new string.

| Method | What it does | Example → result |
| --- | --- | --- |
| `upper()` / `lower()` | Change case. | `"Akuu".upper()` → `"AKUU"` |
| `strip([chars])` | Remove surrounding whitespace/characters. | `"  AKUU  ".strip()` → `"AKUU"` |
| `split([sep[, maxsplit]])` | Split into a list of strings. | `"a,b,c".split(",", 1)` → `['a', 'b,c']` |
| `join(iterable)` | Join strings with this separator; total length guarded. | `" | ".join(["Akuu", "Py"])` → `"Akuu | Py"` |
| `replace(old, new[, count])` | Replace occurrences; result length guarded. | `"a-b-c".replace("-", "+")` → `"a+b+c"` |
| `startswith` / `endswith` | Prefix/suffix test (optional slice bounds). | `"AkuuPy".startswith("Akuu")` → `True` |
| `find` / `rfind` / `index` / `rindex` | Search; `find` returns `-1`, `index` raises `ValueError`. | `"AkuuPy".find("Py")` → `4` |
| `count(sub[, start[, end]])` | Count non-overlapping occurrences. | `"banana".count("a")` → `3` |
| `capitalize()` / `title()` | Capitalize text/words. | `"akuupy waa luuqad".title()` → `"Akuupy Waa Luuqad"` |

Additional allowlisted string methods: `casefold`, `center`, `expandtabs`,
`isalnum`, `isalpha`, `isascii`, `isdecimal`, `isdigit`, `isidentifier`,
`islower`, `isnumeric`, `isprintable`, `isspace`, `istitle`, `isupper`,
`ljust`, `lstrip`, `partition`, `removeprefix`, `removesuffix`, `rjust`,
`rpartition`, `rsplit`, `rstrip`, `splitlines`, `swapcase`, `zfill`.

Not available: `format`, `format_map`, `encode`, `translate`, and everything
private. `%` formatting works through the `%` operator and is guarded for huge
widths; f-strings are usually clearer.

```akuupy
magac = "  AKUU  "
daabac("[" + magac.strip() + "]", "[" + magac.lower() + "]")
qoraal = "AkuuPy waa luuqad cusub"
daabac(qoraal.startswith("Akuu"), qoraal.endswith("cusub"))
daabac(qoraal.find("luuqad"), qoraal.find("Python"))
daabac(" | ".join(qoraal.split()))
```

The full string example is `examples/strings.ak`.

### Functions

Functions are defined with `shaqo` (or `def`) and return values with
`soo_celi` (or `return`). A function that finishes without `return`, or executes
a bare `soo_celi`, returns `None`. Functions are ordinary values: they can be
stored in variables, passed as callbacks (`key=` to `sort`, `sorted`, `min`,
`max`), and returned from other functions.

| Task | Syntax | Notes |
| --- | --- | --- |
| Define | `shaqo isku_dar(a, b):` | `shaqo`/`def` and all other keywords can be mixed with English. |
| Parameters | `shaqo f(a, b = 2, *args, c, **opts):` | Positional-only before `/`, defaults, `*args`, keyword-only, `**kwargs`. Defaults are evaluated once when the definition runs. |
| Call | `f(1, b=2)`, `f(*items)`, `f(**options)` | `*` accepts any iterable; `**` accepts only a `dict` with string keys. |
| Scope | local, `global name`, `nonlocal name` | Reading a global/enclosing binding needs no declaration; assigning needs `global`/`nonlocal`. Mutable globals can be mutated without `global`. |
| Recursion | direct/indirect self-call | Bounded by `max_recursion_depth`; exceeding it raises `ExecutionLimitError`. |
| Collections | Pass lists/dicts and mutate them | Arguments are references; use `soo_celi` for a new value. |
| Callability | `f()`, `sort(key=f)` | Only wrapped functions, builtins, bound methods, exception constructors, and classes are callable. |

Argument-binding mistakes raise `TypeError` with `Tirada arguments-ka sax ma
aha.` and a specific explanation. Missing positional, too many positional,
unknown/duplicate keyword, missing keyword-only, bad `**` mapping, and
non-callable errors all include the calling frame and the function frame.

```akuupy
shaqo isku_dar(a, b):
    soo_celi a + b

shaqo salaan(magac, erey = "Salaan"):
    soo_celi erey + ", " + magac + "!"

natiijo = 100

shaqo labanlaab(n):
    natiijo = n * 2
    soo_celi natiijo

shaqo factorial(n):
    haddii n <= 1:
        soo_celi 1
    soo_celi n * factorial(n - 1)

daabac(isku_dar(10, 20))               # 30
daabac(salaan("Akuu"))                 # Salaan, Akuu!
daabac(labanlaab(21), natiijo)         # 42 100
daabac(factorial(5), factorial(10))    # 120 3628800
```

The full function example is `examples/functions.ak`.

---

## Classes, objects, and inheritance

Classes are defined with `fasal` (or `class`). The class body is executed once
when the definition runs, and its namespace becomes the class attribute mapping.

```akuupy
fasal Bangi:
    bangiyada = 0

    shaqo __init__(self, milkiile, lacag):
        self.milkiile = milkiile
        self.lacag = lacag
        Bangi.bangiyada += 1

    shaqo sheeg(self):
        soo_celi f"{self.milkiile}: ${self.lacag}"

b1 = Bangi("Amina", 100)
b2 = Bangi("Hodan", 50)
daabac(b1.sheeg())            # Amina: $100
daabac(b2.sheeg())            # Hodan: $50
daabac(Bangi.bangiyada)       # 2
```

### Constructors and instances

- Calling a class creates a fresh `AkuuInstance` and invokes the nearest
  `__init__` found in the MRO with the instance as the first argument.
  `fasal A: pass; A(1)` raises `TypeError` because no constructor accepts
  arguments; `A()` succeeds.
- `__init__` must return `None`. Returning any non-`None` value raises
  `TypeError`.
- An inherited `__init__` is used when a subclass does not define its own.
- Constructor arguments support positional arguments, keyword arguments,
  defaults, `*args`, `**kwargs`, and the same binding errors as functions.
- Arguments can be any AkuuPy value. There is no implicit type checking.
- `self` is an ordinary parameter name; it is not a keyword and is not
  required to be called `self`.
- Objects are created by the interpreter only. Calling a class with the wrong
  argument count raises `TypeError` with the standard Somali arity phrase.

### Instance and class attributes

- Names assigned in the class body are **class attributes**, shared by all
  instances until shadowed.
- Assigning `self.name = value` in a method creates an **instance attribute**,
  isolated per instance. Reading an attribute checks the instance mapping
  first, then walks the MRO of class attributes.
- Public attributes can be read, assigned, augmented (`+=`), and deleted on
  user-defined instances and classes:
  - `obj.x`, `obj.x = 1`, `obj.x += 1`, `del obj.x`;
  - `Class.x`, `Class.x = 1`, `Class.x += 1`, `del Class.x`.
- Assigning or deleting on built-in values, functions, module namespaces, or
  the built-in exception classes is rejected with `UnsupportedFeatureError`
  (`attribute assignment/deletion`). The built-in exception classes are shared
  runtime objects and cannot be patched, so one run cannot leak class-attribute
  changes into a later run on a reused interpreter.
- Missing instance/class attributes raise catchable `AttributeError`:
  - `Sifada 'x' lagama helin nooca 'A'.` for an instance;
  - `Sifada 'x' lagama helin fasal-ka 'A'.` for a class.
- Deleting an inherited class attribute through an instance is an
  `AttributeError` (`... waxay ku jirtaa fasal-ka.`); delete it from the class
  instead.
- Instance and class attribute dictionaries are limited to
  `max_sequence_length` entries. Adding an attribute beyond the limit raises
  `ExecutionLimitError` (`Xadka dhererka xogta (N) ayaa la gaaray.`).
- Internal runtime fields (`klass`, `attrs`, `mro`, module `env`/`path`) are not
  visible through attribute access. A user attribute named `klass` is just an
  ordinary attribute and does not alter host internals.
- Reading or writing any attribute whose name starts with `_` is blocked by
  static validation (`SecurityError`). `super().__init__(...)` is the only
  allowed dunder attribute access.

If an exception escapes a class body, the class name is not bound.

### Methods

- Functions defined directly in a class body are methods. Accessing them on an
  instance returns a bound method wrapper that passes the instance first.
- Accessing a method through the class returns the unbound function:
  `A.m(a)` is valid when `m` expects `self`.
- Methods can call other methods through `self`, be passed as callbacks
  (`ardayda.sort(key=Arday.key)`), and be stored in variables/containers as
  bound methods.
- Methods do **not** close over the class namespace (matching Python). They
  close over the lexical scope enclosing the class, while class attributes are
  reached through `self` or the class name. A class body can read enclosing
  function locals and earlier class locals; a later class-body assignment does
  not make an earlier read use the class local.

```akuupy
x = 100
fasal A:
    x = 5
    shaqo module_x(self):
        soo_celi x            # module global 100
    shaqo class_x(self):
        soo_celi self.x       # class/instance attribute 5
```

### Inheritance, MRO, and `super()`

```akuupy
fasal Xayawaan:
    nooc = "xayawaan"

    shaqo __init__(self, magac):
        self.magac = magac

    shaqo hadal(self):
        soo_celi f"{self.magac} waa {self.nooc}"

fasal Bisad(Xayawaan):
    nooc = "bisad"

    shaqo __init__(self, magac, cod):
        super().__init__(magac)
        self.cod = cod

    shaqo hadal(self):
        soo_celi super().hadal() + f" - cod: {self.cod}"

b = Bisad("Mimi", "miyaw")
daabac(b.hadal())            # Mimi waa bisad - cod: miyaw
daabac(b.magac)              # Mimi
daabac(Xayawaan.nooc)        # xayawaan
```

- **Single and multiple inheritance** are supported:
  `fasal D(B, C):`. The MRO is computed with **C3 linearization**. Duplicate
  bases, invalid base values (anything not an AkuuPy class), or inconsistent
  MROs raise catchable `TypeError`.
- Attribute lookup walks the computed MRO. Overridden methods are selected from
  the most-derived class; inherited methods not overridden can themselves call
  `super()` and participate dynamically in the instance's MRO.
- **Zero-argument `super()`** works inside methods and resolves the superclass
  after the method's owner class using the current instance's MRO:
  `super().__init__(...)`, `super().hadal()`.
- **Explicit `super(Class, instance)`** starts lookup after `Class` in the MRO
  of the instance's class. The class must be in that MRO; otherwise a
  catchable `TypeError` is raised. `super()` with one or more than two
  arguments is a `TypeError`.
- `super()` outside a method (without explicit arguments) raises catchable
  `RuntimeError`.
- `super().__init__(...)` is the only dunder attribute access accepted
  statically and at runtime. It dispatches to a user `__init__` in the
  remaining MRO, or to the native exception constructor when a built-in
  exception base comes next. Native exception init accepts positional
  arguments and rejects keyword arguments.
- Method tracebacks use the method name (`in hadal`) and the original `.ak`
  source line.

Object and class string forms are defaults: `str(instance)` and `print(instance)`
produce `<ClassName object>`; `repr`/`print` of a class produces
`<fasal ClassName>`. Custom `__str__`, `__repr__`, `__eq__`, `__hash__`,
arithmetic, comparison, iteration, descriptor, `__new__`, and `__del__` hooks
are not dispatched by the interpreter. Instance equality and hashing are
identity-based.

See `examples/classes.ak` and `examples/inheritance.ak`.

---

## Exceptions and custom errors

### Syntax

```akuupy
isku_day:
    # code that may fail
haddii_qalad_dhaco ValueError as e:
    # first matching handler
haddii_qalad_dhaco (KeyError, IndexError):
    # tuple of accepted classes
haddii_qalad_dhaco:
    # bare handler: catches every language exception
haddii_kale:
    # runs only when the try body finished with no exception
ugu_dambayn:
    # always runs
```

Rules and behavior:

- A `try` may have one or more `except` handlers, an optional `else`, and an
  optional `finally` (a `try`/`finally` without a handler is valid).
- Handlers are checked top to bottom; the first matching exception class or
  tuple member wins. Put subclasses before their base classes.
- A handler type must be an exception class or a tuple of exception classes.
  Anything else raises catchable `TypeError`.
- `as name` binds the caught exception instance for the handler. The binding is
  removed when the handler finishes (including when the handler returns or
  raises), matching Python.
- An exception raised in a handler is **not** caught by sibling handlers; an
  exception raised in `else` is not caught by that `try`'s handlers. Both still
  run `finally` and propagate outward.
- `finally` runs on normal completion, caught or uncaught exceptions, `return`,
  `break`, and `continue`. Control flow or an exception in `finally` overrides
  pending control flow, as in Python.
- Runtime failures (including host failures inside whitelisted builtins) are
  converted to language exception instances and can be caught by matching
  built-in classes. Examples: `ZeroDivisionError`, `IndexError`, `KeyError`,
  `NameError`, `UnboundLocalError`, `TypeError`, `ValueError`,
  `AttributeError`, `AssertionError`, `EOFError`.
- `SecurityError`, `ExecutionLimitError`, static validation errors
  (`AkuuSyntaxError`, `UnsupportedFeatureError`), and uncatchable boundary
  failures are never swallowed by `.ak` handlers, even `except Exception` or a
  bare `except`.

### Raising and re-raising

- `tuur_qalad ValueError("fariin")` raises an exception instance.
- `tuur_qalad ValueError` instantiates the class with no arguments and raises
  it. A class with a required-argument `__init__` raises `TypeError` instead.
- Raising a non-exception value or non-exception class raises catchable
  `TypeError`.
- A bare `tuur_qalad` inside or called from an active `except` handler re-raises
  the active exception and preserves its original raise location/traceback.
  With no active exception it raises catchable `RuntimeError` (`Ma jiro khalad
  firfircoon (active exception) oo dib loo tuuro.`).
- In AkuuPy 0.6.0, a bare `tuur_qalad` directly inside `ugu_dambayn` re-raises
  the pending exception while `finally` runs (after an uncaught exception or
  pending `return`/`break`/`continue`), matching Python. If `finally` was
  entered normally with no active exception, bare `tuur_qalad` raises the same
  catchable `RuntimeError`. Uncatchable boundary errors
  (`SecurityError`/`ExecutionLimitError`/static errors) cannot be swallowed or
  replaced by a `finally` block. See `examples/error_causes.ak`.
- `tuur_qalad NewError("x") from cause` accepts an exception class, exception
  instance, or `None` as the cause and validates that type with a catchable
  `TypeError` otherwise (`from None` clears the cause). In 0.6.0 an uncaught
  error with a cause renders `Khaladka asalka ah (direct cause):` blocks
  recursively, and `Diagnostic.to_dict()` adds an optional `"cause"` object only
  when present. Chains are bounded to 31 rendered links and cycles are cut
  safely; interpreter-owned metadata is never exposed as a public `.ak`
  attribute, and no host traceback object is returned.

### Built-in exception hierarchy

31 built-in exception classes are available per interpreter:

```
BaseException
└── Exception
    ├── ArithmeticError
    │   ├── ZeroDivisionError
    │   ├── OverflowError
    │   └── FloatingPointError
    ├── AssertionError
    ├── AttributeError
    ├── EOFError
    ├── ImportError
    │   └── ModuleNotFoundError
    ├── LookupError
    │   ├── IndexError
    │   └── KeyError
    ├── MemoryError
    ├── NameError
    │   └── UnboundLocalError
    ├── OSError
    │   ├── FileNotFoundError
    │   └── PermissionError
    ├── RuntimeError
    │   ├── RecursionError
    │   ├── NotImplementedError
    │   ├── SecurityError
    │   └── ExecutionLimitError
    ├── StopIteration
    ├── SyntaxError
    ├── TypeError
    └── ValueError
        └── UnicodeError
            └── UnicodeDecodeError
```

Built-in exception instances expose `.args` (a tuple of constructor arguments).
`str(e)` returns the single argument as text, or the tuple representation for
multiple arguments, or `""` when there are no arguments. Printing an exception
uses the same text. For example:

```akuupy
e = ValueError("x")
daabac(e.args, str(e))          # ('x',) x
m = ValueError("a", 2)
daabac(m.args, str(m))          # ('a', 2) ('a', 2)
```

`SecurityError` and `ExecutionLimitError` are present as classes so handlers can
match their hierarchy, but boundary security/limit failures are raised as
host-level uncatchable errors and never reach user handlers.

### Custom exceptions

Custom exceptions are classes derived from `Exception` (or any exception
subclass), including through multiple inheritance. They support inherited
behavior, custom `__init__`, `super().__init__(...)`, custom attributes, and
normal class/method features.

```akuupy
fasal KhaladLacag(Exception):
    shaqo __init__(self, fariin, lacagta):
        super().__init__(fariin)
        self.lacagta = lacagta

fasal KhaladLacagYar(KhaladLacag):
    shaqo __init__(self, lacagta):
        super().__init__("lacagta aad rabto waa yar tahay", lacagta)

shaqo bixi(lacagta_la_hayo, lacagta):
    haddii lacagta > lacagta_la_hayo:
        haddii lacagta - lacagta_la_hayo < 10:
            tuur_qalad KhaladLacagYar(lacagta)
        tuur_qalad KhaladLacag("lacag ku filan ma jirto", lacagta)
    soo_celi lacagta_la_hayo - lacagta

isku_day:
    daabac("Haraaga:", bixi(20, 28))
haddii_qalad_dhaco KhaladLacagYar as e:
    daabac("Yar:", e, "| lacagta:", e.lacagta)
haddii_qalad_dhaco KhaladLacag as e:
    daabac("KhaladLacag:", e, "| lacagta:", e.lacagta)
```

Output:

```
Yar: lacagta aad rabto waa yar tahay | lacagta: 28
```

The full examples are `examples/exceptions.ak` and
`examples/custom_errors.ak`.

### Tracebacks

Uncaught exceptions produce (caret and hint lines appear when known):

```
Khalad: <message> (<ExceptionType>)
  File "<filename>", line N, in <module>
    <original .ak source line>
    <spaces>^
  File "<filename>", line M, in <function-or-method>
    <original .ak source line>
    <spaces>^
  Tilmaam (hint): <hint>
```

- Frames include module frames, functions, methods, and imported module code,
  each with its own original filename, line, and available source column.
- Bare re-raise preserves the original raise frames.
- Stacks longer than 12 frames are abbreviated: first 4, a
  `... N frames oo dhexe ayaa la dhaafay ...` line, and the last 7.
- The CLI never prints a raw Python traceback for expected AkuuPy errors.

---

## Local `.ak` modules and import rules

Modules are ordinary AkuuPy `.ak` files loaded by the interpreter's own safe
loader. Python modules and packages are never imported or exposed.

```akuupy
# examples/modules/xisaab.ak
PI = 3.14159

shaqo isku_dar(a, b):
    soo_celi a + b
```

```akuupy
# examples/modules/main.ak
soo_geli xisaab

daabac("PI:", xisaab.PI)
daabac("Isku dar 7 + 5:", xisaab.isku_dar(7, 5))
```

```
PI: 3.14159
Isku dar 7 + 5: 12
```

### Import syntax

- `soo_geli xisaab` — bind the module namespace as `xisaab`.
- `soo_geli xisaab as x` — bind it as `x`.
- `soo_geli a, b as bee` — multiple imports in one statement.
- `soo_geli pkg.util` — load `pkg/util.ak` and expose the loaded namespace as
  `pkg.util`; intermediate `pkg` namespaces are synthesized.
- `soo_geli pkg.util as u` — bind the leaf namespace directly as `u`.
- Imports are allowed at module level, inside functions, in class bodies, and
  inside `try` handlers. A local import inside a function is local to that
  function.
- `from ... import ...`, `import *`, relative imports, and module names that
  are not dot-separated identifiers are rejected. A module name is always a
  literal static name: `soo_geli magac` means the file `magac.ak`, never the
  value of a variable named `magac`.

### Approved module root and search order

- `Interpreter(..., module_root=DIR)` and `run(..., module_root=DIR)` /
  `run_file(..., module_root=DIR)` approve one directory tree. The CLI option
  `--module-root DIR` does the same.
- With no explicit `module_root`, execution derives the approved root from the
  entry file's directory. For a synthetic filename such as `<akuu>`, the
  current directory is used unless `module_root` is supplied.
- For an import appearing in an importer file, the loader tries:
  1. the importing file's directory (only if it is inside the approved root),
  2. the approved module root (if different).
- For a dotted name `a.b`, each base considers:
  1. `<base>/a/b.ak`,
  2. `<base>/a/b/__init__.ak`.
- For `soo_geli pkg`, candidates are `<base>/pkg.ak` and
  `<base>/pkg/__init__.ak`. For a dotted `soo_geli pkg.util`, intermediate
  `pkg` namespaces are synthesized; `pkg/__init__.ak` is **not** implicitly
  executed as a package initializer. `.ak` files are the only module files.
- The first existing candidate in search order wins. If none exists, the
  interpreter raises catchable `ModuleNotFoundError`:
  `Module-ka '<name>' lama helin. Waa inuu noqdaa fayl .ak gudaha module
  root-ka la oggolaaday.`
- Imports inside functions execute relative to that function's defining
  module file, not the caller's file. An imported function also keeps its
  module's globals and filenames for tracebacks.

### Confinement and safety

- Every module name segment must be a valid Python identifier; `..`, path
  separators, absolute paths, and empty segments are rejected.
- Candidate paths are resolved with `Path.resolve()` (following symlinks) and
  must be inside the resolved approved root. A resolved candidate outside the
  root raises uncatchable `SecurityError`:
  `Path-ka module-ka '<name>' wuu ka baxayaa module root-ka la oggolaaday.`
- An importer path outside the approved root is never searched; resolution
  falls back to the approved root only.
- Files are read as UTF-8 with optional BOM and pass through the same
  translation, validation, scope analysis, and execution pipeline as the entry
  file. A static error in an imported file points to that imported file.
- Module loading cannot reach `os`, `sys`, `pathlib`, `importlib`, `socket`,
  `subprocess`, or any host module. If a local `os.ak` exists inside the
  approved root, `soo_geli os` loads that AkuuPy code; otherwise it raises
  `ModuleNotFoundError`. `examples/modules/xisaab.ak` is simply AkuuPy code.

### Caching, failures, and cycles

- Modules are cached by canonical resolved path for one run. Repeated imports
  (including under different aliases or dotted paths) execute the file once
  and return the same namespace object (`a is b` is `True` for module aliases).
- The entry file is also cached while it is loading, so self-import and import
  cycles are detected. The interpreter resets caches, package namespaces,
  exception state, and class-build state at the start of each `execute`/`run`.
- A circular import raises catchable `ImportError` with the chain:
  `Wareegga (circular import) ayaa la ogaaday: a -> b -> a.` or
  `selfmod -> selfmod.`
- A failed import (syntax/security/runtime error) is removed from the module
  cache and can be retried. Submodules that loaded successfully before a later
  failure remain cached.
- `interpreter.modules` returns a copy of the cache mapping
  `Path -> _ModuleRecord`; mutating the returned dict does not affect the
  interpreter.

### Module namespaces

- `module.NAME` reads a public top-level binding from the module's environment.
  Imported classes, functions, and constants are ordinary values, and classes
  from modules support inheritance and `super()`.
- `module.child` reads a nested loaded package namespace.
- Module attributes are read-only to importing AkuuPy code:
  `m.X = 2`, `del m.X`, and augmented assignment raise uncatchable
  `UnsupportedFeatureError` (`attribute assignment/deletion`).
- Loader internals (`env`, `path`), children not loaded, and missing names
  raise catchable `AttributeError` (`Sifada '<name>' lagama helin nooca
  'module'.`). Private names are blocked by static validation.
- Imported module code can mutate its own module globals through normal module
  assignment or `global` inside its functions; importers observe the shared
  namespace because it is cached.

### Module limits

- Each imported module body runs as an interpreter module frame and consumes
  `max_steps` for its statements/expressions. Import depth counts against
  `max_recursion_depth`; exceeding it raises uncatchable `ExecutionLimitError`.
- Sequence, integer, and power limits apply to values created or mutated by
  imported code.
- Reading/parsing a module file is a host I/O operation and is not charged per
  byte against interpreter steps; module source size is bounded by the file
  system and host memory, not by `max_sequence_length`.

## Standard library (`stdlib`)

AkuuPy 0.5.0 added **exactly three** standard-library leaves; AkuuPy 0.6.0
keeps that set of three leaves and extends only `stdlib.xisaab` with nine new
functions. They are pure in-memory modules with no filesystem or network
capability. The `stdlib` root
namespace is reserved and virtual: it takes precedence over any local
`stdlib.ak` or `stdlib/*` files and never falls back to path-based loading.
Local modules such as `examples/modules/xisaab.ak` remain unaffected because
their names do not start with `stdlib.`.

```akuupy
# Explicit alias form (recommended)
soo_geli stdlib.xisaab as xisaab
soo_geli stdlib.waqti as waqti
soo_geli stdlib.json as json

# Dotted form also works
soo_geli stdlib.xisaab
daabac(stdlib.xisaab.sqrt(16))   # 4.0
```

### Import and namespace rules

- Approved leaves: `stdlib.xisaab`, `stdlib.waqti`, `stdlib.json`. Aliases
  (`soo_geli stdlib.json as j`) and dotted access
  (`stdlib.json.parse(...)`) work through the existing import syntax.
- `soo_geli stdlib` alone, `stdlib.fayl` (and any submodule),
  `stdlib.http` (and any submodule), and every unknown `stdlib.*` name raise
  **catchable `ModuleNotFoundError`** when executed. They are never
  `SecurityError` and never fall back to local files. Static `check` still
  accepts valid dotted import syntax without resolving or loading imports.
- Module namespaces are read-only `AkuuModule` objects exposing only
  `BuiltinFunction` wrappers and plain scalar constants (`PI`, `E`, `TAU`).
  No host module, function, class, module instance, `datetime`, `json` module,
  file handle, or socket is reachable. Missing attributes and host-only names
  raise the interpreter's existing `AttributeError` or static private-name
  `SecurityError`.
- Attribute assignment/deletion on any stdlib module (for example
  `json.parse = ...` or `del json.parse`) raises the existing **uncatchable**
  `UnsupportedFeatureError` (`AKU0003`, `attribute assignment/deletion`),
  exactly like local modules. It is not reclassified as `SecurityError` or
  `ModuleNotFoundError`.
- Importing a standard library leaf opens no path and grants no ambient
  capability. The default interpreter and CLI expose no stdlib filesystem or
  network operation.
- Per-run stdlib namespaces are fresh, but `Interpreter.stdlib_policy` is
  read-only and preserved across `execute`/`run` calls. `Interpreter.reset`
  semantics remain per-run cache/state resets.

### Python embedding API: `JsonPolicy` and `StdlibPolicy`

`akuupy` exports two frozen host-side dataclasses (they are never visible to
`.ak` programs):

```python
from datetime import datetime, timezone
from akuupy import Interpreter, JsonPolicy, StdlibPolicy

policy = StdlibPolicy(
    json=JsonPolicy(
        max_chars=1_000_000,
        max_depth=64,
        max_nodes=100_000,
        max_string_length=1_000_000,
        max_integer_digits=4_300,
    ),
    clock=lambda: datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc),
)
interpreter = Interpreter(stdlib_policy=policy)
```

`JsonPolicy` fields:

| Field | Default | Validation | Effect |
| --- | --- | --- | --- |
| `max_chars` | `1_000_000` | Exact positive `int` (not `bool`) | Raw JSON input length checked **before scanning**; also caps stringify output together with `limits.max_sequence_length`. Counts Unicode code points (`len(str)`), not UTF-8 bytes. Revision 4 Option A adds no separate hard ceiling; values are trusted embedder configuration. |
| `max_depth` | `64` | Exact `int` in `1..128` | Container nesting only. Root scalar depth `0`; root array/object depth `1`; each nested container increments by one. |
| `max_nodes` | `100_000` | Exact positive `int` | Every JSON value (root scalar/container, each array element, each object member value) counts as one node; every object key counts as one additional node. |
| `max_string_length` | `1_000_000` | Exact positive `int` | Decoded string/key code-point limit. Effective bound is `min(max_string_length, limits.max_sequence_length)` for both parse and stringify. |
| `max_integer_digits` | `4_300` | Exact `int` in `1..4300` | Decimal digits excluding sign for JSON integers, parse and stringify. Independent of host `sys.int_max_str_digits`. |

`StdlibPolicy` fields:

| Field | Default | Validation |
| --- | --- | --- |
| `json` | `JsonPolicy()` | Must be a `JsonPolicy` instance; otherwise host-side `TypeError`. |
| `clock` | `None` | `None` or a callable returning a timezone-aware `datetime`; non-callable fails construction with host-side `TypeError`. Used by `stdlib.waqti.now`/`now_utc`; `None` uses the system UTC clock. |

- Both dataclasses are frozen (`frozen=True`); all `JsonPolicy` limit errors are
  host-side Python `ValueError` at construction, and non-callable `clock` or
  wrong `json` type is host-side `TypeError`. They are embedder configuration
  errors, not `.ak` runtime exceptions.
- `StdlibPolicy()` configures only in-memory bounds and no clock override.
  There is **no** `FilePolicy`, file-root configuration, or filesystem/network
  capability to grant.
- `Interpreter(..., stdlib_policy=...)`, `run(..., stdlib_policy=...)`, and
  `run_file(..., stdlib_policy=...)` accept the optional keyword; existing
  calls remain compatible. Passing a non-`StdlibPolicy` value raises host
  `TypeError`.

### `stdlib.xisaab` — math

| Export | Kind / result | Behavior |
| --- | --- | --- |
| `PI`, `E`, `TAU` | Read-only `float` constants | Host `math.pi`, `math.e`, `math.tau`. |
| `sqrt(x)` | `float` | Dual-purpose math: `x` (xisaab: xidid labajibbaaran). Converts to binary64. Finite `x < 0` or `-inf` -> `ValueError`; `+inf` -> `+inf`; `nan` -> `nan`; negative zero preserves signed zero. |
| `floor(x)`, `ceil(x)` | `int` | For exact `int` input (no float conversion), return the same integer after `max_integer_bits` validation. For finite `float`, host floor/ceil; `nan` -> `ValueError`; `±inf` -> `OverflowError`. Result is always checked against `limits.max_integer_bits` (`ExecutionLimitError` if over). |
| `log(x)`, `log10(x)`, `log2(x)` | `float` | Converts to binary64. `x <= 0` (including `-0.0`) or `-inf` -> `ValueError`; finite positive -> finite; `+inf` -> `+inf`; `nan` -> `nan`. |
| `exp(x)` | `float` | Positive finite overflow (host overflow) -> `OverflowError`; `+inf` -> `+inf`; `-inf` -> `0.0`; `nan` -> `nan`; finite negative underflow to `0.0` is allowed. |
| `sin(x)`, `cos(x)`, `tan(x)` | `float` | `±inf` -> `ValueError`; `nan` -> `nan`; finite inputs return finite floats. |
| `asin(x)`, `acos(x)` | `float` | Finite `x` outside `[-1, 1]` or `±inf` -> `ValueError`; `nan` -> `nan`; valid finite input -> finite. |
| `atan(x)` | `float` | `±inf` -> `±pi/2`; `nan` -> `nan`; finite -> finite. |
| `atan2(y, x)` | `float` | Converts both operands; `nan` in either -> `nan`; infinities and signed zeros follow host IEEE `math.atan2` (for example `atan2(0.0, -0.0) == pi`). No domain exception for finite floats. |
| `degrees(x)`, `radians(x)` | `float` | `nan` -> `nan`; `±inf` -> `±inf`; finite conversion, except a finite input that overflows to non-finite in `degrees` raises `OverflowError` rather than returning silent `inf`. |
| `isfinite(x)`, `isnan(x)`, `isinf(x)` | `bool` | Exact `int` classified directly without float conversion (any `int` is finite: `True`, `False`, `False`); `float` classified per IEEE. |

**Added in 0.6.0 (nine functions; `xisaab` now has 31 exports):**

| Export | Kind / result | Behavior |
| --- | --- | --- |
| `isclose(a, b, *, rel_tol=1e-09, abs_tol=0.0)` | `bool` | Exact `int`/`float` operands (`bool` rejected) converted to binary64; tolerances must be exact non-bool numbers and nonnegative (`ValueError` otherwise); keyword-only tolerance arguments. Follows host `math.isclose` semantics: `inf` equals same-sign `inf`, `nan` never close, `a == b` short-circuits (including when a tolerance is `nan`). Host failures are sanitized. |
| `trunc(x)` | `int` | Exact `int` returned unchanged after `max_integer_bits` validation; finite `float` truncated toward zero (`-0.0` -> `0`); `nan` -> `ValueError`; `±inf` -> `OverflowError`. Result is checked against `max_integer_bits` (`ExecutionLimitError`). |
| `gcd(a, b)`, `lcm(a, b)` | `int` | Exact non-bool `int` operands only; negatives allowed (`gcd` nonnegative, `lcm` nonnegative). Both inputs and results are checked against `max_integer_bits`; `lcm(0, x) == 0`; results are exact and deterministic. |
| `hypot(x, y)` | `float` | Exact `int`/`float` operands converted to binary64; follows host `math.hypot` IEEE/NaN/infinity semantics (`hypot(nan, inf)` is `inf`). Finite inputs whose result overflows binary64 -> `OverflowError`; huge int conversion overflow -> `OverflowError`. |
| `factorial(n)` | `int` | Exact non-bool `int` `n >= 0` (`ValueError` for negatives). Input and estimated/result bit sizes are checked against `max_integer_bits` before host work; estimated bit cost is charged to `max_steps`. |
| `comb(n, k)`, `perm(n, k)` | `int` | Exact non-bool nonnegative `int` arguments (`ValueError` otherwise); `k > n` returns `0`; `k == 0` returns `1`. Inputs, pre-estimated high/low result bit estimates, and actual result are checked against `max_integer_bits`; estimated bit cost is charged to `max_steps` **before** calling host `math.comb`/`math.perm`, so huge combinatorics are rejected without unbounded CPU/allocation. |
| `fsum(values)` | `float` | Accepts the controlled iterables programs can build (`list`, `tuple`, `range`, `str` rejected elementwise, etc.); exact non-bool `int`/`float` elements only (bool/non-number -> `TypeError`). Iteration charges steps and enforces `max_sequence_length`; matches `math.fsum` precision (`[1e100, 1.0, -1e100]` -> `1.0`); mixed `+inf`/`-inf` -> `ValueError`; finite overflow -> `OverflowError`; huge int conversion overflow -> `OverflowError`; host failures are sanitized. |

Shared math rules:

- Accepted types are **exact `int` and exact `float`**; `bool` is explicitly
  rejected even though Python treats it as an `int` subclass. Every other
  type and wrong arity/keywords raise catchable `TypeError`.
- Except `floor`/`ceil` (which preserve `int` directly) and the three
  predicates (which classify `int` directly), every numeric argument is
  converted to binary64 `float` before the host call. If that conversion
  overflows (a huge but allowed `int`) -> catchable `OverflowError`. This is
  uniform even for functions such as `log` whose host implementation can
  handle big integers differently.
- Domain violations -> catchable `ValueError`; host/float-conversion overflow,
  `exp` overflow, `floor`/`ceil` of infinity, and non-finite results caused by
  finite inputs (except documented NaN propagation) -> catchable
  `OverflowError`. NaN propagates only where the table says so.
- `floor`/`ceil` (0.5.0) and `trunc`, `gcd`, `lcm`, `factorial`, `comb`,
  `perm` (0.6.0) return integers and enforce `limits.max_integer_bits` via the
  existing integer-size check -> uncatchable `ExecutionLimitError` if exceeded.
  `factorial`/`comb`/`perm` reject obviously oversized results from conservative
  bit estimates before invoking the host operation, and charge estimated CPU
  work to `max_steps`.
- Error messages are adapter-constructed and name the operation/reason; raw
  host exception text is not exposed. No `xisaab` function raises
  `SecurityError`. Any host exception raised by a new 0.6.0 adapter is caught
  and sanitized into a controlled catchable error; `ExecutionLimitError`
  remains uncatchable.
- Powers remain the existing `**` operator with its limits; `abs`, `round`,
  `min`, `max`, `sum`, `int`, and `float` remain the existing builtins. No
  `pow`, random, statistics, complex, decimal, or vector APIs exist.

```akuupy
soo_geli stdlib.xisaab as xisaab

daabac(xisaab.sqrt(16))                 # 4.0
daabac(xisaab.floor(3.7))               # 3
daabac(xisaab.log10(1000))              # 3.0
daabac(xisaab.sin(xisaab.PI / 2))       # 1.0
daabac(xisaab.degrees(xisaab.PI))       # 180.0
daabac(xisaab.gcd(48, 18))              # 6
daabac(xisaab.fsum([1e100, 1.0, -1e100]))  # 1.0
```

### `stdlib.waqti` — ISO-8601 date and time

All date/time values crossing the language boundary are **ISO-8601 strings**
at second precision; no host `datetime`, `timedelta`, or timezone object is
returned.

| Function | Signature | Behavior |
| --- | --- | --- |
| `now()` | `waqti.now()` -> `str` | Reads the configured clock **once**, converts that same instant to the **host local timezone** via `astimezone()`, truncates microseconds (no rounding), and returns ISO-8601 with numeric offset and second precision. |
| `now_utc()` | `waqti.now_utc()` -> `str` | Reads the configured clock once, converts that same instant to UTC, truncates microseconds, and returns ISO-8601 ending in `+00:00`. |
| `format(value, pattern)` | `waqti.format(value, pattern)` -> `str` | Parses `value`, keeps its stated offset (date-only/naive normalized to UTC), and formats fields without host-timezone conversion. |
| `add(value, *, days=0, hours=0, minutes=0, seconds=0)` | `waqti.add(...)` -> `str` | Adds signed exact integer durations. Each duration must be an exact `int` (bool rejected); wrong type or unknown keyword is `TypeError`. Date-only/naive inputs normalize to UTC; aware inputs preserve their stated offset; result is full ISO second precision. |
| `diff(a, b)` | `waqti.diff(a, b)` -> `int` | Parses both inputs (date-only/naive = UTC) and returns exact whole seconds **`b - a`**: positive when `b` is later, zero for the same instant even with different offsets. |

Accepted ISO-8601 input grammar (strict):

- `YYYY-MM-DD` — valid calendar date with year `0001..9999`; interpreted as
  **midnight UTC** (`YYYY-MM-DDT00:00:00+00:00`) in `format`, `add`, and `diff`.
- `YYYY-MM-DDTHH:MM` or `YYYY-MM-DDTHH:MM:SS`, optionally followed by `Z` or
  `±HH:MM`. Omitted seconds are `00`. A date-time **without** a suffix is naive
  and is interpreted as UTC (`+00:00`), never host local time. `Z` is UTC; a
  zero offset (including `-00:00`) is normalized to `+00:00`; `Z` is never
  emitted.
- Hours `00..23`, minutes `00..59`, seconds `00..59`; offsets `00..23` hours
  and `00..59` minutes (`-23:59..+23:59`); Gregorian leap-year rules apply.
- Leading/trailing whitespace, fractional seconds, leap second `60`, localized
  names, arbitrary separators, and out-of-range dates/times/offsets are
  rejected with catchable `ValueError`. Input longer than **64** Unicode code
  points raises uncatchable `ExecutionLimitError` before parsing.

Clock and host-timezone semantics:

- `now()` and `now_utc()` each invoke the configured `clock` callback **once**
  per call. The callback must return a `datetime` with a non-`None` timezone
  (`utcoffset()` not `None`), in any fixed or host-provided offset.
- A non-`datetime` clock result -> catchable `TypeError`; a naive result ->
  catchable `ValueError`; an unexpected exception raised by the clock callback
  itself -> catchable `RuntimeError` with a constructed sanitized message (no
  raw host exception text). These are host-callback contract violations, not
  normal `.ak` input errors.
- `now()` ignores the offset supplied by the clock for output and converts the
  same instant to host local time via `astimezone()` at call time. `now_utc()`
  converts that same instant to UTC. Both denote the same instant.
- Separate calls are independent clock reads and may differ if the clock
  advances. AkuuPy caches no local timezone or offset: if host timezone/DST
  settings change between calls, later `now()` calls use the new local rules
  while `now_utc()` stays UTC. No monotonicity or change notification is
  promised. With no injected clock, the system clock is read as an aware UTC
  instant and the same conversions apply.
- `now()`/`now_utc()` are the only functions that read a clock or use host
  local time; all parsing, `format`, `add`, and `diff` are deterministic
  functions of their string arguments.

`format` pattern grammar and tokens:

| Token | Meaning |
| --- | --- |
| `YYYY` | 4-digit year (`0001..9999`) |
| `MM` | 2-digit month (`01..12`) |
| `DD` | 2-digit day (`01..31`) |
| `HH` | 2-digit 24-hour (`00..23`) |
| `mm` | 2-digit minute (`00..59`) |
| `SS` | 2-digit second (`00..59`) |
| `OFFSET` | `+HH:MM` or `-HH:MM` (`+00:00` for UTC) |

- The pattern is scanned left to right by Unicode code point. At each position,
  an exact case-sensitive token match (longest match, `OFFSET` first) emits the
  corresponding value; otherwise the code point is emitted literally. `MM`
  (month) and `mm` (minute) are distinct. Text that does not exactly spell a
  token (for example `yy`, `YY`, `SSS`) is literal; no locale names or host
  `strftime` are used.
- `\` escapes the **next** code point: that code point is emitted literally
  and can never start a token. Examples: `\YYYY` emits literal `YYYY`; `X\MM`
  emits literal `XMM`; `\\` emits one backslash; `\a` emits `a`; `\\YYYY`
  emits a literal backslash followed by the year token. A trailing single
  unescaped `\` raises catchable `ValueError`. An empty pattern returns `""`.
- Pattern must be exact `str` (`TypeError` otherwise). Pattern longer than
  **256** Unicode code points raises uncatchable `ExecutionLimitError`; the
  produced string must also fit `limits.max_sequence_length`
  (`ExecutionLimitError` otherwise).

Duration and range rules:

- `add` accepts any exact integer durations (booleans rejected); huge values
  that cannot be represented, or results falling outside years `0001..9999`
  in the stated offset, raise catchable `OverflowError`.
- `diff` returns exact seconds on the UTC timeline; inputs differing only by
  offset for the same instant return `0`.
- No months/years arithmetic, DST/timezone-database adjustment, fractional
  seconds, parsing of arbitrary formats, `sleep`, timers, deadlines, monotonic
  clock, or duration objects exists in 0.6.0. `add` preserves the input's
  fixed numeric offset; date-only/naive inputs normalize to UTC.

```akuupy
soo_geli stdlib.waqti as waqti

hadda = waqti.now()
daabac("Hadda:", waqti.format(hadda, "YYYY-MM-DD HH:mm:SS OFFSET"))
daabac("UTC:", waqti.now_utc())

berri = waqti.add(hadda, days=1)
daabac("Berri:", berri)
daabac("Ilbiriqsi:", waqti.diff(hadda, berri))
```

### `stdlib.json` — strict pure in-memory JSON

`stdlib.json` exposes **only** `parse` and `stringify`:

| Function | Signature | Behavior |
| --- | --- | --- |
| `parse` | `json.parse(text)` -> `None`/`bool`/`int`/`float`/`str`/`list`/`dict` | Strictly parses exact `str` JSON text into AkuuPy values. Dict keys are `str`; arrays become `list`; objects become `dict`; insertion order is preserved. |
| `stringify` | `json.stringify(value, *, indent=None)` -> `str` | Serializes a JSON-compatible AkuuPy value to text (`ensure_ascii=False`, `allow_nan=False`, no key sorting, insertion order preserved). |

**No filesystem helpers exist.** `json.read`, `json.write`, `load`, `loads`,
`dump`, `dumps`, `open`, and every other filesystem-dependent JSON operation
are **not exported, not registered, and not implemented** in partial form.
The module opens no paths and exposes no file handles. Accessing `json.read`
or `json.write` raises the interpreter's existing missing-attribute
`AttributeError`.

#### `json.parse` rules and enforcement stages

1. **Exact `str` and input cap.** `text` must be exact `str` (`TypeError`
   otherwise). `len(text) > policy.max_chars` raises uncatchable
   `ExecutionLimitError` **before scanning or parsing**. Empty/whitespace-only
   text raises catchable `ValueError` from strict JSON syntax.
2. **Authoritative iterative structural pre-scan (before `json.loads`).** One
   iterative left-to-right scan with an explicit context stack bounded by
   `max_depth` (never Python recursion) validates strict JSON grammar:
   whitespace, string/escape grammar, number grammar, `true`/`false`/`null`,
   object/array punctuation, and complete input consumption (no trailing data).
   While scanning, it enforces:
   - container depth `<= max_depth`;
   - value nodes + object keys `<= max_nodes`;
   - array element and object member counts `<= limits.max_sequence_length`;
   - decoded Unicode code-point length of every string value and object key
     `<= min(max_string_length, limits.max_sequence_length)`;
   - integer-token decimal digits excluding sign `<= max_integer_digits`.
   The scanner materializes no parsed containers and no decoded token strings;
   it only advances bounded counters and aborts immediately at the first
   violation: limit violations raise uncatchable `ExecutionLimitError` before
   `json.loads`; malformed syntax within limits raises catchable `ValueError`.
   `NaN`, `Infinity`, `-Infinity`, comments, single quotes, unquoted keys,
   trailing commas, missing separators, invalid escapes, unescaped control
   characters, and leading-zero numbers are rejected as invalid JSON.
3. **String/key length accounting.** Counts Unicode code points matching
   Python 3 `json` on supported runtimes: literal code points count 1
   (including raw lone surrogate code points); simple escapes (`\"`, `\\`,
   `\/`, `\b`, `\f`, `\n`, `\r`, `\t`) count 1; a `\uXXXX` escape counts 1,
   except a high surrogate (`D800..DBFF`) immediately followed by a
   `\uXXXX` low surrogate (`DC00..DFFF`) counts 1 combined supplementary code
   point; a lone surrogate counts 1. Escaped quotes/backslashes never confuse
   structural counting. Object keys are measured by decoded length.
4. **Bounded host parse within pre-validated caps.** Only syntactically valid
   input within all pre-scan caps reaches `json.loads`, with internal-only
   callbacks (`object_pairs_hook`, `parse_constant`, `parse_int`,
   `parse_float`); no user callbacks, no custom decoder hooks, no arbitrary
   object traversal. Duplicate keys (including escaped-equivalent keys such as
   `"a"` and `"\u0061"`) raise catchable `ValueError` in `object_pairs_hook`;
   keys are inserted in source order. Float conversion is binary64; a
   non-finite result (`1e400`, `-1e400`) raises `ValueError`; underflow to
   finite `0.0`/`-0.0` is allowed, `-0.0` sign preserved, and `1e3` is a float
   `1000.0`. No silent overflow to `inf`/`nan`.
5. **Integer parsing.** The pre-scan rejects an integer token over
   `max_integer_digits` before `json.loads`; `parse_int` defensively repeats
   the digit check and converts in chunks independent of
   `sys.int_max_str_digits`. The resulting `int` must also satisfy
   `limits.max_integer_bits`, else uncatchable `ExecutionLimitError`. Because
   conversion is bounded by the digit/input caps, the bit check is an
   acceptance check after bounded conversion, **not** a pre-conversion
   allocation guarantee. Integer tokens receive no float conversion and
   round-trip exactly within the caps.
6. **Post-parse iterative validation — defense-in-depth only.** An explicit
   stack re-validates depth, value/key node counts, string/key lengths, and
   container lengths, mapping any discrepancy to uncatchable
   `ExecutionLimitError`. This step is an invariant check only: it does
   **not** prevent allocations already performed by `json.loads`, and neither
   this documentation nor the tests claim such prevention. Any host
   `RecursionError` is a mapped `ExecutionLimitError` backstop, never the
   primary depth control.
7. Returned values are only `None`, `bool`, `int`, finite `float`, `str`,
   `list`, and `dict` with `str` keys; no host object, tuple, set, custom
   instance, or exception is returned or retained by the module.

#### `json.stringify` rules and bounded incremental emission

1. **Exact supported types.** Allowed runtime types are exactly `None`,
   `bool`, `int`, finite `float`, `str`, `list`, `tuple` (serialized as a JSON
   array), and `dict` with exact `str` keys. `bool` is handled before `int`
   and emitted as `true`/`false`. `set`, bytes/bytearray, instances, classes,
   modules, functions, exceptions, non-`str` dict keys, and unknown host
   values raise catchable `TypeError`. No `default=` hook, attribute traversal,
   or custom encoder callback exists.
2. **`indent` contract.** `indent` must be `None` or an exact `int` that is
   not `bool`, in `0..16`. `bool`, `str`, `float`, or other types raise
   catchable `TypeError`; negative or `> 16` raise catchable `ValueError`;
   wrong arity/keywords raise `TypeError`. Output matches
   `json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=False,
   indent=indent)` for supported values: insertion order preserved, non-ASCII
   characters kept (no forced `\u` escaping), control characters escaped as
   required by JSON. Lone surrogates are emitted unchanged as one code point
   in pure `str` output (no UTF-8 encoding, no `UnicodeError`).
3. **Type/finite/digit checks.** Non-finite floats (`nan`, `±inf`) raise
   catchable `ValueError`. Integers must satisfy both
   `bit_length() <= limits.max_integer_bits` and a decimal digit count
   `<= max_integer_digits` (sign excluded), else uncatchable
   `ExecutionLimitError`; formatting uses internal fixed-size decimal chunks
   independent of `sys.int_max_str_digits`.
4. **Pre-emission iterative validation.** An explicit stack traverses the
   value with an active-path container-identity set **before any output**.
   A container found on the current active path raises catchable `ValueError`
   (cycle); reused non-cyclic references (the same object in two sibling
   positions) are allowed and serialized each time. Depth over `max_depth`,
   node count over `max_nodes`, any string/key/container over its effective
   bound, or integer digit/bit excess raises uncatchable
   `ExecutionLimitError`. Because validation completes first, cycle and
   structural/value limit errors precede any output-cap error and no partial
   value is serialized when they occur.
5. **Bounded incremental escaping/emission.** Emission iterates with an
   explicit stack into an internal sink, tracking emitted Unicode code points.
   The budget is **`min(max_chars, limits.max_sequence_length)`** code points.
   Before appending **any** piece, the emitter computes the piece's emitted
   code-point length; if `emitted + piece_length > budget`, it immediately
   raises uncatchable `ExecutionLimitError`, aborts emission, and discards the
   partial internal buffer. It never appends a piece crossing the cap and
   never returns a partial string. Pieces are bounded:
   - **Strings and keys:** escaped incrementally one input code point at a
     time. Each code point yields 1 code point for ordinary/non-ASCII/lone
     surrogate text; 2 ASCII characters for `\"`, `\\`, `\b`, `\f`, `\n`,
     `\r`, `\t`; or 6 ASCII characters (`\u00XX`) for remaining control
     characters `U+0000..U+001F`. The budget is checked and the piece appended
     immediately; `json.dumps` is never called on a user string or key and no
     escaped fragment is accumulated before checking the cap.
   - **Structural text, literals, and indentation:** `{`, `}`, `[`, `]`, `,`,
     `:`, newlines, indent spaces, and `true`/`false`/`null` are emitted in
     bounded pieces. `indent <= 16` and depth `<= 128` bound a line's
     indentation to at most 2,048 spaces; indentation is emitted in chunks
     with the budget checked for each append.
   - **Numbers:** validated integers are formatted in fixed-size decimal
     chunks directly into the sink with the remaining budget checked before
     each chunk; no complete full-length decimal digit string is assembled
     before the cap check. Binary64 float text is constant-bounded (already
     checked finite); it is computed, the budget checked, then appended.
   - Pure `json.stringify` returns the completed `str` only after successful
     emission; its length is guaranteed `<=` the budget, and any cap violation
     returns no string.
6. Serialization is pure `str` operation: it never exposes Python `json`
   functions/module/classes, never UTF-8 encodes, never opens files, and never
   accesses the host filesystem. `json.dumps` is never called on a complete
   value or user string/key, and no unbounded intermediate is built.

#### JSON limits, node counting, and examples

| Bound | Source | Counts / effective limit |
| --- | --- | --- |
| Input chars | `JsonPolicy.max_chars` | `len(text)` Unicode code points, checked before scanning. |
| Depth | `JsonPolicy.max_depth` | Container nesting only; root scalar `0`, root container `1`. Valid policy range `1..128`. |
| Nodes | `JsonPolicy.max_nodes` | Every value plus every object key. Examples: `null` = 1 node; `[1, 2]` = 3; `[null, true]` = 3; `{"a": 1}` = 3; `[[]]` = 2; `{"a": [1, 2]}` = 5; `{"a": 0, "b": 0, "c": 0, "d": 0}` = 9. Empty `[]`/`{}` = 1 node (the container). |
| String/key length | `min(JsonPolicy.max_string_length, limits.max_sequence_length)` | Decoded code points, for parse and stringify values and object keys. |
| Container length | `limits.max_sequence_length` | Entries per `list`/`tuple`/`dict` (array elements or object members). |
| Integer digits | `JsonPolicy.max_integer_digits` | Decimal digits excluding sign (1..4,300 policy range), parse and stringify. |
| Integer bits | `limits.max_integer_bits` | `int.bit_length()` for parsed and stringified integers. |
| Output chars | `min(JsonPolicy.max_chars, limits.max_sequence_length)` | Emitted Unicode code points during incremental stringify. |

```akuupy
soo_geli stdlib.json as json

xog = json.parse('{"magac": "Aamu", "xisaab": [1, 2, 3]}')
daabac(xog["magac"], xog["xisaab"][0])     # Aamu 1

qoraal = json.stringify(xog, indent=2)
daabac(qoraal)
```

Result types and round-trip notes:

- `parse` returns only `None`, `bool`, `int`, finite `float`, `str`, `list`,
  and `dict` with `str` keys. `stringify` accepts `tuple`, which serializes as
  a JSON array and parses back as a `list`, so compare tuple round-trips
  against the expected list conversion.
- `parse(stringify(value)) == value` holds for JSON-native supported values
  (`None`, `bool`, `int`, finite `float`, `str`, `list`, `dict` with exact
  `str` keys) subject to normal binary64/JSON representation nuances such as
  `-0.0` preservation and exponent formatting. Dict insertion order is
  preserved; no key sorting occurs.
- `indent=None` outputs compact JSON with `", "` / `": "` separators per
  Python's canonical `json.dumps(..., ensure_ascii=False, allow_nan=False,
  indent=None)` behavior; `indent=0`, `2`, `4`, and `16` match the same
  canonical formatting oracle used by the tests.

### Standard-library error contract

This table is the complete error mapping for the three approved modules.
Policy construction errors happen on the host as Python `ValueError`/`TypeError`
and are not `.ak` runtime exceptions.

| Condition | Language-visible result | Catchable by `.ak`? |
| --- | --- | --- |
| `soo_geli stdlib`, unknown `stdlib.*`, or deferred `stdlib.fayl`/`stdlib.http` (including any submodule spelling) | `ModuleNotFoundError` (`AKU0100`, type `ModuleNotFoundError`) | Yes |
| Attribute assignment/deletion on a stdlib (or local) module namespace | `UnsupportedFeatureError` (`AKU0003`, `attribute assignment/deletion`) | No (existing boundary) |
| Resource limit exceeded: time input over 64 code points, pattern over 256 code points, formatted time result over `max_sequence_length`; JSON input chars, parse pre-scan limits (depth, value/key nodes, decoded string/key length, container length, integer digits), stringify output chars during incremental emission, integer bits after bounded conversion, or host JSON recursion backstop | `ExecutionLimitError` (`AKU0005`) | No (boundary) |
| Wrong argument type/arity/keyword; non-`str` text/value where `str` is required; unsupported JSON input type or non-`str` dict key; `indent` of wrong type; `bool` math/date numeric arguments | `TypeError` (`AKU0100`, type `TypeError`) | Yes |
| Malformed JSON, trailing data, duplicate key, non-finite JSON constant/float, JSON cycle, invalid ISO date/time, invalid pattern escape/trailing backslash, out-of-range `indent`, or math domain error | `ValueError` (`AKU0100`, type `ValueError`) | Yes |
| Numeric overflow: unrepresentable int-to-float conversion/result, `exp` overflow, date arithmetic outside years `0001..9999`, `floor`/`ceil` of infinity | `OverflowError` (`AKU0100`, type `OverflowError`) | Yes |
| Non-`datetime` result from the trusted configured clock | `TypeError` | Yes |
| Timezone-naive `datetime` result from the trusted configured clock | `ValueError` | Yes |
| Unexpected exception raised by the trusted clock callback itself | `RuntimeError` (`AKU0100`, sanitized constructed message) | Yes |

- Standard-library import errors never use `SecurityError` for a stdlib name.
  Only the pre-existing local `.ak` module-root escape uses `SecurityError`
  (unchanged from 0.3.0/0.4.0). No approved stdlib function raises
  `SecurityError`.
- Malformed data, domain/format/indent errors, wrong types/arity, overflow,
  and clock contract errors use adapter-constructed sanitized messages naming
  the operation/reason. No raw host exception text, content dump, or host
  traceback is exposed. Boundary `ExecutionLimitError` and
  `UnsupportedFeatureError` remain uncatchable even inside `try`/`except`.
- No new exception classes or diagnostic codes were added. Runtime stdlib
  errors use the existing `AKU0100` code with `python_type`; boundary errors
  keep `AKU0005`/`AKU0003`; `check --json` diagnostics and trace events keep
  their existing shapes.

### Deferred standard-library functionality

The following are **explicitly outside 0.6.0** and are not available in any
partial or experimental form. `soo_geli stdlib.fayl` and `soo_geli stdlib.http`
(and aliases/submodule spellings) raise catchable `ModuleNotFoundError`, never
`SecurityError` and never a local fallback.

- **Filesystem (`stdlib.fayl`, JSON file helpers):** no `akuupy/_stdlib/fayl.py`,
  `_paths.py`, `_io.py`, `FilePolicy`, `json.read`, `json.write`, or
  filesystem-dependent JSON operation; no `--file-root` or `--allow-file` CLI
  flag; no filesystem capability or filesystem sandbox claim. Also deferred:
  read/write/append/exists/mkdir/listdir, delete/rename/move/copy, glob/walk,
  binary/bytes values, persistent handles/streaming, symlink/junction
  operations, chmod/chown/stat, temporary files, atomic writes/locks, and
  native race-resistant confinement (future filesystem support requires a
  separate approved design and security review).
- **Networking (`stdlib.http`):** no HTTP/TLS/DNS/socket API, network
  functions, network CLI flags, network builtins, or network examples;
  default stdlib/CLI performs no network I/O. Future networking requires a
  separate approved plan and threat model.
- **Time:** fractional seconds, calendar month/year arithmetic, named timezone
  database zones, locale-dependent names, arbitrary parsing formats,
  `sleep`/timers/deadlines, monotonic clock, duration objects.
- **Math:** random/statistics (including `mean`/`median`), decimal/fractions,
  complex numbers, arbitrary-precision math beyond checked integers, gamma and
  other special functions, vector/matrix math, units. Powers stay on `**`;
  `abs`/`round` stay existing builtins. The nine 0.6.0 additions
  (`isclose`, `trunc`, `gcd`, `lcm`, `hypot`, `factorial`, `comb`, `perm`,
  `fsum`) are the complete math expansion for this release.
- **JSON:** file helpers and every filesystem-dependent operation,
  streaming/JSON Lines, custom encoders/decoders or object hooks, sort keys /
  custom `ensure_ascii` options, duplicate-key preservation, comments/trailing
  commas, YAML/TOML/CSV, binary data, JSON Patch/Path. Non-finite numbers,
  cycles, and integer digit caps above 4300 are unsupported.
- **General:** process/environment access, host Python modules, dynamic
  imports, reflection, `with`/context managers, `yield`/generator expressions,
  async/await, decorators, metaclasses/descriptors, broad dunder dispatch,
  new keywords/builtins/method allowlist entries/exception classes,
  per-module isolated capability domains, PyPI packaging/console entry
  points, and third-party dependencies.

---

## Command-line interface

```
python main.py <command> [options]        # or: python -m akuupy <command> [options]
```

| Command | Description |
| --- | --- |
| `run FILE [options]` | Translate, validate, analyze, and execute `FILE` (UTF-8, optional BOM). |
| `translate FILE` | Print the translated Python source to stdout (no execution). |
| `check FILE [FILE ...] [--json]` | Translate, parse, validate, and analyze one or more files without executing them or loading imports. Prints `Waa sax: FILE` for each passing file, or one JSON diagnostic document with `--json`. |
| `keywords` | Print all 21 keywords with their Python equivalents, categories, and Somali descriptions. |

Global options: `--version` prints `akuupy 0.6.1`; `-h`/`--help` prints usage.

AkuuPy 0.6.1 adds **no CLI options** (and 0.6.0 added none). There are no `--file-root`,
`--allow-file`, `--allow-network`, JSON-policy, or clock flags. `run` uses
only the existing options and can execute programs importing the three
stdlib leaves; `check` and `translate` remain static-only (stdlib imports and
unknown/deferred stdlib names pass the same static dotted-import check
without loading imports); `check --json` keeps its exact schema; and
`run --trace` preserves program stdout and trace format. The CLI exposes no
stdlib filesystem or network capability and makes no filesystem sandbox
claim.

`run` options:

| Option | Meaning | Default |
| --- | --- | --- |
| `--module-root DIR` | Approved directory tree for local `.ak` imports. | directory of `FILE` |
| `--max-steps N` | Maximum interpreter steps before `ExecutionLimitError`. | `1000000` |
| `--max-recursion N` | Maximum call-stack depth (module frame + nested calls/imports). | `100` |
| `--max-sequence-length N` | Maximum length/size of strings, lists, tuples, dicts, sets, and instance/class attribute maps. | `1000000` |
| `--max-integer-bits N` | Maximum bit length of integers produced by literals, operations, and conversions. | `1000000` |
| `--max-power-exponent N` | Maximum `abs(exponent)` for `**` and maximum estimated bits for int powers. | `10000` |
| `--show-translation` | After the program finishes, print the translated Python. | off |
| `--trace` | Write `call`/`line`/`return`/`exception` trace events to stderr while leaving program stdout unchanged. | off |

`check` options:

| Option | Meaning | Default |
| --- | --- | --- |
| `FILE [FILE ...]` | One or more UTF-8 `.ak` files to check. Every file is checked even if an earlier one fails. | required |
| `--json` | Print one structured JSON diagnostic payload to stdout instead of human text; failures still exit `1`. | off |

All limit flags must be positive integers; invalid values exit with code 2.
`translate` and `check` never execute the program and `check` never opens
imported module files. For multiple files, human output prints `Waa sax: FILE`
on stdout for each passing file and formatted errors on stderr; the exit code
is `1` if any file fails. `check --json` writes only JSON to stdout (including
`AKU0103` file read/UTF-8 diagnostics) and leaves stderr empty for expected
check failures.

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | Success (or `--help` / `--version`). |
| `1` | AkuuPy error (`TranslationError`, `AkuuSyntaxError`, `UnsupportedFeatureError`, `SecurityError`, `AkuuRuntimeError`, `ExecutionLimitError`) or a file read/decoding error. Human details go to **stderr**, never a raw Python traceback; with `check --json` the structured diagnostic goes to stdout. |
| `2` | Invalid command-line usage (argparse: unknown option, missing argument, non-positive limit). |
| `130` | Interrupted with Ctrl+C. |

### CLI examples

```console
$ python main.py --version
akuupy 0.6.1

$ python main.py run examples/classes.ak
Amina: $100
Hodan: $50
Bangi dhigo: 125
Bangi qaado: 85
Tirada bangiyada: 2
Milkiilaha b1: Amina
Khalad: lacag ku filan ma jirto

$ python main.py run examples/inheritance.ak
Xayawaan waa xayawaan
Mimi waa bisad - cod: miyaw
Laacib waa ey daacad ah
Bisad nooc: bisad | Xayawaan nooc: xayawaan
b.magac: Mimi

$ python main.py run examples/custom_errors.ak
Haraaga: 70
Yar: lacagta aad rabto waa yar tahay | lacagta: 28
Waa la qabtay KhaladLacag: lacag ku filan ma jirto | lacagta: 100
Dhamaad

$ python main.py run examples/modules/main.ak
PI: 3.14159
Isku dar 7 + 5: 12
Kaladuwan 7 - 5: 2
Labanlaab 21: 42
Wareeg r=2: 12.56636

$ python main.py check examples/hello.ak examples/modules/main.ak
Waa sax: examples/hello.ak
Waa sax: examples/modules/main.ak

$ python main.py run examples/stdlib/math.ak
PI: 3.141592653589793
E: 2.718281828459045
TAU: 6.283185307179586
# ... remaining deterministic math output ...

$ python main.py run examples/stdlib/json.ak
magac: Aamu
# ... deterministic JSON parse/stringify output ...
```

Notes:

- `.ak` files are read as UTF-8 with an optional BOM. The CLI writes UTF-8 for
  translated source and configures UTF-8 text streams when Windows redirects
  stdout/stderr through a legacy code page.
- `translate` preserves line endings exactly (LF stays LF, CRLF stays CRLF) and
  does not perform newline translation on Windows.
- Comments in translated output are preserved verbatim, so they still contain
  Somali keywords; that is only comment text and has no effect on execution.
- A runtime error exits with code 1, writes the Somali message, the AkuuPy
  stack, source lines, available carets/hints, and no Python traceback.
- To import across subdirectories, approve a containing root explicitly:
  `python main.py run project/main.ak --module-root .`.
- `run FILE --trace` writes trace events only to stderr; program output on
  stdout is unchanged. `check --json` writes only its JSON payload to stdout.
- `python main.py check --json FILE ...` and Python API `Diagnostic.to_dict()`
  share the same diagnostic object shape; see
  [Developer tools: diagnostics and tracing](#developer-tools-diagnostics-and-tracing).

---

## Developer tools: diagnostics and tracing

### Error metadata and hints

Every expected AkuuPy error is an `AkuuError` (or subclass) with:

| Attribute | Meaning |
| --- | --- |
| `.code` | Stable diagnostic code such as `AKU0002` or `AKU0100`. |
| `.phase` | One of `translation`, `syntax`, `validation`, `security`, `limit`, or `runtime`; file diagnostics from `diagnostic_from_os_error` use `io`. |
| `.hint` | Optional Somali/English hint string, or `None` when no tailored hint applies. |
| `.message`, `.filename`, `.lineno`, `.column`, `.source_line` | Existing message and original-source location metadata. |
| `.to_diagnostic()` | Return the structured `Diagnostic` for the error. |

The human formatter appends `Tilmaam (hint): <hint>` when `.hint` is non-empty.
Hints can be overridden per error (`hint="..."`) or disabled (`hint=""`).
Runtime errors carry stack frames with `.column`; `format()` prints a caret
under the active expression when a column is available. The five long-standing
Somali runtime headers and Python type formatting are unchanged.

### Structured diagnostics and `check --json`

`akuupy` exports `Diagnostic`, `diagnostic_from_error(error)`,
`diagnostic_from_os_error(error, filename)`, and `DIAGNOSTIC_CODES`.
`Diagnostic` is a frozen dataclass whose `.to_dict()` returns only
JSON-serializable primitives:

```python
from akuupy import Interpreter, AkuuError, diagnostic_from_error

try:
    Interpreter().run('daabac(aan_jirin)\n', filename="demo.ak")
except AkuuError as error:
    print(error.code)              # AKU0100
    print(error.phase)             # runtime
    print(error.hint)              # NameError hint
    data = diagnostic_from_error(error).to_dict()
    print(data["stack"][-1]["function"], data["stack"][-1]["line"])
```

A diagnostic dictionary always has these keys:

| Key | Type | Meaning |
| --- | --- | --- |
| `code` | string | Stable diagnostic code. |
| `severity` | string | Always `"error"` for current failures. |
| `phase` | string | `translation`, `syntax`, `validation`, `security`, `limit`, `runtime`, or `io`. |
| `message` | string | Somali/English message without the title prefix. |
| `type` | string | Python-style type name (`SyntaxError`, `NameError`, custom class name, `FileNotFoundError`, …). |
| `filename` | string or `null` | Original `.ak` filename or checked path when known. |
| `line` | integer or `null` | 1-based original source line for syntax/static errors. |
| `column` | integer or `null` | 0-based original source column for syntax/static errors. |
| `source_line` | string or `null` | Original `.ak` source line for syntax/static errors. |
| `hint` | string or `null` | Tailored hint when available. |
| `stack` | array (runtime only) | Present only when a runtime error has frames. Entries contain `function`, `filename`, `line`, `column`, and `source_line`. |

`check --json FILE [FILE ...]` writes one payload to stdout:

| Key | Type | Meaning |
| --- | --- | --- |
| `ok` | boolean | `true` only when every checked file passed. |
| `files_checked` | integer | Number of input files examined. |
| `error_count` | integer | Number of diagnostics collected. |
| `passed` | array of strings | Filenames that passed static checks, in input order. |
| `diagnostics` | array | Diagnostic dictionaries for failing files, in input order. |

File read failures and invalid UTF-8 appear as `AKU0103` diagnostics with
`phase: "io"` and `type` set to the host error name. JSON output uses
`ensure_ascii=False`; expected check failures exit `1` and leave stderr empty.
`check` still performs no execution and does not open imported module files.

### Diagnostic codes

| Code | Error / source | Phase |
| --- | --- | --- |
| `AKU0000` | Base `AkuuError` | `runtime` (base default) |
| `AKU0001` | `TranslationError` | `translation` |
| `AKU0002` | `AkuuSyntaxError` (`type` is `SyntaxError`) | `syntax` |
| `AKU0003` | `UnsupportedFeatureError` | `validation` |
| `AKU0004` | `SecurityError` | `security` |
| `AKU0005` | `ExecutionLimitError` | `limit` |
| `AKU0100` | Other runtime `AkuuRuntimeError` values | `runtime` |
| `AKU0103` | File read/decoding diagnostic (`FileError`) | `io` |

Runtime errors share `AKU0100`; use `type` (and the existing `.python_type` on
the exception) to distinguish `NameError`, `ZeroDivisionError`, `KeyError`, and
other runtime failures.

### Execution tracing

Tracing is opt-in via `trace_hook` on `Interpreter(...)`, `run(...)`, and
`run_file(...)`, or via the CLI `run --trace` flag. When no hook is installed,
no `TraceEvent` is constructed and program behavior is unchanged.

| `TraceEvent` field | Meaning |
| --- | --- |
| `kind` | `call`, `line`, `return`, or `exception`. |
| `filename` | Original entry or imported `.ak` filename. |
| `lineno` | Original `.ak` source line (module frame starts at line 1). |
| `function` | `<module>`, function name, or method name. |
| `source_line` | Original `.ak` text for `lineno`, or `""` when unavailable. |
| `column` | Original source column when known (`None` on some initial call events). |
| `depth` | Active AkuuPy frame depth (1 for the module frame, 2 for a direct call, …). |
| `detail` | `None`, or the exception type name for `exception` events. |

`TraceEvent.format()` produces a one-line record such as:

```
TRACE line demo.ak:3 depth=2 shaqo: soo_celi a + 1
```

`--trace` sends those lines to stderr and never modifies program stdout.
`exception` events are emitted for runtime/limit failures and for `raise`
statements; normal errors are still printed afterward with the usual formatted
diagnostic. `TraceEvent.to_dict()` returns the same fields with key `line` for
`lineno`. Trace hooks and events are host-facing only; `.ak` programs cannot
read the hook, the interpreter frames, or any new builtin.

---

## Bundled examples

All **20** `.ak` files pass `python main.py check`; the **19** standalone
runnable programs (everything except the helper module
`examples/modules/xisaab.ak`) run with exit code 0 through both
`python main.py run` and `python -m akuupy run` with byte-identical stdout.
`examples/hello.ak` reads one line from stdin (the verifier supplies `Akuu`);
`examples/modules/main.ak` exercises local `.ak` imports (`xisaab.ak`)
unchanged. Run `python tools/verify_examples.py` to reproduce all checks.

| File | Shows | Run |
| --- | --- | --- |
| `examples/hello.ak` | `geli`, string concatenation, `haddii`/`haddii_kale`, `daabac` | `python main.py run examples/hello.ak` (type a name, or press Enter) |
| `examples/conditions.ak` | `haddii_kale_haddii`, `iyo`, `ama`, `ma`, `Run`/`Been`, conditional expression | `python main.py run examples/conditions.ak` |
| `examples/loops.ak` | `ku_celi` + `range`, `inta`, functions, recursion, `soo_celi`, `list.append` | `python main.py run examples/loops.ak` |
| `examples/collections.ak` | List creation/mutation, `sort`, `reverse`, iteration, nested lists, slicing | `python main.py run examples/collections.ak` |
| `examples/dictionaries.ak` | Dict creation, read/update, `get`, membership, views, `pop`, `del`, nested dicts | `python main.py run examples/dictionaries.ak` |
| `examples/tuples.ak` | Tuple indexing/slicing, unpacking, `count`/`index`, immutability with nested list | `python main.py run examples/tuples.ak` |
| `examples/strings.ak` | Highlighted string methods, slicing, whitespace cleanup | `python main.py run examples/strings.ak` |
| `examples/functions.ak` | Parameters, defaults, keywords, scope, recursion, list mutation | `python main.py run examples/functions.ak` |
| `examples/classes.ak` | Class attributes, `__init__`, methods, shared class counter, raising/catching `ValueError` | `python main.py run examples/classes.ak` |
| `examples/inheritance.ak` | Base/derived classes, overriding, `super().__init__`, `super().method()`, class attributes | `python main.py run examples/inheritance.ak` |
| `examples/exceptions.ak` | `try`/`except`/`finally`, multiple handlers, tuple handler, runtime errors, bare re-raise | `python main.py run examples/exceptions.ak` |
| `examples/custom_errors.ak` | Custom exception hierarchy, custom `__init__`, `super().__init__`, custom attributes | `python main.py run examples/custom_errors.ak` |
| `examples/modules/main.ak` | Importing a local `.ak` module, constants, functions, dotted lookup | `python main.py run examples/modules/main.ak` |
| `examples/modules/xisaab.ak` | Helper module (`PI`, arithmetic and circle functions); checked directly, imported by `main.ak` | `python main.py check examples/modules/xisaab.ak` |
| `examples/comprehensions.ak` | List/set/dict comprehensions, multiple `for` clauses and filters, nested comprehensions, no loop-variable leakage (new in 0.6.0) | `python main.py run examples/comprehensions.ak` |
| `examples/lambdas.ak` | Lambdas, defaults, `sorted`/`sort` keys, closures, recursive lambda (new in 0.6.0) | `python main.py run examples/lambdas.ak` |
| `examples/error_causes.ak` | Bare re-raise in `finally`, `from None`, finally override (new in 0.6.0) | `python main.py run examples/error_causes.ak` |
| `examples/stdlib/math.ak` | `stdlib.xisaab` constants, roots, rounding, logs, trig, conversion, predicates, and the nine 0.6.0 functions (pure computation) | `python main.py run examples/stdlib/math.ak` |
| `examples/stdlib/time.ak` | `stdlib.waqti` deterministic `format`, backslash escapes, offset-preserving `add`, and `diff` (no wall-clock output) | `python main.py run examples/stdlib/time.ak` |
| `examples/stdlib/json.ak` | `stdlib.json` pure in-memory `parse`/`stringify`, `indent=2`, tuple/list round-trip, no files | `python main.py run examples/stdlib/json.ak` |

Expected output of `examples/conditions.ak`:

```
Dhibcaha: 84
Grade-ka: A
Waa lagu gudbay: True
Grade wanaagsan: True
Xaaladda: sax
Haddii ... wuu shaqeeyaa.
```

Expected output of `examples/loops.ak`:

```
Wadarta 1..5: 15
Qoraalku wuxuu leeyahay 6 xaraf.
5! = 120
Fibonacci(0..7): [0, 1, 1, 2, 3, 5, 8, 13]
```

`examples/hello.ak` with input `Ayaan`:

```
Magacaaga: Salaan, Ayaan! Ku soo dhawoow AkuuPy.
Waxaad hadda ku qoraysaa barnaamijyo Somali-English ah.
```

Expected output of `examples/exceptions.ak`:

```
Qaybinta: 5.0
Qabtay ZeroDivisionError: eber laguma qaybin karo
ugu_dambayn 1 wuu shaqeeyay
42
Qabtay ValueError
ugu_dambayn 2 wuu shaqeeyay
Qabtay IndexError ama KeyError
ugu_dambayn 3 wuu shaqeeyay
Gudaha: waa la qabtay
Gudaha: ugu_dambayn
Dibadda: waa la qabtay: khalad gudaha ah
Barnaamijku wuu dhammaaday
```

Expected output of `examples/custom_errors.ak`:

```
Haraaga: 70
Yar: lacagta aad rabto waa yar tahay | lacagta: 28
Waa la qabtay KhaladLacag: lacag ku filan ma jirto | lacagta: 100
Dhamaad
```

Expected output of `examples/modules/main.ak`:

```
PI: 3.14159
Isku dar 7 + 5: 12
Kaladuwan 7 - 5: 2
Labanlaab 21: 42
Wareeg r=2: 12.56636
```

Additional 0.2 example outputs (all verified by the CLI test suite):

`examples/collections.ak`:

```
Ardayda: ['Akuu', 'Deeqa', 'Hodan', 'Axmed', 'Maryan', 'Cabdulle', 'Sagal']
Tirada: 7
Ardayga ugu horreeya: Akuu
Ardayga ugu dambeeya: Sagal
Ka dib beddelidda: AkuuPy
La saaray: Sagal
Ardayda hadda: ['AkuuPy', 'Deeqa', 'Hodan', 'Maryan', 'Cabdulle']
Sort: [1, 2, 5, 7, 9]
Sort (hoos): [9, 7, 5, 2, 1]
Reverse: [1, 2, 5, 7, 9]
Wadarta: 24
Shax: [[1, 2], [3, 4, 5]]
Qayb (slice 1:3): [2, 5]
```

`examples/dictionaries.ak`:

```
Magac: Akuu
Dal: Somalia
Telefoon (ma jiro): lama hayo
Ka dib cusboonaysiin: {'magac': 'Akuu', 'da': 21, 'dal': 'Somalia', 'xirfad': ['Python', 'AkuuPy']}
'magac' waa key: True
'telefoon' waa key: False
Keys: ['magac', 'da', 'dal', 'xirfad']
Values: ['Akuu', 21, 'Somalia', ['Python', 'AkuuPy']]
 - magac = Akuu
 - da = 21
 - dal = Somalia
 - xirfad = ['Python', 'AkuuPy']
Xirfad la tiray: True
pop key aan jirin: lama helin
Keys hadda: ['magac', 'dal']
Ardayga 2aad: Hodan - fasalka 10A
```

`examples/tuples.ak`:

```
Midabka 1aad: casaan
Midabka ugu dambeeya: cagaar
Qayb (1:3): ('buluug', 'cagaar')
Lambarrada: 3
'buluug' waa midab: True
'madow' waa midab: False
 - casaan
 - buluug
 - cagaar
Kala furid: casaan buluug cagaar
Tirada 1: 3
Index-ka 4: 2
Index-ka ugu horreeya ee 1: 1
Xogta: ('Akuu', ['Python', 'AkuuPy', 'Somali'])
Madhan: () | Hal: ('keliya',)
```

`examples/strings.ak` (leading/trailing spaces preserved as printed):

```
Strip: AKUU
Lower:   akuu  
Upper:   AKUU  
Replace:   AkuuPy  
StartsWith 'Akuu': True
EndsWith 'cusub': True
Find 'luuqad': 11
Find 'Python': -1
Count 'a': 3
Capitalize: Akuupy waa xiiso
Title: Akuupy Waa Luuqad
Split: ['AkuuPy', 'waa', 'luuqad', 'cusub']
Join: AkuuPy | waa | luuqad | cusub
Split comma: ['a', 'b', 'c']
Nadiif: Hodan Ali
Index 'w': 7
```

`examples/stdlib/math.ak`:

```
PI: 3.141592653589793
E: 2.718281828459045
TAU: 6.283185307179586
sqrt(16): 4.0
sqrt(2) ~: 1.4142
floor(3.7): 3
ceil(3.2): 4
log10(1000): 3.0
log2(8): 3.0
exp(0): 1.0
sin(0): 0.0
cos(0): 1.0
atan2(1, 1) ~: 0.7854
degrees(PI): 180.0
radians(180): 3.141592653589793
isfinite(1.5): True
isnan(nan): True
isinf(inf): True
```

`examples/stdlib/time.ak`:

```
2026-12-27
2026-12-27 09:05:07 +03:00
YYYY \ 12
add days: 2026-12-28T00:00:00+00:00
add offset: 2026-12-27T03:32:03+02:00
add negative: 2026-12-26T01:02:04+00:00
diff days: 86400
diff seconds: 1
```

`examples/stdlib/json.ak`:

```
magac: Aamu
fasallo: [1, 2.5, True, None]
len: 4
stringify: {"magac": "Aamu", "fasallo": [1, 2.5, true, null], "ok": false}
indent=2:
{
  "magac": "Aamu",
  "fasallo": [
    1,
    2.5,
    true,
    null
  ],
  "ok": false
}
liiska: [1, 2, 3, 4]
round-trip: True
```

`examples/functions.ak`:

```
10 + 20 = 30
Salaan, Akuu!
Waad ku mahadsan tahay, Hodan!
Cabbirka 4: 4
Cabbirka 4 x 3: 12
Natiijada shaqada: 42
Natiijada bannaanka: 100
Wicitaan 1: 1
Wicitaan 2: 2
5! = 120
10! = 3628800
Liiska: ['Akuu', 'Hodan']
```

---

## Errors and diagnostics

AkuuPy reports user-facing messages in Somali and keeps the Python exception
type name for developers. Example:

```akuupy
shaqo qaybi(a, b):
    soo_celi a / b

qaybi(1, 0)
```

```
Khalad: Qaybinta eber (0) lama sameyn karo. (ZeroDivisionError)
  File "qaybi.ak", line 4, in <module>
    qaybi(1, 0)
    ^
  File "qaybi.ak", line 2, in qaybi
    soo_celi a / b
                 ^
  Tilmaam (hint): Hubi qiimaha qaybiyaha ka hor qaybinta (guard the divisor).
```

When a column is known, runtime tracebacks print a caret under the active
expression; when a tailored hint applies, the last line starts with
`Tilmaam (hint):`. Errors also expose `.code`, `.phase`, `.hint`, and
`.to_diagnostic()`; see
[Developer tools: diagnostics and tracing](#developer-tools-diagnostics-and-tracing).

### Somali error reference

The five 0.2.0 runtime headers remain stable. Each keeps the Python exception
type in parentheses and is followed by the AkuuPy stack and original `.ak`
source line.

| Somali message | Python type | Raised when | Minimal example |
| --- | --- | --- | --- |
| `Variable aan jirin.` | `NameError` | Reading/deleting an unbound name that is not a builtin; wrapper for host `NameError`. Unassigned locals use `UnboundLocalError` with its own message. | `daabac(aan_jirin)` |
| `Index-ka aad codsatay lama helin.` | `IndexError` | Out-of-range list/tuple/string index; `list.pop()` on empty list or bad index. | `["Akuu"][4]` |
| `Tirada arguments-ka sax ma aha.` | `TypeError` | Wrong positional count, unknown/duplicate/missing argument for functions, builtins, methods, constructors, `super`, or `raise`/`except` shapes. | `daabac(len())` |
| `Nooca xogta lama jaanqaadayo.` | `TypeError` | Wrong operand types, wrong argument types, non-iterable values, non-callable calls, unhashable keys, bad `print` options, and other host `TypeError`s; also invalid base classes or non-exception `raise` values. | `daabac("Akuu" + 1)` |
| `Dictionary key-ga lama helin.` | `KeyError` | Missing key in `d[key]`, `del d[key]`, or `d.pop(key)` without default; empty-dict `popitem()`. | `{"magac": "Akuu"}["dal"]` |

Examples with their stable headers (filenames shown as `demo.ak`):

```akuupy
daabac(aan_jirin)
# Khalad: Magac 'aan_jirin' lama aqoonsan. Variable aan jirin. (NameError)

ardayda = ["Akuu"]
daabac(ardayda[4])
# Khalad: Index-ka aad codsatay lama helin. Tilmaamuhu wuu ka baxsan yahay xadka: list index out of range (IndexError)

daabac(len())
# Khalad: Tirada arguments-ka sax ma aha. len() wuxuu qaataa 1 dood, laakiin 0 ayaa la bixiyay. (TypeError)

daabac("Akuu" + 1)
# Khalad: Nooca xogta lama jaanqaadayo. Nooca xogta khaldan: can only concatenate str (not "int") to str (TypeError)

arday = {"magac": "Akuu"}
daabac(arday["dal"])
# Khalad: Dictionary key-ga lama helin. Furaha 'dal' lagama helin dikshinarka. (KeyError)
```

The exact host detail after the colon can vary between Python versions; the
Somali header and Python type name are the stable contract.

### Language error messages (0.3.0 and later)

| Situation | Type | Message / behavior |
| --- | --- | --- |
| Missing instance attribute | `AttributeError` (catchable) | `Sifada '<name>' lagama helin nooca '<Class>'.` |
| Missing class attribute | `AttributeError` (catchable) | `Sifada '<name>' lagama helin fasal-ka '<Class>'.` |
| Missing module attribute | `AttributeError` (catchable) | `Sifada '<name>' lagama helin nooca 'module'.` |
| Missing `super()` attribute | `AttributeError` (catchable) | `Sifada '<name>' lagama helin nooca 'super'.` |
| Delete inherited class attr through instance | `AttributeError` (catchable) | `Sifada '<name>' lagama tirtiri karin; waxay ku jirtaa fasal-ka.` |
| Missing module | `ModuleNotFoundError` (catchable) | `Module-ka '<name>' lama helin. Waa inuu noqdaa fayl .ak gudaha module root-ka la oggolaaday.` |
| Circular import | `ImportError` (catchable) | `Wareegga (circular import) ayaa la ogaaday: a -> b -> a.` (or `mod -> mod.`) |
| Module path escapes root | `SecurityError` (uncatchable) | `Path-ka module-ka '<name>' wuu ka baxayaa module root-ka la oggolaaday.` |
| Private/dunder attribute access | `SecurityError` (static/runtime, uncatchable) | `Helitaanka sifooyinka gaarka ah (private/dunder attributes) waa la mamnuucay.` |
| Attribute assignment/deletion on unsupported target, module, or built-in exception class | `UnsupportedFeatureError` (uncatchable) | `Maanta lama taageero: attribute assignment/deletion.` |
| Invalid base / duplicate base / MRO conflict | `TypeError` (catchable) | `Fasal-ka saldhigga ...` / `... laba jeer ayaa lagu sheegay.` / `MRO-ga fasal-ka '<Name>' ma saxna: ...` |
| Constructor returned non-`None` | `TypeError` (catchable) | `__init__-ka fasal-ka '<Name>' waa inuu soo celiyaa None.` |
| Invalid `super` arguments | `TypeError` (catchable) | `Tirada arguments-ka sax ma aha. super() waxay qaadataa 0 ama 2 dood.` / class not in MRO message |
| Zero-argument `super()` outside method | `RuntimeError` (catchable) | `'super()' oo aan dood la siin waa inuu ku jiraa hab fasal (method).` |
| Raising non-exception value/class | `TypeError` (catchable) | `Kaliya instance khalad (exception) ama fasal khalad ayaa la tuuri karaa.` / `Fasal-ka '<Name>' ma aha fasal khalad ...` |
| `raise ... from` invalid cause | `TypeError` (catchable) | `'raise ... from ...' waxay u baahan tahay khalad (exception) ama None.` |
| Bare raise with no active exception | `RuntimeError` (catchable) | `Ma jiro khalad firfircoon (active exception) oo dib loo tuuro.` |
| Invalid `except` type | `TypeError` (catchable) | `Nooca xogta lama jaanqaadayo. 'except' wuxuu u baahan yahay fasal khalad (exception class) ama tuple oo fasaladaas ah.` |
| Attribute/class/instance map limit | `ExecutionLimitError` (uncatchable) | `Xadka dhererka xogta (N) ayaa la gaaray.` |

Resource limit headers:

- `Xadka tallaabooyinka fulinta (N) ayaa la gaaray.`
- `Xadka dhererka xogta (N) ayaa la gaaray.`
- `Xadka recursion-ka (N) ayaa la gaaray.`
- `Xadka cabbirka tirooyinka (N bits) ayaa la gaaray.`
- `Xadka exponent-ka power-ka (N) ayaa la gaaray.`

Other existing diagnostics are preserved:

- Set removal: `Key-ga lama helin set-ka: <x>.` and empty-set pop detail
  `'pop from an empty set'`.
- Values/divisions: `Qiimaha la bixiyay khaldan: …` (`ValueError`) and
  `Qaybinta eber (0) lama sameyn karo.` (`ZeroDivisionError`).
- Argument errors include a specific explanation after
  `Tirada arguments-ka sax ma aha.` (missing/extra positional, keyword-only,
  unexpected/duplicate keyword, bad `**` mapping).
- Syntax errors point at the original `.ak` source and add a caret under the
  offending column.

### Error classes

| Error class | Code | Phase | When |
| --- | --- | --- | --- |
| `TranslationError` | `AKU0001` | `translation` | Tokenization failed (unterminated string, bad indentation, unclosed bracket, …). |
| `AkuuSyntaxError` | `AKU0002` | `syntax` | Translated code does not parse, or a target/shape/placement rule is violated. Carries `lineno`, `column`, `source_line`, `filename` in original-source coordinates. Diagnostic `type` is `SyntaxError`. |
| `UnsupportedFeatureError` | `AKU0003` | `validation` | Subclass of `AkuuSyntaxError`: a feature outside the supported subset was used (or runtime attribute assignment to an unsupported target). Has `.feature`. |
| `AkuuRuntimeError` | `AKU0100` | `runtime` | A runtime failure. `.python_type` holds the Python-style type name (`NameError`, `TypeError`, `ZeroDivisionError`, `ValueError`, custom exception class name, …); `.frames` holds `RuntimeFrame` entries for the AkuuPy call stack, including original source `.column` when known. |
| `SecurityError` | `AKU0004` | `security` | Subclass of `AkuuRuntimeError`: forbidden capability/private-attribute access or module-root escape. Attribute and private-name checks happen during validation; module confinement is checked during import. Uncatchable by `.ak` code. |
| `ExecutionLimitError` | `AKU0005` | `limit` | Subclass of `AkuuRuntimeError`: a configured resource limit was exceeded. Uncatchable by `.ak` code. |

All of these derive from `AkuuError` (code `AKU0000`, phase `runtime` by
default). Each error carries `.code`, `.phase`, `.hint`, `.to_diagnostic()`,
and the formatted `.message`/source location fields. File read/decoding
diagnostics use `AKU0103` with phase `io` via `diagnostic_from_os_error`.
`AkuuError.format()` returns the formatted message including any hint (the CLI
prints it to stderr); `str(error)` is the same. `check --json` serializes the
same fields through `Diagnostic.to_dict()`.

---

## Architecture

AkuuPy keeps the 0.2.0/0.3.0 pipeline, the 0.4.0 developer-tool projections
(error metadata/hints, `Diagnostic` JSON views, and opt-in `TraceEvent`
hooks), and the 0.5.0 virtual standard-library layer. AkuuPy 0.6.0 extends
the validated language subset with interpreter-owned lambdas and
list/set/dict comprehensions, adds exception-cause chaining and precise
multi-line locations, and extends `stdlib.xisaab`; it introduces no host
capability or execution shortcut. The stdlib layer resolves only the three
approved leaves into read-only `AkuuModule` namespaces of
`BuiltinFunction` wrappers/constants:

```
 .ak source (UTF-8) / imported .ak files
        │
        ▼
┌─────────────────────┐   token-aware splicing of exact NAME keywords
│  akuupy/translator  │   (strings, comments, layout, line endings kept)
└─────────┬───────────┘
          │ Python source text
          ▼
┌─────────────────────┐   ast.parse(..., mode="exec")  (parse only)
│  Python ast module  │
└─────────┬───────────┘
          │ ast.Module
          ▼
┌─────────────────────┐   allowlist AST nodes; reject unsupported features
│  akuupy/_analysis   │   and private attributes; SourceMap (translated →
│  validate_program   │   original positions); lexical scope analysis for
│  analyze_scopes     │   modules, classes, and functions
└─────────┬───────────┘
          │ validated tree + ScopeInfo per module/class/function
          ▼
┌─────────────────────┐   custom tree-walk evaluator: statements, expressions,
│ akuupy/interpreter  │   calls, closures, classes, MRO/super, exceptions,
│  class Interpreter  │   module loading/cache, limits, tracebacks, conversion,
└─────────┬───────────┘   optional trace_hook → TraceEvent (tracing.py)
          │ only whitelisted operations / controlled runtime objects
          ▼
┌─────────────────────┐   BuiltinFunction wrappers, BoundMethod dispatch,
│  akuupy/_builtins   │   exact-type allowlists, iterable/size guards,
│  akuupy/_runtime    │   atomic dict/set/list mutations, controlled classes,
└─────────────────────┘   instances, modules, frames, signals, limits

Errors (errors.py: code/phase/hint + RuntimeFrame.column)
        │
        ├── human formatter: AkuuError.format() (CLI stderr)
        └── diagnostics.py: Diagnostic.to_dict() (API / check --json stdout)
```

| File | Responsibility |
| --- | --- |
| `akuupy/keywords.py` | Single source of truth for keywords (`KeywordSpec`, `KEYWORDS`, `TRANSLATION_MAP`), version constant (`AKUUPY_VERSION = "0.6.1"`). |
| `akuupy/translator.py` | `translate` / `translate_with_details`: tokenize and splice keyword tokens; returns `TranslationResult` and `Replacement` records. |
| `akuupy/errors.py` | Error hierarchy with `.code`/`.phase`/`.hint`, Somali message formatting, Python-exception → Somali message mapping, `RuntimeFrame` (with `.column`), `source_line_at`, exception-message helper. |
| `akuupy/diagnostics.py` | Public `Diagnostic`, `DIAGNOSTIC_CODES`, `diagnostic_from_error`, `diagnostic_from_os_error`; JSON-serializable view of errors for API and `check --json`. |
| `akuupy/tracing.py` | Public frozen `TraceEvent` with `.format()`/`.to_dict()` for opt-in interpreter tracing. |
| `akuupy/interpreter.py` | Public `Interpreter`, `ExecutionLimits` re-export, `run`, `run_file`; parser wrapper, evaluator, operators, loops, calls, binding, classes/MRO/super, exceptions, module loader/cache (including reserved virtual `stdlib.*` resolution before local `.ak` lookup and no fallback), limits, error snapshots with columns, optional `trace_hook` event emission, optional `stdlib_policy` plumbing/read-only property. |
| `akuupy/_analysis.py` | Internal: `SourceMap`, `_Validator`, `_ScopeAnalyzer`, `validate_program`, `analyze_scopes`; class/function/class-scope handling, lambda/comprehension validation and lexical scopes, and import validation. |
| `akuupy/_runtime.py` | Internal: `ExecutionLimits`, `Env`, `UserFunction`, interpreter-owned `LambdaFunction`, controlled `AkuuInstance`/`AkuuClass`/`AkuuModule`/`BoundUserMethod`/`AkuuSuper`/`BoundExceptionInit`, `BuiltinFunction`, `BoundMethod`, C3 MRO, control/exception signals with optional cause links, `_METHOD_ALLOWLIST`. |
| `akuupy/_builtins.py` | Internal: 25 whitelisted builtins, `super` helper, 31 built-in exception classes, `make_builtins()`, `make_extra_builtins()`, `make_exception_classes()`, `call_bound_method()` with size/iteration guards, atomic `dict.update`/set mutations, and `list.sort`. |
| `akuupy/cli.py` | Argument parsing, `run`/`translate`/`check`/`keywords`, multi-file and JSON `check`, `run --module-root`/`--trace`, UTF-8/exact-newline output handling, exit codes. No 0.6.0 flags were added. |
| `akuupy/_stdlib/__init__.py` | Internal registry: approved leaves (`APPROVED_STDLIB_MODULES`), read-only `AkuuModule` factory, `build_stdlib_module` dispatch; no deferred leaves. |
| `akuupy/_stdlib/_policy.py` | Frozen host-side `JsonPolicy` and `StdlibPolicy` validation; no `FilePolicy`. |
| `akuupy/_stdlib/xisaab.py` | Internal math adapters and controlled exports for `stdlib.xisaab`. |
| `akuupy/_stdlib/waqti.py` | Internal strict ISO parser, clock adapter, formatter, `add`/`diff` for `stdlib.waqti`. |
| `akuupy/_stdlib/json_support.py` | Internal strict pre-scan, parse callbacks/chunked integers, defense-in-depth post-parse validator, stringify pre-emission validator, and bounded incremental emitter for `stdlib.json`; pure in-memory only. |
| `akuupy/__main__.py` | Enables `python -m akuupy`. |
| `akuupy/__init__.py` | Public package exports and version. |
| `main.py` | Entry point for `python main.py ...`. |

Execution model highlights:

- **Scopes are lexical and Python-like.** Each function call creates an `Env`
  linked to its closure. Names assigned in a function are locals unless
  declared `global`/`nonlocal`; reading a local before assignment raises
  `UnboundLocalError`; free variables come from enclosing function scopes,
  module globals, then builtins. Class scopes execute the class body and collect
  class attributes, while methods close over the enclosing lexical scope rather
  than the class namespace.
- **Functions** are `UserFunction` values holding AST nodes, resolved
  `ScopeInfo`, closure `Env`, defaults evaluated at definition time, source
  metadata, and an optional `owner_class`.
- **Classes** are interpreter-owned `AkuuClass` objects with `bases`, `attrs`,
  an `is_exception` flag, and a C3 `mro`; instances are `AkuuInstance` objects
  with per-instance `attrs`. Methods are `BoundUserMethod` wrappers carrying
  the instance and owner class. No host class, type, or function object is
  exposed.
- **Attribute rules** are central in `_analysis.py` (private/dunder names and
  `super().__init__` exception) and `_get_attribute`/`_assign_attribute`/
  `_delete_attribute` (controlled user targets, read-only modules and built-in
  exception classes, size limits).
- **Exceptions** use `_AkuuRaised(BaseException)` internally to carry a
  language exception instance, its frames, and optional explicit cause/frames.
  `_exec_try` catches that carrier or converts `AkuuRuntimeError`/host
  exceptions into language instances, runs handlers with an active-exception
  stack, clears `as` targets, and always runs `finally`. While `finally` runs
  for a pending uncaught exception, `_exec_try` exposes that pending signal to
  bare `raise`; boundary `SecurityError`/`ExecutionLimitError` and static
  errors are excluded from user handlers and are never replaced by `finally`.
  Uncaught cause chains are rendered/attached to `AkuuRuntimeError` with a
  depth cap of 31 links and cycle protection.
- **Lambdas and comprehensions** are evaluated by interpreter-owned helpers.
  `LambdaFunction` shares the existing argument binder, closure environment,
  frame/recursion/step accounting, and callable validation with `UserFunction`.
  Comprehensions create a dedicated lexical environment per evaluation,
  evaluate the first iterable in the enclosing scope, bind targets without
  leaking them, tick per iteration, check container growth against
  `max_sequence_length`, and build the result atomically.
- **Modules** are `_ModuleRecord` objects holding source, translated source,
  source map, scopes, tree, environment, filename, and loading state. The
  loader resolves paths itself (`Path.resolve`, root confinement, identifier
  checks), parses/validates imported files through the normal pipeline, detects
  cycles, and caches namespaces by canonical path. It never calls `importlib`
  or `__import__`.
- **Control flow** uses private signal exceptions (`_ReturnSignal`,
  `_BreakSignal`, `_ContinueSignal`) caught only by owning constructs.
- **Mutation and growth guards** cover sequences, strings, dicts, sets,
  attributes, class bodies, and instances. `list.sort` computes keys before
  mutating; `dict.update` and mutating set methods work on copies; slice
  assignment and attribute stores are checked against `max_sequence_length`.
- **Traceback snapshots** record original source lines, filenames, and
  available columns for every frame, including method frames and imported
  module frames; bare re-raise keeps the original snapshot.
- **Developer-tool projections are read-only and opt-in.** Error metadata and
  `Diagnostic` views contain only strings/numbers/frame metadata; trace events
  are constructed only when a host `trace_hook` is installed, and neither
  feature adds names or capabilities to `.ak` programs.
- **Standard library is virtual and capability-free.** The interpreter
  checks the reserved `stdlib` prefix before any local path lookup, builds
  fresh read-only namespaces for exactly `stdlib.xisaab`, `stdlib.waqti`, and
  `stdlib.json`, raises catchable `ModuleNotFoundError` for everything else
  (including `soo_geli stdlib`, `stdlib.fayl`, and `stdlib.http`), and never
  consults Python's import system or local files for those names. The
  modules return only controlled primitives/containers and expose no
  filesystem or network operation.

---

## Security model and execution boundary

AkuuPy is designed so that a `.ak` program can only do what the interpreter
explicitly implements. The goal is a **restrictive execution boundary** for
learning programs and embedding — not a replacement for operating-system
isolation.

### What the interpreter guarantees

1. **No dynamic execution of user code.** The interpreter never calls `eval`,
   `exec`, or `compile` on translated source or any program value. `ast.parse`
   only builds a syntax tree, and the interpreter walks it itself. Host Python
   runs only AkuuPy's own code; `re.compile` is used only for fixed internal
   regular expressions, never user code.
2. **Static validation before anything runs.** Every AST node is checked against
   an allowlist. Unsupported features (generator expressions, `with`, `match`,
   walrus, decorators, annotations, `from` imports, `async`, `yield`,
   `try/except*`, …) are rejected before the first statement executes. Lambdas
   and list/set/dict comprehensions are allowlisted with dedicated validation
   and lexical scope analysis; their targets, defaults, filters, and bodies
   undergo the same private-name and node checks. Private/dunder attribute
   access is rejected statically with `SecurityError`, except the exact
   controlled `super().__init__` form. Public attribute assignment/deletion is
   allowed statically so runtime checks can accept only controlled user
   instances and classes; modules and built-in exception classes stay
   read-only.
3. **Only wrapped callables are callable.** Calling succeeds only for
   `UserFunction`, `LambdaFunction`, `BuiltinFunction`, `BoundMethod`,
   `BoundUserMethod`, `BoundExceptionInit`, or `AkuuClass` wrappers. This
   applies everywhere a callable is accepted, including `key=` for
   `list.sort`, `sorted`, `min`, and `max`, and lambdas used as callbacks.
   Programs never obtain a raw Python function, method, module, class, or type
   object.
4. **Attribute access is controlled by runtime value type.** Built-in values use
   the exact-type `_METHOD_ALLOWLIST` (`str`, `list`, `tuple`, `dict`, `set`,
   `frozenset`). Instances/classes expose only their interpreter-owned `attrs`
   and MRO methods; modules expose only public environment values and loaded
   children. Internal runtime fields and host attributes (`__class__`,
   `__globals__`, `__builtins__`, `__mro__`, `__subclasses__`, `format`,
   `format_map`, …) are unreachable. Attribute assignment/deletion is accepted
   only for controlled user instances/classes; modules, built-in values, and
   built-in exception classes reject it.
5. **Only whitelisted builtins and controlled classes exist.** There is no real
   module namespace or `__builtins__` mapping: names live in interpreter-owned
   `Env` objects, with a builtin namespace containing the 25 `BuiltinFunction`
   entries, the controlled `super` helper, and 31 interpreter-owned exception
   classes. No `open`, `getattr`, `setattr`, `type`, `object`, `eval`, `exec`,
   `compile`, `__import__`, `globals`, `locals`, `vars`, or `dir`.
6. **No ambient capabilities beyond approved local source files, the three
   pure stdlib leaves, and the configured clock.** There is no host import
   system, file API, network API, subprocess API, or environment access in the
   language. The only file reads are the entry `.ak` file and local `.ak`
   modules selected by the interpreter's own loader within the approved
   `module_root`. The standard library (`stdlib.xisaab`, `stdlib.waqti`,
   pure in-memory `stdlib.json`, with `xisaab` extended in 0.6.0) adds no
   filesystem/network capability; only
   `waqti.now`/`now_utc` read the configured trusted `clock` callback (or
   system clock when `clock=None`). `geli`/`input` reads only configured stdin;
   `daabac`/`print` writes only configured stdout. Other host callbacks are
   only those passed to `Interpreter(...)`/`run(...)`/`run_file(...)`
   (`stdin`, `stdout`, `input_fn`, the optional host-only `trace_hook`, and
   the trusted `stdlib_policy.clock`). Diagnostics and trace events carry only
   strings, numbers, and frame metadata; they do not expose raw host objects
   or add `.ak` names/attributes.
7. **Module loading is confined and `stdlib` is virtual.** Module names are
   static identifiers/dotted identifiers; no dynamic import of a variable
   string is possible. The reserved `stdlib` root takes precedence over local
   `stdlib.ak`/`stdlib/*` paths and never falls back to them; only the three
   approved leaves resolve, and `soo_geli stdlib`, unknown `stdlib.*`,
   `stdlib.fayl`, and `stdlib.http` (and submodules) raise catchable
   `ModuleNotFoundError`, never `SecurityError`. For local modules, paths are
   resolved and checked against the resolved approved root; candidates outside
   it raise `SecurityError`. Python import machinery and `sys.path` are never
   consulted. Local files named like host modules (for example `os.ak`)
   contain only AkuuPy source and confer no host capability.
8. **Mutating operations and object stores are bounded.** `list.sort` computes
   keys before touching the list; `dict.update`, `dict.setdefault`, list slice
   assignment, `dict | dict`, `**` unpacking, mutating set methods, instance
   attribute stores, class body bindings, and class attribute stores check
   `max_sequence_length` before or atomically with the change. A limit error or
   bad argument to these hardened operations does not leave the container
   partially updated.
9. **Resource limits are always on.** Runs use finite defaults; callers can
   tighten or raise them through `ExecutionLimits` or CLI flags. Classes,
   methods, constructors, exception handlers, and imported modules all consume
   steps and follow recursion limits.
10. **No catchable security boundary.** Static validation errors,
    `SecurityError`, and `ExecutionLimitError` cannot be swallowed by
    `try`/`except`, including bare `except` or `except Exception`.

### Resource limits

| Limit | Default | What it bounds |
| --- | --- | --- |
| `max_steps` | `1_000_000` | Interpreter steps: statements, expression evaluation, call dispatch (including every `sort`/`sorted`/`min`/`max` key call and class instantiation), loop-item iteration, and collected iterable items. A run fails when `steps > max_steps`. |
| `max_recursion_depth` | `100` | Length of the AkuuPy call stack before a new user-function call or imported module frame is rejected. The module frame counts, so the default permits up to 99 nested calls; constructors, methods, recursive key functions, and nested imports count too. |
| `max_sequence_length` | `1_000_000` | Length of built strings/lists/tuples/dicts/sets; repetition, concatenation, construction, starred unpacking, `join`/`replace`/padding/format widths, `%` widths, `extend`/`update`/set operations, list slice assignment, dict subscript insertion, `append`/`insert`/`add`, `setdefault`, dict merge `|`, non-mutating set results, **instance attributes**, and **class attributes/class-body bindings**. |
| `max_integer_bits` | `1_000_000` | Bit length of integers: literals, arithmetic/bitwise results, `int()`, `abs()`, `round()`, `sum()`, left shifts, and pre-checks for `**` and `*`. |
| `max_power_exponent` | `10_000` | `abs(exponent)` for `**`, plus a pre-computation bit estimate for positive integer powers. |

All five values must be positive integers (booleans rejected);
`ExecutionLimits(...)` raises `ValueError` otherwise.

The standard library reuses these limits: `max_sequence_length` bounds JSON
container lengths, effective JSON string/key lengths
(`min(JsonPolicy.max_string_length, max_sequence_length)`), JSON output
chars (`min(JsonPolicy.max_chars, max_sequence_length)`), formatted
time results, and `fsum` input iteration; `max_integer_bits` bounds JSON
integers, `floor`/`ceil` results, and 0.6.0 `trunc`/`gcd`/`lcm`/`factorial`/
`comb`/`perm` inputs, pre-estimates, and results; `max_steps` charges stdlib
builtin calls like other calls and additionally charges estimated bit work
for `factorial`/`comb`/`perm` before host computation. Comprehensions and
lambda calls also consume steps, and comprehension results are bounded by
`max_sequence_length`; `max_recursion_depth` applies to lambda calls like
other interpreter calls. Fixed stdlib caps are ISO time input `<= 64` code
points, format pattern `<= 256` code points, and `JsonPolicy` bounds
(`max_chars`, `max_depth` 1..128, `max_nodes`, `max_string_length`,
`max_integer_digits` 1..4,300). All resource-limit violations raise
uncatchable `ExecutionLimitError`.

Examples of guarded operations (all raise `ExecutionLimitError`):

```akuupy
x = 10 ** 1000000          # exponent > max_power_exponent
s = "a" * 10 ** 9          # sequence repetition > max_sequence_length
x = 0
inta Run:                  # infinite loop stopped by max_steps
    x += 1

shaqo f(n):
    soo_celi f(n + 1)
f(0)                       # stopped by max_recursion_depth

fasal Node:
    shaqo __init__(self, n):
        self.child = Node(n + 1)
Node(0)                    # constructor recursion is bounded too
```

`ExecutionLimitError` is never catchable by `.ak` code, even when an infinite
loop or runaway recursion occurs inside `try`/`except`.

### Known limitations — what this boundary does **not** protect against

AkuuPy is **not** a hardened operating-system or process sandbox. Run untrusted
`.ak` code only inside an isolated process/container with OS-level CPU, memory,
file, and network restrictions.

- **No wall-clock timeout or preemption.** `max_steps` bounds interpreter
  operations, but a single host operation inside a builtin/method cannot be
  interrupted mid-call. This includes sorting or scanning a large sequence,
  building a large merged dictionary/set, big-integer arithmetic within the bit
  limit, `str.join`/`replace`/splitting/padding on large strings, printing
  large containers, and **reading/parsing a large imported module file**.
  There is no built-in timeout flag or signal handling for runaway host C calls.
  `geli`/`input` can block indefinitely waiting for input if no EOF arrives.
- **Limits are resource-safety rails, not exact memory quotas.** Defaults are
  generous (one million elements/bits), and Python object overhead makes real
  memory usage several times larger than element counts suggest. Some host
  operations may allocate before the interpreter post-checks the result length
  and raises (the guard then prevents the value from being used, but the
  transient allocation already happened). Widths/precisions of f-strings and `%`
  formatting are pre-checked for the main padding vectors, but complex format
  strings are ultimately handled by host formatting. Source literals (a very
  large string/integer written directly in an entry or imported `.ak` file) and
  the number/size of module files are bounded only by the file system and host
  memory, not by `max_sequence_length`.
- **Module loading is in-process file I/O, not OS-level confinement.** The
  loader enforces identifier syntax, an approved root, and resolved-path
  containment, but it is not a kernel sandbox. A local process/race modifying
  the filesystem between resolution and read is outside this boundary. All
  loaded `.ak` modules share the same interpreter, limits, and capabilities;
  modules are not isolated security domains. There is no signature verification
  and no restriction against importing any readable `.ak` file inside the
  approved root.
- **Output is unlimited and done by the host in one call.** `daabac`/`print` can
  write as much text as the program produces within step/size limits; printing a
  list, dictionary, tuple, set, instance, or exception uses host `str()`/
  `repr()` in a single builtin call, so printed output size is not bounded by
  `max_sequence_length` and cannot be interrupted mid-print. Redirect or cap
  output at the OS level if that matters.
- **Failure atomicity is limited to documented operations.** The README and
  tests promise atomic behavior for `list.sort`, `dict.update`,
  `dict.setdefault` growth, list growth pre-checks
  (`append`/`insert`/`extend`/slice assignment), `dict | dict` result checks,
  and mutating set methods (`update`, `difference_update`,
  `intersection_update`, `symmetric_difference_update`). Do not assume any
  other failing host call inside a builtin is rolled back.
- **Python's own integer/string conversion limit still applies to ordinary
  language conversions, except JSON integers.** CPython limits decimal
  conversion of very large integers (`sys.int_max_str_digits`, default 4300
  digits). `int("9" * 5000)`, `str(10 ** 5000)`, f-string formatting, and
  `%d` of such integers raise a host `ValueError` (wrapped as
  `AkuuRuntimeError`) even when the value is below `max_integer_bits`.
  `stdlib.json` is the deliberate exception: JSON integer parse and format
  use internal chunked decimal conversion within `max_integer_digits
  <= 4300`, so JSON integer behavior is independent of the host
  `sys.int_max_str_digits` setting.
- **Host callbacks and embedder policy are trusted.** `input_fn`, custom
  `stdin`/`stdout` streams, `stdlib_policy.clock`, any host `trace_hook`, and
  any host code that reads `.ak` files (`run_file`, the CLI, embedders) run
  with full host privileges. `input_fn` must return a `str` (otherwise a
  `TypeError` is reported). `clock` must return a timezone-aware `datetime`;
  its results and exceptions are mapped as documented, but a malicious clock
  can return arbitrary times or perform host work. `JsonPolicy` fields are
  trusted embedder configuration (Revision 4 Option A adds no separate hard
  ceiling on `max_chars`); they are not an OS memory quota and cannot be
  modified from `.ak` code.
- **Standard-library scope and no filesystem/network capability.** AkuuPy
  0.6.x ships only `stdlib.xisaab` (extended in 0.6.0), `stdlib.waqti`, and
  pure in-memory `stdlib.json`. There is no `stdlib.fayl`, `stdlib.http`, `json.read`,
  `json.write`, `FilePolicy`, `_paths.py`/`_io.py`, or filesystem/network/
  JSON-policy/clock CLI flag in any partial or experimental form. Importing
  `stdlib.fayl` or `stdlib.http` (or submodules) raises catchable
  `ModuleNotFoundError`, never `SecurityError`, and never falls back to local
  files. 0.6.1 provides **no filesystem sandbox** and makes no such claim;
  untrusted code still requires OS-level process/container isolation.
- **JSON parse resource boundary (precise claim).** `json.parse` checks
  `max_chars` before scanning, then runs the authoritative iterative
  structural pre-scan before `json.loads` enforcing strict grammar and the
  configured depth, node/key, container, decoded string/key, and integer
  digit caps. Only syntactically valid input within those caps reaches the
  host parser. `limits.max_integer_bits` is checked after bounded integer
  conversion (bounded by the digit/input caps), not as a pre-conversion
  allocation guarantee. Post-parse validation is **defense-in-depth only**;
  it does not prevent allocations already made by `json.loads`, and no such
  prevention is claimed. Duplicate-key detection and float-overflow
  rejection occur during the bounded host parse. Host JSON calls are not
  preemptible by `max_steps`, and there is no wall-clock timeout.
- **JSON stringify resource boundary (precise claim).** `stringify` validates
  exact types, `indent`, cycles, depth, nodes, strings/keys, containers,
  integer digits/bits, and finite floats before emitting any output. Emission
  is incremental into an internal bounded sink: string escaping is one input
  code point per bounded piece, structural/indent text is chunked, and
  integer digits are emitted in fixed-size chunks, checking the remaining
  budget before every append. Exceeding `min(max_chars, max_sequence_length)`
  aborts immediately, discards the partial buffer, and returns no string.
  No full `json.dumps` runs on a complete value, user string, or key and no
  unbounded escaped intermediate is built. This constrains in-memory
  allocation, not CPU time; host calls remain non-preemptible.
- **`stdlib.waqti` host time/clock dependence.** Only `now()`/`now_utc()`
  read a clock or use host local time; `format`, `add`, and `diff` are
  deterministic. `now()` converts the configured instant with host
  `astimezone()` at call time and caches no offset, so wall-clock changes,
  NTP adjustments, host timezone/DST changes, or OS/Python timezone caching
  rules can move output backward or forward; `now_utc()` stays UTC. There is
  no monotonicity, timezone-change notification, timer, or `sleep`. Only
  fixed numeric offsets are represented; named timezone databases are not
  used. Microseconds are truncated, never rounded.
- **Raw host objects never cross the stdlib boundary.** Stdlib wrappers return
  only plain AkuuPy `int`/`float`/`bool`/`str`/`list`/`dict`/`None` values or
  raise controlled errors. `stdlib.json` performs no UTF-8 encode/decode and
  produces no `OSError`, `FileNotFoundError`, `PermissionError`,
  `UnicodeDecodeError`, or `UnicodeError`; pure `str` stringify emits a lone
  surrogate unchanged. No approved stdlib function raises `SecurityError`.
- **Object-model limitations.**
  - Classes support `__init__` only as a special method. Custom `__str__`,
    `__repr__`, `__eq__`, `__hash__`, `__bool__`, ordering, arithmetic,
    iteration, context-manager, descriptor, `__new__`, `__del__`, and other
    dunder hooks are not dispatched. Instances compare and hash by identity;
    string forms are `<ClassName object>` and `<fasal ClassName>`.
  - No `classmethod`, `staticmethod`, `property`, `__slots__`, metaclasses,
    decorators, class keyword arguments, abstract base classes, or generic type
    parameters. Inside a class body, `@decorator` is rejected.
  - No `isinstance`, `issubclass`, `type`, `getattr`, `setattr`, `hasattr`,
    `delattr`, `vars`, `dir`, or reflection. Programs cannot inspect the MRO
    directly or access class/instance/module internals.
  - Methods are not closures over the class namespace; use `self.attr` or
    `ClassName.attr`. A zero-argument `super()` outside a method frame raises
    `RuntimeError`. Only the exact static `super().__init__(...)` dunder form is
    permitted; storing `super()` in a variable and accessing `.__init__` is
    blocked.
  - `__init__` must return `None`. Calling a class whose `__init__` is missing
    accepts no arguments (except built-in exception classes, which accept
    positional arguments for `.args`).
- **Exception-model limitations.**
  - No `with`, exception groups/`except*`, `sys.exc_info`, traceback objects,
    or `__cause__`/`__context__` attributes. `raise ... from ...` stores,
    renders, and serializes an explicit cause chain (up to 31 links with cycle
    protection), but implicit chaining (`__context__`) is not exposed as an
    attribute and cause chains are not host Python traceback objects. A bare
    `raise` directly in `finally` re-raises the pending exception; a bare
    `raise` after an `except` block has ended has no active exception. Some
    nested bare-`raise`-in-`finally` layouts are rejected by the host Python
    parser (treated as syntax errors), matching host grammar behavior.
  - Built-in exception messages and `.args` come from the interpreter's Somali
    conversion; the host detail after a colon can vary by Python version.
  - Custom exception classes work through normal inheritance and handler
    matching; custom `__str__` or other hooks on exceptions are not dispatched.
  - `SecurityError`, `ExecutionLimitError`, static errors, and unsupported
    features cannot be caught. Built-in exception classes with those names
    exist for hierarchy completeness; manually constructing and raising one in
    AkuuPy code creates an ordinary language exception.
- **Module-system limitations.**
  - No `from ... import`, `import *`, relative imports, namespace packages,
    `.py`/extension modules, dynamic imports, reload, `sys.modules`, or host
    standard library. Dotted names synthesize intermediate namespaces but do
    not execute `__init__.ak` as a package initializer.
  - Resolution is intentionally simple: importer directory (if inside the
    root), then root; no `sys.path`, environment variables, or current-working-
    directory fallback beyond the approved root. Two files with the same module
    name resolve by search order and are cached by canonical path.
  - `soo_geli pkg.inner.mod` registers loaded package namespaces but does not
    automatically load sibling submodules; code must import what it uses.
    Submodules loaded before a later import failure remain cached.
  - Module attributes are read-only from importing code. Mutate module state
    through functions defined in that module or by importing code only if the
    module exposes explicit setter functions.
  - Import loading depth counts against `max_recursion_depth`; extremely deep
    import chains can hit that limit before loading. Module cache size is
    bounded by steps/recursion and host memory, not by a separate module-count
    limit.
- **Minor semantic differences from Python.**
  - **Augmented assignment on mutable builtins rebinds instead of mutating in
    place.** `x += y`, `x *= n`, `x |= y`, etc. compute a new value and assign
    it to the name. With `x = [1]; y = x; x += [2]`, `x` becomes `[1, 2]` but
    `y` stays `[1]` (`x is y` is `False`); this holds for lists, dictionaries,
    and sets. Use mutating methods when aliases must observe the change.
    Attribute augmented assignment (`obj.x += 1`) reads and stores the
    attribute normally.
  - `**kwargs` unpacking in calls accepts only a `dict` (not arbitrary
    mappings); iteration in calls and loops accepts any iterable value the
    program can construct. `*` unpacking in calls accepts any iterable.
  - Method lookup on built-in values is an exact-type allowlist, not Python's
    full attribute protocol (no `__getattr__`, descriptors, `str.format`).
  - Keyword argument names and parameter names that are AkuuPy keywords are
    translated (reserved) and therefore rejected; after-dot attribute names are
    exempt.
  - `frozenset` is not a builtin name (`NameError`), even though frozenset types
    appear in the internal method allowlist. Create mutable sets with `set(...)`
    or `{...}`.
  - `dict.keys()/values()/items()` return read-only view objects with no
    allowlisted methods; use `len`, `in`, iteration, or `list(...)`.
  - `list.pop` accepts at most one argument; there is no default-value form.
  - `set.remove` / `set.pop` on an absent member report
    `Key-ga lama helin set-ka: <x>.` (or `'pop from an empty set'`) rather
    than the dictionary key message; empty `dict.popitem()` reports the
    dictionary key message with `'popitem(): dictionary is empty'`.
  - Slicing returns copies; slice assignment can change a list's length and is
    size-checked before the list is changed. A non-list/tuple right-hand side
    (for example a `range`) is collected first with a step tick per item.
  - Comprehensions and lambdas are supported as restricted, interpreter-owned
    language features (see the language and security sections). Generator
    expressions, `yield`, `with`, `match`, walrus, async, and decorators are
    not; programs written for full Python will usually need edits.
  - Exception cause chains are rendered up to 31 links for formatting/diagnostics
    to bound output; longer chains remain represented internally but rendering
    stops at the limit. Exception `.args`, `.__cause__`, and traceback objects
    are not exposed as public `.ak` attributes; use `except ... as e` and
    `e.args` as documented.
- **UTF-8 only at the file/CLI boundary.** Source files (entry and modules) must
  be UTF-8 (optional BOM). Non-UTF-8 encodings are rejected with a file error.
  Source must be decoded text; AkuuPy does not implement PEP 263 coding cookies.
- **Python version dependence and platform verification.** Translation of
  keyword tokens inside f-string replacement fields relies on the Python 3.12+
  tokenizer and host `ast` grammar. AkuuPy 0.6 targets Python 3.12+.
  `.github/workflows/ci.yml` runs the full suite, examples, archive
  verification, and benchmark smoke on Python 3.12/3.13/3.14 across
  `ubuntu-latest`, `windows-latest`, and `macos-latest`. The 0.6.1 release
  commit passed all nine CI jobs, and local release engineering was performed
  on **Windows 11 with CPython 3.14.2**; only platforms with actual completed
  CI runs are claimed as verified. Host detail text after Somali message
  headers can vary between Python versions.

---

## PyCharm setup

AkuuPy is a plain Python project with no build step and no third-party
packages.

1. **Open the project:** *File → Open…* and select the `AkuuPy` folder (the one
   containing `main.py` and the `akuupy/` package).
2. **Create/select an interpreter:** *Settings → Project: AkuuPy → Python
   Interpreter → Add Interpreter → Add Local Interpreter… → Virtualenv
   Environment → New* (or choose an existing Python **3.12+** interpreter).
   PyCharm usually detects a `.venv` automatically if one already exists.
   Installing `requirements.txt` is optional because it lists no packages
   (`pip install -r requirements.txt` is a no-op).
3. **Run a program:** *Run → Edit Configurations… → + → Python* and fill in:
   - **Script path:** `…\AkuuPy\main.py` (or choose **Module name** and enter
     `akuupy` instead).
   - **Parameters:** e.g. `run examples/classes.ak`,
     `run examples/inheritance.ak`, `run examples/exceptions.ak`,
     `run examples/custom_errors.ak`, `run examples/modules/main.ak`,
     `run examples/stdlib/math.ak`, `run examples/stdlib/time.ak`,
     `run examples/stdlib/json.ak`,
     `check examples/classes.ak`, `translate examples/inheritance.ak`,
     `keywords`, or `--show-translation`. Limit flags such as `--max-steps
     50000` and `--module-root .` also work here.
   - **Working directory:** the `AkuuPy` project root.
   - **Python interpreter:** the interpreter from step 2.
   - For interactive examples such as `examples/hello.ak`, tick **Emulate
     terminal in output console** in the configuration's *Execution* options so
     you can type input when `geli` prompts. Alternatively enter the input via
     the Run tool window's console.
   - When running a program that imports modules from a parent/other directory,
     add `--module-root .` (or the desired approved directory) to **Parameters**.
     `run examples/modules/main.ak` works without it because `xisaab.ak` is in
     the same directory as `main.ak`.
4. **Debug:** start the configuration with *Debug* (the bug icon), then set
   breakpoints in any project file — for example `akuupy/interpreter.py`
   (`_exec_stmt`, `_eval`, `_exec_class_def`, `_exec_try`, `_load_module`,
   `_call_user_function`), `akuupy/_runtime.py`
   (`AkuuInstance`, `AkuuClass`, `compute_c3_mro`), `akuupy/_builtins.py`
   (`call_bound_method`, `make_exception_classes`), `akuupy/translator.py`
   (`translate_with_details`), or `akuupy/_analysis.py` (`validate_program`,
   `analyze_scopes`). Debugging steps through the interpreter's own Python code;
   AkuuPy does not generate or execute a Python file, so there is no breakpoint
   inside translated source. The *Frames* view shows Python frames for the
   translator/validator/interpreter, while the AkuuPy call stack is available in
   the exception's `frames` attribute and in the printed error message.
5. **Run the tests in PyCharm:** *Settings → Tools → Python Integrated Tools →
   Default test runner: Unittest*. Then right-click the `tests` folder → *Run
   'Python tests in tests'*. Or open a terminal in the project root and run the
   command from the next section.
6. **`.ak` files:** PyCharm has no built-in AkuuPy syntax highlighting; `.ak`
   files open as plain text, which is fine for editing. To inspect translated
   Python, run the `translate` command or use `--show-translation`.
7. **Console encoding on Windows:** the CLI switches redirected stdio to UTF-8
   itself. If you embed AkuuPy in an existing script and print Somali text to a
   non-UTF-8 Windows console, set `PYTHONUTF8=1` or configure the stream encoding
   in your run configuration's environment variables.

---

## Running the tests

Test suite: **525 `unittest` tests** — 15 translator, 56 interpreter, 43 CLI,
99 0.2.0 feature tests, 96 0.3.0 feature tests, 50 0.4.0 feature tests,
112 0.5.0 feature tests, and 54 0.6.0 feature tests — standard library only.
All 525 pass in the 0.6.1 maintenance release with zero failures, errors, or
skips.

```bash
# From the AkuuPy project root:
python -m unittest discover -s tests -t . -v

# Release quality gates (also run in CI):
python tools/verify_examples.py
python tools/benchmarks.py --repeats 5
python tools/build_release.py
python tools/verify_release.py
```

| File | Covers |
| --- | --- |
| `tests/test_translator.py` | Keyword registry coverage (21 keywords), mixed Somali/English translation, strings/comments/attribute preservation, CRLF/indentation, f-strings, error locations. (15 tests.) |
| `tests/test_interpreter.py` | Language semantics (control flow, loops, functions, closures, recursion, unpacking, containers, f-strings, builtins), error messages/locations/stacks, scope rules, unsupported-feature and dunder/attribute security checks, resource limits, `ExecutionLimits` validation, interpreter reuse. (56 tests; obsolete 0.2-only unsupported-feature assertions updated for 0.3.) |
| `tests/test_cli.py` | End-to-end `run`/`translate`/`check`/`keywords` through `main.py` and `python -m akuupy`; bundled examples (exact output for new examples, `check` for every `.ak` file); errors and exit codes; Somali error categories; sort-key failure stacks; limit flags; UTF-8/CRLF preservation; `--show-translation`; in-process `main()`. (43 tests; version, example list, and unsupported-import expectations updated over 0.3/0.4/0.5/0.6.) |
| `tests/test_v02_features.py` | 0.2.0 coverage: lists and `list.sort` (order, stability, `key`, `reverse`, atomicity, argument errors, growth guards), dictionaries (`get`/`update`/`setdefault`/`pop`/`popitem`/`del`, views, merge, nested dicts, guards), tuples, strings, functions, five Somali error headers, security, allowlist exactness, limits, and 0.1.0 regression compatibility. (99 tests.) |
| `tests/test_v03_features.py` | 0.3.0 coverage: 21 keywords/translation; classes, constructors, attributes, methods, closures, callbacks, limits, tracebacks; inheritance, C3 MRO, multiple inheritance, `super`; exceptions, handlers, `else`/`finally`, propagation/re-raise, custom errors, runtime error conversion, handler cleanup, limits; local modules (imports, aliases, dotted namespaces, caching, cycles, missing modules, relative search, `.ak`-only confinement, symlink escape, read-only namespaces, module tracebacks, static errors, API `module_root`, interpreter reuse); security/limits for new constructs; cyclic exception-message safety; CLI examples, `--module-root`, custom-exception exit codes, compatibility. (96 tests.) |
| `tests/test_v04_features.py` | 0.4.0 coverage: version/public exports and unchanged allowlists; error codes/phases/hints/formatting; `Diagnostic` conversion for syntax, runtime, security, and OS/UTF-8 errors; multi-file and `--json` `check` (success, mixed failures, missing/invalid files, no imports executed); `TraceEvent` formatting, trace hook API/call-line-return-exception events, imported modules, and `run --trace` stdout/stderr behavior. (50 tests.) |
| `tests/test_v05_features.py` | 0.5.0 coverage: version/policy exports and unchanged allowlists; `JsonPolicy`/`StdlibPolicy` validation/frozen/plumbing; stdlib namespace, alias/dotted imports, deferred/unknown imports, reserved-namespace precedence/no fallback, read-only mutation, per-run reset; `xisaab` known values/domain/NaN/Infinity/overflow/types/floor-ceil bit limit; `waqti` clock contract, host-local vs UTC, no cache, ISO grammar, format tokens/escapes, add/diff, limits; JSON parse pre-scan boundaries (depth/nodes/keys/containers/decoded strings/surrogates/integer digits/chars), host-parse call counts, duplicate/non-finite/trailing/grammar rejection, chunked integer independence from `sys.int_max_str_digits`, post-parse defense-in-depth/host backstops, stringify oracle/indent/types/cycles/shared refs/validation-before-emission/output caps/incremental emitter/no full `json.dumps`, JSON/module security and no I/O; CLI static `check`/`check --json` schema/version/no deferred flags/run/trace/stdin/examples; deferred filesystem/network absence. (112 tests; exact `xisaab` export-set assertions updated for 0.6.0's nine additions.) |
| `tests/test_v06_features.py` | 0.6.0 coverage: explicit cause chains/cycles/depth cap/`from None`/cause validation and diagnostics; bare re-raise in `finally`, finally override/return, boundary-limit preservation, multi-line lambda/comprehension error locations, CLI cause rendering; list/set/dict comprehensions, evaluation order, multiple clauses/filters, unpacking, nested scope/no leakage/class-body scope, attribute/subscript targets, step/sequence/recursion limits, atomic failure, unsupported forms/security; lambdas (argument forms, defaults once, posonly/kwonly/varargs/kwargs, closures, callbacks, class methods, interpreter-owned values, recursion/step limits, controlled binding errors, traceback/security rejection); all nine `xisaab` functions (normal/special/NaN/Infinity/domain/overflow/type/arity/keyword rules, input/result bit limits, pre-host combinatorial rejection, fsum iteration/step limits, host-failure sanitization); local module integration (imported lambda/comprehension closures and cross-module cause frames); 0.6.0 version/registry/stdlib/deferred contracts and CI/tool/release-doc assets, with version assertions updated for 0.6.1. (54 tests.) |

The CLI tests launch subprocesses with the same Python interpreter
(`sys.executable`), so they work inside a PyCharm virtualenv as well as a plain
terminal. On the development machine (Windows, Python 3.14.2) the full suite
passes; most time is process startup for CLI tests.

The original 106 tests from 0.1.0 and the 107 additions from 0.2.0 are included
in the 213 pre-0.3 tests; all 213 still pass (with the obsolete 0.2-only
assertions disclosed in the release notes updated). The 0.3.0 suite adds 96
tests, 0.4.0 adds 50, 0.5.0 adds 112, and 0.6.0 adds 54 for a total of
**525 passing tests**. Obsolete version/hint assertions and the four 0.2.0
tests that previously asserted lambda/comprehension rejection were updated
for `0.6.0`; the 0.6.1 maintenance release updates only version metadata and
version assertions and includes the Windows/macOS path-alias and CPython 3.12
test-portability fixes. No security test was weakened and no test was skipped
or deleted.

---

## Extending AkuuPy

- **Add a keyword:** add a `KeywordSpec(akuu, python, category, description)` to
  `_KEYWORD_SPECS` in `akuupy/keywords.py`. The translator, `keywords` command,
  and public registry update automatically. Add coverage in
  `tests/test_translator.py` (the registry-coverage test picks it up
  automatically) and update the README table. Keywords are reserved everywhere
  except after a dot.
- **Add a builtin:** implement `_builtin_<name>(interp, args, kwargs)` in
  `akuupy/_builtins.py` and register it in `_BUILTIN_IMPLEMENTATIONS`. Use
  `_arity` (or `interp._runtime_error("TypeError", "Tirada arguments-ka sax ma
  aha. …")`) for argument errors and `interp._ensure_callable` for callable
  arguments; route iteration/allocation through `interp._iter_values`,
  `interp._collect_iterable`, `interp._tick`, and `interp.limits`. If it should
  not be part of the 25-name whitelist, add it via `make_extra_builtins()`
  instead (as `super` is). Update tests and README.
- **Add a method:** add the name to `_METHOD_ALLOWLIST` in `akuupy/_runtime.py`
  for an allowed built-in type (never a private/dunder name). Guard arbitrary
  iterables, growth, or allocation in `call_bound_method` /
  `_guard_method_width` or register in `_ITERABLE_SET_METHODS`; mutating set
  methods belong in `_SET_INPLACE_METHODS` so they work on a copy and commit
  atomically. For methods invoking user callables (like `list.sort`), validate
  with `interp._ensure_callable`, call through `interp._invoke`, and compute
  before mutating. Keep allowlist assertions in `tests/test_v02_features.py` in
  sync.
- **Add syntax or language constructs:** add AST node types/operators to the
  allowlists in `akuupy/_analysis.py`, update `_Validator` and name-binding
  collectors (`_LocalCollector`, `_RefCollector`, scope building), then
  implement execution/evaluation in `akuupy/interpreter.py`. Add controlled
  runtime values in `akuupy/_runtime.py` rather than exposing host objects.
  Never call `eval`/`exec`/`compile` on user code. Keep attribute access behind
  controlled runtime types/allowlists and enforce `interp._tick()` and limits.
  Add tests for successful execution, rejection, security boundaries, limits,
  and tracebacks.
- **Change exception classes:** extend `make_exception_classes()` in
  `akuupy/_builtins.py` using `add(name, base)` so the MRO, `is_exception`, and
  handler matching stay consistent. Keep boundary security/limit failures
  uncatchable by `.ak` code.
- **Change module loading:** keep all path validation and resolution inside
  `_module_candidates`/`_load_module` in `akuupy/interpreter.py`, using
  `Path.resolve()`, root containment, `.ak` candidates, and the canonical-path
  cache; do not call Python's import machinery. Add tests for traversal,
  symlink escape, cycles, cache behavior, and error locations.
- **Change errors, diagnostics, or hints:** keep `AkuuError` `.code`/`.phase`/
  `.hint`, `Diagnostic` keys, and `DIAGNOSTIC_CODES` stable or document the
  change; `Diagnostic.to_dict()` must stay JSON-serializable and must not expose
  raw host objects. Preserve the human default output and `check`'s no-execution/
  no-import guarantees; add tests in `tests/test_v04_features.py`.
- **Extend tracing:** emit events through `Interpreter._emit_trace(...)` with
  original `.ak` locations, keep tracing opt-in (no hook means no `TraceEvent`
  construction), and never inject the hook or interpreter frames into the
  `.ak` namespace. Update `tests/test_v04_features.py` and this README.
- **Change resource limits:** edit defaults in `ExecutionLimits`
  (`akuupy/_runtime.py`), CLI flags in `akuupy/cli.py`, and document new values
  in the README; add enforcement tests.
- **Standard library:** the approved scope is still exactly
  `stdlib.xisaab` (31 exports after the 0.6.0 additions),
  `stdlib.waqti` (5 exports), and pure in-memory `stdlib.json` (2 exports)
  under `akuupy/_stdlib/`. Do not add `stdlib.fayl`, `stdlib.http`,
  `json.read`/`json.write`, `FilePolicy`, or filesystem/network/JSON-policy/
  clock CLI flags without a separately approved plan and security review.
  Keep exports wrapped in `BuiltinFunction`/read-only `AkuuModule`, keep
  policy dataclasses host-side/frozen, keep JSON pre-scan authoritative before
  `json.loads`, post-parse validation defense-in-depth only, and stringify
  validation + bounded incremental emission. New `xisaab` operations must use
  exact type checks, sanitized host failures, and pre-checks/step charging
  before expensive integer work; update `tests/test_v05_features.py`,
  `tests/test_v06_features.py`, and this README with any approved change.
- **Quality gates and releases:** keep `tools/benchmarks.py`,
  `tools/verify_examples.py`, `tools/build_release.py`, and
  `tools/verify_release.py` stdlib-only. Follow `docs/RELEASE_CHECKLIST.md`;
  build archives from tracked files and verify clean extraction, full tests,
  examples, and SHA-256 before publishing.

---

## Project layout

```
AkuuPy/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.yml
│   │   ├── config.yml
│   │   └── feature_request.yml
│   └── workflows/
│       └── ci.yml           # Python 3.12/3.13/3.14 × Ubuntu/Windows/macOS
├── .gitattributes
├── .gitignore
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── main.py                  # python main.py <command> ...
├── requirements.txt         # stdlib-only; comment-only file
├── README.md
├── akuupy/
│   ├── __init__.py          # public exports, __version__
│   ├── __main__.py          # python -m akuupy
│   ├── keywords.py          # keyword registry + version (0.6.1)
│   ├── translator.py        # token-aware .ak → Python translator
│   ├── errors.py            # error classes, codes/phases/hints, cause formatting
│   ├── diagnostics.py       # Diagnostic / JSON diagnostics (optional cause)
│   ├── tracing.py           # TraceEvent for opt-in execution tracing
│   ├── interpreter.py       # Interpreter / run / run_file / check / modules / trace_hook / stdlib_policy
│   ├── cli.py               # argparse CLI (run/translate/check/keywords, --json/--trace)
│   ├── _analysis.py         # internal: source map, validator, scope analyzer (lambdas/comprehensions)
│   ├── _runtime.py          # internal: limits, envs, runtime types (incl. LambdaFunction), allowlists
│   ├── _builtins.py         # internal: builtins, super, exception classes, methods
│   └── _stdlib/             # internal standard-library adapters
│       ├── __init__.py      # approved-leaf registry, read-only namespace factory
│       ├── _policy.py       # frozen JsonPolicy / StdlibPolicy (no FilePolicy)
│       ├── xisaab.py        # stdlib.xisaab math adapters (31 exports)
│       ├── waqti.py         # stdlib.waqti ISO time / clock / format / add / diff
│       └── json_support.py  # stdlib.json strict pre-scan / parse / bounded stringify
├── examples/
│   ├── hello.ak             # 0.1.0
│   ├── conditions.ak        # 0.1.0
│   ├── loops.ak             # 0.1.0
│   ├── collections.ak       # 0.2.0
│   ├── dictionaries.ak      # 0.2.0
│   ├── tuples.ak            # 0.2.0
│   ├── strings.ak           # 0.2.0
│   ├── functions.ak         # 0.2.0
│   ├── classes.ak           # 0.3.0
│   ├── inheritance.ak       # 0.3.0
│   ├── exceptions.ak        # 0.3.0
│   ├── custom_errors.ak     # 0.3.0
│   ├── comprehensions.ak    # 0.6.0
│   ├── lambdas.ak           # 0.6.0
│   ├── error_causes.ak      # 0.6.0
│   ├── modules/
│   │   ├── main.ak          # 0.3.0 module consumer
│   │   └── xisaab.ak        # 0.3.0 helper module
│   └── stdlib/
│       ├── math.ak          # 0.5.0/0.6.0 stdlib.xisaab example
│       ├── time.ak          # 0.5.0 stdlib.waqti example
│       └── json.ak          # 0.5.0 stdlib.json example
├── docs/
│   ├── RELEASE_CHECKLIST.md # release/review/publish checklist (exact-commit CI gate)
│   └── roadmap/
│       ├── AkuuPy-0.5.0-PLAN.md  # Revision 4 plan + release record
│       ├── AkuuPy-0.6.0-PLAN.md  # implemented 0.6.0 scope + evidence
│       └── AkuuPy-0.6.1-PLAN.md  # 0.6.1 maintenance scope + release record
├── tools/
│   ├── benchmarks.py        # stdlib-only benchmark harness (0.5.0-compatible workloads)
│   ├── build_release.py     # deterministic tracked-files archive builder
│   ├── verify_examples.py   # check all examples + run both CLI entries
│   └── verify_release.py    # archive structure, extraction, tests, examples, SHA-256
└── tests/
    ├── __init__.py
    ├── test_translator.py
    ├── test_interpreter.py
    ├── test_cli.py
    ├── test_v02_features.py
    ├── test_v03_features.py # 0.3.0 coverage
    ├── test_v04_features.py # 0.4.0 developer-tools coverage
    ├── test_v05_features.py # 0.5.0 standard-library coverage
    └── test_v06_features.py # 0.6.0 language/stdlib/quality-gate coverage
```

`_analysis.py`, `_runtime.py`, `_builtins.py`, and `_stdlib/` are internal
helper modules/packages (names start with `_`); they are not part of the
python public API and may change between releases. The language-facing
public namespaces are `stdlib.xisaab`, `stdlib.waqti`, and `stdlib.json`;
the public host API additions are `JsonPolicy`, `StdlibPolicy`, and the
optional `stdlib_policy` keyword/property.

## Project documents

- [CHANGELOG.md](CHANGELOG.md) — release history and
  0.6.1/0.6.0/0.5.0/0.4.0/0.3.0 notes.
- [CONTRIBUTING.md](CONTRIBUTING.md) — development setup, verification steps,
  quality tools, and review rules.
- [SECURITY.md](SECURITY.md) — vulnerability reporting, scope, and secure-use
  guidance, including 0.6.0 language additions and the
  0.5.0 stdlib/JSON/clock/no-filesystem/no-network boundaries.
- [docs/roadmap/AkuuPy-0.6.1-PLAN.md](docs/roadmap/AkuuPy-0.6.1-PLAN.md) —
  0.6.1 maintenance scope, portability fixes, release gates, and record.
- [docs/roadmap/AkuuPy-0.6.0-PLAN.md](docs/roadmap/AkuuPy-0.6.0-PLAN.md) —
  implemented 0.6.0 scope, boundaries, limitations, and verification evidence.
- [docs/roadmap/AkuuPy-0.5.0-PLAN.md](docs/roadmap/AkuuPy-0.5.0-PLAN.md) —
  Revision 4 approved plan with implementation and release records.
- [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) — review, verification,
  archive, commit/tag, and publication checklist.
- [LICENSE](LICENSE) — MIT License, Copyright (c) 2026 Akuu Developer.

AkuuPy is released under the [MIT License](LICENSE).
