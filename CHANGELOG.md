# Changelog

All notable changes to AkuuPy are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and release numbers use
[Semantic Versioning](https://semver.org/). Earlier release dates were not
recorded in this repository; dates are recorded for releases from 0.3.0
through 0.6.1.

## [0.6.1] - 2026-12-30

AkuuPy 0.6.1 is a maintenance release of the 0.6.0 ("Language Conformance")
line. It changes **no production language, standard-library, CLI, or runtime
behavior** and introduces **no new features, dependencies, or performance
claims**. Its purpose is cross-platform test portability and release
integrity: the test-only portability fixes that followed the 0.6.0
publication are included in the 0.6.1 release commit, tag, and source archive.
The immutable 0.6.0 tag, archive, and GitHub Release are left unchanged.

### Fixed

- Test portability on path-alias platforms: temporary test roots are resolved
  before use so canonical runtime paths match Windows 8.3/short-path aliases
  (for example `RUNNER~1`) and macOS `/var` → `/private/var` aliases.
- Test portability on CPython 3.12: the stdlib no-I/O tests construct the
  interpreter and module before installing I/O traps, and permit only
  current-directory canonicalization through a cwd-only `os.stat` guard while
  all other `stat`, file, and network calls remain trapped.
- Release integrity: the 0.6.1 release commit is required to pass all nine
  GitHub Actions CI jobs (Ubuntu, Windows, and macOS on Python 3.12, 3.13, and
  3.14) before the `v0.6.1` tag is created and the source archive is published.
  The archive is built from that exact verified, tagged commit.

### Changed

- `AKUUPY_VERSION`, `akuupy.__version__`, both CLI `--version` outputs, and
  unsupported-feature hints report `0.6.1` (`AkuuPy 0.6.1`,
  `Language supported in 0.6`).
- Release documentation, the release checklist, and the archive verifier were
  updated for the 0.6.1 maintenance process and release record.

### Compatibility and security

- The 21 keywords, 25-name builtin whitelist, 31 builtin exception classes,
  exact-type method allowlists, three approved stdlib leaves, execution
  limits, and security boundaries are unchanged from 0.6.0.
- No filesystem, network, subprocess, environment, dynamic-import, host
  reflection, or `eval`/`exec` capability was added; `requirements.txt`
  remains comment-only with no third-party dependency.
- All **525** tests are retained with zero failures, errors, or skips; no test
  was removed, skipped, or weakened. Example and CLI verification remain at
  **20** checked files and **19** standalone runnable examples through both CLI
  entries with byte-identical stdout.

### Verification

- Local verification host: Windows 11, CPython 3.14.2.
- The exact 0.6.1 release commit passed all nine CI jobs: Ubuntu, Windows, and
  macOS with Python 3.12, 3.13, and 3.14.
- The deterministic source archive `AkuuPy-0.6.1.tar.gz` is built from the
  tagged commit, verified by `tools/verify_release.py` in a clean extraction,
  and attached to the `v0.6.1` GitHub Release with its SHA-256 checksum in the
  release notes. The release report records the CI run URL and archive hash.

## [0.6.0] - 2026-12-30

AkuuPy 0.6.0 ("Language Conformance") was released on 2026-12-30 as a
backward-compatible language and library refinement of 0.5.0. The verified
source archive `AkuuPy-0.6.0.tar.gz` is attached to the `v0.6.0` GitHub
Release. AkuuPy 0.6.0 is distributed under the MIT License (Copyright (c) 2026
Akuu Developer). It preserves the translator → allowlist validator/scope
analyzer → custom tree-walk interpreter pipeline, the 21 keywords, 25-name
builtin whitelist, six exact-type method allowlists, 31 built-in exception
classes, read-only stdlib namespaces, module-root confinement, CLI commands and
flags, execution limits, and security boundary. It adds **no filesystem or
network capability** and **no third-party runtime dependency**.

### Added

- **E1 — Exception causes and semantic conformance:**
  - `tuur_qalad NewError(...) from cause` now stores and renders cause chains.
    A cause may be an exception class (instantiated with no arguments), an
    exception instance, or `None` (`from None` clears the cause); any other
    value raises catchable `TypeError`. Uncaught `AkuuRuntimeError.format()`
    appends recursive `Khaladka asalka ah (direct cause):` blocks;
    `Diagnostic.to_dict()` includes `"cause"` only when a cause exists.
    Rendered/attached chains are capped at 31 links with cycle protection.
  - Bare `tuur_qalad` inside `ugu_dambayn` now re-raises the pending exception
    (including for pending `return`/`break`/`continue`), matching Python;
    with no active exception it raises catchable `RuntimeError`. Uncatchable
    boundary errors and static errors are never swallowed or replaced by
    `finally`.
  - Multi-line lambda and comprehension errors refine frame/column to the
    actual failing sub-expression while loop traceback-line behavior is
    preserved. CLI cause rendering remains controlled and never prints a host
    Python traceback.
- **E2 — Safe comprehensions:** list, set, and dict comprehensions with
  multiple `for` clauses, `if` filters, unpacking targets, nested
  comprehensions, and Python-like lexical scope. Loop variables do not leak;
  the first iterable is evaluated in the enclosing scope; class-body scoping
  matches Python (`NameError` for class-local names inside the comprehension
  body). Every AST node is validated, each iteration/filter charges steps,
  `max_sequence_length` bounds result containers, recursion/step limits apply,
  failures are atomic, and generator expressions and walrus filters remain
  rejected statically.
- **E3 — Lambda expressions:** Python-compatible `lambda` with positional-only,
  default, `*args`, keyword-only, and `**kwargs` parameters. Lambdas are
  interpreter-owned `LambdaFunction` values using the existing argument
  binder, closure environment, frame/recursion/step accounting, and callable
  validation. They work as `key=` callbacks and class/method attributes,
  support late binding and recursion, and never expose or call raw host
  functions. The 21-keyword registry is unchanged; decorators, annotations,
  async lambdas, walrus, `yield`, and generator expressions remain rejected.
- **E4 — `stdlib.xisaab` additions (nine functions; 31 exports total):**
  `isclose(a, b, *, rel_tol=1e-09, abs_tol=0.0)`, `trunc(x)`, `gcd(a, b)`,
  `lcm(a, b)`, `hypot(x, y)`, `factorial(n)`, `comb(n, k)`, `perm(n, k)`, and
  `fsum(values)`. Exact `int`/`float` validation rejects `bool`; errors are
  controlled and sanitized (`TypeError`/`ValueError`/`OverflowError`);
  integer-size limits are checked on inputs, pre-estimated results, and actual
  results; `factorial`/`comb`/`perm` charge estimated bit cost to `max_steps`
  and reject oversized work before calling host functions; `fsum` iterates
  controlled values with element type checks, step charging, and
  `max_sequence_length`. Existing 22 exports are backward compatible and
  `stdlib.waqti`/`stdlib.json` are unchanged.
- **E5 — Engineering and release quality:** `.github/workflows/ci.yml` CI
  matrix (Python 3.12/3.13/3.14 on Ubuntu, Windows, and macOS; full tests,
  examples, archive build/verification, benchmark smoke);
  `tools/benchmarks.py` (stdlib-only workloads compatible with 0.5.0);
  `tools/verify_examples.py` (all examples checked, standalone examples run
  through both CLI entries with identical stdout);
  `tools/build_release.py` (deterministic archive from tracked files);
  `tools/verify_release.py` (structure, tracked parity, clean extraction, full
  tests, examples, CLI/version checks, SHA-256); and
  `docs/RELEASE_CHECKLIST.md`.
- **Examples:** `examples/comprehensions.ak`, `examples/lambdas.ak`,
  `examples/error_causes.ak`; `examples/stdlib/math.ak` extended with the nine
  new math functions.
- **Tests:** `tests/test_v06_features.py` adds **54 test methods** covering
  E1–E4, local module integration of the new syntax/cause frames,
  version/registry contracts, and quality-gate assets. The complete
  suite is **525 tests** (15 translator, 56 interpreter, 43 CLI, 99 0.2.0,
  96 0.3.0, 50 0.4.0, 112 0.5.0, 54 0.6.0), all passing locally with zero
  failures/errors/skips on Windows 11 CPython 3.14.2.
- **Documentation:** README updated with 0.6.0 release notes, language
  reference (lambdas/comprehensions/causes), all nine math APIs and resource
  rules, examples, architecture, security/limitations, quality tools, tests,
  and project layout. `SECURITY.md`, `CONTRIBUTING.md`,
  `docs/RELEASE_CHECKLIST.md`, and
  `docs/roadmap/AkuuPy-0.6.0-PLAN.md` updated for 0.6.0. `requirements.txt`
  remains comment-only (no new dependency).

### Changed

- `AKUUPY_VERSION`, `akuupy.__version__`, `python main.py --version`, and
  `python -m akuupy --version` report `0.6.0`; unsupported-feature hints
  reference `AkuuPy 0.6.0` and `Language supported in 0.6`.
- Obsolete version assertions and exact stdlib export-set assertions were
  updated for 0.6.0. Four 0.2.0 test cases that explicitly expected `lambda`
  and comprehensions to be rejected were updated to assert the now-supported
  controlled behavior; generator expressions remain a rejected-feature test.
  No security test was weakened, and no test was deleted or skipped.
- Internal exception signal/instance metadata now carries optional
  interpreter-owned frames and explicit cause links; these are not exposed as
  public `.ak` attributes and dunder/private access remains blocked.

### Security

- No filesystem, network, subprocess, environment, dynamic import, or host
  reflection capability was added. `stdlib.fayl`, `stdlib.http`,
  `json.read`/`json.write`, `FilePolicy`, and filesystem/network/policy/clock
  CLI flags remain absent in every form; unknown/deferred `stdlib.*` imports
  still raise catchable `ModuleNotFoundError` and never fall back to local
  files.
- New language features are interpreter-owned values validated by the same
  AST allowlist/scope checks and bounded by the same step, recursion, sequence,
  and integer limits. Lambda/comprehension callables cannot escape as host
  objects; private/dunder attribute access and unsupported forms remain
  rejected statically.
- New `xisaab` adapters catch and sanitize host exceptions; no new function
  raises `SecurityError`; `ExecutionLimitError` remains uncatchable. Large
  combinatorics are rejected by bit/step pre-checks before host CPU/allocation.
- Explicitly deferred remains deferred: generators/`yield`, async/await,
  `with`, decorators, metaclasses, descriptors, broad dunder dispatch, dynamic
  imports, host reflection, `eval`/`exec`, timezone databases, statistics
  helpers, and PyPI packaging.

### Verification

- Local release host: Windows 11, CPython 3.14.2. Full test suite: 525 passed,
  0 failed, 0 errors, 0 skipped. Examples: 20 files checked; 19 standalone
  runnable examples executed through both CLI entries with byte-identical
  stdout.
- CI matrix is defined for Python 3.12/3.13/3.14 on Ubuntu, Windows, and
  macOS. Only platforms with completed actual CI runs are claimed as verified;
  0.6.0 local verification was performed on Windows/CPython 3.14.2.
- Benchmarks (`tools/benchmarks.py --repeats 5`) compare 0.6.0 against an
  extracted `v0.5.0` tree; measured results are recorded in
  `docs/roadmap/AkuuPy-0.6.0-PLAN.md` and the release report. Shared-host
  timings are noisy and shared workloads show no intentional semantic change.

## [0.5.0] - 2026-12-30

AkuuPy 0.5.0 ("Standard Library") was released on 2026-12-30 as a
backward-compatible standard-library expansion of 0.4.0 implemented under
Revision 4 of the 0.5.0 plan. The verified source archive
`AkuuPy-0.5.0.tar.gz` is attached to the `v0.5.0` GitHub Release. AkuuPy 0.5.0
is distributed under the MIT License. It preserves the 21 keywords, 25-name builtin whitelist,
six exact-type method allowlists, 31 built-in exception classes, AST
restrictions, execution limits, developer tools, local `.ak` modules, and
interpreter security boundary. It adds **no filesystem or network capability**.

### Added

- **Exactly three standard-library leaves** under the reserved virtual
  `stdlib` namespace, exposed as read-only `AkuuModule` objects containing
  controlled `BuiltinFunction` wrappers and scalar constants:
  - `stdlib.xisaab` (22 exports): `PI`, `E`, `TAU`, `sqrt`, `floor`, `ceil`,
    `log`, `log10`, `log2`, `exp`, `sin`, `cos`, `tan`, `asin`, `acos`,
    `atan`, `atan2`, `degrees`, `radians`, `isfinite`, `isnan`, `isinf`.
    Exact `int`/`float` arguments only (`bool` rejected); uniform binary64
    conversion except direct `int` handling for `floor`/`ceil` and predicates;
    `floor`/`ceil` results checked against `max_integer_bits`; controlled
    `TypeError`/`ValueError`/`OverflowError` messages.
  - `stdlib.waqti` (5 exports): `now`, `now_utc`, `format`, `add`, `diff` over
    strict ISO-8601 strings at second precision. Date-only/naive inputs are UTC;
    `now()` reads the trusted clock once and converts the same instant to host
    local time; `now_utc()` returns the same instant in UTC; microseconds are
    truncated. Format tokens are `YYYY`, `MM`, `DD`, `HH`, `mm`, `SS`, and
    `OFFSET`, with backslash literal escaping. `add(value, *, days=0, hours=0,
    minutes=0, seconds=0)` preserves the stated offset and checks years
    `0001..9999`; `diff(a, b)` returns exact seconds `b - a`. ISO input and
    format patterns are capped at 64 and 256 code points (`ExecutionLimitError`
    otherwise).
  - `stdlib.json` (2 exports): strict pure in-memory `parse(text)` and bounded
    incremental `stringify(value, *, indent=None)`. There is no `read`,
    `write`, `load`, `loads`, `dump`, or `dumps`.
- **Host-side policy API:** frozen `JsonPolicy(max_chars=1_000_000,
  max_depth=64, max_nodes=100_000, max_string_length=1_000_000,
  max_integer_digits=4_300)` and `StdlibPolicy(json=JsonPolicy(), clock=None)`,
  exported from `akuupy`. `JsonPolicy` validates exact non-bool positive `int`
  fields, `max_depth` in `1..128`, and `max_integer_digits` in `1..4_300`
  (`ValueError` otherwise). `StdlibPolicy` requires a `JsonPolicy` and an
  optional callable clock (`TypeError` otherwise). `Interpreter(...)`, `run(...)`,
  and `run_file(...)` accept an optional `stdlib_policy=None` keyword;
  `Interpreter.stdlib_policy` is read-only and preserved across runs while
  per-run stdlib namespaces are rebuilt. There is no `FilePolicy`.
- **Strict JSON parsing:** exact `str` input; `max_chars` is checked before
  scanning; an authoritative iterative strict-grammar pre-scan runs before
  `json.loads` and enforces `max_depth`, `max_nodes` (values plus object keys),
  `limits.max_sequence_length` containers, decoded string/key length
  `min(max_string_length, limits.max_sequence_length)` (simple escapes and
  surrogate pairs counted per decoded code point), and `max_integer_digits`.
  `NaN`/`Infinity`/trailing data/malformed grammar are rejected by the pre-scan.
  Duplicate keys (including escape-equivalent keys) and non-finite float
  overflow raise `ValueError` during the bounded host parse. Integers are
  parsed in chunks independent of `sys.int_max_str_digits` and checked against
  `max_integer_bits` after bounded conversion. Post-parse validation is
  defense-in-depth only; it does not claim to prevent allocations already made
  by `json.loads`.
- **Bounded JSON serialization:** accepts exact `None`, `bool`, `int`, finite
  `float`, `str`, `list`, `tuple`, and `dict` with exact `str` keys;
  `indent` is `None` or an exact non-bool `int` in `0..16`. Validation before
  emission checks cycles, depth, nodes, strings/keys, containers, integer
  digits, and integer bits. Bounded incremental emission checks the remaining
  budget `min(max_chars, max_sequence_length)` before every append (strings and
  keys one input code point at a time, structural/indent text chunked, integer
  digits in fixed-size chunks), discards the partial buffer on overflow, and
  never returns a partial string. Output matches canonical
  `json.dumps(..., ensure_ascii=False, allow_nan=False, indent=indent)` for
  supported values without calling `json.dumps` on a complete value, user
  string, or key.
- **Standard-library examples:** `examples/stdlib/math.ak`,
  `examples/stdlib/time.ak`, and `examples/stdlib/json.ak` are deterministic,
  pure in-memory examples.
- **Tests:** `tests/test_v05_features.py` adds **112 tests** across policy,
  namespace, math, time, JSON parse/stringify, JSON security, CLI, and
  deferred-absence coverage. The complete suite is **471 tests** (359-test
  pre-0.5 baseline plus 112 new tests).
- **Documentation:** README documents the full 0.5.0 stdlib API, policy fields,
  resource boundaries, error contract, security guarantees/limitations, and
  deferred scope; `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`,
  `requirements.txt`, and the roadmap implementation status are updated.

### Changed

- `AKUUPY_VERSION`, `akuupy.__version__`, `python main.py --version`, and
  `python -m akuupy --version` report `0.5.0`; error hints reference AkuuPy
  0.5.0.
- Obsolete version/hint assertions in `tests/test_cli.py`,
  `tests/test_v02_features.py`, `tests/test_v03_features.py`, and
  `tests/test_v04_features.py` were updated to `0.5.0`. The
  `tests/test_v04_features.py` version test was renamed
  `test_version_is_0_5_0_everywhere`; the older `tests/test_v02_features.py`
  method name `test_version_is_0_4_0_everywhere` was kept for history while its
  assertions now check `0.5.0`. No existing test was deleted, skipped, or
  weakened.
- Local `.ak` module loading is unchanged for non-`stdlib` names, but the
  reserved `stdlib` prefix now resolves before local lookup and never falls
  back to local `stdlib.ak`/`stdlib/*` files.

### Security

- **No filesystem or network capability is added.** `stdlib.fayl`,
  `stdlib.http`, `json.read`/`json.write`, `FilePolicy`, `_paths.py`/`_io.py`,
  and filesystem/network/JSON-policy/clock CLI flags are deferred entirely and
  absent in every form. `soo_geli stdlib`, deferred `stdlib.fayl`/`stdlib.http`
  (including submodule spellings), and unknown `stdlib.*` names raise catchable
  `ModuleNotFoundError` when executed, never `SecurityError`, and never fall
  back to local files. Static `check` remains static-only and `check --json`
  keeps its exact schema.
- Stdlib namespaces are read-only; module attribute assignment/deletion raises
  uncatchable `UnsupportedFeatureError` (`AKU0003`, `attribute
  assignment/deletion`). No approved stdlib function raises `SecurityError`.
  Resource-limit violations raise uncatchable `ExecutionLimitError`. Catchable
  type/value/overflow/clock-contract failures use constructed sanitized
  messages with no raw host exception text.
- No new keywords, builtins, method allowlist entries, exception classes, AST
  nodes, dependencies, or CLI flags were added. `BUILTIN_NAMES` remains 25
  names, `_METHOD_ALLOWLIST` remains the same six built-in value types, and the
  31 exception classes are unchanged.
- AkuuPy remains explicitly **not an OS sandbox** and adds no filesystem
  sandbox claim. See `SECURITY.md` and the README security and limitations
  sections for the precise JSON parse/stringify and clock boundaries.

## [0.4.0] - 2026-12-27

AkuuPy 0.4.0 ("Developer Tools") is a backward-compatible developer-tooling
expansion of 0.3.0. It preserves the 21 keywords, 25-name builtin whitelist,
method allowlist, 31 built-in exception classes, execution limits, examples,
and interpreter security boundary. AkuuPy 0.4.0 is released under the MIT
License, and the `AkuuPy-0.4.0.tar.gz` source archive is attached to the
`v0.4.0` GitHub Release.

### Added

- **Error metadata and hints:** every `AkuuError` exposes stable `.code`,
  `.phase`, and `.hint` attributes plus `.to_diagnostic()`. Codes are `AKU0000`
  (base), `AKU0001` (`TranslationError`), `AKU0002` (`AkuuSyntaxError`),
  `AKU0003` (`UnsupportedFeatureError`), `AKU0004` (`SecurityError`),
  `AKU0005` (`ExecutionLimitError`), `AKU0100` (runtime errors, discriminated
  by `.python_type`), and `AKU0103` (file I/O diagnostics).
- **Human-readable hints and carets:** `AkuuError.format()` appends
  `Tilmaam (hint): ...` when a hint is present. Hints cover translation, common
  syntax errors, unsupported features, security restrictions, execution limits,
  and common runtime failures; custom exceptions get no generic runtime hint.
  Hints can be overridden or disabled with `hint=...`. Runtime frames record an
  original-source `.column`, and formatted tracebacks print carets when a
  column is available.
- **Structured diagnostics API:** frozen `Diagnostic` dataclass with
  JSON-serializable `.to_dict()`, plus `diagnostic_from_error`,
  `diagnostic_from_os_error`, and `DIAGNOSTIC_CODES`, all exported from
  `akuupy`. Diagnostic dictionaries carry `code`, `severity`, `phase`,
  `message`, `type`, `filename`, `line`, `column`, `source_line`, `hint`, and
  (for runtime errors with frames) `stack` entries with `function`, `filename`,
  `line`, `column`, and `source_line`.
- **Multi-file and JSON `check`:** `akuupy check FILE [FILE ...] [--json]`.
  Every file is checked even after a failure; any failure exits `1`. Human
  output prints `Waa sax: FILE` for each passing file and errors on stderr.
  `--json` writes one payload to stdout with `ok`, `files_checked`,
  `error_count`, `passed`, and `diagnostics`, including `AKU0103` diagnostics
  for unreadable/invalid UTF-8 files. `check` still never executes source or
  opens imported module files.
- **Execution tracing:** frozen `TraceEvent` dataclass with `.format()` and
  `.to_dict()`, plus an optional `trace_hook` parameter on `Interpreter(...)`,
  `run(...)`, and `run_file(...)`. Events cover `call`, `line`, `return`, and
  `exception` with original `.ak` filename/line/source line/column, function
  name, depth, and detail, including imported module frames. `run --trace`
  writes events to stderr while preserving program stdout and normal error
  reporting.
- **Tests and docs:** `tests/test_v04_features.py` adds 50 tests covering
  version/API exports, error metadata/hints, diagnostics, multi-file/JSON
  `check`, trace API, and `run --trace`; the complete suite is 359 tests.
  README documents the developer tools, JSON schema, diagnostic codes, and
  tracing behavior.
- **MIT License:** added the standard MIT License as `LICENSE`
  (Copyright (c) 2026 Akuu Developer), updated README/CONTRIBUTING licensing
  references, and included `LICENSE` in the source archive.

### Changed

- Version is now `0.4.0` in `akuupy/keywords.py` (`AKUUPY_VERSION`),
  `akuupy.__version__`, CLI `--version`, and the `requirements.txt` note.
- CLI description uses `AKUUPY_VERSION` instead of a hardcoded version.
- Older version assertions in `tests/test_cli.py`,
  `tests/test_v02_features.py`, and `tests/test_v03_features.py` were updated
  from `0.3.0` to `0.4.0`; the 0.2 version test was renamed to
  `test_version_is_0_4_0_everywhere`. No test was deleted or weakened.
- README release notes, quick start, CLI reference, error reference,
  architecture, tests, extending guidance, and project layout were updated for
  the developer tools and the 0.4.0 release.

### Security

- No new keywords, builtins, methods, host objects, reflection helpers, or
  `.ak`-visible capabilities were added. `BUILTIN_NAMES` remains 25 names,
  `_METHOD_ALLOWLIST` remains the same six built-in value types, and the 21
  keyword mappings are unchanged.
- Diagnostics and trace events contain only JSON primitives and frame metadata;
  they do not expose raw host objects. `trace_hook` is a host-only callback; it
  is not injected into the `.ak` namespace. The default no-hook path constructs
  no trace events.
- `SecurityError` and `ExecutionLimitError` remain uncatchable by `.ak`
  handlers, and all existing validation, module-root, size, recursion, and step
  limits are preserved.
- AkuuPy remains explicitly **not an OS sandbox**. See `SECURITY.md` and the
  README security and limitations sections.

## [0.3.0] - 2026-12-26

AkuuPy 0.3.0 is the first GitHub release candidate. It keeps the 0.2.0
token-aware translator, AST validator, custom evaluator, builtin whitelist,
method allowlist, and resource limits while adding classes, exceptions, and
local `.ak` modules.

### Added

- **Classes and objects:** `fasal` / `class`, `__init__` constructors, class and
  instance attributes, bound methods, method callbacks, and public attribute
  assignment, augmented assignment, and deletion on controlled user instances
  and classes.
- **Inheritance:** single and multiple inheritance with C3 linearization (MRO),
  method overriding, inherited constructors, zero-argument and explicit
  `super()`, and `super().__init__(...)`.
- **Exceptions:** `isku_day` / `try`, `haddii_qalad_dhaco` / `except`
  (including typed, tuple, bare, and `as` handlers), `haddii_kale` / `else`,
  `ugu_dambayn` / `finally`, `tuur_qalad` / `raise`, bare re-raise, `raise ...
  from ...` cause validation, 31 built-in exception classes per interpreter,
  custom exception classes, and AkuuPy stack traces with original `.ak` source
  locations.
- **Local `.ak` modules:** `soo_geli` / `import` with aliases, dotted
  package-like names, comma-separated imports, importer-relative then module-root
  resolution, canonical-path caching, circular-import diagnostics, failed-import
  eviction, and read-only module namespaces.
- **CLI and API:** `run --module-root DIR`, and `module_root=` on
  `Interpreter(...)`, `run(...)`, and `run_file(...)`.
- **Keywords:** six new keywords (`fasal`, `isku_day`, `haddii_qalad_dhaco`,
  `ugu_dambayn`, `tuur_qalad`, `soo_geli`) for 21 total. The original 15
  mappings are unchanged.
- **Examples:** `examples/classes.ak`, `examples/inheritance.ak`,
  `examples/exceptions.ak`, `examples/custom_errors.ak`,
  `examples/modules/main.ak`, and `examples/modules/xisaab.ak`.
- **Tests:** `tests/test_v03_features.py` with 96 tests covering keywords,
  classes, inheritance, exceptions, modules, security/limits, and
  CLI/compatibility. The complete suite is 309 tests.
- **Documentation:** expanded README covering release notes, classes,
  inheritance, exceptions, modules, CLI, error reference, architecture, security
  boundary, limitations, PyCharm setup, and the added release documents.

### Changed

- Version is now `0.3.0` in the package, CLI, and requirements note.
- Handler variables bound by `except ... as name` are cleared when the handler
  finishes, matching Python.
- Invalid attribute assignment/deletion targets raise uncatchable
  `UnsupportedFeatureError`; modules and built-in exception classes are
  read-only.
- A small number of obsolete 0.2-only assertions in the original test files
  were updated for 0.3 contracts (version, 21-keyword registry, examples, and
  imports that are now supported). No original test was deleted or removed from
  the suite.

### Security

- Local imports are confined to an approved module root with identifier
  validation, `Path.resolve()` containment checks, `.ak`-only candidates, and
  no Python import machinery or host modules.
- Private/dunder attribute access remains blocked except the exact controlled
  `super().__init__` form. `BUILTIN_NAMES` remains at 25 names and
  `_METHOD_ALLOWLIST` remains limited to `str`, `list`, `tuple`, `dict`, `set`,
  and `frozenset`.
- Runtime failures, including failures raised while formatting user-controlled
  exception messages, are converted to AkuuPy errors rather than leaking raw
  host exceptions such as `RecursionError`.
- Built-in exception classes are read-only, so class-attribute changes cannot
  leak between runs on a reused interpreter.
- No runtime `eval`, `exec`, or `compile` on user code; `ast.parse` is used only
  to build syntax trees.
- AkuuPy remains explicitly **not an OS sandbox**. See `SECURITY.md` and the
  README security and limitations sections.

## [0.2.0]

### Added

- Lists, including `list.sort` with `key` and `reverse`, mutating list methods,
  slicing, tuple/list unpacking, and growth guards.
- Dictionaries with `get`, `update`, `setdefault`, `pop`, `popitem`, `del`,
  views, merge operators, nested dictionaries, and size limits.
- Tuples and expanded string operations.
- Function features including defaults, positional-only and keyword-only
  parameters, `*args`, `**kwargs`, recursion, closures, `global`, and
  `nonlocal`.
- Stable Somali error headers for the main runtime error categories.
- Atomicity and size guards for the newly added mutating operations.
- 107 additional tests (213 cumulative) and five 0.2.0 examples.

### Changed

- Version moved to `0.2.0`; the 0.1.0 translator, evaluator, builtin whitelist,
  method allowlist, and resource limits were preserved.

## [0.1.0]

### Added

- Initial AkuuPy implementation: token-aware Somali/English keyword translator,
  AST allowlist validation, custom AST-walking interpreter, and Somali error
  messages.
- 15 keywords, 25 whitelisted builtins, an exact-type method allowlist for six
  built-in collection/string types, configurable resource limits, and the
  `run`, `translate`, `check`, and `keywords` CLI commands.
- Initial examples and 106 tests.
