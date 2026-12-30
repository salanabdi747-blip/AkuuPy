# Contributing to AkuuPy

Thanks for helping improve AkuuPy. The project is deliberately small and
stdlib-only; focused bug fixes, tests, documentation corrections, and
well-scoped language features are welcome.

## Ground rules

- **Preserve the security boundary.** AkuuPy is a restricted language runtime,
  not a wrapper around Python execution. Do not add host `eval`, `exec`,
  `compile`, `importlib`, `__import__`, `open`, `getattr`/`setattr`, reflection
  helpers, raw host objects, or unrestricted filesystem/network/process access
  for `.ak` code.
- **Never weaken validation, allowlists, limits, or uncatchable boundary
  errors.** Private/dunder attribute checks, the 25-name `BUILTIN_NAMES`
  whitelist, the exact-type `_METHOD_ALLOWLIST`, module-root confinement, and
  the rule that `SecurityError`/`ExecutionLimitError` cannot be caught by `.ak`
  handlers are intentional. Diagnostics and trace events must stay data-only
  (strings, numbers, frame metadata) and must not expose raw host objects or
  add `.ak`-visible names/capabilities.
- **Do not remove or weaken existing tests.** Add regression tests for bug fixes
  and new behavior. A test that no longer matches a deliberately changed
  contract must be updated explicitly and explained in the pull request.
- **Keep dependencies at zero.** Runtime and tests must use only the Python
  standard library. Do not add a package, build backend, or generated artifact
  requirement without prior discussion.
- **Do not commit generated or local files.** `__pycache__/`, `*.pyc`, virtual
  environments, archives, coverage output, editor metadata, and local secrets
  are covered by `.gitignore`.
- **Keep licensing consistent.** AkuuPy is released under the MIT License in
  `LICENSE` (Copyright (c) 2026 Akuu Developer). Do not add conflicting license
  terms, remove the `LICENSE` file, or claim a different license for the
  project.

## Development setup

Requirements: **Python 3.12 or newer**. Local release verification is done on
Python 3.14.2 on Windows, and `.github/workflows/ci.yml` defines the
Python 3.12/3.13/3.14 matrix on Ubuntu, Windows, and macOS. There is no build
step and no third-party package to install.

```bash
# From the repository root. Virtual environment is optional.
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Windows cmd:        .venv\Scripts\activate.bat
# Linux/macOS:        source .venv/bin/activate

python main.py --version          # expected: akuupy 0.6.1
python -m unittest discover -s tests -t .
```

`python -m pip install -r requirements.txt` is a comment-only no-op; it is safe
to skip or run for consistency.

## Verifying a change

Run the full suite from the project root:

```bash
python -m unittest discover -s tests -t . -v
```

The suite contains 525 tests for the 0.6.1 maintenance release (15
translator, 56 interpreter, 43 CLI, 99 0.2.0 features, 96 0.3.0 features, 50
0.4.0 features, 112 0.5.0 features, and 54 0.6.0 features). CLI tests spawn
subprocesses using `sys.executable`, so they work inside a virtual
environment. 0.6.1 changes no production behavior; its test updates cover the
new version metadata and include the Windows/macOS path-alias and CPython 3.12
no-I/O portability fixes.

Quality-gate tools (all stdlib-only):

```bash
python tools/verify_examples.py
python tools/benchmarks.py --repeats 5
python tools/build_release.py
python tools/verify_release.py
```

`verify_examples.py` checks every `examples/**/*.ak` file and runs all
standalone runnable examples through both `python main.py run` and
`python -m akuupy run`, requiring byte-identical stdout. `build_release.py`
creates a deterministic archive from tracked files;
`verify_release.py` checks its structure, extracts it into a clean temporary
directory, and runs the full suite/examples there. Follow
`docs/RELEASE_CHECKLIST.md` before any release.

Also check the bundled examples and a few CLI paths:

```bash
python main.py check examples/classes.ak
python main.py check examples/inheritance.ak
python main.py check examples/exceptions.ak
python main.py check examples/custom_errors.ak
python main.py check --json examples/hello.ak examples/modules/main.ak
python main.py run examples/modules/main.ak
python main.py run examples/conditions.ak --trace
python main.py run examples/stdlib/math.ak
python main.py run examples/stdlib/time.ak
python main.py run examples/stdlib/json.ak
python -m akuupy --version
python -m compileall -q akuupy tests tools main.py
```

All 20 bundled `.ak` files must pass `check`; the 19 standalone runnable
programs (all except the helper module `examples/modules/xisaab.ak`) must exit
with status 0 through both CLI entries with identical stdout.
`examples/hello.ak` needs one line of stdin (for example
`echo Ayaan | python main.py run examples/hello.ak`). Use
`python tools/verify_examples.py` to run the complete example gate. Use
`python main.py check <file>` for a quick static check and
`python main.py translate <file>` to inspect keyword translation without
executing code.

Also compile-check Python sources before committing:

```bash
python -m compileall -q akuupy tests tools main.py
```

## Where to make changes

- **Keywords:** `akuupy/keywords.py` (`_KEYWORD_SPECS`) is the single source of
  truth. Add a `KeywordSpec`, update `tests/test_translator.py`, and update the
  README keyword table.
- **Builtins and methods:** keep new builtins behind `BuiltinFunction` wrappers
  and `_BUILTIN_IMPLEMENTATIONS` in `akuupy/_builtins.py`; keep methods on the
  exact-type `_METHOD_ALLOWLIST` in `akuupy/_runtime.py`. Route iteration and
  allocation through the interpreter's limit/tick helpers.
- **Syntax or runtime features:** update the AST allowlists and validators in
  `akuupy/_analysis.py`, use controlled runtime values in `akuupy/_runtime.py`,
  and implement evaluation in `akuupy/interpreter.py`. Lambdas use the
  interpreter-owned `LambdaFunction` and the existing cancellation/argument
  binder; comprehensions evaluate in their own lexical scope with per-iteration
  step charging, `max_sequence_length` checks, and atomic failure. Add
  positive, rejection, security, limit, scope, and traceback tests. Keep
  generator expressions, `yield`, async, `with`, decorators, annotations, and
  other deferred syntax rejected.
- **Exceptions and diagnostics:** `_AkuuRaised` carries language exception
  instances/frames and optional explicit cause links; `AkuuRuntimeError` and
  `Diagnostic` render/serialize causes without host tracebacks (31-link cap,
  cycle protection). Bare re-raise in `finally` uses the pending signal.
  Keep `SecurityError`/`ExecutionLimitError` and static errors uncatchable and
  never replaced by `finally`; add regression tests in
  `tests/test_v06_features.py`.
- **Exceptions:** extend `make_exception_classes()` in `akuupy/_builtins.py` so
  MRO and handler matching stay consistent. Do not make boundary errors
  catchable from `.ak` code.
- **Modules:** keep all path validation, resolution, and caching inside the
  interpreter's loader (`akuupy/interpreter.py`); do not call Python's import
  machinery. Keep the reserved virtual `stdlib` namespace ahead of local lookup
  with no local fallback. Add traversal, symlink, cycle, cache, and read-only
  namespace tests for loader changes.
- **Standard library (approved scope):** the shipped leaves are exactly
  `stdlib.xisaab` (31 exports after the nine 0.6.0 additions),
  `stdlib.waqti` (5 exports), and pure in-memory `stdlib.json` (2 exports)
  under `akuupy/_stdlib/`. Do not add `stdlib.fayl`, `stdlib.http`,
  `json.read`/`json.write`, `FilePolicy`, `_paths.py`/`_io.py`, or
  filesystem/network/JSON-policy/clock CLI flags without a separately approved
  plan and security review. Keep exports as controlled `BuiltinFunction`
  wrappers in read-only `AkuuModule` namespaces; keep `JsonPolicy` and
  `StdlibPolicy` frozen and host-only. Preserve the authoritative iterative JSON
  pre-scan before `json.loads`, defense-in-depth post-parse validation (never
  claimed to prevent allocations already made by `json.loads`), validation
  before emission, and bounded incremental stringify with partial-buffer
  discard on overflow. New `xisaab` functions must use exact type validation
  (bool rejected), sanitized host failures, integer-bit checks, and pre-host
  bit/step estimates for expensive combinatorics. Unknown/deferred stdlib
  imports must raise catchable `ModuleNotFoundError`, never `SecurityError`
  and never a local fallback. Add boundary, adversarial, and limit tests in
  `tests/test_v05_features.py` and/or `tests/test_v06_features.py`.
- **Diagnostics, hints, and check output:** keep error `.code`/`.phase`/`.hint`
  metadata, `DIAGNOSTIC_CODES`, `Diagnostic.to_dict()` keys, and the default
  single-file `check` output stable or update README/CHANGELOG/tests together.
  Keep diagnostics JSON-serializable and data-only, and preserve `check`'s
  no-execution/no-import guarantees. Add coverage in
  `tests/test_v04_features.py`.
- **Tracing:** emit events through `Interpreter._emit_trace(...)` with original
  `.ak` locations and keep tracing opt-in (no hook means no `TraceEvent`
  construction). Never expose the hook or interpreter frames to `.ak` code.
  Update `tests/test_v04_features.py` and README.
- **Limits:** update `ExecutionLimits` in `akuupy/_runtime.py`, CLI flags in
  `akuupy/cli.py`, README limits, and enforcement tests together. Standard
  library bounds live in frozen `JsonPolicy`/`StdlibPolicy` (`akuupy/_stdlib/
  _policy.py`) and fixed time caps in `akuupy/_stdlib/waqti.py`; keep resource
  limit failures as uncatchable `ExecutionLimitError`.

The README's "Extending AkuuPy" section has more detail. Keep `README.md` and
`CHANGELOG.md` in sync with user-visible changes.

## Code and test style

- Follow the surrounding style: `from __future__ import annotations`, type
  hints on public and helper functions, frozen dataclasses for immutable
  records, clear private helper names, and no unnecessary abstractions.
- Keep error messages compatible with the documented Somali/English contracts in
  the README and existing tests.
- Prefer table-driven `unittest` cases with `subTest` for translation and
  message variants. Add a focused test class or method for each behavior.
- Use `tempfile.TemporaryDirectory` for filesystem tests and keep tests
  deterministic and offline.
- For security fixes, include both the exploit/reproducer and a test proving the
  boundary still rejects it. For resource-limit fixes, use a small custom
  `ExecutionLimits` instead of allocating large data.
- Do not edit tests only to make a failing implementation pass; determine
  whether the implementation or the contract is wrong.

## Pull request checklist

- [ ] The change is focused and does not alter unrelated behavior.
- [ ] I added or updated tests, and did not delete or weaken existing coverage.
- [ ] `python -m unittest discover -s tests -t .` passes.
- [ ] New or changed `.ak` examples pass `check`, and runnable examples exit 0.
- [ ] Security invariants above are preserved; new negative tests cover abuse
      paths.
- [ ] README and CHANGELOG are updated for user-visible changes.
- [ ] Default CLI output, diagnostic JSON keys/codes, and trace formatting stay
      compatible or the change is explicitly documented.
- [ ] No secrets, local machine paths, caches, virtual environments, or build
      artifacts are included.

For a normal bug or feature proposal, use the GitHub issue templates. For a
security vulnerability, follow [SECURITY.md](SECURITY.md) and do not open a
public issue with exploit details.
