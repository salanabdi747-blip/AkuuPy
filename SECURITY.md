# Security Policy

AkuuPy executes `.ak` programs with its own restricted AST interpreter. It is
designed to expose only explicitly implemented operations, but it is **not an
operating-system sandbox** and must not be treated as one. The full execution
boundary and known limitations are documented in the README sections
"Security model and execution boundary" and "Known limitations".

## Supported versions

| Version | Security support |
| --- | --- |
| 0.4.0 (prepared) | Developer Tools line on `feature/0.4.0-developer-tools`; not yet tagged or published as a GitHub Release. Security review covers it together with the current public line. |
| 0.3.x | Current public release line; security fixes target this line. |
| Earlier than 0.3 | Not supported for security fixes. Upgrade to 0.3.x (or the prepared 0.4.0 branch when testing the next release). |

Always reproduce security issues against the latest available 0.3.x source, or
against the prepared 0.4.0 branch when the issue involves developer tools.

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
  any required files, flags, limits, or API callbacks.
- Expected result versus actual result, and the security impact you believe it
  has.
- Whether the issue requires untrusted host code, a malicious `input_fn`/stream,
  or a modified filesystem; those are outside the normal trust boundary.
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
    `Interpreter`.
- A defect in the documented guarantees that makes a `.ak` program gain a host
  capability the README says it does not have.
- Security-relevant crashes or unbounded recursion in the translator, validator,
  or evaluator triggered by a small `.ak` program where the documented limits
  should have stopped it.

### Out of scope

- **AkuuPy is not an OS sandbox.** Running untrusted code without OS-level
  process, container, CPU, memory, filesystem, or network isolation is outside
  this policy. Known resource-exhaustion and host-call limitations are listed in
  the README.
- Host callbacks and embedders are trusted: `.ak` files supplied by the host,
  `input_fn`, custom `stdin`/`stdout` streams, `trace_hook`, and Python code
  that calls the library run with full host privileges.
- Denial of service that requires a trusted host to supply an enormous source
  file, malicious `stdin`/`stdout` objects, or malicious Python callbacks.
- Missing full-Python features (`lambda`, generators, `with`, decorators,
  metaclasses, custom dunder dispatch, `from ... import`, host standard library,
  etc.), undocumented syntax preferences, and cosmetic message differences that
  do not affect the boundary.
- Ordinary functional bugs without a security impact; report those with the bug
  issue template.
- Vulnerabilities in Python itself or in the host operating system.

## Security model in brief

- `.ak` source is translated token-by-token and parsed to an AST with
  `ast.parse(..., mode="exec")`; the resulting tree is validated against an
  allowlist and executed by AkuuPy's own evaluator. There is no runtime `eval`,
  `exec`, or `compile` of user code.
- Programs receive only interpreter-owned values: 25 whitelisted builtin
  wrappers, a controlled `super` helper, 31 controlled exception classes, and
  user-defined objects. Raw host functions, modules, classes, and types are not
  exposed.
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
- `SecurityError`, `ExecutionLimitError`, static validation errors, and
  unsupported-feature errors are not catchable by `.ak` exception handlers.
- Structured diagnostics contain only JSON primitives and frame metadata.
  Opt-in trace events contain only source-location metadata and details; trace
  hooks are host callbacks and add no `.ak` names, builtins, or attributes.
- Resource limits are always on: `max_steps`, `max_recursion_depth`,
  `max_sequence_length`, `max_integer_bits`, and `max_power_exponent`.

## Secure use guidance

- Run untrusted `.ak` code only in a dedicated process or container with
  OS-level CPU, memory, file, network, and timeout restrictions.
- Keep `module_root` as narrow as possible and do not place secrets or unrelated
  files inside it.
- Treat `input_fn`, streams, and any host code that embeds AkuuPy as trusted.
- Keep limits tightened for public or embedded execution; do not raise them
  without understanding the memory and host-call cost.
- Use the latest available source (public 0.3.x, or the prepared 0.4.0 branch
  when evaluating developer tools) and run the test suite, including the
  security/limit tests in `tests/test_v03_features.py` and
  `tests/test_v04_features.py`, after local changes.
- AkuuPy has no third-party runtime dependencies, which keeps the supply chain
  limited to Python and the standard library.
