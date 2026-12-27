# Changelog

All notable changes to AkuuPy are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and release numbers use
[Semantic Versioning](https://semver.org/). Earlier release dates were not
recorded in this repository; dates are recorded for the 0.3.0 and 0.4.0
releases.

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
