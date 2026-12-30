# Security Policy

AkuuPy executes `.ak` programs with its own restricted AST interpreter. It is
designed to expose only explicitly implemented operations, but it is **not an
operating-system sandbox** and must not be treated as one. The full execution
boundary and known limitations are documented in the README sections
"Security model and execution boundary", "Known limitations", and
"Standard library (`stdlib`)".

## Supported versions

| Version | Security support |
| --- | --- |
| 0.6.x | Current release line (0.6.1, a maintenance release of 0.6.0, was released on 2026-12-30); security fixes target this line. |
| 0.5.x | Previous release line; upgrade to 0.6.x. |
| 0.4.x | Earlier release line; upgrade to 0.6.x. |
| 0.3.x | Earlier release line; upgrade to 0.6.x. |
| Earlier than 0.3 | Not supported for security fixes. Upgrade to 0.6.x. |

Always reproduce security issues against the latest available 0.6.x source
(or an older tag when verifying whether an issue predates 0.6.0).

## Reporting a vulnerability

**Do not open a public GitHub issue for a security vulnerability.**

Use GitHub's private vulnerability reporting for this repository when it is
enabled (repository **Security** tab → **Report a vulnerability**). If private
reporting is not available, contact the repository maintainers through a private
channel listed on their GitHub profile and ask for a secure way to send the
details. Do not include exploit details, credentials, or third-party data in a
public issue, discussion, or pull request.

Please include:

- AkuuPy version (`python main.py --version`) and Python version.
- Operating system and how AkuuPy was invoked (CLI, `Interpreter`, or embedder).
- A minimal `.ak` reproducer or a precise description of the issue, including
  any required files, flags, limits, `JsonPolicy`/`StdlibPolicy` settings, or API
  callbacks.
- Expected result versus actual result, and the security impact you believe it
  has.
- Whether the issue requires untrusted host code, a malicious `input_fn`/stream,
  a malicious configured clock, or a modified filesystem; those are outside the
  normal trust boundary.
- Any suggested fix or regression test, if you have one.

Maintainers will review the report, confirm scope, and coordinate a fix and
disclosure. Please allow time for a fix before publishing details. Good-faith
research is welcome; avoid privacy violations, data destruction, service
disruption, and testing against systems you do not own or have permission to
test.

## Scope

### In scope

- Escaping the documented interpreter boundary through `.ak` code, for example:
  - obtaining a raw host object, module, function, class, or type;
  - reaching host `eval`, `exec`, `compile`, `open`, `__import__`, reflection
    helpers, or Python import machinery;
  - bypassing private/dunder attribute blocking;
  - leaving the approved `module_root`, loading non-`.ak` files, or escaping
    through traversal or symlink handling;
  - bypassing `_METHOD_ALLOWLIST`, `BUILTIN_NAMES`, class/module read-only
    rules, size limits, recursion limits, or step limits;
  - catching `SecurityError`, `ExecutionLimitError`, static validation errors,
    or unsupported-feature boundary errors from `.ak` code;
  - leaking user-controlled raw host exceptions (for example `RecursionError`)
    across the interpreter boundary;
  - exposing raw host objects through structured diagnostics or trace events,
    or making a host `trace_hook` reachable from `.ak` code;
  - cross-run state leakage through shared interpreter objects when reusing an
    `Interpreter`, including leaking stdlib namespaces or policy state.
- Escaping the 0.6.0 lambda/comprehension boundary:
  - obtaining a raw host Python function, callable, iterator, or frame through
    a `lambda` or comprehension;
  - bypassing AST validation, scope analysis, no-leakage scoping, step
    charging, `max_sequence_length`, recursion/step limits, or atomic failure
    for comprehensions;
  - leaking loop variables into enclosing scopes or triggering unbounded
    allocation from a comprehension/lambda;
  - bypassing rejection of generator expressions, walrus, `yield`, async,
    decorators, annotations, or private/dunder attribute access inside
    lambda/comprehension syntax;
  - exposing raw host exception text or host traceback objects through
    `raise ... from` chains, or making `AkuuInstance` cause/frame metadata
    reachable from `.ak` code.
- Escaping or bypassing the stdlib boundary (0.5.0 leaves plus 0.6.0
  `xisaab` additions):
  - importing `stdlib`, `stdlib.fayl`, `stdlib.http`, or any unknown/deferred
    `stdlib.*` name in a way that falls back to local files, returns a host
    module/object, or raises `SecurityError` instead of the documented catchable
    `ModuleNotFoundError`;
  - reaching a host module, function, class, `datetime`, JSON decoder/encoder
    hook, file handle, or socket through `stdlib.xisaab`, `stdlib.waqti`, or
    `stdlib.json`;
  - mutating or deleting a stdlib module attribute without the documented
    uncatchable `UnsupportedFeatureError`;
  - making an approved stdlib function raise `SecurityError` or leak raw host
    exception text;
  - bypassing `JsonPolicy` limits, the authoritative JSON parse pre-scan, the
    post-parse defense-in-depth checks, bounded incremental stringify emission,
    or container/integer limits through crafted input, escapes, surrogate pairs,
    duplicate keys, non-finite/overflow values, cycles, shared references, or
    `indent`;
  - triggering unbounded allocation in JSON stringify from a small accepted
    value (for example via escaping, indentation, or integer formatting);
  - bypassing the 64-code-point time input cap, 256-code-point format-pattern
    cap, formatted-output bound, or clock-result contract sanitization;
  - bypassing exact-type/bool rejection, integer input/result bit checks,
    pre-host bit/step estimation, fsum iterable/step/sequence bounds, or
    host-exception sanitization in the nine 0.6.0 `stdlib.xisaab` functions
    (`isclose`, `trunc`, `gcd`, `lcm`, `hypot`, `factorial`, `comb`, `perm`,
    `fsum`);
  - reaching filesystem or network capabilities through stdlib, CLI, or example
    code; 0.6.0 ships none.
- A defect in the documented guarantees that makes a `.ak` program gain a host
  capability the README says it does not have.
- Security-relevant crashes or unbounded recursion in the translator, validator,
  or evaluator triggered by a small `.ak` program where the documented limits
  should have stopped it.

### Out of scope

- **AkuuPy is not an OS sandbox, and 0.6.0 adds no filesystem or network
  sandbox.** Running untrusted code without OS-level process, container, CPU,
  memory, filesystem, or network isolation is outside this policy. Known
  resource-exhaustion and host-call limitations are listed in the README.
- Host callbacks and embedders are trusted: `.ak` files supplied by the host,
  `input_fn`, custom `stdin`/`stdout` streams, `trace_hook`, `StdlibPolicy.clock`,
  `JsonPolicy`/`StdlibPolicy` configuration values, and Python code that calls
  the library run with full host privileges. A malicious clock can return
  arbitrary times or perform arbitrary host work; a maliciously huge
  `JsonPolicy` value (Revision 4 Option A adds no separate hard ceiling on
  `max_chars`) is trusted configuration, not a defensive boundary.
- Denial of service that requires a trusted host to supply an enormous source
  file, malicious `stdin`/`stdout` objects, malicious Python callbacks, or
  oversized trusted policy limits.
- Wall-clock timeouts or preemption of a single host call. `stdlib.json` parse
  and stringify, regex-free ISO parsing, and host math/`datetime` calls are not
  preemptible by `max_steps`, and AkuuPy provides no built-in timeout or
  signal-handling mechanism.
- Missing full-Python features (generators/`yield`, `with`, decorators,
  annotations, async/await, metaclasses, descriptors, broad custom dunder
  dispatch, `from ... import`, host standard library, etc.), explicitly
  deferred functionality (`stdlib.fayl`, `stdlib.http`, `json.read`/
  `json.write`, `FilePolicy`, filesystem/network/JSON-policy/clock CLI flags,
  fractional seconds, named timezone databases, statistics helpers, PyPI
  packaging, etc.), undocumented syntax preferences, and cosmetic message
  differences that do not affect the boundary.
- Ordinary functional bugs without a security impact; report those with the bug
  issue template.
- Vulnerabilities in Python itself or in the host operating system.

## Security model in brief

- `.ak` source is translated token-by-token and parsed to an AST with
  `ast.parse(..., mode="exec")`; the resulting tree is validated against an
  allowlist and executed by AkuuPy's own evaluator. There is no runtime `eval`,
  `exec`, or `compile` of user code.
- Programs receive only interpreter-owned values: 25 whitelisted builtin
  wrappers, a controlled `super` helper, 31 controlled exception classes,
  user-defined objects, and the three approved stdlib namespaces when imported.
  Raw host functions, modules, classes, and types are not exposed.
- Built-in value methods come from an exact-type allowlist limited to `str`,
  `list`, `tuple`, `dict`, `set`, and `frozenset`; private/dunder names are not
  allowlisted.
- Attribute access to private/dunder names is rejected statically except the
  exact controlled `super().__init__` form. Modules are read-only, and built-in
  exception classes are read-only.
- Imports are static local `.ak` imports resolved by the interpreter's own
  loader inside an approved `module_root`. Module names must be identifiers or
  dotted identifiers, paths are resolved and checked for containment, and
  Python's import system is never consulted.
- The `stdlib` root namespace is reserved and virtual. It takes precedence over
  any local `stdlib.ak`/`stdlib/*` files and never falls back to them. Exactly
  `stdlib.xisaab`, `stdlib.waqti`, and pure in-memory `stdlib.json` resolve to
  read-only `AkuuModule` namespaces holding controlled `BuiltinFunction`
  wrappers and scalar constants. `soo_geli stdlib`, unknown `stdlib.*`,
  `stdlib.fayl`, and `stdlib.http` (including submodule spellings) raise
  catchable `ModuleNotFoundError` at run time and never `SecurityError`.
- Standard-library module attribute assignment/deletion raises the existing
  uncatchable `UnsupportedFeatureError` (`AKU0003`, `attribute
  assignment/deletion`). No approved stdlib function raises `SecurityError`.
- `JsonPolicy` and `StdlibPolicy` are frozen host-side configuration exported
  from `akuupy`; they are never visible or writable from `.ak`. Policy
  construction rejects invalid values with host `ValueError`/`TypeError`.
- `json.parse` checks `len(text) <= policy.max_chars` before scanning, then runs
  an authoritative iterative strict-grammar pre-scan before `json.loads`. The
  pre-scan enforces `max_depth`, `max_nodes` (values plus object keys),
  `limits.max_sequence_length` containers, effective decoded string/key length
  `min(max_string_length, limits.max_sequence_length)`, and
  `max_integer_digits`. Only valid within-cap input reaches the host parser.
  Post-parse validation is defense-in-depth only and does not claim to prevent
  allocations already made by `json.loads`. `limits.max_integer_bits` is
  checked after bounded chunked conversion. Duplicate keys and non-finite floats
  are rejected during the bounded host parse.
- `json.stringify` validates exact types, `indent`, cycles, depth, nodes,
  strings/keys, containers, integer digits/bits, and finite floats before any
  output. Emission is bounded incremental: the remaining budget
  `min(max_chars, limits.max_sequence_length)` is checked before every append
  (strings/keys one input code point at a time, structural/indent text chunked,
  integers in fixed-size decimal chunks), and exceeding it aborts immediately
  and discards the partial buffer. No complete-value `json.dumps`, no unbounded
  escaped intermediate, and no full-length decimal string is built first.
- `stdlib.waqti` treats all language-boundary values as strict ISO-8601 strings
  at second precision. Only `now()`/`now_utc()` read the trusted configured
  clock (once per call); `format`, `add`, and `diff` are deterministic string
  functions. Clock contract violations are mapped to sanitized controlled
  errors, never raw host exception text.
- `SecurityError`, `ExecutionLimitError`, static validation errors, and
  unsupported-feature errors are not catchable by `.ak` exception handlers.
- Structured diagnostics contain only JSON primitives and frame metadata.
  Opt-in trace events contain only source-location metadata and details; trace
  hooks are host callbacks and add no `.ak` names, builtins, or attributes.
- Resource limits are always on: `max_steps`, `max_recursion_depth`,
  `max_sequence_length`, `max_integer_bits`, and `max_power_exponent`. The
  stdlib reuses these limits plus fixed time caps (64-code-point input,
  256-code-point pattern) and `JsonPolicy` bounds.

## Zero added filesystem or network capability in 0.6.0

AkuuPy 0.6.1 is a maintenance release of 0.6.0: it changes no production
interpreter or standard-library behavior and introduces no new capability or
security-boundary change.

AkuuPy 0.6.x ships **only** `stdlib.xisaab` (31 pure-math exports, including
nine additions in 0.6.0), `stdlib.waqti`, and pure in-memory `stdlib.json`.
The following are deferred entirely and are absent in every partial or
experimental form: `stdlib.fayl`, `stdlib.http`, `json.read`, `json.write`,
`FilePolicy`, `_paths.py`/`_io.py`, and filesystem, network, JSON-policy, or
clock CLI flags. There is no filesystem sandbox claim; the default stdlib and
CLI open no stdlib files and perform no network I/O.

0.6.0 language additions (`lambda`, list/set/dict comprehensions, exception
cause chains) introduce no host capability: lambdas and comprehension results
are interpreter-owned, all AST nodes/scope rules are validated, loop variables
do not leak, and step/recursion/sequence/integer limits still apply. Uncaught
cause chains render only controlled messages/source frames, capped at 31
links with cycle protection, and never include host tracebacks.

## Secure use guidance

- Run untrusted `.ak` code only in a dedicated process or container with
  OS-level CPU, memory, file, network, and timeout restrictions.
- Keep `module_root` as narrow as possible and do not place secrets or unrelated
  files inside it.
- Treat `input_fn`, streams, `trace_hook`, `StdlibPolicy.clock`, and any host
  code that embeds AkuuPy as trusted. Use a fixed, side-effect-free clock
  callback when deterministic or least-privilege behavior matters.
- Tighten `JsonPolicy` limits for public or embedded execution:
  `max_chars`, `max_depth` (1..128), `max_nodes`, `max_string_length`, and
  `max_integer_digits` (1..4,300). Do not raise them without understanding the
  memory cost, and do not treat them as an OS memory quota.
- Keep `ExecutionLimits` tightened for public or embedded execution; do not
  raise them without understanding the memory and host-call cost.
- Use the latest available source (0.6.1/0.6.x, or an older tag when
  reproducing an issue that predates 0.6.0) and run the test suite, including
  the security/limit tests in `tests/test_v03_features.py`,
  `tests/test_v04_features.py`, `tests/test_v05_features.py`, and
  `tests/test_v06_features.py`, after local changes.
  `python tools/verify_examples.py`, `tools/verify_release.py`, and the CI
  matrix in `.github/workflows/ci.yml` provide additional regression gates.
- AkuuPy has no third-party runtime dependencies, which keeps the supply chain
  limited to Python and the standard library.
