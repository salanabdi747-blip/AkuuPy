# AkuuPy 0.5.0 — Standard Library: Audit, Implementation Plan & Approved Scope Alignment

**Status:** **RELEASED_0_5_0** on 2026-12-30 from the approved Revision 4 scope (implementation and pre-release verification completed 2026-12-28; release-stage verification and archive checksum are published in the `v0.5.0` GitHub Release)

**Revision:** 4 — Phase 2C JSON resource-boundary clarification (2026-12-27); implementation status updated 2026-12-28; release record added 2026-12-30 without changing approved scope or decisions

**Audience:** AkuuPy project lead / owner

**Project Lead release record:** The Project Lead authorized final completion and release of AkuuPy 0.5.0 on 2026-12-30. The Option A decision (defer filesystem capabilities) and Revision 4 JSON resource-boundary decision are unchanged.

> **Release status (2026-12-30):** AkuuPy 0.5.0 was released from the approved Revision 4 scope and committed under tag `v0.5.0`; the verified `AkuuPy-0.5.0.tar.gz` source archive is attached to the GitHub Release. The 2026-12-28 implementation verification record in Section 1.1.1 is preserved as the pre-release verification record. No filesystem or network capability was added, and PyPI publication remains out of scope.
>
> **Historical implementation status (2026-12-28):** At that pre-release checkpoint, implementation was complete in the then-uncommitted working tree for Project Lead review. This document retains that historical Revision 4 planning and verification record; the release record above supersedes its pre-release repository state.
>
> **Revision 4 scope (approved; unchanged):** Keeps the Project Lead's approved **Option A: Defer filesystem capabilities**. AkuuPy 0.5.0 ships only `stdlib.xisaab`, `stdlib.waqti`, and pure in-memory `stdlib.json`. `stdlib.fayl`, `json.read`, `json.write`, every filesystem-dependent JSON operation, `FilePolicy`, and standard-library file-permission CLI flags remain removed from 0.5.0 scope and are not available in any partial or experimental form. `stdlib.http` and all networking remain deferred. Phase 2C adds no capability and selects an authoritative iterative structural pre-scan before `json.loads` for JSON parse resource limits, while `json.stringify` uses bounded incremental escaping/emission. Revision 4 itself did not authorize implementation; subsequent Project Lead authorization allowed implementation, which is now complete in the working tree (Section 1.1.1).

---

## Executive summary and approved product scope

- **Approved 0.5.0 modules (three only):**
  1. `stdlib.xisaab` — mathematical functions and constants.
  2. `stdlib.waqti` — date/time functionality over ISO-8601 strings with an optional trusted clock.
  3. `stdlib.json` — strict, bounded, **pure in-memory** JSON parsing and serialization.
- **Explicitly deferred from 0.5.0:**
  - `stdlib.fayl` — entirely deferred; no partial implementation.
  - JSON file helpers — `json.read`, `json.write`, and every filesystem-dependent JSON operation.
  - File capability policies (`FilePolicy`) and the CLI file-permission flags proposed solely for standard-library filesystem access (`--file-root`, `--allow-file`).
  - `stdlib.http` and all networking capabilities.
- **Unavailable imports:** `soo_geli stdlib.fayl` and `soo_geli stdlib.http` (with aliases and submodule spellings) raise catchable `ModuleNotFoundError`; they never raise `SecurityError` and never fall back to local files. `stdlib.json` exports only `parse` and `stringify`; it has no `read` or `write` helper.
- **Preserved contracts:** 21 keywords, 25 builtins, six exact-type method allowlists, 31 exception classes, AST restrictions, local `.ak` import behavior, and existing `AkuuModule` read-only behavior (attribute assignment/deletion raises the existing uncatchable `UnsupportedFeatureError`). No new keywords, builtins, AST nodes, method allowlist entries, exception classes, or third-party dependencies.
- **Security posture:** 0.5.0 adds **no filesystem capability and no network capability** and provides no filesystem sandbox. Deferring `stdlib.fayl` is a deliberate security decision recorded in Section 5.4.
- **JSON resource boundary:** `json.parse` performs an authoritative iterative structural pre-scan before `json.loads`, enforcing depth, value/key node counts, container lengths, decoded string/key lengths (escape and Unicode-surrogate aware), and integer decimal digits. Only syntactically valid input within those caps reaches the host parser. Post-parse validation remains defense-in-depth only and is never claimed to prevent allocations already performed. `json.stringify` validates before emission and writes escaped output incrementally into a bounded buffer, checking the remaining output budget before every append; it creates no full `json.dumps` value/string or unbounded escaped intermediate (Section 6.3).
- **Baseline (historical):** previously verified at AkuuPy 0.4.0 (`21814e53f7533b7c396a90352b9700381ca16e42`) with 359/359 tests, 14 static example checks, 13 runnable examples, and preserved `v0.4.0`/`v0.3.0` history. These baseline checks were **not** re-run during Phase 2A, Phase 2B, or Phase 2C. Fresh implementation verification on 2026-12-28 is recorded in Section 1.1.1: all 471 tests pass (359 retained baseline tests plus 112 new tests), 17/17 examples pass static `check`, and 16/16 runnable examples run through both entry points.
- **Status:** **Released 2026-12-30** as AkuuPy 0.5.0 under tag `v0.5.0`, with the verified `AkuuPy-0.5.0.tar.gz` source archive attached to the GitHub Release. Revision 4 approved scope and decisions are unchanged. The pre-release verification record from 2026-12-28 is preserved below.

---

## 1. Audit basis and repository state

### 1.1 Verified baseline (historical Phase 1 snapshot)

| Item | Verified value |
| --- | --- |
| Repository | `https://github.com/salanabdi747-blip/AkuuPy` |
| Local project | `C:\Users\user\Documents\Default Project\AkuuPy` |
| Branch (Phase 1 snapshot) | `main...origin/main`; at that time the only working-tree change was the untracked `docs/` tree containing this plan. The 2026-12-28 implementation snapshot is described in Section 1.1.1; the release state is recorded at the top of this document. |
| `HEAD` / `origin/main` | `21814e53f7533b7c396a90352b9700381ca16e42` (`Merge AkuuPy 0.4.0 — Developer Tools (MIT License)`) |
| Tags present | `v0.3.0`, `v0.4.0` |
| `v0.4.0^{}` | `21814e53f7533b7c396a90352b9700381ca16e42` |
| Baseline `AKUUPY_VERSION` / CLI version (historical) | `0.4.0` (`akuupy 0.4.0`) |
| Test baseline (historical: previously verified during the Phase 1 audit and not re-run in Phase 2A/2B/2C) | `Ran 359 tests in 56.141s` — `OK` |
| Examples — static check (previously verified in Phase 1; not re-run in Phase 2A/2B/2C) | `14/14` `.ak` examples pass `python main.py check` |
| Examples — runnable (previously verified in Phase 1; not re-run in Phase 2A/2B/2C) | `13/13` runnable examples exit `0` (all except helper `examples/modules/xisaab.ak`; `hello.ak` supplied with input `Ayaan`) |
| Existing `docs/` directory | Did not exist before this plan; this file creates `docs/roadmap/` |
| License | MIT License, Copyright (c) 2026 Akuu Developer |
| Runtime/OS used for Phase 2A platform checks (historical; filesystem scope now deferred) | Windows (`win32`), CPython 3.14.2; `requirements.txt` documents Python 3.12+ as the support floor. Phase 2B/2C performed read-only inspection only; no platform probes or cross-OS claims are made. |

### 1.1.1 Implementation verification (2026-12-28, uncommitted working tree)

This table distinguishes fresh implementation verification on Windows (`win32`), CPython 3.14.2 from the historical Phase 1 baseline above.

| Item | Fresh result |
| --- | --- |
| Repository state | `HEAD` remains `21814e53f7533b7c396a90352b9700381ca16e42`; `v0.4.0^{}` remains `21814e53f7533b7c396a90352b9700381ca16e42`; only tags `v0.3.0` and `v0.4.0` exist. Implementation, tests, examples, and documentation are uncommitted working-tree changes. No commit, push, tag, publication, or 0.5.0 archive build was performed. |
| Version | `AKUUPY_VERSION` and `akuupy.__version__` are `0.5.0`; `python main.py --version` and `python -m akuupy --version` each print `akuupy 0.5.0`. |
| Fresh full test suite | `python -m unittest discover -s tests -t . -v`: `Ran 471 tests in 108.413s`, `OK` — Passed 471, Failed 0, Errors 0, Skipped 0 (359 retained baseline tests plus 112 new `tests/test_v05_features.py` tests). |
| Fresh example static checks | `17/17` bundled `.ak` files pass `check` through both `python main.py check` and `python -m akuupy check` (34 invocations, all exit 0 with expected `Waa sax: FILE` output and empty stderr). |
| Fresh runnable examples | `16/16` runnable programs (all except helper `examples/modules/xisaab.ak`) exit 0 through both `python main.py run` and `python -m akuupy run` (32 invocations), with identical stdout across entry points and empty stderr. `examples/hello.ak` was supplied stdin `Ayaan`; `examples/modules/main.ak` imports local `examples/modules/xisaab.ak` unchanged; the three `examples/stdlib/*.ak` outputs are deterministic. |
| Compile check | `python -m compileall -q akuupy tests main.py` exits 0. |
| Packaging/source checks | No `pyproject.toml`, `setup.py`, setup config, manifest, tox, or Makefile/build backend exists. `requirements.txt` is comment-only and `python -m pip install --dry-run -r requirements.txt` exits 0 with no packages installed. Existing source archives `dist/AkuuPy-0.3.0.tar.gz` (SHA-256 `01f7c524654d06b7f802b540a0d77b8893a7131b27a704a4253457c8361fb66a`) and `dist/AkuuPy-0.4.0.tar.gz` (SHA-256 `5be1dfe8ad566a249de33148e856268d62589fa9736484b4c98c977584a775af`) remain; no `AkuuPy-0.5.0.tar.gz` was built or published because archive creation and release are separate owner-approved steps. |
| Final Revision 4 safety audit | Confirmed: JSON `max_chars` check before scanning; authoritative iterative pre-scan before `json.loads` enforcing depth, value/key nodes, container and effective string/key bounds, integer digits, and strict grammar; post-parse validation retained only as defense-in-depth; `json.stringify` validates before emission and checks the output budget before every bounded incremental append with partial-buffer discard; integer parse/format is chunked independent of `sys.int_max_str_digits`; all `JsonPolicy` limits and deferred-absence/error/read-only contracts tested; sanitized adapter messages; no approved stdlib function raises `SecurityError`; unknown/deferred imports raise catchable `ModuleNotFoundError`; module mutation raises uncatchable `UnsupportedFeatureError`; no filesystem or network capability was added. |
| Historical baseline distinction | The Phase 1 baseline (`359` tests, `14` static checks, `13` runnable examples at `0.4.0`) remains historical and separately reported above. Fresh results cover the retained baseline tests plus the 112 new tests, and 17 examples (16 runnable plus the helper). |

### 1.2 Documentation conventions observed

- There was no `docs/` tree, `roadmap/` directory, or prior planning-document convention in the repository.
- Project documentation is currently kept in the root files: `README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, plus `LICENSE`.
- `README.md` is the primary user and architecture reference (2,460 lines at baseline): release notes, language reference, CLI, developer tools, examples, architecture, security model, tests, extending guidance, and project layout.
- `CHANGELOG.md` follows Keep a Changelog and records 0.3.0 and 0.4.0 dates and changes.
- Therefore this plan is placed at the requested path `docs/roadmap/AkuuPy-0.5.0-PLAN.md`, while the recommendation for implementation documentation is to keep the established **README-first** convention and add examples under `examples/stdlib/` rather than creating a competing docs tree.

### 1.3 Revision history and Phase 2C alignment

| Revision | Phase | Summary |
| --- | --- | --- |
| 1 | Phase 1 | Initial read-only audit and implementation plan; baseline verified at 0.4.0 (359 tests, 14 checked examples, 13 runnable examples); proposed four modules plus deferred networking. |
| 2 | Phase 2A | Focused technical corrections: filesystem best-effort security analysis, canonical error contract, date/time contract, math verification, JSON strictness; proposed `stdlib.fayl` only as opt-in cooperative/best-effort; status pending approval. |
| 3 | Phase 2B | Project Lead approved **Option A: Defer filesystem capabilities**. Scope reduced to `stdlib.xisaab`, `stdlib.waqti`, and pure `stdlib.json`; `stdlib.fayl`, JSON file helpers, `FilePolicy`, and file CLI flags removed from 0.5.0; security decision record retained; all sections aligned. |
| 4 | Phase 2C | Project Lead identified that depth-only pre-scan plus post-parse node/string/container checks still allowed `json.loads` to allocate first. Revision 4 selects **Option A**: an authoritative iterative structural pre-scan before host parsing, and confirms bounded incremental stringify escaping/emission. Post-parse checks are reclassified as defense-in-depth only. Approved Option A module/filesystem scope is unchanged; status pending final approval. |

**Changes applied in Revision 3 (retained):**

1. **Approved scope applied:** only `stdlib.xisaab`, `stdlib.waqti`, and pure in-memory `stdlib.json` are in 0.5.0. The prior four-module plus file-policy proposal is withdrawn.
2. **Filesystem removed:** `stdlib.fayl`, `json.read`, `json.write`, filesystem-dependent JSON operations, `FilePolicy`, shared `_paths.py`/`_io.py`, and CLI `--file-root`/`--allow-file` flags are removed from architecture, APIs, error contract, CLI, phases, tests, examples, docs, estimates, and acceptance criteria. No partial filesystem feature remains.
3. **Pure JSON contract preserved:** strict parsing, bounded serialization, duplicate-key and non-finite rejection, integer digit/bit limits independent of `sys.int_max_str_digits`, iterative validation, cycle detection, output-size enforcement, and exact type/indent validation remain, with all file helpers removed. Revision 4 below corrects the parse-side enforcement stages and stringify emission method.
4. **Security decision record retained (Section 5.4):** records why `stdlib.fayl` was deferred, why portable Python path checks cannot guarantee race-free confinement, why the Project Lead chose the safer in-memory-only scope, and what conditions must be met before filesystem support can be reconsidered.
5. **Plan-wide consistency:** approved module count, error tables, deferred imports, tests, phases, estimates, examples, risks, approval history, and final status agree. `stdlib.fayl` and `stdlib.http` are consistently documented as unavailable (catchable `ModuleNotFoundError`).

**Changes applied in Revision 4 (Phase 2C):**

1. **JSON parse allocation boundary fixed (Option A selected; Option B evaluated):** before `json.loads`, an authoritative iterative structural pre-scan validates strict JSON grammar and enforces depth, value/key node counts, container lengths, decoded string/key lengths (escape- and Unicode-surrogate-aware), and integer decimal digits. A limit violation raises `ExecutionLimitError` before the host parser runs. Post-parse validation remains defense-in-depth and is no longer claimed to prevent allocations already performed by `json.loads` (Section 6.3).
2. **Bounded stringify confirmed:** `json.stringify` performs a validation pass (cycle/depth/nodes/string/key/container limits) and then emits incrementally into a bounded buffer. String escaping, structural/indent whitespace, and integer decimal formatting emit bounded pieces and check the remaining output budget before every append; no complete `json.dumps` value/string or unbounded escaped intermediate is created (Section 6.3).
3. **Policy, error, test, acceptance, risk, and estimate alignment:** JsonPolicy validation, Section 4.4 error/resource contract, Section 8 test requirements, Section 10 acceptance criteria, Section 11 risk table, and Phase 4 estimate/Section 9 total are updated (Phase 4 now 4–5 engineer-days; total 10–13).
4. **Approved Option A scope unchanged:** only `stdlib.xisaab`, `stdlib.waqti`, and pure in-memory `stdlib.json`; all filesystem and networking functionality remains deferred; no filesystem-sandbox claim.
5. **Status (Phase 2C historical):** planning only; implementation was not authorized during Phase 2C. Subsequent Project Lead authorization allowed implementation, which is now complete in the uncommitted working tree (Section 1.1.1).

---

## 2. Current architecture assessment (confirmed existing 0.4.0 behavior)

### 2.1 Execution pipeline

AkuuPy 0.4.0 is a token-aware translator plus a custom AST-walking interpreter, not a Python wrapper:

```
.ak source (UTF-8)
  -> akuupy/translator.py       exact NAME-token keyword replacement
  -> Python ast.parse(...)      parse only; never executed by Python
  -> akuupy/_analysis.py        AST allowlist validation + SourceMap + lexical scopes
  -> akuupy/interpreter.py      custom tree-walk evaluator
  -> akuupy/_builtins.py        whitelisted BuiltinFunction / BoundMethod calls
  -> akuupy/_runtime.py         controlled values, limits, exact-type allowlists
```

Evidence:

- `akuupy/translator.py:1-13` and `:73-125` — tokenize and splice only exact keyword `NAME` tokens; strings, comments, layout, line endings, and identifiers are preserved; keyword tokens after `.` are attributes and are not translated.
- `akuupy/_analysis.py:140-193` — explicit AST node allowlist. No comprehensions, `with`, `lambda`, `async`, `yield`, `match`, decorators, annotations, `from` imports, or dynamic execution nodes.
- `akuupy/_analysis.py:272-292` — private/dunder attribute access rejected statically, with only the controlled `super().__init__` exception.
- `akuupy/_analysis.py:324-339` — imports are static identifier/dotted-identifier names; `from ... import ...` is unsupported.
- `akuupy/interpreter.py:230-323` — `Interpreter.execute` translates, parses, validates, analyzes scopes, resets run state, and evaluates statements itself.
- `akuupy/interpreter.py:342-359` — `Interpreter.check` performs translation/validation/scope analysis without executing and without loading imports.

### 2.2 Language surface (confirmed)

- **Keywords:** 21 mappings in `akuupy/keywords.py:16,29-62`. No new keywords are needed for this plan.
- **Builtin function whitelist:** exactly 25 names in `akuupy/_builtins.py:350-378` (`print`, `input`, `len`, `range`, `int`, `float`, `str`, `bool`, `list`, `tuple`, `dict`, `set`, `abs`, `round`, `chr`, `ord`, `any`, `all`, `sum`, `min`, `max`, `sorted`, `reversed`, `enumerate`, `zip`). `super` is added separately via `make_extra_builtins`.
- **Built-in exception classes:** 31 interpreter-owned classes in `akuupy/_builtins.py:405-453`, including `OSError`, `FileNotFoundError`, `PermissionError`, `UnicodeDecodeError`, `ValueError`, `TypeError`, `OverflowError`, `SecurityError`, and `ExecutionLimitError`.
- **Method allowlist:** exact-type allowlists for `str`, `list`, `tuple`, `dict`, `set`, and `frozenset` only (`akuupy/_runtime.py:314-464`). `method_allowed` refuses any name starting with `_`.
- **No host capabilities currently exposed to `.ak`:** no `open`, data-filesystem API, clock/date API, math module, JSON API, network API, environment access, subprocess, reflection, or Python import machinery. See README “Security model and execution boundary” (`README.md:1981+`), especially item 6 (`:2038-2050`).
- **Modules currently importable are only local `.ak` files:** loader in `akuupy/interpreter.py:1754-1974`; no host modules, no Python `importlib`/`__import__`. The host interpreter reads `.ak` source/import files for code loading only; this is not a language data-file API.
- **Call dispatch:** `Interpreter._invoke` (`akuupy/interpreter.py:584-608`) accepts only `UserFunction`, `BuiltinFunction`, `BoundMethod`, `BoundUserMethod`, `BoundExceptionInit`, and `AkuuClass` wrappers.

### 2.3 Runtime security and resource limits (confirmed)

- `ExecutionLimits` (`akuupy/_runtime.py:21-49`) has five finite defaults: `max_steps=1_000_000`, `max_recursion_depth=100`, `max_sequence_length=1_000_000`, `max_integer_bits=1_000_000`, `max_power_exponent=10_000`.
- Limits are enforced throughout the evaluator and builtins, including sequences, attributes, class bodies, dict/set mutations, sorting keys, and module frames.
- `SecurityError` and `ExecutionLimitError` are intentionally **not catchable** by `.ak` handlers (`akuupy/interpreter.py:1667-1684`). Existing module attribute assignment/deletion uses the uncatchable `UnsupportedFeatureError` (`AKU0003`).
- Runtime operations are not a hardened OS sandbox. Known limits include no wall-clock timeout/preemption, unlimited output, possible transient allocations inside host calls, and host filesystem races in source loading (`README.md:2056-2238`).

### 2.4 CLI (confirmed)

`akuupy/cli.py:41-161` defines:

- `run FILE` with `--module-root`, five `--max-*` flags, `--show-translation`, `--trace`.
- `translate FILE`.
- `check FILE [FILE ...] [--json]` — static only; never executes and never loads imports.
- `keywords`.
- Global `--version`.

There are currently **no** file-access, JSON, clock, or network CLI options. This plan adds none.

### 2.5 Diagnostics and tracing (confirmed)

- `akuupy/errors.py:129-352` — `AkuuError` has `.code`, `.phase`, `.hint`; `Diagnostic` JSON shape is stable (`akuupy/diagnostics.py:24-83`).
- Codes: `AKU0000` base, `AKU0001` translation, `AKU0002` syntax, `AKU0003` unsupported feature, `AKU0004` security, `AKU0005` execution limit, `AKU0100` runtime, `AKU0103` CLI file I/O diagnostic.
- `akuupy/tracing.py` — opt-in `TraceEvent` with `call`, `line`, `return`, `exception`; no raw host objects. Trace hooks are host-only and not visible in `.ak`.
- Runtime host exceptions are converted to `AkuuRuntimeError` with a Somali message and controlled `python_type`; raw host tracebacks are suppressed.

### 2.6 Tests, docs, packaging (confirmed)

- **Tests:** 6 test modules totaling 359 `unittest` tests:
  - `tests/test_translator.py` — 15
  - `tests/test_interpreter.py` — 56
  - `tests/test_cli.py` — 43
  - `tests/test_v02_features.py` — 99
  - `tests/test_v03_features.py` — 96
  - `tests/test_v04_features.py` — 50
- Existing allowlist assertions are exact and must remain true: `BUILTIN_NAMES` length 25, six method-allowlist types, 21 keywords, 31 exception classes (`tests/test_v04_features.py:154-162`, `tests/test_v02_features.py:1672-1729,1841-1844`).
- Version assertions in older suites currently expect `0.4.0`; prior releases updated only those assertions (and related hint text), without deleting or weakening tests.
- **Examples:** 14 `.ak` files; 13 runnable; `examples/modules/xisaab.ak` is an import helper only.
- **Packaging:** no `pyproject.toml`, `setup.py`, or third-party dependency. `requirements.txt` is comment-only and documents Python 3.12+; release archives are built from committed trees (0.4.0 archive is gitignored under `dist/` and includes tracked source/docs/tests/examples).
- **Docs:** README security model explicitly states there is no file, network, clock, math, or JSON API today. The 0.5.0 documentation update must add the three approved pure modules and update the security model, limitations, architecture, CLI, project layout, and tests sections while continuing to state that there is **no data-file API, no JSON file helper, and no network API**.

---

## 3. Design principles applied to 0.5.0

1. **Preserve all existing syntax and behavior.** No new keywords, builtins, AST node types, method-allowlist entries, or exception classes are required for the approved standard library.
2. **Explicit imports.** Standard library functionality is reached through existing `soo_geli` (`import`) syntax, not ambient builtins.
3. **Approved 0.5.0 scope: pure, in-memory standard library only.** No filesystem capability and no network capability are exposed. `stdlib.fayl`, JSON file helpers, filesystem capability policies, and standard-library file CLI flags are deferred entirely; `stdlib.http` and networking remain deferred. There is no partial filesystem feature. AkuuPy 0.5.0 makes no filesystem sandbox claim.
4. **Controlled runtime values only.** Modules are read-only `AkuuModule` namespaces whose exports are `BuiltinFunction` wrappers and scalar constants. No Python modules, file objects, handles, datetime objects, JSON library objects, sockets, responses, or exceptions are exposed.
5. **Consistent, learner-friendly naming.** Module names are Somali (`waqti`, `xisaab`) plus the universal technical name `json`. Function names are short, standard English verbs already familiar from Python and existing AkuuPy methods (`now`, `sqrt`, `parse`, `stringify`). Documentation gives Somali explanations and English glosses.
6. **Namespaced standard library.** All modules live under one reserved virtual namespace `stdlib`, e.g. `stdlib.xisaab`. This avoids colliding with the existing local `xisaab.ak` example and with user files named `time`, `math`, or `json`. `stdlib.fayl` and `stdlib.http` are reserved but unavailable in 0.5.0.
7. **Pure Python standard library only.** Host adapters may use Python's `datetime`, `math`, and `json` internally, but no dependency is added to `requirements.txt`.
8. **Boundary errors stay uncatchable and consistent.** Resource limits raise uncatchable `ExecutionLimitError`; module namespace mutation keeps the existing uncatchable `UnsupportedFeatureError` (`AKU0003`); existing local module-root escapes keep `SecurityError`. Unknown or deferred stdlib imports raise catchable `ModuleNotFoundError`. Ordinary failures (malformed JSON, invalid dates, math domain errors, wrong types, invalid indent/format) are catchable language exceptions as specified in Section 4.4. No approved stdlib function raises `SecurityError`.
9. **No filesystem-sandbox claim.** 0.5.0 exposes no filesystem API and provides no OS sandbox. Existing interpreter behavior for loading `.ak` source and local imports is unchanged; it is code loading, not a data-file capability. Strong isolation of untrusted code remains an OS-level concern (Section 5.4).
10. **State guarantees precisely.** The plan distinguishes in-process guarantees from best-effort behavior and OS-sandbox-only protections. `Path.resolve()` is a point-in-time check, not a race-free confinement primitive; this is why portable Python path checks were not accepted as a 0.5.0 filesystem boundary (Section 5.4).
11. **Never claim post-allocation validation prevents allocation.** JSON parse limits that guard host-parser allocation (input size, depth, nodes/keys, container lengths, decoded string/key lengths, integer digits) are enforced by the pre-scan before `json.loads`. Post-parse validation is retained only as defense-in-depth. Bounded stringify checks the output budget before each incremental append rather than building a full escaped value first (Section 6.3).

---

## 4. Approved standard-library namespace and shared API (implemented)

### 4.1 Import syntax (approved; implemented)

```akuupy
# Explicit alias form (recommended for readable programs)
soo_geli stdlib.waqti as waqti
soo_geli stdlib.xisaab as xisaab
soo_geli stdlib.json as json

# Dotted form also works with existing import semantics
soo_geli stdlib.xisaab
daabac(stdlib.xisaab.sqrt(16))   # 4.0
```

Semantics:

- `soo_geli stdlib.xisaab` loads the built-in leaf and binds the synthesized `stdlib` namespace; `stdlib.xisaab` is then available.
- `soo_geli stdlib.xisaab as xisaab` binds the leaf directly as `xisaab`.
- `soo_geli stdlib` alone is rejected with catchable `ModuleNotFoundError`; users must import a specific leaf.
- The approved leaves are exactly `stdlib.xisaab`, `stdlib.waqti`, and `stdlib.json`.
- `stdlib.fayl`, any submodule under it (for example `stdlib.fayl.extra`), `stdlib.http`, any submodule under it, and every other unknown `stdlib.*` name are rejected with catchable `ModuleNotFoundError`. They are **not** `SecurityError`, and they never fall back to local files.
- Importing a standard-library module is pure namespace resolution. The three approved modules expose no filesystem or network capability; importing one opens no path and grants no ambient capability.
- The `stdlib` root namespace is reserved and takes precedence over any local `stdlib.ak` or `stdlib/...` path. Existing local modules such as `xisaab.ak` and `examples/modules/main.ak` are unaffected because they are imported outside the `stdlib.` prefix.
- `.ak` programs cannot assign to or delete attributes of standard-library modules; existing `AkuuModule` read-only behavior applies. Such mutation attempts raise the existing uncatchable `UnsupportedFeatureError` (`attribute assignment/deletion`, `AKU0003`), exactly as they do for local modules (`README.md:1297-1299`, `tests/test_v03_features.py:1573-1584`). They are not reclassified as `SecurityError` or `ModuleNotFoundError`.
- Local `.ak` module loading keeps its existing contract: missing local modules raise catchable `ModuleNotFoundError`; a local module path escaping the approved `module_root` raises uncatchable `SecurityError`.

### 4.2 Python embedding API (approved; implemented)

```python
from akuupy import Interpreter, JsonPolicy, StdlibPolicy

policy = StdlibPolicy(
    json=JsonPolicy(max_chars=1_000_000, max_depth=64, max_nodes=100_000),
    clock=None,
)

Interpreter(stdlib_policy=policy).run_file("program.ak")
```

Approved policy dataclasses (implemented; public host-side configuration only, never visible to `.ak`):

```python
@dataclass(frozen=True)
class JsonPolicy:
    max_chars: int = 1_000_000       # raw JSON input (checked before scan) and stringify output cap; Unicode code points
    max_depth: int = 64              # container nesting; valid range 1..128
    max_nodes: int = 100_000         # values + object keys; pre-checked by parse scan, validated by stringify
    max_string_length: int = 1_000_000  # decoded string/key code points; pre-checked by parse scan
    max_integer_digits: int = 4_300  # decimal digits, parse + stringify, excluding sign; 1..4_300

@dataclass(frozen=True)
class StdlibPolicy:
    json: JsonPolicy = field(default_factory=JsonPolicy)
    clock: Callable[[], datetime] | None = None  # trusted host clock for tests/embedders
```

Rules:

- `StdlibPolicy()` (the default) configures only in-memory bounds and no clock override. All three approved modules remain available under their normal bounds; there is **no** filesystem or network capability to grant, and no `FilePolicy` or file-root configuration exists in 0.5.0.
- All `JsonPolicy` limit fields must be exact positive integers (booleans rejected). `JsonPolicy.max_depth` must be `1..128` (a hard ceiling to stay well below host recursion limits) and `max_integer_digits` must be `1..4_300`. Invalid values fail policy construction with host-side Python `ValueError`; a non-callable `clock` fails with host-side Python `TypeError`.
- **Enforcement stages:** `max_chars` is checked against raw parse input before any scanning and caps stringify output during incremental emission. `max_nodes`, `max_string_length` (effectively `min(max_string_length, limits.max_sequence_length)`), container bounds, and `max_integer_digits` are enforced by the authoritative parse pre-scan before `json.loads`; `max_integer_bits` remains the interpreter limit checked on the bounded integer result. Stringify validates the same structural/string/digit bounds before emission. Post-parse JSON validation is defense-in-depth only and is not an allocation guard (Section 6.3).
- `clock`, when supplied, must be callable and return a timezone-aware `datetime` on each call; it is a trusted host callback like `input_fn`. Its exact effect on `now()`/`now_utc()`, including host-timezone changes and error mapping, is specified in Section 6.2.
- `JsonPolicy.max_integer_digits` is capped at `4_300`; decimal conversion within that policy cap is implemented without depending on the host's `sys.int_max_str_digits` setting (Section 6.3).
- **Option A policy decision:** because the parse pre-scan enforces the configured caps before host parsing, Revision 4 does not add Option B's separate immutable ceiling on `max_chars`. `JsonPolicy` values are trusted embedder configuration and are never writable or modifiable from `.ak`; if the Project Lead prefers a deployment-wide ceiling on any policy field, it must be specified explicitly rather than assumed.
- `Interpreter(...)`, `run(...)`, and `run_file(...)` gain an optional keyword `stdlib_policy=None`; existing calls are unchanged.
- The approved stdlib modules are purely computational: math, ISO string time with clock read, and in-memory JSON. No method on `StdlibPolicy` configures data-file access, network access, or filesystem roots.
- Policy-validation failures are embedder-facing Python configuration errors, not `.ak` runtime exceptions. Host filesystem policy design remains deferred (Sections 5.4 and 12).

### 4.3 CLI API (implemented: unchanged from 0.4.0)

**No CLI options are added in 0.5.0.** The existing `run`, `translate`, `check`, `keywords`, and global `--version` commands and their flags are unchanged.

Rules:

- `run FILE` executes programs that may `soo_geli` the three approved stdlib modules using only the existing run options (`--module-root`, `--max-*`, `--show-translation`, `--trace`).
- `check` and `translate` gain no policy flags and preserve their static-only behavior; `check` does not load imports or execute code. Stdlib imports and unknown/deferred stdlib names pass static validation like any valid dotted import; resolution and `ModuleNotFoundError` occur only during execution.
- **No** `--file-root`, `--allow-file`, `--allow-network`, JSON-policy, or clock CLI flags exist in 0.5.0. The file-permission flags proposed solely for `stdlib.fayl` and JSON file helpers are deferred together with filesystem support (Section 5.4).
- The CLI exposes no filesystem or network capability beyond the pre-existing host handling of `.ak` source paths and `--module-root`. The CLI makes no filesystem sandbox claim.

Example (illustrative, after implementation):

```console
python main.py run examples/stdlib/math.ak
python main.py check examples/stdlib/json.ak
```

### 4.4 Canonical error and limit contract (approved; implemented)

This table is the single error contract for the three approved modules. Module sections below refine causes but do not introduce different mappings.

| Condition | Language-visible result | Catchable by `.ak`? |
| --- | --- | --- |
| Unknown local module, `soo_geli stdlib`, unknown `stdlib.*` name, or reserved/deferred `stdlib.fayl`/`stdlib.http` (including any submodule spelling) | `ModuleNotFoundError` (`AKU0100`, type `ModuleNotFoundError`) | Yes |
| Local `.ak` module path escaping `module_root` (existing local-module behavior, not raised by the three stdlib modules) | `SecurityError` (`AKU0004`) | No (existing boundary) |
| Attribute assignment/deletion on a standard-library (or local) module namespace | `UnsupportedFeatureError` (`AKU0003`, `attribute assignment/deletion`) | No (existing uncatchable feature boundary) |
| Resource limit exceeded: time input over 64 or pattern over 256 code points, formatted time result over `max_sequence_length`; JSON input chars, parse pre-scan limits (depth, value/key nodes, decoded string/key length, container length, integer digits), output chars during incremental emission, integer bits after bounded conversion, or host JSON recursion backstop | `ExecutionLimitError` (`AKU0005`) | No (boundary) |
| Wrong argument type/arity/keyword; non-`str` text/value where `str` is required; unsupported JSON input type or non-`str` dict key; `indent` of wrong type | `TypeError` (`AKU0100`, type `TypeError`) | Yes |
| Malformed JSON, trailing data, duplicate key, non-finite JSON constant/float, JSON cycle, invalid ISO date/time, invalid pattern escape/trailing backslash, out-of-range `indent`, or math domain error | `ValueError` (`AKU0100`, type `ValueError`) | Yes |
| Numeric overflow: unrepresentable float conversion/result, `exp` overflow, date arithmetic outside years `0001..9999`, `floor`/`ceil` of infinity | `OverflowError` (`AKU0100`, type `OverflowError`) | Yes |
| Non-`datetime` or timezone-naive result from the trusted configured clock (host misconfiguration) | `TypeError` for non-`datetime`; `ValueError` for naive | Yes |
| Unexpected exception raised by the trusted clock callback itself (host integration defect) | `RuntimeError` (`AKU0100`, sanitized constructed message) | Yes |

Rules for this contract:

- **Module import errors never use `SecurityError` for a stdlib name.** Standard-library resolution is virtual; `stdlib.fayl`, `stdlib.http`, unknown `stdlib.*`, and `soo_geli stdlib` yield catchable `ModuleNotFoundError`. Only the existing local `.ak` module-path escape uses `SecurityError`. Module namespace mutation keeps the existing uncatchable `UnsupportedFeatureError`.
- **Boundary stops in the new stdlib code are `ExecutionLimitError` (resource caps) and the existing uncatchable `UnsupportedFeatureError` (module mutation).** Existing local module-root escape `SecurityError` is unchanged. **No approved stdlib function raises `SecurityError`.** Unknown/deferred modules, malformed data, domain errors, clock contract violations, invalid indent/format, and wrong types remain catchable where the table says so.
- **JSON parse limits are enforced before host-parser allocation where the boundary requires it.** `json.parse` checks input characters, then runs the authoritative iterative structural pre-scan (depth, value/key nodes, container lengths, decoded string/key lengths including escapes/Unicode surrogates, integer decimal digits) before invoking `json.loads`. A pre-scan limit violation raises uncatchable `ExecutionLimitError` before `json.loads`. Only valid input within those caps reaches the host parser, so host allocations are bounded by the pre-validated caps. Post-parse validation is retained only as defense-in-depth/invariant verification and **is not claimed to prevent allocations already made by `json.loads`**. The integer `max_integer_bits` check occurs after bounded integer conversion (bounded by the digit/input caps); it is not a pre-conversion allocation guarantee.
- **JSON stringify limits are enforced before an oversized append.** After the pre-emission validation pass, incremental escaping/emission tracks emitted Unicode code points and checks the remaining budget before appending every piece (escaped string code point, structural/indent chunk, integer decimal chunk, fixed literal). Exceeding `min(max_chars, max_sequence_length)` raises uncatchable `ExecutionLimitError`, aborts emission, and discards the partial internal buffer; no completed or partial string is returned.
- **Pre-scan error precedence:** the scan proceeds left-to-right and aborts at the first violation. A pre-scan limit violation encountered before a syntax error yields `ExecutionLimitError`; invalid JSON syntax encountered within limits yields `ValueError`. Duplicate keys, non-finite float results, and float overflow remain `ValueError` during the bounded host parse. In stringify, cycle validation and structural/string/container/integer limits run before emission, so a cyclic value that is otherwise within structural caps yields `ValueError` even if the output cap is very small.
- **No filesystem, path, byte, or UTF-8 encode/decode operations are exposed by the stdlib modules in 0.5.0.** Consequently `OSError`, `FileNotFoundError`, `PermissionError`, `UnicodeDecodeError`, and `UnicodeError` are not produced by these stdlib APIs; those classes remain among the unchanged 31 interpreter exception classes. `json.read` and `json.write` are absent exports; attempting to access them yields the interpreter's existing missing-attribute error. Importing `stdlib.fayl` yields catchable `ModuleNotFoundError`.
- **No new exception classes are added.** The interpreter keeps its existing 31 classes. Ordinary host math/date/JSON failures are caught at the adapter boundary, classified exactly as above, and raised with controlled types.
- **No raw host exception text, file content, resolved host paths, or raw traceback is exposed.** Adapters construct sanitized messages naming the operation and argument reason. They must not pass raw host exception strings into `_convert_host_exception`. Boundary errors use `ExecutionLimitError`/`UnsupportedFeatureError` and remain uncatchable.
- **No new diagnostic codes or `Diagnostic` keys are proposed.** Runtime stdlib errors use existing `AKU0100` and `python_type`; boundary errors keep `AKU0005`/`AKU0003` (and existing `AKU0004` for local module escapes). Hints for `ModuleNotFoundError` may be updated without changing format.
- **Policy construction errors are host-side Python exceptions** (`ValueError`/`TypeError`) raised to the embedder, not `.ak` runtime errors.

---

## 5. Security decision record and implementation architecture

### 5.1 Implemented files

```text
akuupy/
├── _stdlib/
│   ├── __init__.py          # virtual module registry and builders; no host imports exposed
│   ├── _policy.py           # JsonPolicy, StdlibPolicy + validation
│   ├── xisaab.py            # math exports
│   ├── waqti.py             # ISO-8601 string time API and clock adapter
│   └── json_support.py      # pure JSON: authoritative parse pre-scan + bounded incremental stringify; no file helpers
├── __init__.py              # re-export JsonPolicy, StdlibPolicy
├── _runtime.py              # AkuuModule optional read-only exports mapping
└── interpreter.py           # stdlib registry lookup, policy storage, module branch
```

- `akuupy/_stdlib/` is an internal package (underscore prefix) following the existing `_analysis.py`, `_runtime.py`, and `_builtins.py` convention; the language-facing public API is `stdlib.*`, not Python imports of this package.
- **Not added in 0.5.0:** `akuupy/_stdlib/fayl.py`, `_paths.py`, `_io.py`, or any HTTP/network module. No changes to `akuupy/_analysis.py`, translator, keywords, builtins list, method allowlists, or CLI options.
- No JSON file helper module, path helper, or file-handle wrapper exists in the implemented tree.

### 5.2 Module-system integration

1. Add an optional read-only `exports` mapping to `AkuuModule` (or a sibling `StdlibModule` if that is cleaner) and make `_get_attribute` (`akuupy/interpreter.py:1102-1177`) check module `children`, then `exports`, then `env.values`.
2. Add a registry in `akuupy/_stdlib/__init__.py`, e.g. `build_stdlib_module(interp, name) -> AkuuModule | None`, keyed by exact leaf name: `stdlib.xisaab`, `stdlib.waqti`, `stdlib.json` only. Each builder returns a new read-only namespace containing `BuiltinFunction` wrappers and scalar constants only. No callable closes over a host file handle or exposes a host module/function/class; no stdlib callable performs file or network I/O.
3. In `_load_module`/`_exec_import` (`akuupy/interpreter.py:1754-1902`), branch on the `stdlib` prefix **before any local `.ak` lookup**. A recognized approved leaf resolves virtually; `soo_geli stdlib` alone, `stdlib.fayl`/`stdlib.http` (and submodules), and any other unrecognized `stdlib.*` name raise catchable `ModuleNotFoundError` immediately and never fall back to local files. Register the virtual package namespace through the existing `_register_package`/`_package_namespaces` path so dotted and aliased imports behave like local dotted imports. Never call Python's import machinery, `sys.path`, or `__import__`.
4. Reset per-run virtual module state alongside existing run state in `_reset_run_state`; keep policy immutable for the interpreter's lifetime. No mutable module state is planned, so runs cannot leak data through stdlib modules.
5. Do not change AST allowlists, keyword registry, translator, builtin whitelist, method allowlists, or exception class list. `check` remains non-executing/non-importing; `soo_geli stdlib.xisaab` and unavailable `stdlib.*` names pass static validation like any valid dotted import, and resolution/errors happen only on execution. A missing local `.ak` module remains catchable `ModuleNotFoundError`; only a local module path that escapes `module_root` is a boundary `SecurityError`.

### 5.3 Host callback and error discipline inside adapters

- Every public stdlib function is a module-level Python function registered as `BuiltinFunction`, so `_invoke` ticks it and `_arity`/custom validation produces controlled errors.
- All ordinary host failures (`ValueError`, `OverflowError`, etc.) are caught at the adapter boundary, classified exactly as in Section 4.4, and raised through `interp._runtime_error(...)`/`interp._limit(...)` with **constructed sanitized messages**. Adapters must not pass raw host exception strings into `_convert_host_exception`. `ExecutionLimitError` passes through unchanged and remains uncatchable. The stdlib adapters do not raise `SecurityError`.
- No returned value may be a raw host object. Math APIs return `int`, `float`, or `bool`; time APIs return ISO strings/ints; JSON APIs return only `None`, `bool`, `int`, finite `float`, `str`, `list`, or `dict` built from JSON-compatible values.
- No host content or resolved host paths are placed in trace events, diagnostic messages, or exception text. Trace events remain the existing line/exception events; no new trace kinds.
- Host operations are bounded before allocation where the approved contract requires it: JSON parse runs its authoritative pre-scan before `json.loads`, and stringify checks the remaining output budget before each incremental append. Host math, `json`, and clock calls are not preemptible and this is not a wall-clock timeout, matching the existing documented limitation (`README.md:2091-2110`). In 0.5.0, host calls are limited to in-memory math/JSON computation and the clock read; there is no data-file I/O. JSON host-parser allocations are bounded by pre-scan caps; post-parse checks are defense-in-depth only.

### 5.4 Security decision record: deferred filesystem capabilities (Option A)

**Decision (Project Lead, Phase 2B):** For AkuuPy 0.5.0, **defer filesystem capabilities entirely**. The approved 0.5.0 release ships only `stdlib.xisaab`, `stdlib.waqti`, and pure in-memory `stdlib.json`. `stdlib.fayl`, `json.read`, `json.write`, every filesystem-dependent JSON operation, `FilePolicy`, shared path/IO helpers, and the standard-library file-permission CLI flags (`--file-root`, `--allow-file`) are removed from 0.5.0 scope. They are not present in partial, hidden, or experimental form. `stdlib.http` and all networking remain deferred.

**Why `stdlib.fayl` was deferred (Phase 2A findings):**

- **`Path.resolve()` plus `relative_to()` is only a point-in-time check.** It returns a path string; every later `open`, `stat`, `mkdir`, or `scandir` resolves the pathname again. Concurrent local code can swap an ancestor directory or the final file between check and use (TOCTOU), escaping the root or changing the object acted on; size/entry prechecks can likewise be invalidated. `Path.resolve()` does not eliminate filesystem races.
- **POSIX symbolic links:** every path component, including the final one, can be a symlink. `O_NOFOLLOW` protects only the final component unless each directory is opened and traversed relative to a trusted directory descriptor (`openat`/`dir_fd` with `O_NOFOLLOW`/`O_DIRECTORY`/`fstat`). Stronger containment requires Linux `openat2` with `RESOLVE_BENEATH`/`RESOLVE_NO_SYMLINKS` or equivalent. Python's standard library does not expose a uniform cross-platform subset of these facilities, and flag availability varies by OS.
- **Windows reparse points and aliases:** file/directory symlinks and directory junctions are reparse points (`FILE_ATTRIBUTE_REPARSE_POINT`), other reparse tags exist, and checking `is_symlink()` alone is insufficient. Drive-relative paths (`C:file`), UNC/device prefixes (`\\server\share`, `\\?\`, `\\.\`), NTFS alternate data streams (`name:stream`), trailing dots/spaces, reserved device names (`CON`, `NUL`, `COM1`, etc.), and case-insensitive aliases add parsing and policy-bypass hazards.
- **Python facilities on the audited host:** on Windows with CPython 3.14.2, `os.open` lacks `O_NOFOLLOW`/`O_DIRECTORY`, and `os.open`/`os.mkdir`/`os.stat`/`os.scandir` do not support `dir_fd`; path-based opens follow reparse points at call time. Stronger Windows handle-relative native opens (`CreateFileW`/`NtCreateFile` with reparse-point flags) are Windows-specific, nontrivial, and outside a pure-Python 0.5.0 design.
- **Directory creation and writes:** `os.makedirs`/`exist_ok=True`-style logic can follow a swapped link or accept an unexpected existing object; path-based opens can truncate or write through a swapped parent. Preflight validation cannot make writes transactional or prevent a race-induced escape.
- **Conclusion:** portable Python path checks cannot guarantee race-free confinement. They reduce accidental and static-link escapes on a trusted/quiescent root, but they are not a hard boundary for untrusted `.ak` programs on a concurrently modified or hostile host.

**Why the Project Lead selected the safer in-memory-only scope:** Shipping `stdlib.fayl` would add the first ambient host filesystem capability and could be mistaken for a sandbox. Because 0.5.0 cannot provide race-free confinement with portable Python stdlib calls alone, the Project Lead chose **Option A: defer filesystem capabilities**. This removes the filesystem threat surface from 0.5.0 rather than shipping a cooperative/best-effort boundary whose guarantees are weaker than they appear. The three approved modules are purely computational and preserve the existing no-data-file, no-network standard-library boundary. AkuuPy 0.5.0 therefore makes and implies **no filesystem sandbox claim**.

**Technical conditions before filesystem support can be reconsidered (separate future plan and approval required):**

1. **Confinement mechanism:** either a native race-resistant backend — POSIX directory-descriptor traversal, preferably `openat2` with `RESOLVE_BENEATH`/`RESOLVE_NO_SYMLINKS`, and Windows handle-relative native opens that refuse reparse points — or an explicit deployment requirement that untrusted programs run under OS-level isolation (separate user/container/AppContainer/namespace, restricted mounts/ACLs) with only a dedicated non-sensitive data root exposed.
2. **Policy and interface:** an approved capability policy and CLI contract (default deny, per-operation grants, explicit flags), with the guarantee boundary documented. No filesystem helper may ship partially without the same gate.
3. **Validation and testing:** complete portable path grammar, static link/reparse rejection, bounded I/O, explicit TOCTOU/concurrency limitations, and tests on every supported OS/Python combination (deterministic mocked tests plus justified platform-specific coverage; no claim based only on one audited host).
4. **Security approval:** explicit Project Lead and security approval of the filesystem threat model. Until all conditions are approved and implemented, `stdlib.fayl`, `json.read`, `json.write`, filesystem policies, and file CLI flags remain unavailable.

**No filesystem sandbox claim:** 0.5.0 provides no data-file API, no file capability, and no kernel sandbox. Existing interpreter behavior for loading `.ak` source and local imported modules under `module_root` is unchanged and pre-existing; its best-effort path containment is for code loading only and is not a general filesystem confinement mechanism.

### 5.5 Guarantee classification for 0.5.0

| Layer | Classification | What is actually guaranteed |
| --- | --- | --- |
| Approved module surface / no stdlib data-file or network capability | **Technically guaranteed in-process** | The three stdlib modules expose only `BuiltinFunction` wrappers and scalar constants for in-memory math/time/JSON. No filesystem or network API is registered; `stdlib.fayl`/`stdlib.http` imports fail; no file/network CLI flag exists. Assumes CPython/AkuuPy runtime integrity. |
| Namespace immutability | **Technically guaranteed in-process** | Attribute assignment/deletion on any `AkuuModule` raises the existing uncatchable `UnsupportedFeatureError`; `.ak` cannot replace exports. |
| Resource caps on pure/in-memory operations | **Bounded API behavior, not an OS quota** | Parse: input chars, then authoritative iterative structural pre-scan (depth, nodes/keys, container lengths, decoded string/key lengths incl. escapes/Unicode surrogates, integer digits) before `json.loads`; host allocations are bounded by those pre-validated caps. Post-parse validation is defense-in-depth only and does not prevent allocations already made. Stringify: validation pass then bounded incremental escaping/emission with remaining-budget checks before every append. Time input/pattern/output caps are enforced in the adapter. Host math, `json`, and clock calls are not preemptible; configured caps are not an OS memory quota, and transient allocations within those caps remain possible. |
| Existing local `.ak` module loading | **Pre-existing best-effort mechanism, not a data-file sandbox** | The interpreter still reads `.ak` source and local imported modules under `module_root` using its existing path checks and tests. This is host code loading, unchanged in 0.5.0, and does not expose a data-file API to `.ak`. |
| Strong confinement, isolation, quotas, preemption | **Requires OS-level sandboxing; not provided** | 0.5.0 provides no filesystem sandbox. Running untrusted `.ak` code safely still requires OS/process isolation, resource limits, and restricted filesystem access outside the language runtime. |

---

## 6. Approved module analysis and deferred areas

### 6.1 Math — `stdlib.xisaab`

**Feasibility:** Low to medium complexity, low security risk (pure numeric functions). Recommended for 0.5.0; good pilot module for the stdlib registry.

#### 1. Existing support (confirmed)

- Operators: `+ - * / // % **`, unary `+ - ~`, bitwise `<< >> & | ^`, comparisons (`akuupy/_analysis.py:111-138`; `akuupy/interpreter.py:79-111`).
- Builtins: `abs`, `round`, `sum`, `min`, `max`, `int`, `float` (`akuupy/_builtins.py:123-205,234-326`).
- Limits: integer bit length, power exponent, integer-power bit estimate (`akuupy/_runtime.py:30-34`; `akuupy/interpreter.py:511-519`).
- No math module, constants (`PI`, `E`), roots, floor/ceil, logarithms, exponential, trigonometry, or finite/NaN predicates.
- Existing example `examples/modules/xisaab.ak` is a **local user module**, not a standard-library module.

#### 2. Missing capabilities (confirmed gaps)

- Mathematical constants.
- Square root and rounding helpers `floor`/`ceil` (existing `int()` truncates; existing `round()` uses Python's rounding behavior).
- Logarithms, exponential, trigonometric and inverse trigonometric functions, degree/radian conversion.
- Numeric classification helpers (`isfinite`, `isnan`, `isinf`).

#### 3. Recommended API and syntax (approved; implemented)

Import:

```akuupy
soo_geli stdlib.xisaab as xisaab
```

No new syntax; all calls use ordinary function-call syntax and public attributes. `xisaab` is the Somali word for mathematics and matches the existing example naming, but the `stdlib.` namespace prevents any collision with `examples/modules/xisaab.ak`.

Public exports:

| Export | Result | Verified input/domain/NaN/Infinity/overflow contract |
| --- | --- | --- |
| `PI`, `E`, `TAU` | `float` constants | Host `math.pi`, `math.e`, `math.tau`; read-only module constants. |
| `sqrt(x)` | `float` | Convert `x` to float. Finite `x < 0` or `-inf` -> `ValueError`; finite `x >= 0` -> finite float; `+inf` -> `+inf`; `nan` -> `nan`. |
| `floor(x)`, `ceil(x)` | `int` | For `int` input (no float conversion), return the same integer. For `float`: finite -> host floor/ceil integer; `nan` -> `ValueError`; `±inf` -> `OverflowError`. Always check the returned integer with the interpreter's `max_integer_bits` (`_check_int_size`) -> `ExecutionLimitError` if exceeded. |
| `log(x)`, `log10(x)`, `log2(x)` | `float` | Convert `x` to float. `x <= 0` (including `-0.0`) or `-inf` -> `ValueError`; finite positive -> finite float; `+inf` -> `+inf`; `nan` -> `nan`. |
| `exp(x)` | `float` | Convert `x` to float. Positive finite overflow (host `OverflowError`) -> catchable `OverflowError`; `+inf` -> `+inf`; `-inf` -> `0.0`; `nan` -> `nan`; finite negative underflow to `0.0` is allowed. |
| `sin(x)`, `cos(x)`, `tan(x)` | `float` | Convert `x` to float. `±inf` -> `ValueError`; `nan` -> `nan`; any finite float (including large finite values) is passed to host `math` and returns a finite float. |
| `asin(x)`, `acos(x)` | `float` | Convert `x` to float. Finite `x` outside `[-1, 1]` or `±inf` -> `ValueError`; `nan` -> `nan`; valid finite input -> finite float. |
| `atan(x)` | `float` | Convert `x` to float. `±inf` -> `±π/2`; `nan` -> `nan`; finite -> finite float. |
| `atan2(y, x)` | `float` | Validate/convert both operands. If either is `nan` -> `nan`; infinities and signed zero inputs follow host IEEE `math.atan2` results (for example `atan2(0.0, -0.0) == π`); no domain exception for finite floats. |
| `degrees(x)`, `radians(x)` | `float` | Convert `x` to float. `nan` -> `nan`; `±inf` -> `±inf`; `radians` of a finite value is finite; if `degrees` of a finite value overflows to a non-finite result (host behavior at extreme magnitude), the adapter maps finite-input overflow to catchable `OverflowError` rather than returning silent `inf`. |
| `isfinite(x)`, `isnan(x)`, `isinf(x)` | `bool` | Do **not** convert `int` to float: any `int` is finite (`True`, `False`, `False`). For `float`, classify `nan`/`±inf`/finite per IEEE. No domain/overflow exceptions for accepted numeric types. |

Exact shared math rules:

- **Accepted types:** exact `int` and exact `float`, with `bool` explicitly rejected even though Python treats `bool` as an `int` subclass. Every other runtime type (`str`, `list`, `dict`, `None`, instances, etc.) and wrong arity/keywords -> catchable `TypeError`. Missing/extra arguments use the existing controlled arity errors.
- **Integer conversion:** except for `floor`/`ceil` (which preserve an `int` directly) and the three predicates (which classify `int` directly), every numeric argument is converted to binary64 `float` before the host function. If that conversion overflows (a huge but allowed `int`) -> catchable `OverflowError`. This makes huge-integer behavior uniform even for functions whose host implementation might otherwise special-case big ints (for example `log`).
- **Domain vs overflow:** domain violations as listed -> catchable `ValueError`; host `OverflowError`, float-conversion overflow, `exp` overflow, `floor`/`ceil` of `±inf`, and any non-finite result caused by a finite input (except the documented NaN propagation) -> catchable `OverflowError`. NaN input propagates to NaN only where the table says so.
- **Integer output limit:** `floor`/`ceil` results are checked against `limits.max_integer_bits` via existing `_check_int_size`; an over-limit result -> uncatchable `ExecutionLimitError`. No other function returns an integer.
- **Error hygiene:** adapters construct messages naming the operation/argument reason; raw host exception text is not passed through.
- **Do not duplicate `abs`, `round`, `min`, `max`, `sum`, `int`, or `float`:** keep the 25-name builtin whitelist and existing semantics unchanged.
- **Powers remain `**`:** the operator already exists and has limit guards; `sqrt` is the root helper. No redundant `pow` function in 0.5.0.
- **No new number types:** results are ordinary AkuuPy `int`, `float`, or `bool`. Non-finite values produced by existing float operations (`float("nan")`, `float("inf")`) remain possible; JSON `stringify` rejects them explicitly.

Example (implemented):

```akuupy
soo_geli stdlib.xisaab as xisaab

daabac(xisaab.sqrt(16))                 # 4.0
daabac(xisaab.floor(3.7))               # 3
daabac(xisaab.log10(1000))              # 3.0
daabac(xisaab.sin(xisaab.PI / 2))       # 1.0
daabac(xisaab.degrees(xisaab.PI))       # 180.0
```

#### 4. Implemented module/file structure

- `akuupy/_stdlib/xisaab.py` — exports and numeric argument validation; imports Python's `math` internally only.
- `akuupy/_stdlib/__init__.py` — registry entry `"stdlib.xisaab"`.
- No changes to `akuupy/_builtins.py` or `_runtime.py` allowlists; the existing files remain untouched.

#### 5. Security implications

- **Lowest risk of the approved modules:** pure numeric functions; no filesystem, clock, network, dynamic code, or host object references.
- No raw `math` module/function is exported; only `BuiltinFunction` wrappers. `PI`/`E`/`TAU` are plain floats.
- Reject `bool` and non-numeric values; map domain/overflow/type failures exactly as in the table; check integer results with existing `_check_int_size`; construct sanitized messages naming the operation.
- No unbounded allocations beyond ordinary numeric results; no loops over user input except fixed argument validation. Huge-int-to-float conversion is caught as `OverflowError`; huge `floor`/`ceil` results are stopped by `max_integer_bits`.
- Module namespace/constants are read-only via existing module assignment/deletion rejection, which raises uncatchable `UnsupportedFeatureError` (`attribute assignment/deletion`), not `SecurityError`.

#### 6. Required tests (implemented)

- Constants: `PI`, `E`, `TAU` values and read-only behavior (`xisaab.PI = ...`/`del` rejected with uncatchable `UnsupportedFeatureError`).
- Each function with known values (including zero, negatives, fractions, large/small values; `sin(PI/2)≈1`, `atan2` quadrants and signed-zero/infinity cases, `degrees`/`radians`).
- Domain failures: `sqrt(-1)`/`sqrt(-inf)`, `log(0)`/`log(-1)`/`log(-inf)`, `asin(2)`/`acos(-2)`/`asin(inf)`, `sin(inf)`/`cos(-inf)`/`tan(inf)` -> catchable `ValueError`; constructed message names the operation; no raw host traceback.
- Overflow failures: `exp(1000)`, `exp(1e308)`, int-to-float overflow for every converting function (including `log(10**400)` under the uniform conversion rule), `degrees(1e308)` finite-input overflow -> catchable `OverflowError`; `floor(nan)` -> `ValueError`, `floor(inf)`/`ceil(-inf)` -> `OverflowError`; `floor`/`ceil` result over a small custom `max_integer_bits` -> uncatchable `ExecutionLimitError`.
- Type failures: strings/lists/dicts/None/bool rejected with `TypeError` for every function, including `bool` for `isfinite(True)`/`floor(True)`; wrong arity/keyword names rejected; `floor`/`ceil` preserve arbitrary `int` inputs within bit limits without float conversion.
- Special floats for every function: `nan` propagation/rejection as tabled; `+inf`/`-inf` results as tabled; predicates classify `int`, finite float, `±inf`, and `nan` correctly with no unexpected exception.
- Regression: importing `stdlib.xisaab` does not affect `soo_geli xisaab` local example; no new keywords/builtins (25-name whitelist unchanged); all 359 existing tests pass.

#### 7. Documentation and example requirements (implemented)

- README standard-library math table with Somali descriptions and English/Python equivalents; document exact acceptance of `int`/`float` with `bool` rejection, uniform int-to-float conversion, per-function domain/NaN/Infinity/overflow behavior, `floor`/`ceil` bit limit, radian units, and that powers use `**` while `abs`/`round` are existing builtins.
- New `examples/stdlib/math.ak` using deterministic values (sqrt, floor, log10, trig, degrees); pass `check` and run with exit 0.
- Update architecture file table and README project layout.
- `CHANGELOG.md` entry during implementation.

#### 8. Backward compatibility risks

- **Very low:** new namespaced module only. Existing `examples/modules/xisaab.ak` remains a normal local module (`soo_geli xisaab`).
- **Naming review risk:** `xisaab` module name is Somali and matches the domain; if project lead prefers all-English module names, rename to `stdlib.math` before implementation. This plan recommends `stdlib.xisaab` for learner consistency.
- No new builtins/methods/keywords, so exact-allowlist tests stay intact.

#### 9. Dependencies

- Python standard library only: `math`. No third-party numeric libraries, no filesystem or network modules.

---

### 6.2 Date & Time — `stdlib.waqti`

**Feasibility:** Medium complexity, low host-capability risk if dates are represented as bounded strings rather than exposed host `datetime` objects. Recommended for 0.5.0; purely computational except for reading the configured/system clock.

#### 1. Existing support (confirmed)

- **None in `.ak`.** No `datetime`, `time`, `clock`, date formatting, or time-calculation builtin/module exists.
- Runtime values are controlled Python primitives, instances, classes, modules, and wrappers; raw host `datetime` objects are not part of the runtime model.
- There is no injectable clock in `Interpreter`; only `stdin`, `stdout`, `input_fn`, `limits`, `module_root`, and `trace_hook`.
- Existing error classes include `ValueError`, `TypeError`, `OverflowError`, `ValueError`-derived `UnicodeError`, and boundary `SecurityError`/`ExecutionLimitError`.

#### 2. Missing capabilities (confirmed gaps)

- Current local date/time and UTC date/time.
- Stable date formatting.
- Time arithmetic (add/subtract durations).
- Date/time differences.
- Deterministic testing via an injected clock.
- Timezone-safe textual representation without exposing host objects.

#### 3. Recommended API and syntax (approved; implemented)

Import:

```akuupy
soo_geli stdlib.waqti as waqti
```

**Representation decision:** all date/time values crossing the language boundary are **ISO-8601 strings**, second precision, e.g. `"2026-12-27T18:30:00+03:00"` or `"2026-12-27T15:30:00+00:00"`. This avoids adding a new runtime value type, raw host `datetime` objects, mutable date fields, or custom dunder dispatch. ISO strings are printable, comparable in documentation, and JSON-friendly.

Accepted input grammar and canonical interpretation (strict, documented):

- `YYYY-MM-DD` — a valid calendar date with year `0001..9999`. It is interpreted as **midnight UTC**: `YYYY-MM-DDT00:00:00+00:00`. This same interpretation applies to `format`, `add`, and `diff`.
- `YYYY-MM-DDTHH:MM` or `YYYY-MM-DDTHH:MM:SS`, optionally followed by `Z` or `±HH:MM`. Omitted seconds are `00`.
- A date-time **without** a suffix is naive and is interpreted as **UTC** (`+00:00`), never as host local time. `Z` is UTC. A zero offset (including `-00:00`) is normalized to `+00:00`; `Z` is never emitted by this API.
- Time-of-day fields accept hours `00..23`, minutes `00..59`, seconds `00..59`. Offsets accept two-digit hours `00..23` and minutes `00..59` (`-23:59..+23:59`). Gregorian leap-year rules apply.
- Leading/trailing whitespace, fractional seconds, leap second `60`, localized names, arbitrary separators, and out-of-range dates/times/offsets are rejected with catchable `ValueError` in 0.5.0. Input longer than 64 Unicode code points is an uncatchable `ExecutionLimitError` before parsing.
- Only `now()`/`now_utc()` read a clock or use the host local timezone. All parsing, `format`, `add`, and `diff` are deterministic functions of their string arguments.

Public exports:

| Function | Signature | Behavior |
| --- | --- | --- |
| `now` | `waqti.now()` → `str` | Read the configured clock once, convert that same instant to the **host local timezone** with `astimezone()`, truncate microseconds (no rounding), and return ISO-8601 with numeric offset and second precision. |
| `now_utc` | `waqti.now_utc()` → `str` | Read the configured clock once, convert that same instant to UTC with `astimezone(timezone.utc)`, truncate microseconds, and return ISO-8601 ending in `+00:00`, second precision. |
| `format` | `waqti.format(value, pattern)` → `str` | Parse `value`, keep its stated offset (date-only/naive normalized to UTC), and format its fields without host-timezone conversion. Tokens: `YYYY`, `MM`, `DD`, `HH` (24h), `mm` (minute), `SS` (second), `OFFSET` (`+HH:MM`/`-HH:MM`; `+00:00` for UTC). Tokens are case-sensitive. Literal/escape grammar is specified below. |
| `add` | `waqti.add(value, *, days=0, hours=0, minutes=0, seconds=0)` → `str` | Add signed exact integer durations. Each duration must be an exact `int` (booleans rejected); wrong type or unknown keyword is `TypeError`. Date-only/naive inputs normalize to UTC and return `YYYY-MM-DDTHH:MM:SS+00:00`; aware inputs preserve their stated offset and return full ISO second precision. No DST/zone-database adjustment and no calendar months/years. |
| `diff` | `waqti.diff(a, b)` → `int` | Parse both inputs, normalize date-only/naive inputs to UTC, and return exact whole seconds `b - a`; positive when `b` is later, zero for the same instant even with different offsets. Returns a plain `int`. |

**Clock and host-timezone semantics (`now` / `now_utc`):**

- The configured `clock` callback is invoked once per `now()` call or `now_utc()` call. It must return a `datetime` with a non-`None` timezone (`utcoffset()` not `None`), in any fixed or host-provided offset. A non-`datetime` result raises catchable `TypeError`; a naive result raises catchable `ValueError`. These are trusted-host-callback contract violations, not `.ak` input errors.
- `now()` **does not print the offset supplied by the clock**. It takes the returned aware instant and calls `.astimezone()` with no argument, which converts that same instant into the host's local timezone at call time. Thus on a host configured to UTC, an injected clock returning `12:00:00+03:00` produces `now()` = `09:00:00+00:00`; on a host locally in `+03:00`, it produces `12:00:00+03:00`. `now_utc()` converts that same returned instant to UTC (`09:00:00+00:00`). Both values denote the same instant.
- A single `now()` or `now_utc()` call reads the clock once and performs one conversion, so clock reads cannot tear within that call. Separate calls (`now()` then `now_utc()`, or two `now()` calls) are independent clock reads and may differ if the clock advances between calls.
- AkuuPy does not cache a local timezone or offset. Each `now()` uses the host's local-zone conversion rules at call time (subject to the host OS/Python timezone configuration and its caching rules). If host local timezone/DST settings change between calls, later `now()` results may show the new offset and may jump; `now_utc()` remains UTC. No monotonicity or timezone-change notification is promised.
- If the trusted clock callback itself raises an unexpected exception, the adapter catches it and raises catchable `RuntimeError` with a constructed sanitized message (never raw host exception text); this is also a host-integration defect, not a normal `.ak` input error.
- With no injected clock, the adapter reads the current system clock once as an aware instant and applies the same conversions: `now()` returns current host-local time; `now_utc()` returns current UTC. Wall-clock changes (manual adjustment, NTP, DST) may move time backward or forward.

**`format` literal/escape grammar:**

- The pattern is scanned left to right by Unicode code point. At each position, if the remaining text starts with one of the exact case-sensitive tokens above (longest match), the corresponding value is emitted; otherwise the code point is emitted literally.
- `\` escapes the **next** code point: that code point is emitted literally and can never start a token. Examples: `\YYYY` emits literal `YYYY`; `X\MM` emits literal `XMM`; `\\` emits one backslash; `\a` emits `a`. To emit a literal backslash immediately before a real token, escape the backslash (`\\YYYY` emits `\` followed by the year token).
- A pattern ending in a single, unescaped `\` is invalid (`ValueError`). There is no other quoting syntax. Text that does not exactly spell a token (for example `yy`, `YY`, `SSS`) is emitted literally. No locale names or host `strftime` are used.
- Pattern must be an exact `str` (`TypeError` otherwise). An empty pattern is valid and returns `""`. Pattern length over 256 Unicode code points is `ExecutionLimitError`. The produced string must also fit the interpreter's `limits.max_sequence_length` (`ExecutionLimitError` otherwise); with the fixed 256-character pattern cap, expansion never exceeds the pattern length.

**Date/duration bounds and errors:**

- `add` accepts any exact integer durations (booleans rejected); huge values that cannot be represented are caught and mapped to catchable `OverflowError`. If the resulting instant falls outside years `0001..9999` in its stated offset, raise catchable `OverflowError` (normalizing host `OverflowError`/`ValueError` from date arithmetic to this one type).
- `diff` on two accepted inputs cannot exceed the representable year span; the result is exact seconds. Invalid inputs map to `ValueError`; wrong argument type/arity maps to `TypeError`; overlong ISO input maps to `ExecutionLimitError`.
- No time function returns a host `datetime`, `timedelta`, or timezone object; results are strict `str` or `int` values only.

Examples (implemented; not runnable in 0.4.0, runnable in 0.5.0):

```akuupy
soo_geli stdlib.waqti as waqti

hadda = waqti.now()
daabac("Hadda:", waqti.format(hadda, "YYYY-MM-DD HH:mm"))
daabac("UTC:", waqti.now_utc())

berri = waqti.add(hadda, days=1)
daabac("Berri:", berri)
daabac("Inta u dhexaysa:", waqti.diff(hadda, berri), "ilbiriqsi")
```

Scope limits:

- Fixed caps: ISO input `<= 64` code points; format pattern `<= 256` code points; formatted result `<= limits.max_sequence_length`. Exceeding any cap raises uncatchable `ExecutionLimitError`.
- No `sleep`, timers, deadlines, monotonic clock, named timezone database APIs, or duration objects in 0.5.0. No filesystem or network access.

#### 4. Implemented module/file structure

- `akuupy/_stdlib/waqti.py` — strict ISO parser, formatter, `now`/`now_utc` clock adapter, add/diff; private helpers use host `datetime` internally and return only `str`/`int`.
- `akuupy/_stdlib/_policy.py` — `StdlibPolicy.clock` validation.
- `akuupy/_stdlib/__init__.py` — registry entry `"stdlib.waqti"`.
- For tests, `StdlibPolicy(clock=...)` injects a host callable returning a timezone-aware `datetime` (trusted host callback; never exposed to `.ak`).

#### 5. Security implications

- **No host object exposure:** `datetime`, `timedelta`, timezone objects, and host errors never enter the interpreter value space; only ISO strings and ints are returned.
- **Clock determinism/privacy:** `now()` depends on both the configured clock instant and the host local timezone; `now_utc()` depends on the clock instant but not the host local offset. Docs state this explicitly; tests use a fixed injected aware clock and compute the expected local conversion rather than assuming the test host is non-UTC. No secret host metadata beyond the current time/local offset is exposed.
- **Bounded formatting:** token scanning and backslash escaping are implemented by the adapter (not arbitrary host `strftime` locale behavior); ISO input, pattern, and result lengths are bounded, so a pathological pattern cannot allocate unbounded output. Literal token-looking text is explicitly escaped with `\` rather than relying on ambiguous replacement order.
- **Error boundary:** malformed/empty input, invalid calendar values, invalid pattern escapes -> catchable `ValueError`; wrong types/arity/keywords -> catchable `TypeError`; date arithmetic outside `0001..9999` or unrepresentable durations -> catchable `OverflowError`; length limits -> uncatchable `ExecutionLimitError`; clock contract violations -> catchable `TypeError`/`ValueError`, and an unexpected exception from the trusted clock callback -> catchable `RuntimeError` with a constructed sanitized message. No file/network access.
- **No timers/sleep**, avoiding blocking calls and denial-of-service vectors.

#### 6. Required tests (implemented)

- Injected fixed aware clock: a clock returning a non-UTC offset (for example `+03:00`) on a host in any local zone yields `now()` equal to `clock_value.astimezone()` (derived dynamically, not hard-coded to a non-UTC host offset) and `now_utc()` equal to the same instant in `+00:00`; verify both denote the same instant. Also test on the actual host local zone, including when the host is UTC. Assert microseconds are truncated, not rounded.
- Clock contract: callable returning non-`datetime` -> catchable `TypeError`; naive `datetime` -> catchable `ValueError`; callback raising an exception -> catchable `RuntimeError` with sanitized message and no raw host text; clock called once per individual `now()`/`now_utc()` call (counting callback); two separate calls are independent. Test host-timezone-change behavior through a mocked/patched conversion boundary (or documented platform mechanism) to prove no AkuuPy offset cache: subsequent `now()` uses the new local rules while `now_utc()` stays UTC. Do not make CI depend on changing the machine timezone.
- Parsing/formatting: date-only, minute precision, second precision, `Z`, positive/negative/zero offsets, offset normalization, whitespace rejection; all tokens `YYYY`, `MM`, `DD`, `HH`, `mm`, `SS`, `OFFSET`; literal text and case sensitivity (`MM` month vs `mm` minute); `\YYYY`, `X\MM`, `\\`, `\\YYYY`, `\a`; trailing single `\` -> `ValueError`; unmatched/non-token text literal; leap day; year boundaries; invalid calendar dates (`2026-02-29`, month 13, hour 24, second 60), invalid offsets, fractional seconds rejected, malformed/empty strings, overlong input/pattern -> `ExecutionLimitError`, formatted result over a small `max_sequence_length` -> `ExecutionLimitError`.
- Naive/date-only consistency: `format("2026-12-27", "YYYY-MM-DD HH:mm:SS OFFSET")` -> `2026-12-27 00:00:00 +00:00`; naive date-time formats with `+00:00`; `add` and `diff` treat both as UTC and `add` returns full `+00:00` output; no host local conversion occurs in any of these functions.
- Arithmetic: positive/negative/zero days/hours/minutes/seconds; leap-year transitions; fixed-offset preservation (input offset unchanged; no local timezone database conversion); date-only/naive input; result at year `0001-01-01`/`9999-12-31` and one second beyond -> catchable `OverflowError`; huge integer durations -> `OverflowError`; bool/non-int/float/string values -> `TypeError`; duplicate/unknown keyword errors; wrong arity.
- Differences: date-only, naive vs aware, same instant with different offsets -> 0, positive/negative order, leap day, cross-year, invalid inputs; return type is plain `int`; wrong arity/types.
- Security/containment: returned values are plain strings/ints; no host attributes available on them (e.g. `.__class__` remains blocked); no raw Python exceptions leak; module mutation (`waqti.now = ...`, `del`) remains uncatchable `UnsupportedFeatureError`; limits uncatchable.
- Regression: standard library import works; namespace assignment/deletion (e.g. `waqti.now = ...`, `del waqti.now`) rejected with existing uncatchable `UnsupportedFeatureError`; no new builtins/keywords; existing 359 tests pass.

#### 7. Documentation and example requirements (implemented)

- README API table with accepted ISO grammar, `now()` = configured instant converted to host local zone vs `now_utc()` = same instant in UTC, host-timezone-change behavior, date-only/naive = UTC every function, format token plus backslash escape grammar, `add` keyword arguments and `OverflowError` range, `diff` sign convention, fixed caps, and scope limits (no fractional seconds, months/years, timezone database, sleep).
- New `examples/stdlib/time.ak` that uses `format`, `add`, `diff` and deterministic literals; do not make an example depend on current wall-clock output. A separate small API example or README snippet shows `now()`/`now_utc()`.
- Update SECURITY/architecture limitations (host clock dependence, no timers, no filesystem or network access).
- `CHANGELOG.md` entry during implementation.

#### 8. Backward compatibility risks

- **Very low:** new module only; no existing names conflict (`stdlib.waqti`; local `waqti.ak` remains importable as `soo_geli waqti`).
- **Semantics risk to document:** naive/date-only inputs treated as UTC; only `now()` uses host local zone; second precision; ISO-only parsing; literal token text requires `\` escaping. These are explicit 0.5.0 contracts, not Python `datetime`/`strftime` drop-in behavior.

#### 9. Dependencies

- Python standard library only: `datetime` (internally), `re` if needed for strict validation. No third-party timezone package, no filesystem or network modules. No external timezone database beyond host `datetime.astimezone()` for local offset.

---

### 6.3 JSON Support — `stdlib.json` (pure in-memory)

**Feasibility:** Medium to **High** complexity because parsing/serialization is exposed to adversarial, malformed, deeply nested, cyclic, and large data. Recommended for 0.5.0 as a **pure in-memory** module with strict bounded adapters around Python's stdlib `json`. Parse uses an authoritative iterative structural pre-scan before host parsing; stringify uses a validation pass and bounded incremental escaping/emission. It has no file helpers and no filesystem capability.

#### 1. Existing support (confirmed)

- **None in `.ak`.** No JSON parse, stringify, or JSON file API exists.
- Python's `json` is used only by the host CLI to print `check --json` diagnostics (`akuupy/cli.py:16-17,244-265`), and by `Diagnostic.to_dict()` callers/tests. It is not reachable from `.ak`.
- Existing `Diagnostic` output is JSON-serializable by design, but that is host tooling, not a language module.
- No bytes type, no streaming API, and no custom encoder/decoder hooks in the language.

#### 2. Missing capabilities (confirmed gaps)

- Parse JSON text into AkuuPy primitives/containers.
- Serialize AkuuPy data to JSON text.
- Handle malformed JSON, duplicate/non-finite/oversized/deeply nested data, and cyclic values safely.
- Enforce parse-side structural/string/digit limits before `json.loads` allocates the parsed structure, and enforce stringify output limits before creating oversized escaped output.
- Keep JSON conversion free of host object exposure and unbounded allocation/recursion.
- **Not in 0.5.0:** JSON file reading/writing (`json.read`, `json.write`) and every filesystem-dependent JSON operation are deferred (Sections 5.4 and 6.4.1).

#### 3. Recommended API and syntax (approved; implemented)

Import:

```akuupy
soo_geli stdlib.json as json
```

Public exports:

| Function | Signature | Behavior |
| --- | --- | --- |
| `parse` | `json.parse(text)` → nullable/bool/int/float/str/list/dict | Strictly parse an exact `str` JSON text into AkuuPy values. Dict keys are `str`; arrays become `list`; objects become `dict`; insertion order preserved. Input over `max_chars` -> `ExecutionLimitError` before scan. The authoritative pre-scan rejects pre-scan depth/node/key/container/decoded-string/integer-digit limit violations with `ExecutionLimitError` before `json.loads`; malformed/trailing/duplicate/non-finite content -> `ValueError`; bounded integer bit check per rules below. |
| `stringify` | `json.stringify(value, *, indent=None)` → `str` | Serialize an AkuuPy JSON-compatible value to text. `indent` is `None` or an exact `int` (not `bool`) in `0..16`. Output is `ensure_ascii=False`, `allow_nan=False`, no key sorting, insertion order preserved; non-finite floats/cycles/invalid `indent` range -> `ValueError`; unsupported values/keys or wrong `indent` type -> `TypeError`; structural/value/output limits -> `ExecutionLimitError` per the rules below. Emission is incremental into a bounded buffer; no full escaped intermediate is created. |

**No filesystem helpers in 0.5.0:** `stdlib.json` exports only `parse` and `stringify`. `json.read`, `json.write`, and any other filesystem-dependent JSON operation are **not** exported, not registered, and not implemented in partial form. The module opens no paths, exposes no file handles, introduces no filesystem capability, and does not depend on `stdlib.fayl` (which is itself unavailable). Any future JSON file helper requires a separate approved filesystem design meeting Section 5.4.

**Shared JSON limit definitions:**

- `max_chars` counts Unicode code points (`len(str)`) of the JSON input `str` or of the serialized output `str`, not UTF-8 bytes.
- `max_depth` counts container nesting only: a root scalar has depth `0`; a non-empty or empty array/object at root has depth `1`; nested containers increment. Valid configured range is `1..128`.
- `max_nodes` counts every JSON value (root scalar/container, each array element, each object member value) as one node, and every object key as one additional node. Examples: `null` = 1 node; `[1, 2]` = 3 nodes; `{"a": 1}` = 3 nodes (object + key `"a"` + value `1`).
- Effective string bound for both parsed and stringified string values **and object keys** is `min(JsonPolicy.max_string_length, limits.max_sequence_length)` code points. Effective container bound is `limits.max_sequence_length` entries for each `list`/`dict`.
- Integer bound: decimal digits excluding the sign must be `<= JsonPolicy.max_integer_digits` (policy hard cap `4_300`) **and** bit length must be `<= limits.max_integer_bits`; violation is `ExecutionLimitError`. Decimal parsing/formatting for JSON integers is implemented internally in chunks and must **not** depend on the host's `sys.int_max_str_digits` setting (which may be lower than the policy cap), so behavior within the policy cap is deterministic across host configurations.
- Serialized output length must be `<= min(JsonPolicy.max_chars, limits.max_sequence_length)` code points; violation is `ExecutionLimitError`.

**Enforcement stages and Phase 2C resource-boundary decision:**

- **Parse stages:** exact `str` + `max_chars` check -> authoritative iterative structural pre-scan (strict grammar + depth, value/key nodes, container lengths, decoded string/key lengths, integer digits) -> only if the pre-scan passes, `json.loads` within the pre-validated caps (duplicate-key rejection in `object_pairs_hook`, float-overflow rejection in `parse_float`, `parse_constant` backstop, bounded integer conversion) -> iterative post-parse invariant validation as defense-in-depth only. Host-parser allocations occur within the caps already pre-validated; post-parse checks are never credited with preventing allocations that `json.loads` already made.
- **Stringify stages:** type/indent/finite/value checks -> iterative pre-emission validation (cycles, depth, nodes, string/key/container lengths, integer digit/bit bounds) -> bounded incremental emission that checks remaining output budget before every append and discards the partial internal buffer on limit.
- **Option A selected; Option B evaluated and rejected.** Option B would reclassify post-parse node/string/container checks as acceptance limits and rely on an immutable upper ceiling on `max_chars`. That still permits `json.loads` to allocate the parsed structure up to a coarse raw-input ceiling, ignores tighter configured `max_nodes`/`max_string_length` bounds until after allocation, and weakens those policy fields from pre-allocation gates to after-the-fact acceptance checks. Option A enforces the exact configured caps before host parsing with one iterative, non-allocating pre-scan, so it provides the stronger resource boundary and is selected. Because Option A enforces configured caps before host parsing, Revision 4 adds no separate immutable `max_chars` ceiling; `JsonPolicy` remains trusted embedder configuration (Section 4.2).

**Strict parsing rules (approved; implemented):**

1. `text` must be exact `str` (`TypeError` otherwise). If `len(text) > max_chars` -> `ExecutionLimitError` before scanning or parsing. Empty/whitespace-only text -> catchable `ValueError` from strict JSON syntax.
2. **Authoritative iterative structural pre-scan (before `json.loads`):** before invoking Python's `json.loads`, perform one iterative left-to-right scan over the exact input. It uses an explicit context stack bounded by `max_depth` (never Python recursion), materializes no parsed containers and no decoded token strings, and validates strict JSON grammar: JSON whitespace, string/escape grammar, number grammar, `true`/`false`/`null`, object/array punctuation, and complete consumption of input (no trailing data). As it scans, it enforces:
   - container depth `<= max_depth`;
   - value nodes + object keys `<= max_nodes` using the documented counting (including the root value, each array element, each object member value, and each object key);
   - array element count and object member count `<= limits.max_sequence_length`;
   - decoded Unicode code-point length of every string value and object key `<= min(max_string_length, limits.max_sequence_length)`;
   - integer-token decimal digits excluding the sign `<= JsonPolicy.max_integer_digits`.
   **String/key length accounting:** decoded lengths are counted in Unicode code points matching Python 3 `json` on the supported runtimes. Literal code points count 1 (including raw lone surrogate code points accepted in Python `str`, matching `json.loads`). Simple escapes (`\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`, `\t`) count 1. A `\uXXXX` escape counts 1, except a high surrogate (`D800..DBFF`) immediately followed by a `\uXXXX` low surrogate (`DC00..DFFF`), which counts 1 combined supplementary code point; a lone surrogate counts 1. `\u` requires four hex digits; invalid escapes, unescaped raw control characters U+0000..U+001F, and unterminated strings are invalid JSON (`ValueError`). Escaped quotes/backslashes do not terminate the string or confuse structural counting. The scanner only advances a bounded counter; it never constructs the decoded string, and it aborts as soon as any bound is exceeded.
   The pre-scan aborts immediately at the first violation: a limit violation -> uncatchable `ExecutionLimitError` before `json.loads`; malformed syntax within limits -> catchable `ValueError`. Only syntactically valid input within all pre-scan caps reaches `json.loads`. Non-standard `NaN`, `Infinity`, and `-Infinity` tokens are not valid JSON and are rejected by this strict grammar as `ValueError`; `parse_constant` remains a host-side backstop. Because the pre-scan is the authoritative allocation gate, post-parse checks must never be described as preventing allocations that `json.loads` has already performed.
3. **Host parse within pre-validated caps — duplicate keys and numeric semantics:** `json.loads` receives only input that passed step 2. `object_pairs_hook` checks decoded key strings for duplicates (so `"a"` and `"\u0061"` collide) and raises `ValueError`; keys are inserted in source order into a plain `dict`. This duplicate check occurs after bounded host decoding and is not relied on for resource limits. `parse_constant` raises `ValueError` if reached (defense-in-depth); trailing data, comments, single quotes, unquoted keys, missing separators, invalid escapes, and unescaped control characters are already rejected by step 2 and remain host-parser backstops.
4. **Integer parsing:** step 2 rejects an integer token over `max_integer_digits` before `json.loads`; `parse_int` repeats the digit-count check defensively before integer conversion. Conversion uses the internal chunked parser and is independent of `sys.int_max_str_digits`. The resulting `int` must also fit `limits.max_integer_bits`, else `ExecutionLimitError`. Because conversion is bounded by the digit/input caps, the bit check is an acceptance check after bounded conversion, not a pre-conversion allocation guarantee. No float conversion is applied to integer tokens, so integers round-trip exactly within the caps.
5. **Float parsing:** `parse_float` converts the token to binary64. If the result is non-finite (`1e400`, `-1e400` overflow to `±inf`) -> `ValueError`; no silent overflow to `inf`/`nan`. Underflow to finite `0.0`/`-0.0` is allowed; `-0.0` sign is preserved. Integer-valued exponent/fraction forms such as `1e3` are floats (`1000.0`), per JSON/Python conventions. The token length is bounded by the pre-scan/input caps; the host `RecursionError` backstop remains mapped to `ExecutionLimitError`.
6. **Post-parse iterative validation (defense-in-depth only):** using an explicit stack (never recursion), re-validate depth `<= max_depth`, node count `<= max_nodes`, every string value/key length `<=` the effective string bound, and every list/dict length `<= limits.max_sequence_length`; any discrepancy -> uncatchable `ExecutionLimitError`. This step is an invariant check only: it does **not** prevent allocations already performed by `json.loads`, and the plan claims no such prevention. Any host `RecursionError` is a backstop mapped to `ExecutionLimitError`; it must not be the primary depth control.
7. Returned values are only `None`, `bool`, `int`, finite `float`, `str`, `list`, and `dict` with `str` keys. No host object, tuple, set, custom instance, or exception is returned or retained by the stdlib module.

**Strict stringify rules (approved; implemented):**

1. Allowed input types exactly: `None`, `bool`, `int`, finite `float`, `str`, `list`, `tuple` (serialized as a JSON array), and `dict` with exact `str` keys. `bool` is handled before `int` and emitted as `true`/`false`. `set`, bytes/bytearray, `AkuuInstance`, `AkuuClass`, `AkuuModule`, functions, exceptions, non-`str` dict keys, and unknown host values -> catchable `TypeError` (no `default` hook, attribute traversal, or custom encoder callback).
2. `indent` must be `None` or an exact `int` that is not `bool`, in `0..16`. `bool`, `str`, `float`, or other types -> `TypeError`; negative or `> 16` -> `ValueError`. Wrong arity/keywords -> `TypeError`. Output formatting semantics match `json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=False, indent=indent)` for supported values: insertion order preserved, no forced `\u` escaping of non-ASCII text, original Unicode characters preserved; control characters are escaped as required by JSON.
3. **Type/finite checks:** non-finite floats (`nan`, `±inf`) -> catchable `ValueError`. Integer values must satisfy both `bit_length() <= limits.max_integer_bits` and a decimal digit count `<= max_integer_digits` (sign excluded), else `ExecutionLimitError`; formatting is performed by the internal chunked formatter independent of `sys.int_max_str_digits`.
4. **Pre-emission iterative validation:** traverse with an explicit stack and an active-path container-identity set. If a container's identity is already on the current active path -> catchable `ValueError` (`cycle`); reused non-cyclic references (same object in two sibling positions) are allowed and serialized each time. Depth greater than `max_depth`, node counter greater than `max_nodes`, any string/key or container length over its effective bound, or integer digit/bit excess -> `ExecutionLimitError`. This validation runs to completion before any output is emitted, so cycle and structural/value limit errors precede any output-cap error and no partial value has been serialized when they occur.
5. **Bounded incremental emission (no intermediate escaped-string blowup):** iterate with an explicit stack and write directly into a bounded internal sink while tracking emitted Unicode code points. The budget is `min(max_chars, limits.max_sequence_length)`. Before appending **any** piece, compute that piece's emitted code-point length; if `emitted + piece_length > budget`, immediately raise uncatchable `ExecutionLimitError`, abort emission, and discard the partial internal buffer. Never append a piece that would cross the cap and never return a partial string. Emission pieces are bounded as follows:
   - **Strings and keys:** escape incrementally one input code point at a time. Each code point produces a bounded piece: 1 code point for ordinary/non-ASCII/lone-surrogate text; 2 ASCII characters for `\"`, `\\`, `\b`, `\f`, `\n`, `\r`, or `\t`; or 6 ASCII characters (`\u00XX`) for the remaining control characters U+0000..U+001F. Check the remaining budget, then append that piece immediately. Do **not** call `json.dumps` on a user string/key and do **not** accumulate an escaped fragment before checking the cap.
   - **Structural text, literals, and indentation:** `{`, `}`, `[`, `]`, `,`, `:`, newlines, indent spaces, and `true`/`false`/`null` are emitted in bounded pieces. `indent <= 16` and depth `<= max_depth <= 128` bound a line's indentation to at most 2,048 spaces; emit indentation in chunks and check the budget for each append rather than prebuilding large whitespace strings.
   - **Numbers:** validated integers are formatted in fixed-size decimal chunks (independent of `sys.int_max_str_digits`) directly into the sink, checking the remaining budget before each chunk; no complete full-length decimal digit string is assembled before the cap check. Binary64 float text is constant-bounded (and already checked finite); compute that small text, check the budget, then append.
   - Pure `json.stringify` returns the completed `str` only after successful emission; its length is guaranteed `<=` the budget, and any cap violation returns no string.
6. **Pure `str` operation:** never expose Python `json` functions/module/classes; only `BuiltinFunction` wrappers returning `str` or AkuuPy containers. Serialization does not UTF-8 encode, does not open files, and does not access the host filesystem. Because no bytes are produced, a lone surrogate in a `str` is emitted unchanged (one code point) by pure `stringify` and does not raise `UnicodeError`; this in-memory behavior is documented and distinct from file encoding, which is not part of 0.5.0.

Examples (implemented):

```akuupy
soo_geli stdlib.json as json

xog = json.parse('{"magac": "Aamu", "xisaab": [1, 2, 3]}')
daabac(xog["magac"], xog["xisaab"][0])

qoraal = json.stringify(xog, indent=2)
daabac(qoraal)
```

#### 4. Implemented module/file structure

- `akuupy/_stdlib/json_support.py` — exports only `parse` and `stringify` (no `read`, no `write`).
- Internal helpers in the same module (split into a private internal helper module only if size warrants it): authoritative iterative structural pre-scan (strict grammar plus depth, node/key, container-length, decoded-string/key-length, and integer-digit counters with no token/container materialization), escape-aware string-length scanner, strict parse callbacks (`parse_constant`, `parse_int`, `parse_float`, `object_pairs_hook`), independent chunked integer parse/format, iterative post-parse invariant validator (defense-in-depth only), and two-pass bounded serializer (pre-emission validation plus incremental escaper/sink). Python's `json` is imported only inside this internal module; `json.dumps` is never called on a complete value or user string/key, and no unbounded intermediate is built.
- `akuupy/_stdlib/__init__.py` — registry entry `"stdlib.json"` (with entries for `"stdlib.xisaab"` and `"stdlib.waqti"` only; no `"stdlib.fayl"` or `"stdlib.http"`).
- No `_io.py`, `_paths.py`, `fayl.py`, or file helper exists. `stdlib.json` has no dependency on any filesystem module.
- No new runtime exception classes required. The pure JSON API uses existing `ValueError`, `TypeError`, and `ExecutionLimitError` (plus the existing uncatchable `UnsupportedFeatureError` for module namespace mutation). It performs no file or encoding I/O, so it does not raise `OSError`, `FileNotFoundError`, `PermissionError`, `UnicodeDecodeError`, `UnicodeError`, or `SecurityError`.

#### 5. Security implications

- **Adversarial in-memory parse input:** before `json.loads`, the authoritative iterative structural pre-scan validates strict grammar and enforces input chars, depth, value/key node counts, container lengths, decoded string/key lengths (escape/Unicode-surrogate aware), and integer decimal digits. It uses an O(depth) explicit stack, no recursion, and no token/container materialization; a limit violation becomes `ExecutionLimitError` before the host parser runs. Only syntactically valid input within those pre-validated caps reaches `json.loads`, so parsed-structure allocations are bounded by the configured caps. Duplicate-key checks, float-overflow rejection (`parse_float`), the `parse_constant` backstop, and integer conversion occur within that bounded host parse. Post-parse iterative validation is **defense-in-depth/invariant verification only and is never claimed to prevent allocations already performed**; host `RecursionError` is only a mapped `ExecutionLimitError` backstop, never the primary depth control. No raw host exception text crosses the boundary.
- **No custom object hooks:** `json.loads` is called with only internal callbacks (`parse_constant`, `parse_int`, `parse_float`, `object_pairs_hook`); no user callbacks, no `default=`, no arbitrary object traversal. Input is exact `str` only.
- **No host object leak:** output uses plain containers/primitives; returned dicts/lists are ordinary AkuuPy-compatible builtins; later member access only sees allowed methods.
- **No filesystem or network surface:** `stdlib.json` has no file/path/stream functions, no file handles, and no filesystem capability; it does not import `_io`/`_paths` and does not depend on the unavailable `stdlib.fayl`. Pure parse/stringify operate only on in-memory `str`/containers and cannot read, write, or open host paths. Its only host resources are CPU/memory for in-memory parsing/serialization, bounded by `JsonPolicy` and interpreter limits. This is the Project Lead-approved scope (Section 5.4); 0.5.0 makes no filesystem sandbox claim.
- **Serialization safety:** validation runs before emission and catches cycles and structural/string/container/digit excess first. Emission then escapes strings incrementally one code point per bounded piece, writes structural/indent text in bounded chunks, and writes integer decimal digits in fixed-size chunks, checking the remaining output budget before **every** append. It never calls `json.dumps` on a complete value or user string/key and never builds an unbounded escaped fragment or full-length decimal digit string before the cap check; a cap violation aborts and discards the partial internal buffer. There is no output file target in 0.5.0, so there is no pre-open file-preservation or atomic-write behavior to specify; those concerns move with the deferred `json.write`.
- **Independent integer handling:** the pre-scan and `parse_int` check digit counts before conversion; decimal parse/format is chunked and independent of `sys.int_max_str_digits`; the bit cap is checked after the bounded integer conversion. Stringify validates digit/bit bounds before chunked emission. This avoids host-configuration-dependent acceptance or failure.
- **Resource interaction:** effective container/string bounds are the minimum of `JsonPolicy` and `ExecutionLimits.max_sequence_length`; output chars honor `min(max_chars, max_sequence_length)`; huge integers respect both `max_integer_digits` and `max_integer_bits`; host JSON calls are not preemptible (same limitation as other host C calls). The pre-scan and bounded emission constrain allocation, not CPU preemption; configured policy caps are trusted embedder limits, not an OS memory quota. Post-parse checks are not an allocation guarantee.
- **Error hygiene:** malformed input/duplicate/non-finite/cycle -> catchable `ValueError`; unsupported type/key or wrong `indent` type -> catchable `TypeError`; invalid `indent` range -> catchable `ValueError`; structural/value/output caps -> uncatchable `ExecutionLimitError`; no file/decode/encode errors exist in this module. Messages name the high-level JSON reason without raw host exception text or content dumps.

#### 6. Required tests (implemented)

- Valid `parse`: `null`/`True`/`False`, integers/floats, escaped/Unicode strings (Somali/Arabic/emoji), nested objects/arrays, empty containers, whitespace; expected Python-native AkuuPy types; dict keys strings; `-0.0`, integer-valued exponent/fraction tokens (`1e3` -> `1000.0`), and exact large integers within caps.
- Round-trip: `parse(stringify(value)) == value` for JSON-native supported values (`None`, `bool`, `int`, finite `float`, `str`, `list`, `dict` with exact `str` keys; document float/JSON representation nuances); a `tuple` serializes as an array and parses back as a `list`, so compare against the expected list conversion rather than tuple equality; `indent=None/0/2/4/16`; insertion order; Unicode preserved without forced `\u` escaping; exact bool/int distinction; `-0.0` preserved; canonical output matches `json.dumps(..., ensure_ascii=False, allow_nan=False, indent=indent)` for supported values.
- Malformed JSON: empty/whitespace-only, trailing data, missing commas/colons, bad escapes, unescaped control chars, single quotes, comments, unquoted keys, `NaN`/`Infinity`/`-Infinity`, invalid number forms, duplicate keys including escaped-equivalent keys (`"a"` vs `"\u0061"`), `1e400`/`-1e400` overflow; catchable `ValueError`, never raw host errors. Invalid grammar and non-standard constants are rejected by the pre-scan before `json.loads`; duplicate keys and float overflow are rejected during the bounded host parse. Raw lone surrogate code points inside strings count as one code point each and match `json.loads` length semantics.
- Unsupported values/types: non-`str` parse input; stringify `set`, bytes, instance, class, module, function, exception, dict with non-`str` key, mixed unsupported nested values -> `TypeError`; cyclic list/dict/tuple through self/mutual references -> `ValueError`; reused non-cyclic shared references succeed; non-finite float -> `ValueError`; `indent` bool/string/float -> `TypeError`, negative/>16 -> `ValueError`; wrong arity/keywords -> `TypeError`.
- **Authoritative pre-scan and pre-allocation gates:** for each pre-scan cap, accept exactly at the boundary and reject at cap + 1 with uncatchable `ExecutionLimitError` while asserting via mock that `json.loads` is not called: `max_depth`; `max_nodes` (root scalar/container, array elements, object keys + member values using documented counting); array/object container length over `limits.max_sequence_length`; decoded string/key length over `min(max_string_length, max_sequence_length)`; integer decimal digit count over `max_integer_digits`. Input over `max_chars` is rejected before scanning. Brackets/braces/escaped quotes inside strings do not affect structural counts, node counts, or depth. A valid within-cap corpus reaches `json.loads` and returns expected values. Malformed input whose over-depth/limit is encountered before a syntax error -> `ExecutionLimitError`; malformed input within limits -> `ValueError`. Post-parse validation tests cover invariant/defense behavior only; no test or documentation claims it prevented allocations already made.
- **Pre-scan string/escape length accounting:** literal BMP, non-ASCII, and astral code points each count 1; simple escapes (`\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`, `\t`) count 1; `\uXXXX` BMP and lone-surrogate escapes count 1; a high-surrogate `\u` escape immediately followed by a low-surrogate `\u` escape counts 1 combined code point; a high surrogate followed by non-low text/escape counts separately (for example high + `A` = 2); escaped quotes/backslashes do not terminate the string; invalid `\u` hex, invalid escapes, raw control characters, and unterminated strings -> `ValueError`. Compare decoded-length expectations against `len(json.loads(...))` for valid strings within caps. Verify object keys are measured by decoded length (for example `"\u0061"` counts 1; a control-character escape counts 1 despite six/raw spelling) and enforce the effective minimum string bound.
- Integer digit handling: parse and stringify accept exactly `max_integer_digits` digits and reject `max_integer_digits + 1` with `ExecutionLimitError`; sign excluded; parse pre-scan rejects over-digit integers before `json.loads`, and `parse_int` repeats the check defensively; enforce `limits.max_integer_bits` with small custom limits; simulate/force a lower `sys.int_max_str_digits` (restored safely in test teardown) and verify independent chunked behavior within policy cap; `1e400` is `ValueError`, not `ExecutionLimitError`. Document that the bit cap is checked after bounded integer conversion.
- Other limits: input over `max_chars`; node count at/over `max_nodes` for both parse and stringify using documented counting (including keys); `max_depth`/string/key/container limits; verify all are uncatchable `ExecutionLimitError`.
- **Bounded stringify escaping/emission:** for values within caps, compare exact output against `json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=False, indent=indent)` as a test oracle (including `indent=None/0/2/4/16`, insertion order, `-0.0`, tuples, Unicode/astral text, lone surrogates). With a small custom output cap, accept exactly at the cap and reject cap + 1 with `ExecutionLimitError`, returning no string. Use adversarial strings of quotes, backslashes, and control characters (for example repeated U+0000 -> six output characters per input code point) whose decoded length is within bounds but escaped length exceeds the cap; assert the bounded sink never records more than the cap, a character expansion that would cross the cap is rejected before append, and no full `json.dumps` call is made on a user value/string/key. Cover multi-chunk integer formatting near the cap (no complete digit string assembled first), indentation at `indent=16`/depth boundary charged against the budget, fixed literal float formatting charged before append, and partial-buffer discard on failure.
- **Stringify validation-before-emission:** with a tiny output cap, a cyclic value that is otherwise within structural caps still raises `ValueError` (not `ExecutionLimitError`); depth, node, string/key, container, and integer digit/bit limit violations raise `ExecutionLimitError` before any emission begins; non-finite floats and unsupported types still map as specified.
- Pure in-memory / no filesystem surface: `json.read` and `json.write` are not exported and are not callable; importing/calling pure parse/stringify performs no filesystem access (mock host open/OS functions to assert none are called); importing `stdlib.json` has no dependency on `stdlib.fayl`, and `soo_geli stdlib.fayl` raises catchable `ModuleNotFoundError`; no filesystem policy or file CLI flag exists; lone surrogate in pure `stringify` is emitted as a `str` without encoding or `UnicodeError`.
- Security/containment: JSON values expose no host methods/dunder attributes; `json.parse = ...`, `json.stringify = ...`, and `del json.parse` are rejected with existing uncatchable `UnsupportedFeatureError`; no host `json` module/functions/classes are reachable; no raw host exception text leaks.
- Regression: existing 359 tests; allowlists unchanged; default interpreter allows pure JSON with no file or network access.

#### 7. Documentation and example requirements (implemented)

- README JSON section: supported types table, strict parse rules (authoritative structural pre-scan before `json.loads` enforcing depth/nodes/keys/container/decoded-string/integer-digit limits; duplicate keys, non-finite constants, trailing data, bounded integers independent of `sys.int_max_str_digits`), clear distinction that post-parse validation is defense-in-depth only and does not prevent prior host allocation, limits (`JsonPolicy` defaults + interpreter limits, node counting, output caps), bounded incremental stringify escaping/emission (no full `json.dumps` value/string or unbounded intermediate), `indent` and canonical output behavior, cycle/shared-reference semantics, error/catchability table, pure in-memory scope, and an explicit statement that `json.read`/`json.write` and all JSON file helpers are **not available in 0.5.0**. Examples use strings only.
- New `examples/stdlib/json.ak` (pure parse/stringify, deterministic output, no file access required). No JSON file example is shipped in 0.5.0.
- Security/limitations update for pre-parse resource gating, post-parse defense-in-depth (no allocation-prevention claim), recursion/depth/resource attacks, bounded incremental serialization, pure in-memory scope, and no filesystem/network access from JSON.
- `CHANGELOG.md` entry during implementation.

#### 8. Backward compatibility risks

- **Low:** new namespaced module; no existing JSON language API.
- **Strictness choices:** rejecting duplicate keys, non-finite constants, and non-finite float overflow may differ from Python `json.loads` defaults; deliberately documented and tested. `allow_nan=False` prevents non-standard JSON output. Integer acceptance is governed by `JsonPolicy.max_integer_digits` plus `max_integer_bits`, not host `sys.int_max_str_digits`.
- **Pre-scan/grammar parity (implementation risk):** the authoritative pre-scan must match strict JSON grammar, string decoding length (escapes, Unicode surrogate pairing/lone surrogates), number tokens, and structural counting exactly; a false accept could overrun policy caps and a false reject would break valid JSON. Mitigate with the full-grammar iterative scanner, no token materialization, differential valid/invalid corpus tests against `json.loads` within caps, and explicit escape/surrogate boundary tests. This is an acceptance blocker, not an acceptable approximation.
- **`max_sequence_length` coupling:** JSON results and serialized output honor existing sequence limits; users with small custom limits see corresponding JSON limits. This is intentional and must be documented.
- **No `default=`/custom hooks:** AI/learner code expecting arbitrary object serialization gets a clear `TypeError`, preserving the no-host-objects boundary.
- **No file helpers in 0.5.0:** code expecting `json.read`/`json.write` will not find them; documentation states they are deferred until a future approved filesystem design. `stdlib` namespace reservation has the same low risk as for other stdlib leaves.

#### 9. Dependencies

- Python standard library only: `json` internally, plus pure-Python iterative pre-scan and bounded incremental emitter helpers in the internal module. No third-party JSON library, no new dependency, no filesystem/OS/path modules, no network modules.

---

### 6.4 Deferred stdlib modules (not in 0.5.0)

The Project Lead approved **Option A: Defer filesystem capabilities** for 0.5.0. Neither of the following areas is registered, implemented, or partially available. `soo_geli` of any unavailable `stdlib.*` name raises catchable `ModuleNotFoundError` only when executed; static `check` continues to accept valid dotted import syntax without loading imports.

#### 6.4.1 Filesystem — `stdlib.fayl` and JSON file helpers (deferred entirely)

- **Nothing filesystem-related ships in 0.5.0:** no `akuupy/_stdlib/fayl.py`, no `_paths.py`/`_io.py`, no `FilePolicy`, no `json.read` or `json.write`, no filesystem-dependent JSON operation, no `--file-root`/`--allow-file` CLI flags, and no filesystem example or filesystem test suite.
- `soo_geli stdlib.fayl`, aliases, and any submodule spelling raise catchable `ModuleNotFoundError`; they never raise `SecurityError` and never fall back to local files.
- `stdlib.json` exposes only `parse` and `stringify`. Accessing `json.read` or `json.write` fails via the interpreter's existing missing-attribute behavior; there is no filesystem capability for them to use.
- The full decision rationale and the technical conditions required before filesystem support can be reconsidered are recorded in Section 5.4. AkuuPy 0.5.0 provides no filesystem sandbox and makes no such claim.

#### 6.4.2 Networking — `stdlib.http` (deferred entirely)

**Feasibility:** A safe HTTP client is feasible in principle, but **not appropriate for 0.5.0**. All network capability is deferred to a later milestone (0.6.0 or later) under a separate approved plan and threat model.

0.5.0 boundary:

- `soo_geli stdlib.http`, aliases, and submodule spellings raise catchable `ModuleNotFoundError`; they never raise `SecurityError` and never fall back to local files.
- No `http`, `urllib`, `socket`, `ssl`, or network functions exist in stdlib exports/builtins; no network API, attribute, CLI flag (`--allow-network` or similar), or runnable network example exists.
- Default interpreter/CLI performs no network I/O from stdlib. Documentation clearly states networking is **not included** in 0.5.0.

Minimum safeguards required in any future approved networking plan (illustrative roadmap, not implemented):

- Explicit opt-in egress policy and origin allowlist (scheme + host + port); HTTPS required by default; reject credentials in URLs and non-HTTP(S) schemes (`file:`, `ftp:`, `data:`, `gopher:`, `unix:`); malformed/control-character URLs rejected.
- SSRF/DNS safety: resolve and validate all IPv4/IPv6 addresses against loopback, private, link-local, multicast, unspecified, reserved, and cloud metadata ranges unless explicitly allowed; address DNS rebinding/pinning; no arbitrary port probing beyond allowlist.
- TLS certificate and hostname verification always on; no disable-verification flag exposed to `.ak`; defined minimum TLS version; no custom trust store exposed to `.ak`.
- Redirects off by default or capped and revalidated every hop against the same origin/IP/scheme policy; never forward sensitive headers across origins.
- Required finite connect/read/total timeouts; capped URL length, header count/bytes, body bytes, and decompressed bytes; streaming reads with explicit max+1 checks; no unbounded `read()`.
- Controlled response representation only (status `int`, selected headers `dict`, validated body text `str`, safe metadata) — never socket/response/connection objects or host callbacks. No bytes type or streaming body objects in 0.5.0; a future plan must decide text-only/encoding policy.
- No ambient proxy/environment config, credentials/cookies/auth stores, or `.netrc`; no automatic retrying that amplifies traffic; avoid reflecting secrets in errors; consider request-count/output limits.
- Offline deterministic tests with a mock transport and explicit loopback-only policy; verify allowlist, DNS/IP rejection, redirects, TLS failure, timeouts, size caps, malformed responses, no proxy/env use, and no raw host objects. The interpreter `max_steps` cannot preempt a blocking network call; host-enforced socket timeouts and documented OS/process isolation are prerequisites. No OS-sandbox claim.

Required 0.5.0 tests for the deferred-network boundary:

- `stdlib.http` (and aliases/submodules) import raises catchable `ModuleNotFoundError`; no network symbols/functions in stdlib exports or builtins; no network CLI/API flag exists.
- Existing module security tests remain green; documentation lists networking as deferred; no accidental network promise appears in README API tables.

Dependencies for 0.5.0: none; no network code or host imports added. Future networking may use Python standard library HTTP/TLS/URL facilities only if separately approved; no third-party network client.

---

## 7. Consolidated comparison and feasibility

| Area | Proposed language module | 0.5.0 decision | Complexity (if/when built) | Host capability in 0.5.0 | Default access in 0.5.0 | Primary risk/consideration |
| --- | --- | --- | --- | --- | --- | --- |
| Date & time | `stdlib.waqti` | **Include** | Medium | Host clock + local timezone for `now()` (no filesystem/network) | Allowed (pure strings/ints; clock read) | Host timezone/DST nondeterminism, naive/date-only UTC convention, format escape ambiguity |
| Math | `stdlib.xisaab` | **Include** | Low–Medium | None (pure computation) | Allowed | Numeric domain/NaN/Infinity/overflow errors, bool/type confusion |
| JSON | `stdlib.json` | **Include — pure in-memory only** | **High** | None beyond in-memory parser/serializer | Allowed (no file helpers) | Recursion, resource exhaustion, huge integers, malformed data, cycles, output-size allocation |
| File handling | `stdlib.fayl` + JSON file helpers | **Deferred — NOT in 0.5.0** (Option A approved) | High (if built) | None in 0.5.0 | **Unavailable**; import raises catchable `ModuleNotFoundError`; JSON has only `parse`/`stringify` | Race-free confinement unresolved with portable Python checks; requires native race-resistant backend or OS-level isolation (Section 5.4) |
| Networking | `stdlib.http` | **Defer** to later milestone | High–Very High (if built) | None | **Unavailable**; import raises catchable `ModuleNotFoundError` | SSRF, TLS, redirects, timeouts, exfiltration, resource exhaustion |

The three included modules are implementable with Python standard library only and no new keywords, builtins, AST nodes, exception classes, or dependencies. The only new host-side configuration is `StdlibPolicy` (JSON bounds and an optional trusted clock), which grants no filesystem or network capability. Filesystem and networking capabilities are entirely outside 0.5.0; adding either later requires a separate approved plan.

---

## 8. Test strategy

### 8.1 Baseline preservation

- Keep all 359 existing tests and all 14/13 example checks in the verification loop during implementation.
- **Historical baseline vs. implementation verification:** the 359 tests, 14 static example checks, and 13 runnable examples were verified in the Phase 1 audit against AkuuPy 0.4.0 and were **not** re-run in Phase 2A, Phase 2B, or Phase 2C. No tests were added, edited, skipped, or removed in Phase 2A/2B/2C. During the subsequent authorized implementation phase, all 359 retained tests plus 112 new tests were run fresh (471 passing), and all 17 examples were checked (16 runnable); see Section 1.1.1.
- During implementation, update only version/hint assertions that explicitly encode the current version (e.g. `tests/test_v04_features.py:129-139`, `tests/test_cli.py:68-71`, `tests/test_v02_features.py:1944-1945`, and the `0.4.0` text in `akuupy/errors.py` `_UNSUPPORTED_HINT` / tests around `tests/test_v04_features.py:252,671`). No test deletion, skipping, weakening, or silent reclassification. Record these updates in the changelog like prior releases.
- Keep exact security tests: `BUILTIN_NAMES` 25, `_METHOD_ALLOWLIST` six types unchanged, 21 keywords, 31 exception classes, `check` no-execution/no-import guarantee, uncatchable `SecurityError`/`ExecutionLimitError`/`UnsupportedFeatureError`, default no host data-file/network access from stdlib.
- Existing tests for local module loading/path confinement and module immutability remain untouched; they continue to cover pre-existing interpreter behavior, not a data-file API.

### 8.2 New test module and helpers

Add `tests/test_v05_features.py` (following one test module per release convention), or split only if size becomes unwieldy (`test_v05_stdlib.py` is acceptable if documented). Use table-driven `unittest` + `subTest`, `io.StringIO`, `unittest.mock` for parser short-circuit/clock/host-I/O absence checks, and an injected fixed aware clock. No filesystem fixtures or platform file-permission tests are needed because no filesystem module is in scope. Target roughly **100–140 new tests** across classes:

| Group | Target coverage |
| --- | --- |
| Infrastructure / imports | `stdlib.*` aliases/dotted namespace, exact three-leaf registry (`xisaab`, `waqti`, `json`), unknown/`stdlib` root/`stdlib.fayl`/`stdlib.http` -> catchable `ModuleNotFoundError`, reserved priority/non-fallback, read-only modules -> `UnsupportedFeatureError`, `JsonPolicy`/`StdlibPolicy` validation, no new builtins/keywords/exception classes, interpreter reuse/reset, `json.read`/`json.write` absent |
| Math | constants, exact type/bool rules, all functions, domain/overflow/NaN/Infinity table, int-bit limit, read-only, local `xisaab` regression |
| Time | injected clock local/UTC conversion, host-zone-change mock, clock callback error mapping, ISO grammar, backslash format escaping, date-only/naive consistency, add/diff, boundaries/leap years/offsets, error mapping, limits |
| JSON (pure) | parse/stringify/round-trip, malformed/strict cases, authoritative pre-scan before `json.loads` (depth, nodes/keys, container lengths, decoded string/key lengths including escapes/surrogate pairs, integer digits) with parser-not-called mocks, escape/surrogate boundary accounting, independent integer digits/bits vs `sys.int_max_str_digits`, cycle/shared refs, validation-before-emission precedence, bounded incremental escaping/emission at the output cap (no full `json.dumps` call or unbounded intermediate), depth/nodes/char/bit/sequence limits, lone-surrogate pure in-memory behavior, no host I/O or file helpers, module immutability |
| CLI | existing `run` with stdlib examples, no new file/network/JSON/clock flags, existing usage behavior unchanged, `check` static-only for stdlib imports and unchanged `check --json` schema, trace/stdout/stderr preservation |
| Deferred import/absence boundary | `stdlib.fayl`/`stdlib.http` import failure at runtime, no fayl/http symbols or file/network operations in stdlib exports, no `FilePolicy`/file CLI flags/public file APIs introduced, default stdlib calls perform no data-file or network I/O |

New tests cover only the three approved modules plus their import, error, security, resource-limit, and deferred-absence contracts. No tests are planned for filesystem operations or `stdlib.fayl` implementation internals.

**Implemented result (2026-12-28):** `tests/test_v05_features.py` contains **112 tests** across the target groups above; fresh execution results are in Section 1.1.1.

### 8.3 Required categories per module (mapping to prompt)

Every new module must cover normal operations, invalid inputs, malformed data (time/JSON), resource limits, security boundary tests, and regression tests. Specific cases are listed in each module's “Required tests” subsection above.

Filesystem-specific categories from Revision 2 — missing data files, host permission failures, invalid UTF-8 file decoding, file byte caps, path traversal/absolute paths, symlink/junction/reparse rejection, TOCTOU ordering, and partial-write behavior — are **not applicable and removed**, because `stdlib.fayl`, `json.read`, `json.write`, and all filesystem-dependent JSON operations are deferred from 0.5.0.

### 8.4 Verification commands for implementation phase

```console
python -m unittest discover -s tests -t . -v
python main.py --version
python -m akuupy --version
python -m compileall -q akuupy tests main.py
# all examples check; runnable examples run (with input for hello.ak)
python main.py check examples/<every>.ak
python main.py run examples/stdlib/<example>.ak
```

**These commands were planned for the authorized implementation phase and were run fresh on 2026-12-28; results are in Section 1.1.1.** They were not run in Phase 2A, Phase 2B, or Phase 2C; the baseline results in Section 1.1 are from the earlier Phase 1 verification. Release archive verification remains a separate release-phase activity and was not performed; no archive/version/tag changes were made in the implementation phase.

---

## 9. Implementation phases in dependency order (approved; Phases 1–5 implemented, release-stage steps not performed)

Each phase must end with the full existing suite green and add focused tests for that phase. No phase may weaken existing boundaries or add dependencies.

| Phase | Scope | Why this order | Estimated complexity |
| --- | --- | --- | --- |
| **Phase 0** | Project Lead final review/sign-off of Revision 4 (Option A scope decision already recorded in Section 5.4; Phase 2C JSON resource-boundary correction included); resolve any remaining naming/API decisions in Section 11.2. | Locks scope and contracts before implementation. | Review only |
| **Phase 1** | Stdlib infrastructure: `_stdlib/` package, `JsonPolicy`/`StdlibPolicy` validation, `AkuuModule` read-only exports, registry/import resolution for exactly `stdlib.xisaab`, `stdlib.waqti`, `stdlib.json`; tests for namespace/read-only (`UnsupportedFeatureError`)/unknown and deferred imports (`ModuleNotFoundError`, including `stdlib.fayl` and `stdlib.http`)/no allowlist changes. | All modules depend on the virtual namespace and policy plumbing; no host filesystem or network capability is added. | Medium (≈2–3 engineer-days) |
| **Phase 2** | `stdlib.xisaab` math module + tests + docs snippets. | Pure, lowest risk; validates registry/`BuiltinFunction`/module export design end-to-end. | Low–Medium (≈1 day) |
| **Phase 3** | `stdlib.waqti` ISO time API + clock injection + tests. | Pure/controlled values; depends only on policy `clock`; builds error/formatting patterns. | Medium (≈1.5–2 engineer-days) |
| **Phase 4** | `stdlib.json` pure in-memory strict parse/stringify with authoritative iterative structural pre-scan before `json.loads` (depth, nodes/keys, container/decoded-string lengths, integer digits), independent chunked integer conversion, iterative post-parse defense-in-depth validation, cycle detection, pre-emission validation, bounded incremental escaping/emission, adversarial tests. | Pure JSON can be reviewed independently; no file-layer dependency; highest in-memory adversarial surface. | High (≈4–5 engineer-days) |
| **Phase 5** | CLI verification (no new flags), docs (`README`, `SECURITY`, `CONTRIBUTING`, architecture/project layout), examples `examples/stdlib/math.ak`, `time.ak`, `json.ak`, changelog/version prep. | Documentation and examples after contracts stabilize; verify CLI is unchanged and deferred imports fail as documented. | Medium (≈1–1.5 engineer-days) |
| **Phase 6** | Full regression, archive/release preparation, owner-approved release workflow. | Separate release gate; only after all acceptance criteria pass. | Release process estimate separate |
| **Later milestone** | Filesystem (`stdlib.fayl`, JSON file helpers, file policies, file CLI flags) only after Section 5.4 conditions are met; networking (`stdlib.http`) under a new approved plan and threat model. | Both require separate security approval and implementation plans; explicitly outside 0.5.0. | Separate estimates (not in 0.5.0) |

**Rough total for 0.5.0 implementation (excluding release administration and all deferred work):** approximately **10–13 engineer-days** for one experienced Python developer, including the expanded adversarial and security tests and documentation; estimates were planning-level and are retained as historical planning context. This is reduced from Revision 2's 14–20 engineer-days because the shared path/IO layer, `stdlib.fayl`, JSON file helpers, filesystem policy, CLI file flags, and their tests/documentation are removed from 0.5.0. Phase 4 increased from 3–4 to 4–5 engineer-days to cover the full-grammar iterative pre-scan and bounded incremental emitter. No new dependencies or build system are needed.

**Historical implementation status (2026-12-28):** Phases 1–5 were implemented and verified in the then-uncommitted working tree (Section 1.1.1). Phase 0 scope decisions were recorded and the Project Lead review package was ready. Full implementation regression, version, compile, and example checks are complete; deterministic 0.5.0 archive build/verification, tag/release steps, and publication remain in the separately approved release phase and were not performed. The Later milestone (filesystem/network) remains entirely deferred.

---

## 10. Acceptance criteria for AkuuPy 0.5.0 (approved; implementation verification recorded below)

The implementation is acceptable only when all of the following are true:

1. **Approved scope and compatibility**
   - [x] 0.5.0 ships only three standard-library leaves: `stdlib.xisaab`, `stdlib.waqti`, and `stdlib.json`. No `stdlib.fayl`, no `json.read`/`json.write` or other filesystem-dependent JSON operation, no `stdlib.http`, no filesystem or network capability, no `FilePolicy`, and no file/network CLI flag are added, even partially or experimentally.
   - [x] Existing 21 keywords, 25 whitelisted builtins, six exact-type method allowlists, 31 exception classes, AST restrictions, and local `.ak` import behavior remain intact.
   - [x] All 359 baseline tests pass during implementation; only version/hint assertions changed where required, documented, with no tests deleted/skipped/weakened/silently reclassified. (The 359-test baseline was previously verified in Phase 1; it is not claimed as re-run in Phase 2A/2B/2C.)
   - [x] All existing 14 examples pass `check`; all 13 runnable examples exit `0` (with expected input for `hello.ak`); `examples/modules/main.ak` still imports local `xisaab.ak` unchanged.
   - [x] No new keywords, builtins, exception classes, method allowlist entries, dependencies, build backend, or arbitrary Python execution; `requirements.txt` remains comment-only.

2. **Standard-library namespace and policy**
   - [x] `stdlib.xisaab`, `stdlib.waqti`, `stdlib.json` import via `soo_geli` with aliases and dotted syntax; `soo_geli stdlib`, unknown `stdlib.*`, and reserved/deferred `stdlib.fayl`/`stdlib.http` (including submodule spellings) raise catchable `ModuleNotFoundError` (never `SecurityError`); local missing modules remain catchable `ModuleNotFoundError`; local module-root escapes remain uncatchable `SecurityError`.
   - [x] Standard-library modules are read-only `AkuuModule` namespaces exposing only `BuiltinFunction` wrappers and scalar constants; no raw host modules, functions, classes, file handles, datetime objects, JSON library objects, or sockets are reachable. Attribute assignment/deletion on any module raises the existing uncatchable `UnsupportedFeatureError`, not a new error type or `SecurityError`/`ModuleNotFoundError`.
   - [x] `StdlibPolicy`/`JsonPolicy` validation covers exact-int/non-bool limits, `JsonPolicy` caps (`max_depth` 1..128, `max_integer_digits` 1..4300), and clock callability; `max_chars`/`max_nodes`/`max_string_length`/container/integer-digit caps are enforced by the parse pre-scan before host parsing and stringify validates before emission; no `FilePolicy` or file-root configuration exists; the default policy provides only the three pure modules with no filesystem/network capability; existing `Interpreter`/`run`/`run_file` calls remain backward compatible.
   - [x] Local `stdlib.ak`/`stdlib/*` cannot shadow the reserved standard-library namespace; precedence and non-fallback are documented and tested; importing a stdlib module opens no path and grants no capability; `stdlib.json` exposes only `parse` and `stringify`.

3. **Module functionality and exact contracts**
   - [x] `xisaab` exposes only the agreed constants/functions; exact `int`/`float` accepted and `bool` rejected everywhere; uniform int-to-float conversion; every table entry for domain/NaN/Infinity/overflow is implemented and tested; `floor`/`ceil` int results enforce `max_integer_bits`; constants read-only; `log(10**400)`-style conversion overflow, `degrees` finite overflow, and `atan2` signed-zero/infinity behavior match the plan.
   - [x] `waqti` reads the configured clock once per call: `now()` returns that instant converted to the **host local timezone** via `astimezone()`, `now_utc()` returns the same instant in UTC; host-timezone changes are reflected by later `now()` calls without an AkuuPy offset cache; non-`datetime`/naive clock results and clock callback exceptions map per Section 4.4. Date-only and naive inputs mean midnight/UTC in `format`, `add`, and `diff`; `format` supports case-sensitive tokens and backslash literal escaping (`\YYYY`, `\\`, trailing `\` -> `ValueError`); overflow outside years `0001..9999` maps to `OverflowError`; caps match Section 6.2; no sleep/timers/host datetime objects; no filesystem/network access.
   - [x] `json` exposes exactly strict `parse` and bounded `stringify` over in-memory values and strings only; **no** `read`, `write`, path, file-handle, or filesystem-dependent operation exists. Before `json.loads`, the authoritative iterative structural pre-scan validates strict JSON grammar and rejects input over `max_chars`, depth, value/key nodes, container length, decoded string/key length (escape- and Unicode-surrogate-aware), or integer digits with uncatchable `ExecutionLimitError` (parser not called); duplicate keys (including escaped-equivalent), non-finite constants, non-finite float overflow, trailing/malformed data -> `ValueError`; integer parse/format uses the policy digit cap and bit cap independent of `sys.int_max_str_digits`; post-parse validation is defense-in-depth only and is never claimed to prevent allocations already made by `json.loads`; stringify runs pre-emission validation (cycles via active-path identity with shared non-cyclic refs allowed, depth/nodes/string/key/container/digit bounds) before output, rejects unsupported types/keys and wrong `indent` type with `TypeError`, invalid `indent` range/non-finite floats/cycles with `ValueError`, and enforces the `min(max_chars, max_sequence_length)` output cap during bounded incremental escaping/emission before every append with no `json.dumps` on a complete value or user string/key and no unbounded intermediate. Pure `str` behavior is documented (no UTF-8 encoding, no file I/O, lone surrogate emitted unchanged).
   - [x] Effective JSON bounds, node counting (values + keys), canonical `ensure_ascii=False`/`allow_nan=False`/indent formatting, `-0.0`/float rules, and `ExecutionLimits.max_sequence_length`/`max_integer_bits` interplay are documented and tested.

4. **Boundaries, errors, limits, and security claims**
   - [x] Section 4.4 is the single error contract: resource limits -> uncatchable `ExecutionLimitError`; module namespace mutation -> existing uncatchable `UnsupportedFeatureError`; local module-root escapes -> existing uncatchable `SecurityError`; unknown/deferred modules (including `stdlib.fayl` and `stdlib.http`) -> catchable `ModuleNotFoundError`, never `SecurityError`. No approved stdlib function raises `SecurityError` or performs filesystem/network I/O. Malformed data, domain/format/indent errors, wrong types/arity, overflow, and clock contract errors map to the specified catchable types. Boundary errors remain uncatchable even inside `try/except`; catchable errors can be handled normally.
   - [x] Ordinary stdlib failures use adapter-constructed sanitized messages: no raw host exception text, no content dumps, no raw host traceback; stable `Diagnostic`/`TraceEvent` shapes are preserved.
   - [x] Security documentation and tests state precisely that 0.5.0 adds no filesystem or network capability and provides no filesystem sandbox; `stdlib.fayl`, JSON file helpers, `FilePolicy`, and file CLI flags are deferred per Section 5.4; `Path.resolve()` and portable Python path checks are not claimed as race-free confinement; `stdlib.fayl`/`stdlib.http` imports raise catchable `ModuleNotFoundError`; untrusted code requiring isolation needs OS-level sandboxing.
   - [x] `check` remains static-only and never loads stdlib/local imports; `check --json` output schema unchanged; `run --trace` preserves program stdout and existing trace format.
   - [x] Host math/JSON/clock operations remain bounded by policy/limits for in-memory inputs; JSON parse host allocations occur only after pre-scan validation within policy/limit caps, stringify checks the output budget before every incremental append, and documentation explicitly repeats that post-parse validation is defense-in-depth only, there is no wall-clock timeout/preemption, no OS sandbox, no filesystem API, no JSON file helpers, and no network capability in 0.5.0.

5. **CLI, docs, examples, release prep**
   - [x] CLI gains no new flags/options in 0.5.0: no `--file-root`, `--allow-file`, `--allow-network`, JSON-policy, or clock flags; `run`, `translate`, `check`, `keywords`, and `--version` remain compatible; default CLI exposes no standard-library data-file or network capability.
   - [x] README, CHANGELOG, SECURITY, CONTRIBUTING, architecture/project layout/security model/limitations are updated with all corrected contracts; docs explicitly state the three-module scope, pure in-memory JSON, and absence of `json.read`/`json.write` and `stdlib.fayl`/`stdlib.http`; new `examples/stdlib/math.ak`, `time.ak`, and `json.ak` pass `check` and run deterministically (no filesystem or network examples).
   - [x] Full suite, version checks, `compileall`, examples, deterministic archive build/verification, tag/release steps are performed only in the separately approved release phase; `v0.4.0` and `v0.3.0` remain untouched. **Status:** implementation-side full suite, version, `compileall`, and example verification are complete (Section 1.1.1); deterministic 0.5.0 archive build/verification and tag/release steps remain in the separate owner-approved release phase and were not performed; `v0.4.0` and `v0.3.0` refs/targets remain untouched.
   - [x] **Deferred features:** no `stdlib.fayl` implementation, no JSON file helpers, no filesystem policy or file CLI flags, and no `stdlib.http`/network I/O/network-builtin/CLI capability; `stdlib.fayl` and `stdlib.http` imports raise catchable `ModuleNotFoundError`; deferred requirements and future prerequisites are documented and tested as absent.

**Acceptance verification (2026-12-28):** All approved implementation-side criteria above are satisfied by the uncommitted working tree, with evidence in Section 1.1.1. Release archive creation/verification, tags, publication, and push were intentionally not performed and remain separate Project Lead/owner-approved release steps.

---

## 11. Risks, mitigations, and approval history

### 11.1 Key risks and mitigations

| Risk | Likelihood / impact | Mitigation |
| --- | --- | --- |
| In-memory JSON parse/stringify exhaustion (deep nesting, huge integers, node/string/output blowup) | Medium / High | Authoritative iterative structural pre-scan before `json.loads` enforces input chars, depth, value/key nodes, container lengths, decoded string/key lengths (escapes/surrogates), and integer digits; only pre-validated input reaches host parsing; post-parse validation is defense-in-depth only (no allocation-prevention claim); independent chunked integer conversion; stringify validation before emission plus bounded incremental escaping/emission checking remaining budget before every append (no full `json.dumps` value/string or unbounded intermediate); host recursion backstop; adversarial tests; document no preemption/wall-clock timeout |
| Pre-scan/grammar mismatch (false accept overruns caps; false reject breaks valid JSON) | Medium / High | Full-grammar iterative scanner with explicit stack and no token/container materialization; exact escape/Unicode-surrogate decoded-length accounting; differential valid/invalid corpus tests against `json.loads` within caps; escape/surrogate/container boundary tests; acceptance blocker per Section 6.3 |
| Expensive host math/JSON/clock calls cause resource exhaustion | Medium / Medium | Fixed input/argument caps; bounded pre-checks; existing `max_steps`/`max_sequence_length`; no filesystem/network calls from stdlib; document that host calls are not preemptible; OS isolation for untrusted code |
| Raw host object or exception leaks | Low / High | Only `BuiltinFunction` wrappers and primitives/containers returned; adapters catch and construct sanitized messages; no raw host exception text; test boundary/type errors |
| Timezone/clock nondeterminism or misconfigured clock | Medium / Medium | ISO strings with offsets; `now()` host-local and `now_utc()` UTC from the same clock read; naive/date-only = UTC documented; injected aware clock in tests using dynamic local expectation; no offset cache; explicit `TypeError`/`ValueError`/`RuntimeError` mapping |
| Scope creep / accidental re-introduction of filesystem or network (`stdlib.fayl`, JSON file helpers, `FilePolicy`, file flags, `stdlib.http`) | Medium / High | Option A decision record (Section 5.4); registry/exports limited to three leaves; tests assert `stdlib.fayl`/`stdlib.http` raise `ModuleNotFoundError` and JSON has no `read`/`write`; no file policy or CLI file flags; separate approved plan and threat model required |
| API naming/scope disagreement | Medium / Medium | Final approval gate in Phase 0; only the three approved leaves; no aliases unless approved; no implementation before sign-off |
| Reserved `stdlib` namespace breaks a user local module | Low / Low | Document reservation/precedence; test unknown/local cases; verify no existing example uses `stdlib` |
| Existing exact-allowlist/version test churn | Low / Medium | Do not add builtins/methods/keywords/exceptions; update only version/hint assertions with disclosure; run full regression each phase |
| Module-mutation error misclassification/regression | Low / Medium | Keep the existing `UnsupportedFeatureError` path for all `AkuuModule` objects; test stdlib and local module assignment/deletion; no new exception classes |
| Host `sys.int_max_str_digits`, timezone, or Python-version differences change behavior | Low–Medium / Medium | Chunked JSON decimal parse/format independent of host digit limit; host timezone behavior explicitly documented and tested via mock/derived expectation; audit claims limited to observed Windows/Python 3.14.2 plus planned CI matrix |
| Requirements.txt/docs drift | Low / Low | No dependency changes; docs/changelog/project layout in Phase 5 and release checklist |

**Risks removed by the approved scope (not applicable to 0.5.0):** path traversal, static symlink/junction/reparse escape, TOCTOU root escape, filesystem capability bypass, blocking disk I/O, partial/truncated file writes, and file-locking/concurrency hazards. None apply because no filesystem or JSON file helper is exposed in 0.5.0. They remain prerequisites for any future filesystem proposal under Section 5.4.

### 11.2 Approval history and decisions

| Phase | Date/status | Record |
| --- | --- | --- |
| Phase 1 | Baseline audit completed | Revision 1 initial audit and plan; baseline AkuuPy 0.4.0 verified (359 tests, 14 checked examples, 13 runnable examples); implementation not authorized. |
| Phase 2A | Revision 2 technical review completed | Corrected error contract, date/time, math, and JSON contracts; documented filesystem best-effort risks; status pending approval. |
| Phase 2B | **2026-12-27 — Project Lead decision: Option A approved — Defer filesystem capabilities** | 0.5.0 approved modules: `stdlib.xisaab`, `stdlib.waqti`, pure in-memory `stdlib.json`. `stdlib.fayl`, JSON file helpers, `FilePolicy`, file CLI flags, and `stdlib.http`/networking are deferred entirely. Revision 3 aligns the plan; final sign-off pending; implementation not authorized. |
| Phase 2C | 2026-12-27 — JSON resource-boundary clarification completed | Revision 4 selects **Option A for JSON parsing**: an authoritative iterative structural pre-scan (strict grammar plus depth, value/key nodes, container lengths, decoded string/key lengths with escapes/Unicode surrogates, integer digits) runs before `json.loads`; post-parse validation is defense-in-depth only and never claimed to prevent prior allocation. `json.stringify` confirmed as validation pass plus bounded incremental escaping/emission (no full `json.dumps` value/string or unbounded intermediate). Approved filesystem/module scope unchanged; final sign-off pending; implementation not authorized. |
| Implementation | 2026-12-28 — Implementation and verification completed in uncommitted working tree | Revision 4 approved scope implemented without changing approved decisions: exactly `stdlib.xisaab`, `stdlib.waqti`, pure in-memory `stdlib.json`; `JsonPolicy`/`StdlibPolicy`; authoritative JSON parse pre-scan and bounded incremental stringify; tests/docs/examples. Fresh verification: 471 tests OK (Passed 471, Failed 0, Errors 0, Skipped 0), 17/17 static example checks and 16/16 runnable examples through both CLI entry points, `compileall` exit 0, both version commands `akuupy 0.5.0`. No commit, tag, push, publication, or 0.5.0 archive build; `v0.4.0`/`v0.3.0` untouched. Awaiting Project Lead review. |

**Decisions already recorded (approved; no further action requested):**

- **Filesystem scope — Option A:** defer filesystem capabilities entirely. No `stdlib.fayl`, no `json.read`/`json.write` or filesystem-dependent JSON operations, no `FilePolicy`, and no file CLI flags in 0.5.0; no partial availability. Rationale and future prerequisites are in Section 5.4.
- **Networking:** `stdlib.http` and all network capabilities remain deferred and unavailable in 0.5.0.

**Revision 4 API choices (implemented; approved scope unchanged):**

1. **Namespace and names:** reserved `stdlib` root with `stdlib.xisaab`, `stdlib.waqti`, and `stdlib.json`; `stdlib.fayl` and `stdlib.http` unavailable. Alternative: all-English module names (`stdlib.math`, `stdlib.time`, `stdlib.json`), which still avoids local collisions; plan recommends the Somali names for `xisaab`/`waqti` for learner consistency.
2. **Function naming:** standard English verbs (`sqrt`, `floor`, `now`, `format`, `add`, `diff`, `parse`, `stringify`, etc.) under Somali module names. Alternative: Somali function names; not recommended for 0.5.0 because existing builtins/methods are English and docs already explain English API terms.
3. **Date representation:** ISO-8601 strings with second precision; date-only/naive inputs treated as UTC in all functions; only `now()` uses the host local zone and `now_utc()` always returns UTC; `format` uses backslash literal escaping; no custom `datetime` runtime type. Alternative: controlled date objects (more work, new runtime type) or dict records (verbose, mutable).
4. **JSON strictness and resource boundary:** reject duplicate object keys, non-finite constants, and non-finite overflow; integer acceptance by `JsonPolicy.max_integer_digits` + interpreter bit cap independent of `sys.int_max_str_digits`; authoritative iterative structural pre-scan before `json.loads` enforcing input chars, depth, value/key nodes, container lengths, decoded string/key lengths (escapes/Unicode surrogates), and integer digits (post-parse validation is defense-in-depth only); bounded pure in-memory output via validation-before-emission plus incremental escaping/emission checked before every append; bound by `JsonPolicy` and existing `ExecutionLimits`; no custom encoder/decoder hooks and no file helpers. Revision 4 selected Option A over Option B (post-parse acceptance limits plus a hard `max_chars` ceiling); no separate hard `max_chars` ceiling is added under Option A.
5. **Deferred features/roadmap:** confirm filesystem (subject to Section 5.4 prerequisites) and networking stay out of 0.5.0 and that none of the deferred items in Section 12 are required for 0.5.0 acceptance.

These Revision 4 choices were implemented as written without changing the approved scope. The implementation was released on 2026-12-30 under tag `v0.5.0` after Project Lead release authorization; the pre-release verification record is in Section 1.1.1 and the release-stage verification and archive checksum are published in the GitHub Release.

---

## 12. Deferred features (explicitly outside 0.5.0)

- **Filesystem (entirely deferred; Option A approved):** `stdlib.fayl` and all data-file operations (read/write/append/exists/mkdir/listdir), JSON file helpers (`json.read`, `json.write`) and every filesystem-dependent JSON operation, filesystem capability policy (`FilePolicy`), shared path/IO helpers, and standard-library CLI file flags (`--file-root`, `--allow-file`). Also deferred: delete/rename/move/copy, glob/walk/recursive listing, binary read/write or bytes values, persistent file handles/streaming, symlink/junction creation, chmod/chown/stat metadata, temporary files, atomic write/transaction guarantees, locks, symlink-following inside roots, native race-resistant confinement (`openat2`/`RESOLVE_BENEATH`-style POSIX traversal, Windows handle-relative no-reparse opens), and built-in OS sandbox integration. AkuuPy 0.5.0 provides no filesystem API and no filesystem sandbox; reconsideration requires the conditions in Section 5.4 and a separate approved plan.
- **Networking:** all HTTP/TLS/DNS/socket APIs, `stdlib.http`, proxy/redirect configuration, auth/cookies, streaming network responses, binary/download helpers. Separate future plan and threat model required (Section 6.4.2).
- **Date & time:** fractional seconds, calendar month/year arithmetic, named timezone database zones, locale-dependent month/day names, arbitrary date parsing formats, `sleep`/timers/deadlines, monotonic clock, durations as a distinct type.
- **Math:** random/statistics, decimal/fractions, complex numbers, arbitrary-precision math, factorial/combinatorics/gamma, vector/matrix math, units. Powers stay on `**`; `abs`/`round` stay existing builtins. No duplicate builtins are added.
- **JSON:** JSON file helpers and all filesystem-dependent JSON operations; streaming/JSON Lines, custom encoders/decoders or object hooks, sort keys / custom `ensure_ascii` options, duplicate-key preservation, comments/trailing commas, YAML/TOML/CSV, binary data, JSON Patch/Path. Non-finite numbers, cycles, and configurable integer digit caps above 4300 are not supported in 0.5.0.
- **General:** process/environment access, host Python modules, dynamic imports, reflection, `with`/context managers, async/await, new keywords/builtins, per-module isolated capability domains, PyPI packaging/console entry points, third-party dependencies.

---

## 13. Final status

**RELEASED_0_5_0 — 2026-12-30** — Revision 4 retains the Project Lead's approved **Option A: Defer filesystem capabilities** and applies the Phase 2C JSON resource-boundary clarification. Approved scope and decisions are unchanged. The approved 0.5.0 scope is exactly three modules: `stdlib.xisaab`, `stdlib.waqti`, and pure in-memory `stdlib.json`. `stdlib.fayl`, JSON file helpers (`json.read`, `json.write`) and every filesystem-dependent JSON operation, `FilePolicy`, standard-library file CLI flags (`--file-root`, `--allow-file`), and `stdlib.http`/networking are deferred entirely and are unavailable in 0.5.0; `stdlib.fayl` and `stdlib.http` imports raise catchable `ModuleNotFoundError`. The security decision record in Section 5.4 explains why portable Python path checks cannot guarantee race-free confinement and the conditions required before filesystem support can be reconsidered. AkuuPy 0.5.0 makes no filesystem sandbox claim.

For JSON, `json.parse` enforces input characters, depth, value/key node counts, container lengths, decoded string/key lengths (escape- and Unicode-surrogate-aware), and integer decimal digits in an authoritative iterative structural pre-scan before `json.loads`; post-parse validation is defense-in-depth only and is never claimed to prevent allocations already made by the host parser. `json.stringify` validates cycles and structural/string/container/integer bounds before emission and checks the remaining output budget before every incremental escaped/structural/numeric append, with no full `json.dumps` value/string or unbounded intermediate. Revision 4 evaluates and rejects Option B (post-parse acceptance limits plus a separate hard `max_chars` ceiling) and adds no separate hard `max_chars` ceiling because Option A enforces configured caps pre-parse.

The historical baseline remains AkuuPy 0.4.0 at `21814e53f7533b7c396a90352b9700381ca16e42` with 359/359 baseline tests previously verified in Phase 1, 14 static-checked examples, 13 runnable examples, and preserved `v0.4.0`/`v0.3.0` history. Implementation and fresh verification on 2026-12-28 are recorded in Section 1.1.1: 471/471 tests pass (Passed 471, Failed 0, Errors 0, Skipped 0; 359 retained baseline tests plus 112 new tests), 17/17 `.ak` examples pass static `check` through both `python main.py` and `python -m akuupy` (34 invocations), 16/16 runnable programs exit 0 through both entry points (32 invocations) with identical stdout, `python -m compileall -q akuupy tests main.py` exits 0, and both version commands print `akuupy 0.5.0`.

At the 2026-12-28 implementation checkpoint, the changes above were uncommitted working-tree changes, `HEAD` was still `21814e53f7533b7c396a90352b9700381ca16e42`, and only `v0.3.0` and `v0.4.0` existed. On 2026-12-30 the Project Lead authorized final completion and release: the approved implementation, tests, examples, documentation, and archive were committed under tag `v0.5.0`, and the verified `AkuuPy-0.5.0.tar.gz` archive was attached to the GitHub Release. The archive SHA-256 checksum is recorded in the release notes. PyPI publication was not performed and remains out of scope.

RELEASED_0_5_0 — 2026-12-30
