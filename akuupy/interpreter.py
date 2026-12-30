"""Tree-walking interpreter for AkuuPy 0.6.

Pipeline
--------
1. Translate Somali keywords to Python keywords with :mod:`akuupy.translator`.
2. Parse the translated text with :func:`ast.parse` to obtain a syntax tree.
3. Statically validate the tree and analyze lexical scopes.
4. Execute the tree with this module's own evaluator.

Security boundary
-----------------
The interpreter never calls ``eval``, ``exec``, or host callables supplied by
the program.  It executes only AST nodes it understands, calls only its own
``UserFunction``/``BuiltinFunction``/``BoundMethod`` wrappers, exposes only
whitelisted builtin functions and methods on built-in value types, rejects
private/dunder attributes, and enforces configurable resource limits.  This is
a restrictive execution boundary, not a hardened operating-system sandbox; see
README.md for the remaining limitations.
"""

from __future__ import annotations

import ast
import operator
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterator, TextIO

from ._analysis import ScopeInfo, SourceMap, analyze_scopes, validate_program
from ._builtins import (
    call_bound_method,
    make_builtins,
    make_exception_classes,
    make_extra_builtins,
)
from ._stdlib import build_stdlib_module
from ._stdlib._policy import StdlibPolicy
from ._runtime import (
    AkuuClass,
    AkuuInstance,
    AkuuModule,
    AkuuSuper,
    BoundExceptionInit,
    BoundMethod,
    BoundUserMethod,
    BuiltinFunction,
    Env,
    ExecutionLimits,
    LambdaFunction,
    UserFunction,
    _AkuuRaised,
    _BreakSignal,
    _ContinueSignal,
    _Frame,
    _MISSING,
    _ReturnSignal,
    _exception_message,
    compute_c3_mro,
    method_allowed,
)
from .errors import (
    AkuuError,
    AkuuRuntimeError,
    AkuuSyntaxError,
    ExecutionLimitError,
    RuntimeFrame,
    SecurityError,
    UnsupportedFeatureError,
    describe_host_exception,
)
from .tracing import TraceEvent
from .translator import TranslationResult, translate_with_details


# ---------------------------------------------------------------------------
# Operator tables
# ---------------------------------------------------------------------------


_BINOP_FUNCS: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.LShift: operator.lshift,
    ast.RShift: operator.rshift,
    ast.BitOr: operator.or_,
    ast.BitXor: operator.xor,
    ast.BitAnd: operator.and_,
}

_UNARY_FUNCS: dict[type[ast.unaryop], Callable[[Any], Any]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Invert: operator.invert,
}

_COMPARE_FUNCS: dict[type[ast.cmpop], Callable[[Any, Any], bool]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
    ast.In: lambda left, right: operator.contains(right, left),
    ast.NotIn: lambda left, right: not operator.contains(right, left),
}

_NUMBER_RE = re.compile(r"\d+")

# Width/precision fields of printf-style ``%`` formatting.  Used to reject
# huge padding before the host operator allocates the resulting string.
_PERCENT_FORMAT_RE = re.compile(
    r"%(?:\([^)]*\))?[#0\- +]*(?P<width>\*|\d+)?"
    r"(?:\.(?P<precision>\*|\d+))?[hlL]?[diouxXeEfFgGcrsa%]"
)


@dataclass
class _ModuleRecord:
    """Everything needed to execute and cache one AkuuPy module."""

    name: str
    path: Path | None
    filename: str
    source: str
    source_lines: tuple[str, ...]
    translated_source: str
    source_map: SourceMap
    scopes: dict[int, ScopeInfo]
    tree: ast.Module
    env: Env
    namespace: AkuuModule | None = None
    state: str = "new"


class Interpreter:
    """Execute AkuuPy source on a restrictive, AST-walking runtime."""

    _MAX_EXCEPTION_CAUSE_DEPTH = 32

    def __init__(
        self,
        *,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
        input_fn: Callable[[str], str] | None = None,
        limits: ExecutionLimits | None = None,
        module_root: str | Path | None = None,
        trace_hook: Callable[[TraceEvent], None] | None = None,
        stdlib_policy: StdlibPolicy | None = None,
    ) -> None:
        self.stdin: TextIO = stdin if stdin is not None else sys.stdin
        self.stdout: TextIO = stdout if stdout is not None else sys.stdout
        self._input_fn = input_fn
        if limits is None:
            limits = ExecutionLimits()
        if not isinstance(limits, ExecutionLimits):
            raise TypeError("limits must be an ExecutionLimits instance")
        if trace_hook is not None and not callable(trace_hook):
            raise TypeError("trace_hook must be callable")
        if stdlib_policy is None:
            stdlib_policy = StdlibPolicy()
        if not isinstance(stdlib_policy, StdlibPolicy):
            raise TypeError("stdlib_policy must be a StdlibPolicy instance")
        self.limits = limits
        self._stdlib_policy = stdlib_policy
        self.module_root: Path | None = (
            None if module_root is None else Path(module_root).resolve()
        )
        self.trace_hook = trace_hook
        self._exception_classes = make_exception_classes()
        self._builtin_namespace: dict[str, Any] = make_builtins()
        self._builtin_namespace.update(make_extra_builtins())
        self._builtin_namespace.update(self._exception_classes)

        # Execution state (reinitialized for every run).
        self.source = ""
        self.filename = "<akuu>"
        self.source_lines: list[str] = []
        self.translated_source = ""
        self._source_map: SourceMap | None = None
        self.scopes: dict[int, ScopeInfo] = {}
        self.module_env: Env | None = None
        self.frames: list[_Frame] = []
        self.steps = 0

        # Module/import state and language-level exception state.
        self._modules: dict[Path, _ModuleRecord] = {}
        self._env_records: dict[int, _ModuleRecord] = {}
        self._import_stack: list[_ModuleRecord] = []
        self._package_namespaces: dict[str, AkuuModule] = {}
        self._stdlib_modules: dict[str, AkuuModule] = {}
        self._active_root: Path = Path.cwd().resolve()
        self._exception_stack: list[_AkuuRaised] = []
        self._class_build_stack: list[AkuuClass] = []

    @property
    def stdlib_policy(self) -> StdlibPolicy:
        """Immutable standard-library policy configured for this interpreter."""

        return self._stdlib_policy

    @property
    def modules(self) -> dict[Path, _ModuleRecord]:
        """Canonical-path module cache for the current run (read-only use)."""

        return dict(self._modules)

    # -- public API ------------------------------------------------------
    @staticmethod
    def _pseudo_filename(filename: str) -> bool:
        return filename.startswith("<") and filename.endswith(">")

    def _main_path_from_filename(self, filename: str) -> Path | None:
        if self._pseudo_filename(filename):
            return None
        try:
            return Path(filename).resolve()
        except OSError:  # pragma: no cover - defensive path failure
            return None

    @staticmethod
    def _is_within(path: Path, root: Path) -> bool:
        try:
            path.relative_to(root)
        except ValueError:
            return False
        return True

    def _reset_run_state(self) -> None:
        self._modules = {}
        self._env_records = {}
        self._import_stack = []
        self._package_namespaces = {}
        self._stdlib_modules = {}
        self._exception_stack = []
        self._class_build_stack = []

    def execute(self, source: str, filename: str = "<akuu>") -> None:
        """Translate, validate, and execute *source*."""

        if not isinstance(source, str):
            raise TypeError("source must be a str")

        translation, tree = self._translate_and_parse(source, filename)
        source_map = SourceMap(translation)
        validate_program(tree, source_map)
        scopes = analyze_scopes(tree, source_map)

        self._reset_run_state()
        candidate_main = self._main_path_from_filename(filename)
        if self.module_root is not None:
            self._active_root = self.module_root
        elif candidate_main is not None and candidate_main.parent.is_dir():
            self._active_root = candidate_main.parent
        else:
            self._active_root = Path.cwd().resolve()
        main_path: Path | None = None
        if candidate_main is not None and candidate_main.is_file():
            if self._is_within(candidate_main, self._active_root):
                main_path = candidate_main

        self.source = source
        self.filename = filename
        self.source_lines = source.splitlines()
        self.translated_source = translation.translated
        self._source_map = source_map
        self.scopes = scopes
        self.steps = 0
        self.frames = []

        module_scope = scopes[id(tree)]
        module_env = Env(parent=None, scope=module_scope, is_module=True)
        self.module_env = module_env
        stem = main_path.stem if main_path is not None else "<main>"
        namespace = AkuuModule(name=stem, env=module_env, path=main_path)
        record = _ModuleRecord(
            name=stem,
            path=main_path,
            filename=filename,
            source=source,
            source_lines=tuple(self.source_lines),
            translated_source=translation.translated,
            source_map=source_map,
            scopes=scopes,
            tree=tree,
            env=module_env,
            namespace=namespace,
            state="loading",
        )
        if main_path is not None:
            self._modules[main_path] = record
            self._env_records[id(module_env)] = record

        frame = _Frame(
            "<module>",
            1,
            filename=filename,
            source_lines=tuple(self.source_lines),
        )
        self.frames.append(frame)
        completed = False
        try:
            self._emit_trace("call", frame=frame)
            try:
                self._exec_block(tree.body, module_env, module_scope)
            except (_ReturnSignal, _BreakSignal, _ContinueSignal):
                self._runtime_error(
                    "SyntaxError", "Bayaanka (statement) waa meel aan sax ahayn."
                )
            except _AkuuRaised as signal:
                self._raise_uncaught(signal)
            except AkuuError:
                raise
            except Exception as exc:  # host operation failure at module level
                raise self._convert_host_exception(exc) from exc
            record.state = "loaded"
            completed = True
        except BaseException:
            record.state = "failed"
            if main_path is not None and self._modules.get(main_path) is record:
                self._modules.pop(main_path, None)
            raise
        finally:
            try:
                if completed:
                    self._emit_trace("return", frame=frame)
            finally:
                self.frames.pop()
                if main_path is not None:
                    self._env_records.pop(id(module_env), None)
        return None

    def run(self, source: str, filename: str = "<akuu>") -> None:
        """Alias for :meth:`execute`."""

        return self.execute(source, filename=filename)

    def run_file(self, path: str | Path) -> None:
        """Read a UTF-8 ``.ak`` file and execute it."""

        file_path = Path(path)
        # When no explicit module_root was configured, execute() derives the
        # approved root from this resolved file's directory.  Keeping
        # module_root untouched lets one interpreter run files from different
        # directories safely.
        # Decode bytes directly so line endings (LF/CRLF) are preserved exactly.
        source = file_path.read_bytes().decode("utf-8-sig")
        self.execute(source, filename=str(file_path))

    def check(self, source: str, filename: str = "<akuu>") -> None:
        """Translate, parse, validate, and analyze *source* without running it.

        Raises the same translation/syntax/unsupported-feature/security errors
        that :meth:`execute` would raise before executing the first statement.
        ``translated_source`` is updated so callers can inspect the Python form.
        """

        if not isinstance(source, str):
            raise TypeError("source must be a str")

        translation, tree = self._translate_and_parse(source, filename)
        source_map = SourceMap(translation)
        validate_program(tree, source_map)
        analyze_scopes(tree, source_map)
        self.filename = filename
        self.translated_source = translation.translated

    # -- translation / parsing -----------------------------------------
    def _translate_and_parse(
        self, source: str, filename: str
    ) -> tuple[TranslationResult, ast.Module]:
        translation = translate_with_details(source, filename=filename)
        try:
            tree = ast.parse(translation.translated, filename=filename, mode="exec")
        except SyntaxError as exc:
            raise self._syntax_error_from_python(exc, translation) from exc
        return translation, tree

    def _syntax_error_from_python(
        self, exc: SyntaxError, translation: TranslationResult
    ) -> AkuuSyntaxError:
        source_map = SourceMap(translation)
        lineno = exc.lineno or 1
        translated_line = source_map.translated_line(lineno) or (exc.text or "")
        translated_column = max((exc.offset or 1) - 1, 0)
        original_line = source_map.original_line(lineno)
        column = (
            source_map.map_column(lineno, translated_column)
            if original_line is not None
            else None
        )
        if lineno > len(translated_line) + 1:  # pragma: no cover - defensive
            lineno = max(1, len(translation.translated.splitlines()))
        return AkuuSyntaxError(
            f"Qaab-dhismeed khaldan: {exc.msg}",
            filename=translation.filename,
            lineno=lineno,
            column=column,
            source_line=original_line,
        )

    # -- tracing and errors ----------------------------------------------
    def _set_frame_location(
        self, node: ast.AST, *, only_same_line: bool = False
    ) -> None:
        """Record original-source location on the active frame.

        Statements always advance the frame line.  Expressions refine the
        column only while they stay on the current line, preserving the
        long-standing traceback line for loop conditions and calls that span
        lines.
        """

        if not self.frames:
            return
        frame = self.frames[-1]
        if self._source_map is not None:
            location = self._source_map.location_for_ast(node)
            lineno = location.get("lineno")
            if (
                only_same_line
                and not frame.precise_lines
                and lineno is not None
                and lineno != frame.lineno
            ):
                return
            if lineno is not None:
                frame.lineno = lineno
            column = location.get("column")
            if column is not None:
                frame.column = column
            return
        lineno = getattr(node, "lineno", None)
        if (
            only_same_line
            and not frame.precise_lines
            and lineno is not None
            and lineno != frame.lineno
        ):
            return
        if lineno is not None:
            frame.lineno = lineno
        col_offset = getattr(node, "col_offset", None)
        if col_offset is not None:
            frame.column = col_offset

    def _emit_trace(
        self,
        kind: str,
        *,
        detail: str | None = None,
        frame: _Frame | None = None,
    ) -> None:
        hook = self.trace_hook
        if hook is None:
            return
        if frame is not None:
            active = frame
        elif self.frames:
            active = self.frames[-1]
        else:
            return
        source_line = ""
        if 1 <= active.lineno <= len(active.source_lines):
            source_line = active.source_lines[active.lineno - 1]
        hook(
            TraceEvent(
                kind=kind,
                filename=active.filename,
                lineno=active.lineno,
                function=active.name,
                source_line=source_line,
                column=active.column,
                depth=len(self.frames),
                detail=detail,
            )
        )

    def _snapshot(self) -> tuple[RuntimeFrame, ...]:
        frames: list[RuntimeFrame] = []
        for frame in self.frames:
            line = ""
            if 1 <= frame.lineno <= len(frame.source_lines):
                line = frame.source_lines[frame.lineno - 1]
            frames.append(
                RuntimeFrame(
                    name=frame.name,
                    lineno=frame.lineno,
                    filename=frame.filename,
                    source_line=line,
                    column=frame.column,
                )
            )
        return tuple(frames)

    def _runtime_error(self, python_type: str, message: str) -> None:
        self._emit_trace("exception", detail=python_type)
        frames = self._snapshot()
        if python_type == "SecurityError":
            raise SecurityError(message, frames=frames)
        if python_type == "ExecutionLimitError":
            raise ExecutionLimitError(message, frames=frames)
        raise AkuuRuntimeError(message, python_type=python_type, frames=frames)

    def _limit(self, message: str) -> None:
        self._runtime_error("ExecutionLimitError", message)

    def _convert_host_exception(self, exc: BaseException) -> AkuuRuntimeError:
        try:
            message, python_type = describe_host_exception(exc)
        except Exception:
            # Formatting a host exception invokes ``repr``/``str`` on its
            # user-controlled arguments.  Never let a secondary host failure
            # (for example RecursionError from cyclic data) escape raw.
            message = "Khalad lama filaan ah."
            python_type = type(exc).__name__
        self._emit_trace("exception", detail=python_type)
        return AkuuRuntimeError(
            message, python_type=python_type, frames=self._snapshot()
        )

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > self.limits.max_steps:
            self._limit(
                f"Xadka tallaabooyinka fulinta ({self.limits.max_steps}) ayaa la gaaray."
            )

    def _charge_steps(self, count: int) -> None:
        """Charge a batch of interpreter steps for bounded library work."""

        self.steps += max(1, int(count))
        if self.steps > self.limits.max_steps:
            self._limit(
                f"Xadka tallaabooyinka fulinta ({self.limits.max_steps}) ayaa la gaaray."
            )

    def _check_int_size(self, value: Any) -> None:
        if (
            isinstance(value, int)
            and not isinstance(value, bool)
            and value.bit_length() > self.limits.max_integer_bits
        ):
            self._limit(
                f"Xadka cabbirka tirooyinka ({self.limits.max_integer_bits} bits) ayaa la gaaray."
            )

    def _type_name(self, value: Any) -> str:
        if isinstance(value, AkuuInstance):
            return value.klass.name
        if isinstance(value, AkuuClass):
            return "fasal"
        if isinstance(value, AkuuModule):
            return "module"
        if isinstance(value, AkuuSuper):
            return "super"
        if isinstance(value, (UserFunction, LambdaFunction, BoundUserMethod, BoundMethod, BoundExceptionInit)):
            return (
                "hab"
                if not isinstance(value, (UserFunction, LambdaFunction))
                else "shaqo"
            )
        if isinstance(value, BuiltinFunction):
            return "builtin shaqo"
        return type(value).__name__

    # -- iterable helpers ------------------------------------------------
    def _iter_values(self, value: Any) -> Iterator[Any]:
        """Yield from an AkuuPy value while charging one step per item."""

        try:
            iterator = iter(value)
        except TypeError:
            self._runtime_error(
                "TypeError",
                f"Nooca xogta lama jaanqaadayo. Qiimaha noociisu yahay '{self._type_name(value)}' lama rogrogmi karo (not iterable).",
            )
            raise AssertionError("unreachable")  # pragma: no cover
        while True:
            self._tick()
            try:
                item = next(iterator)
            except StopIteration:
                return
            yield item

    def _collect_iterable(self, value: Any, *, limit: int | None = None) -> list[Any]:
        if limit is None:
            limit = self.limits.max_sequence_length
        items: list[Any] = []
        for item in self._iter_values(value):
            items.append(item)
            if len(items) > limit:
                self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        return items

    def _ensure_callable(self, value: Any, label: str) -> None:
        if not isinstance(
            value,
            (
                UserFunction,
                LambdaFunction,
                BuiltinFunction,
                BoundMethod,
                BoundUserMethod,
                BoundExceptionInit,
                AkuuClass,
            ),
        ):
            self._runtime_error(
                "TypeError",
                f"Nooca xogta lama jaanqaadayo. {label} waa inuu noqdaa shaqo la wici karo (callable), laakiin waxaa la helay '{self._type_name(value)}'.",
            )

    # -- calls and argument binding -------------------------------------
    def _invoke(self, func: Any, args: list[Any], kwargs: dict[str, Any]) -> Any:
        self._tick()
        if isinstance(func, (UserFunction, LambdaFunction)):
            return self._call_user_function(func, args, kwargs)
        if isinstance(func, BuiltinFunction):
            return func.impl(self, args, kwargs)
        if isinstance(func, BoundMethod):
            return call_bound_method(self, func, args, kwargs)
        if isinstance(func, BoundUserMethod):
            return self._call_user_function(
                func.function,
                [func.instance, *args],
                kwargs,
                instance=func.instance,
                owner_class=func.owner,
            )
        if isinstance(func, BoundExceptionInit):
            return self._native_exception_init(func, args, kwargs)
        if isinstance(func, AkuuClass):
            return self._instantiate_class(func, args, kwargs)
        self._runtime_error(
            "TypeError",
            f"Nooca xogta lama jaanqaadayo. Qiimaha noociisu yahay '{self._type_name(func)}' lama wici karo (not callable).",
        )
        raise AssertionError("unreachable")  # pragma: no cover

    def _native_exception_init(
        self, bound: BoundExceptionInit, args: list[Any], kwargs: dict[str, Any]
    ) -> None:
        if kwargs:
            self._runtime_error(
                "TypeError",
                "Tirada arguments-ka sax ma aha. __init__-ka khaladka ma aqbalo doodda keyword ah.",
            )
        if bound.set_exception_args:
            bound.instance.attrs["args"] = tuple(args)
            return None
        if args:
            self._runtime_error(
                "TypeError",
                "Tirada arguments-ka sax ma aha. __init__-ka saldhigga (object) ma qaato dood.",
            )
        return None

    def _instantiate_class(
        self, klass: AkuuClass, args: list[Any], kwargs: dict[str, Any]
    ) -> AkuuInstance:
        instance = AkuuInstance(klass)
        found = self._lookup_class_attr(klass, "__init__")
        if found is not None:
            owner, initializer = found
            if isinstance(initializer, (UserFunction, LambdaFunction)):
                result = self._call_user_function(
                    initializer,
                    [instance, *args],
                    kwargs,
                    instance=instance,
                    owner_class=initializer.owner_class or owner,
                )
                if result is not None:
                    self._runtime_error(
                        "TypeError",
                        f"__init__-ka fasal-ka '{klass.name}' waa inuu soo celiyaa None.",
                    )
                return instance
            if isinstance(initializer, (AkuuClass, BuiltinFunction, BoundMethod, BoundUserMethod)):
                self._invoke(initializer, [instance, *args], kwargs)
                return instance
            self._runtime_error(
                "TypeError",
                f"Sifada '__init__' ee fasal-ka '{klass.name}' waa inay noqotaa shaqo la wici karo.",
            )
        if klass.is_exception:
            self._native_exception_init(BoundExceptionInit(instance, True), args, kwargs)
            return instance
        if args or kwargs:
            self._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. Fasal-ka '{klass.name}' ma qaato dood (wax __init__ ah lama qeexin).",
            )
        return instance

    @staticmethod
    def _root_env(env: Env) -> Env:
        current = env
        while current.parent is not None:
            current = current.parent
        return current

    def _call_user_function(
        self,
        function: UserFunction | LambdaFunction,
        args: list[Any],
        kwargs: dict[str, Any],
        *,
        instance: AkuuInstance | None = None,
        owner_class: AkuuClass | None = None,
    ) -> Any:
        if len(self.frames) >= self.limits.max_recursion_depth:
            self._limit(
                f"Xadka recursion-ka ({self.limits.max_recursion_depth}) ayaa la gaaray."
            )

        owner = owner_class if owner_class is not None else function.owner_class
        bound_instance = instance
        if bound_instance is None and owner is not None and args and isinstance(args[0], AkuuInstance):
            bound_instance = args[0]

        frame = _Frame(
            function.name,
            function.node.lineno,
            filename=function.filename,
            source_lines=function.source_lines,
            owner_class=owner,
            instance=bound_instance,
            precise_lines=isinstance(function, LambdaFunction),
        )
        self.frames.append(frame)
        completed = False
        saved_context = (
            self.filename,
            self.source_lines,
            self._source_map,
            self.scopes,
            self.module_env,
        )
        try:
            if function.filename:
                self.filename = function.filename
            if function.source_lines:
                self.source_lines = list(function.source_lines)
            if function.source_map is not None:
                self._source_map = function.source_map
            if function.scopes:
                self.scopes = function.scopes
            self.module_env = self._root_env(function.closure)

            self._emit_trace("call", frame=frame)
            bound = self._bind_arguments(function, args, kwargs)
            local_env = Env(
                parent=function.closure,
                scope=function.scope,
                is_module=False,
                values=bound,
            )
            if isinstance(function.node, ast.Lambda):
                value = self._eval(function.node.body, local_env, function.scope)
                completed = True
                return value
            try:
                self._exec_block(function.node.body, local_env, function.scope)
            except _ReturnSignal as signal:
                completed = True
                return signal.value
            completed = True
            return None
        except (_BreakSignal, _ContinueSignal):
            self._runtime_error(
                "SyntaxError",
                f"Bayaanka 'break' ama 'continue' laguma isticmaali karo gudaha shaqada '{function.name}'.",
            )
        except AkuuError:
            raise
        except Exception as exc:
            raise self._convert_host_exception(exc) from exc
        finally:
            try:
                if completed:
                    self._emit_trace("return", frame=frame)
            finally:
                self.frames.pop()
                (
                    self.filename,
                    self.source_lines,
                    self._source_map,
                    self.scopes,
                    self.module_env,
                ) = saved_context

    def _bind_arguments(
        self,
        function: UserFunction | LambdaFunction,
        args: list[Any],
        kwargs: dict[str, Any],
    ) -> dict[str, Any]:
        arguments = function.node.args
        posonly = [arg.arg for arg in arguments.posonlyargs]
        regular = [arg.arg for arg in arguments.args]
        pos_params = posonly + regular
        kwonly = [arg.arg for arg in arguments.kwonlyargs]
        local: dict[str, Any] = {}
        varargs: list[Any] = []
        extra_kwargs: dict[str, Any] = {}

        n_pos = len(pos_params)
        if len(args) > n_pos and arguments.vararg is None:
            self._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. {function.name}() wuxuu qaataa ugu badnaan {n_pos} dood oo boos ah, laakiin {len(args)} ayaa la bixiyay.",
            )
        for index, value in enumerate(args):
            if index < n_pos:
                local[pos_params[index]] = value
            else:
                varargs.append(value)

        posonly_set = set(posonly)
        regular_set = set(regular)
        kwonly_set = set(kwonly)

        for key, value in kwargs.items():
            if key in posonly_set:
                if arguments.kwarg is not None:
                    extra_kwargs[key] = value
                else:
                    self._runtime_error(
                        "TypeError",
                        f"Tirada arguments-ka sax ma aha. {function.name}() ma aqbalo doodda keyword ah '{key}'.",
                    )
            elif key in regular_set or key in kwonly_set:
                if key in local:
                    self._runtime_error(
                        "TypeError",
                        f"Tirada arguments-ka sax ma aha. {function.name}() waxaa loo helay qiime laba jeer doodda '{key}'.",
                    )
                local[key] = value
            elif arguments.kwarg is not None:
                extra_kwargs[key] = value
            else:
                self._runtime_error(
                    "TypeError",
                    f"Tirada arguments-ka sax ma aha. {function.name}() ma aqbalo doodda keyword ah '{key}'.",
                )

        first_default = n_pos - len(function.defaults)
        missing_positional: list[str] = []
        for index, param in enumerate(pos_params):
            if param in local:
                continue
            if index >= first_default:
                local[param] = function.defaults[index - first_default]
            else:
                missing_positional.append(param)
        if missing_positional:
            self._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. {function.name}() waxaa ka maqan dood boos ah: {', '.join(missing_positional)}.",
            )

        missing_kwonly: list[str] = []
        for param, default in zip(kwonly, function.kw_defaults):
            if param in local:
                continue
            if default is _MISSING:
                missing_kwonly.append(param)
            else:
                local[param] = default
        if missing_kwonly:
            self._runtime_error(
                "TypeError",
                f"Tirada arguments-ka sax ma aha. {function.name}() waxaa ka maqan dood keyword-only ah: {', '.join(missing_kwonly)}.",
            )

        if arguments.vararg is not None:
            local[arguments.vararg.arg] = tuple(varargs)
        if arguments.kwarg is not None:
            local[arguments.kwarg.arg] = extra_kwargs
        return local

    # -- operators and formatting guards --------------------------------
    def _apply_binop(self, op: ast.operator, left: Any, right: Any) -> Any:
        limits = self.limits

        if isinstance(op, ast.Mod) and isinstance(left, str):
            self._guard_percent_format(left, right)

        if isinstance(op, ast.Pow):
            if isinstance(right, int) and abs(right) > limits.max_power_exponent:
                self._limit(
                    f"Xadka exponent-ka power-ka ({limits.max_power_exponent}) ayaa la gaaray."
                )
            if (
                isinstance(left, int)
                and isinstance(right, int)
                and right > 0
                and left.bit_length() * right > limits.max_integer_bits
            ):
                self._limit(
                    f"Xadka cabbirka tirooyinka ({limits.max_integer_bits} bits) ayaa la gaaray."
                )
        elif isinstance(op, ast.Mult):
            for sequence, count in ((left, right), (right, left)):
                if (
                    isinstance(sequence, (str, list, tuple))
                    and isinstance(count, int)
                    and count > 0
                    and len(sequence) * count > limits.max_sequence_length
                ):
                    self._limit(
                        f"Xadka dhererka xogta ({limits.max_sequence_length}) ayaa la gaaray."
                    )
            if isinstance(left, int) and isinstance(right, int):
                if left.bit_length() + right.bit_length() > limits.max_integer_bits:
                    self._limit(
                        f"Xadka cabbirka tirooyinka ({limits.max_integer_bits} bits) ayaa la gaaray."
                    )
        elif isinstance(op, ast.LShift):
            if isinstance(left, int) and isinstance(right, int) and right > 0:
                if (
                    right > limits.max_integer_bits
                    or left.bit_length() + right > limits.max_integer_bits
                ):
                    self._limit(
                        f"Xadka cabbirka tirooyinka ({limits.max_integer_bits} bits) ayaa la gaaray."
                    )

        result = _BINOP_FUNCS[type(op)](left, right)
        self._check_int_size(result)
        if (
            isinstance(result, (str, list, tuple, dict, set, frozenset))
            and len(result) > limits.max_sequence_length
        ):
            self._limit(
                f"Xadka dhererka xogta ({limits.max_sequence_length}) ayaa la gaaray."
            )
        return result

    def _apply_unary(self, op: ast.unaryop, value: Any) -> Any:
        if isinstance(op, ast.Not):
            return not bool(value)
        result = _UNARY_FUNCS[type(op)](value)
        self._check_int_size(result)
        return result

    def _guard_format_spec(self, spec: str) -> None:
        limit = self.limits.max_sequence_length
        limit_digits = str(limit)
        for match in _NUMBER_RE.findall(spec):
            normalized = match.lstrip("0") or "0"
            if len(normalized) > len(limit_digits) or (
                len(normalized) == len(limit_digits) and normalized > limit_digits
            ):
                self._limit(
                    f"Xadka dhererka xogta ({limit}) ayaa la gaaray."
                )

    def _guard_percent_format(self, fmt: str, values: Any) -> None:
        """Reject huge printf-style widths/precisions before allocation."""

        limit = self.limits.max_sequence_length
        limit_digits = str(limit)
        star_count = 0
        for match in _PERCENT_FORMAT_RE.finditer(fmt):
            for token in (match.group("width"), match.group("precision")):
                if token == "*":
                    star_count += 1
                    continue
                if token is None:
                    continue
                normalized = token.lstrip("0") or "0"
                if len(normalized) > len(limit_digits) or (
                    len(normalized) == len(limit_digits)
                    and normalized > limit_digits
                ):
                    self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        if star_count and isinstance(values, tuple):
            # Dynamic ``*`` widths consume positional integers first.
            for value in values[:star_count]:
                if (
                    isinstance(value, int)
                    and not isinstance(value, bool)
                    and abs(value) > limit
                ):
                    self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")

    # -- name bindings ---------------------------------------------------
    def _module_lookup(self, name: str) -> Any:
        module_env = self.module_env
        if module_env is not None and name in module_env.values:
            return module_env.values[name]
        if name in self._builtin_namespace:
            return self._builtin_namespace[name]
        self._runtime_error("NameError", f"Magac '{name}' lama aqoonsan. Variable aan jirin.")
        raise AssertionError("unreachable")  # pragma: no cover

    def _store_name(
        self, name: str, value: Any, env: Env, scope: ScopeInfo
    ) -> None:
        module_env = self.module_env
        if module_env is None:  # pragma: no cover - defensive
            raise AssertionError("module environment is not initialized")
        if scope.kind == "module" or name in scope.globals:
            module_env.values[name] = value
            return
        if name in scope.nonlocals:
            self._find_nonlocal_env(env.parent, name).values[name] = value
            return
        if scope.kind == "class":
            limit = self.limits.max_sequence_length
            if name not in env.values and len(env.values) >= limit:
                self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        env.values[name] = value

    def _find_nonlocal_env(self, start: Env | None, name: str) -> Env:
        current = start
        while current is not None and not current.is_module:
            if current.scope.kind != "class" and name in current.scope.locals:
                return current
            current = current.parent
        # (nonlocal targets are validated at definition time)
        self._runtime_error(
            "SyntaxError",
            f"'nonlocal {name}' waa inuu jiraa doorsoome maxalli ah oo ku jira shaqo kale.",
        )
        raise AssertionError("unreachable")  # pragma: no cover

    def _lookup_free(self, start: Env | None, name: str) -> Any:
        current = start
        while current is not None and not current.is_module:
            if current.scope.kind != "class" and name in current.scope.locals:
                if name not in current.values:
                    self._runtime_error(
                        "NameError",
                        f"Doorsoomaha xiran (free variable) '{name}' wali lama xidhin.",
                    )
                return current.values[name]
            current = current.parent
        self._runtime_error("NameError", f"Magac '{name}' lama aqoonsan. Variable aan jirin.")
        raise AssertionError("unreachable")  # pragma: no cover

    def _load_name(self, name: str, env: Env, scope: ScopeInfo) -> Any:
        if scope.kind == "module":
            return self._module_lookup(name)
        if scope.kind == "class":
            # Class bodies behave like a namespace followed by the enclosing
            # lexical scope: names already assigned in the body win, otherwise
            # lookup falls through (unlike functions, there is no early
            # UnboundLocal error for a class-local name).
            if name in env.values:
                return env.values[name]
            if name in scope.globals:
                return self._module_lookup(name)
            if name in scope.frees:
                return self._lookup_free(env.parent, name)
            return self._module_lookup(name)
        if name in scope.locals:
            if name not in env.values:
                self._runtime_error(
                    "UnboundLocalError",
                    f"Doorsoomaha maxalliga ah '{name}' waa la isticmaalay ka hor inta aan la xidhin.",
                )
            return env.values[name]
        if name in scope.globals:
            return self._module_lookup(name)
        if name in scope.frees:
            return self._lookup_free(env.parent, name)
        return self._module_lookup(name)

    def _delete_name(self, name: str, env: Env, scope: ScopeInfo) -> None:
        module_env = self.module_env
        if module_env is None:  # pragma: no cover - defensive
            raise AssertionError("module environment is not initialized")
        if scope.kind == "module" or name in scope.globals:
            if name in module_env.values:
                del module_env.values[name]
                return
            self._runtime_error("NameError", f"Magac '{name}' lama aqoonsan. Variable aan jirin.")
        if name in scope.nonlocals:
            target = self._find_nonlocal_env(env.parent, name)
            if name not in target.values:
                self._runtime_error(
                    "NameError",
                    f"Doorsoomaha xiran (free variable) '{name}' wali lama xidhin.",
                )
            del target.values[name]
            return
        if name in env.values:
            del env.values[name]
            return
        self._runtime_error(
            "UnboundLocalError",
            f"Doorsoomaha maxalliga ah '{name}' lama tirtiri karo; ma uusan xidhna.",
        )

    # -- attributes ------------------------------------------------------
    def _unsupported_runtime(self, feature: str, node: ast.AST) -> None:
        if self._source_map is not None:
            raise UnsupportedFeatureError(
                feature, **self._source_map.location_for_ast(node)
            )
        lineno = getattr(node, "lineno", None)
        line = None
        if lineno is not None and 1 <= lineno <= len(self.source_lines):
            line = self.source_lines[lineno - 1]
        raise UnsupportedFeatureError(
            feature, filename=self.filename, lineno=lineno, source_line=line
        )

    @staticmethod
    def _lookup_class_attr(
        klass: AkuuClass, name: str
    ) -> tuple[AkuuClass, Any] | None:
        mro = klass.mro if klass.mro else (klass,)
        for owner in mro:
            if name in owner.attrs:
                return owner, owner.attrs[name]
        return None

    @staticmethod
    def _super_mro_index(super_obj: AkuuSuper) -> int:
        mro = super_obj.instance.klass.mro or (super_obj.instance.klass,)
        for index, owner in enumerate(mro):
            if owner is super_obj.after_class:
                return index
        return -1

    def _lookup_super_attr(
        self, super_obj: AkuuSuper, name: str
    ) -> tuple[AkuuClass, Any] | None:
        mro = super_obj.instance.klass.mro or (super_obj.instance.klass,)
        index = self._super_mro_index(super_obj)
        for owner in mro[index + 1 :]:
            if name in owner.attrs:
                return owner, owner.attrs[name]
        return None

    def _get_attribute(self, obj: Any, name: str) -> Any:
        if isinstance(obj, AkuuInstance):
            if name in obj.attrs:
                return obj.attrs[name]
            found = self._lookup_class_attr(obj.klass, name)
            if found is not None:
                owner, value = found
                if isinstance(value, (UserFunction, LambdaFunction)):
                    return BoundUserMethod(
                        obj, value, value.owner_class or owner
                    )
                return value
            self._runtime_error(
                "AttributeError",
                f"Sifada '{name}' lagama helin nooca '{obj.klass.name}'.",
            )
        if isinstance(obj, AkuuSuper):
            if self._super_mro_index(obj) < 0:
                self._runtime_error(
                    "TypeError",
                    f"Fasal-ka '{obj.after_class.name}' kuma jiro MRO-ga instance-ka '{obj.instance.klass.name}'.",
                )
            if name == "__init__":
                found = self._lookup_super_attr(obj, name)
                if found is not None:
                    owner, value = found
                    if isinstance(value, (UserFunction, LambdaFunction)):
                        return BoundUserMethod(
                            obj.instance, value, value.owner_class or owner
                        )
                    if owner.is_builtin and owner.is_exception:
                        return BoundExceptionInit(obj.instance, True)
                    return value
                mro = obj.instance.klass.mro or (obj.instance.klass,)
                index = self._super_mro_index(obj)
                native = any(
                    owner.is_builtin and owner.is_exception
                    for owner in mro[index + 1 :]
                )
                return BoundExceptionInit(obj.instance, native)
            found = self._lookup_super_attr(obj, name)
            if found is not None:
                owner, value = found
                if isinstance(value, (UserFunction, LambdaFunction)):
                    return BoundUserMethod(
                        obj.instance, value, value.owner_class or owner
                    )
                return value
            self._runtime_error(
                "AttributeError",
                f"Sifada '{name}' lagama helin nooca 'super'.",
            )
        if isinstance(obj, AkuuClass):
            found = self._lookup_class_attr(obj, name)
            if found is not None:
                return found[1]
            self._runtime_error(
                "AttributeError",
                f"Sifada '{name}' lagama helin fasal-ka '{obj.name}'.",
            )
        if isinstance(obj, AkuuModule):
            if name in obj.children:
                return obj.children[name]
            if obj.exports is not None and name in obj.exports:
                return obj.exports[name]
            if obj.env is not None and name in obj.env.values:
                return obj.env.values[name]
            self._runtime_error(
                "AttributeError",
                f"Sifada '{name}' lagama helin nooca 'module'.",
            )
        if method_allowed(obj, name):
            return BoundMethod(obj, name)
        self._runtime_error(
            "AttributeError",
            f"Sifada '{name}' lagama helin nooca '{self._type_name(obj)}'.",
        )
        raise AssertionError("unreachable")  # pragma: no cover

    def _assign_attribute(
        self, obj: Any, name: str, value: Any, node: ast.AST
    ) -> None:
        if name.startswith("_"):
            self._runtime_error(
                "SecurityError",
                "Helitaanka sifooyinka gaarka ah (private/dunder attributes) waa la mamnuucay.",
            )
        if isinstance(obj, AkuuInstance):
            limit = self.limits.max_sequence_length
            if name not in obj.attrs and len(obj.attrs) >= limit:
                self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
            obj.attrs[name] = value
            return
        if isinstance(obj, AkuuClass):
            if obj.is_builtin:
                # Built-in exception classes are shared by every run on this
                # interpreter and are part of the runtime, so user code may
                # not mutate their class attributes.
                self._unsupported_runtime("attribute assignment/deletion", node)
            limit = self.limits.max_sequence_length
            if name not in obj.attrs and len(obj.attrs) >= limit:
                self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
            obj.attrs[name] = value
            return
        self._unsupported_runtime("attribute assignment/deletion", node)

    def _delete_attribute(self, obj: Any, name: str, node: ast.AST) -> None:
        if name.startswith("_"):
            self._runtime_error(
                "SecurityError",
                "Helitaanka sifooyinka gaarka ah (private/dunder attributes) waa la mamnuucay.",
            )
        if isinstance(obj, AkuuInstance):
            if name not in obj.attrs:
                found = self._lookup_class_attr(obj.klass, name)
                if found is None:
                    self._runtime_error(
                        "AttributeError",
                        f"Sifada '{name}' lagama helin nooca '{obj.klass.name}'.",
                    )
                self._runtime_error(
                    "AttributeError",
                    f"Sifada '{name}' lagama tirtiri karin; waxay ku jirtaa fasal-ka.",
                )
            del obj.attrs[name]
            return
        if isinstance(obj, AkuuClass):
            if obj.is_builtin:
                self._unsupported_runtime("attribute assignment/deletion", node)
            if name not in obj.attrs:
                self._runtime_error(
                    "AttributeError",
                    f"Sifada '{name}' lagama helin fasal-ka '{obj.name}'.",
                )
            del obj.attrs[name]
            return
        self._unsupported_runtime("attribute assignment/deletion", node)

    # -- assignment / deletion targets ----------------------------------
    def _assign_target(
        self, target: ast.AST, value: Any, env: Env, scope: ScopeInfo
    ) -> None:
        if isinstance(target, ast.Name):
            self._store_name(target.id, value, env, scope)
        elif isinstance(target, ast.Attribute):
            obj = self._eval(target.value, env, scope)
            value_to_store = value
            self._assign_attribute(obj, target.attr, value_to_store, target)
        elif isinstance(target, ast.Subscript):
            container = self._eval(target.value, env, scope)
            key = self._eval_subscript_key(target.slice, env, scope)
            self._store_subscript(container, key, value)
        elif isinstance(target, (ast.Tuple, ast.List)):
            self._unpack_target(value, target.elts, env, scope)
        else:  # pragma: no cover - blocked by static validation
            self._runtime_error("SyntaxError", "Bartilmaameedka qiimeynta ma saxna.")

    def _store_subscript(self, container: Any, key: Any, value: Any) -> None:
        """Store ``container[key] = value`` while enforcing sequence limits.

        List slice assignment can grow a list by an arbitrary iterable (for
        example ``data[0:0] = range(10**9)``), and dict subscript assignment can
        grow a dict past the configured bound; both are guarded here before the
        host operation runs.
        """

        limit = self.limits.max_sequence_length
        if isinstance(container, list) and isinstance(key, slice):
            try:
                indices = range(*key.indices(len(container)))
            except ValueError:
                indices = None  # e.g. step 0: let the host raise ValueError
            if indices is not None:
                removed = len(indices)
                allowed = limit - (len(container) - removed)
                if isinstance(value, (list, tuple)):
                    if len(value) > allowed:
                        self._limit(
                            f"Xadka dhererka xogta ({limit}) ayaa la gaaray."
                        )
                elif allowed < 0:
                    self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
                else:
                    items: list[Any] = []
                    for item in self._iter_values(value):
                        if len(items) >= allowed:
                            self._limit(
                                f"Xadka dhererka xogta ({limit}) ayaa la gaaray."
                            )
                        items.append(item)
                    value = items
        elif isinstance(container, dict):
            if key not in container and len(container) >= limit:
                self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")

        container[key] = value
        if isinstance(container, (list, dict)) and len(container) > limit:
            self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")

    def _take_fixed_items(self, value: Any, count: int) -> list[Any]:
        try:
            iterator = iter(value)
        except TypeError:
            self._runtime_error(
                "TypeError",
                f"Nooca xogta lama jaanqaadayo. Qiimaha noociisu yahay '{self._type_name(value)}' lama kala furo (not iterable).",
            )
            raise AssertionError("unreachable")  # pragma: no cover

        items: list[Any] = []
        for _ in range(count):
            self._tick()
            try:
                items.append(next(iterator))
            except StopIteration:
                self._runtime_error(
                    "ValueError",
                    f"Qiimo ku filan lama helin si loo kala furo {count} doorsoome (laakiin {len(items)} ayaa la helay).",
                )
        self._tick()
        try:
            next(iterator)
        except StopIteration:
            return items
        self._runtime_error(
            "ValueError",
            f"Qiimo badan ayaa la helay; {count} oo keliya ayaa la filayay.",
        )
        raise AssertionError("unreachable")  # pragma: no cover

    def _unpack_target(
        self,
        value: Any,
        targets: list[ast.AST],
        env: Env,
        scope: ScopeInfo,
    ) -> None:
        star_index = next(
            (index for index, item in enumerate(targets) if isinstance(item, ast.Starred)),
            None,
        )
        if star_index is None:
            items = self._take_fixed_items(value, len(targets))
            for target, item in zip(targets, items):
                self._assign_target(target, item, env, scope)
            return

        items = self._collect_iterable(
            value, limit=self.limits.max_sequence_length
        )
        before = targets[:star_index]
        after = targets[star_index + 1 :]
        required = len(before) + len(after)
        if len(items) < required:
            self._runtime_error(
                "ValueError",
                f"Qiimo ku filan lama helin si loo kala furo {len(targets)} bartilmaameed: {len(items)} ayaa la helay.",
            )
        for target, item in zip(before, items[: len(before)]):
            self._assign_target(target, item, env, scope)
        end = len(items) - len(after)
        star_items = items[len(before) : end]
        starred = targets[star_index]
        assert isinstance(starred, ast.Starred)
        self._assign_target(starred.value, star_items, env, scope)
        for target, item in zip(after, items[end:]):
            self._assign_target(target, item, env, scope)

    def _delete_target(self, target: ast.AST, env: Env, scope: ScopeInfo) -> None:
        if isinstance(target, ast.Name):
            self._delete_name(target.id, env, scope)
        elif isinstance(target, ast.Subscript):
            container = self._eval(target.value, env, scope)
            key = self._eval_subscript_key(target.slice, env, scope)
            del container[key]
        elif isinstance(target, (ast.Tuple, ast.List)):
            for element in target.elts:
                self._delete_target(element, env, scope)
        elif isinstance(target, ast.Attribute):
            obj = self._eval(target.value, env, scope)
            self._delete_attribute(obj, target.attr, target)
        else:  # pragma: no cover - blocked by static validation
            self._runtime_error("SyntaxError", "Bartilmaameedka 'del' ma saxna.")

    # -- statements ------------------------------------------------------
    def _truthy(self, value: Any) -> bool:
        return bool(value)

    def _exec_block(self, statements: list[ast.stmt], env: Env, scope: ScopeInfo) -> None:
        for statement in statements:
            self._exec_stmt(statement, env, scope)

    def _exec_stmt(self, node: ast.stmt, env: Env, scope: ScopeInfo) -> None:
        self._set_frame_location(node)
        self._emit_trace("line")
        self._tick()

        if isinstance(node, ast.Expr):
            self._eval(node.value, env, scope)
            return

        if isinstance(node, ast.Assign):
            value = self._eval(node.value, env, scope)
            for target in node.targets:
                self._assign_target(target, value, env, scope)
            return

        if isinstance(node, ast.AugAssign):
            self._exec_augassign(node, env, scope)
            return

        if isinstance(node, ast.If):
            if self._truthy(self._eval(node.test, env, scope)):
                self._exec_block(node.body, env, scope)
            else:
                self._exec_block(node.orelse, env, scope)
            return

        if isinstance(node, ast.While):
            self._exec_while(node, env, scope)
            return

        if isinstance(node, ast.For):
            self._exec_for(node, env, scope)
            return

        if isinstance(node, ast.Break):
            raise _BreakSignal()

        if isinstance(node, ast.Continue):
            raise _ContinueSignal()

        if isinstance(node, ast.Pass):
            return

        if isinstance(node, ast.FunctionDef):
            self._exec_function_def(node, env, scope)
            return

        if isinstance(node, ast.ClassDef):
            self._exec_class_def(node, env, scope)
            return

        if isinstance(node, ast.Try):
            self._exec_try(node, env, scope)
            return

        if isinstance(node, ast.Raise):
            self._exec_raise(node, env, scope)
            return

        if isinstance(node, ast.Import):
            self._exec_import(node, env, scope)
            return

        if isinstance(node, ast.Return):
            value = None if node.value is None else self._eval(node.value, env, scope)
            raise _ReturnSignal(value)

        if isinstance(node, (ast.Global, ast.Nonlocal)):
            return

        if isinstance(node, ast.Delete):
            for target in node.targets:
                self._delete_target(target, env, scope)
            return

        if isinstance(node, ast.Assert):
            if not self._truthy(self._eval(node.test, env, scope)):
                message = "Hubinta (assert) waa fashilantay."
                if node.msg is not None:
                    message += " " + str(self._eval(node.msg, env, scope))
                self._runtime_error("AssertionError", message)
            return

        # Static validation should make this unreachable.
        self._runtime_error(  # pragma: no cover - defensive
            "UnsupportedFeatureError",
            f"Maanta lama taageero: {type(node).__name__}.",
        )

    def _exec_while(self, node: ast.While, env: Env, scope: ScopeInfo) -> None:
        broken = False
        while self._truthy(self._eval(node.test, env, scope)):
            try:
                self._exec_block(node.body, env, scope)
            except _ContinueSignal:
                continue
            except _BreakSignal:
                broken = True
                break
        if not broken:
            self._exec_block(node.orelse, env, scope)

    def _exec_for(self, node: ast.For, env: Env, scope: ScopeInfo) -> None:
        iterable = self._eval(node.iter, env, scope)
        broken = False
        for item in self._iter_values(iterable):
            self._assign_target(node.target, item, env, scope)
            try:
                self._exec_block(node.body, env, scope)
            except _ContinueSignal:
                continue
            except _BreakSignal:
                broken = True
                break
        if not broken:
            self._exec_block(node.orelse, env, scope)

    def _exec_function_def(
        self, node: ast.FunctionDef, env: Env, scope: ScopeInfo
    ) -> None:
        defaults = tuple(self._eval(default, env, scope) for default in node.args.defaults)
        kw_defaults = tuple(
            _MISSING if default is None else self._eval(default, env, scope)
            for default in node.args.kw_defaults
        )
        is_method = scope.kind == "class"
        owner_class = None
        closure = env
        if is_method:
            if not self._class_build_stack:
                self._runtime_error(
                    "RuntimeError", "Hab (method) lama xidhin fasal firfircoon."
                )
            owner_class = self._class_build_stack[-1]
            closure = env.parent if env.parent is not None else env
        function = UserFunction(
            name=node.name,
            node=node,
            scope=self.scopes[id(node)],
            closure=closure,
            defaults=defaults,
            kw_defaults=kw_defaults,
            filename=self.filename,
            source_lines=tuple(self.source_lines),
            source_map=self._source_map,
            scopes=self.scopes,
            owner_class=owner_class,
        )
        self._store_name(node.name, function, env, scope)

    # -- classes ---------------------------------------------------------
    def _exec_class_def(
        self, node: ast.ClassDef, env: Env, scope: ScopeInfo
    ) -> None:
        bases: list[AkuuClass] = []
        for base_node in node.bases:
            base = self._eval(base_node, env, scope)
            if not isinstance(base, AkuuClass):
                self._runtime_error(
                    "TypeError",
                    f"Fasal-ka saldhigga (base) waa inuu noqdaa fasal AkuuPy ah, laakiin waxaa la helay '{self._type_name(base)}'.",
                )
            if any(base is existing for existing in bases):
                self._runtime_error(
                    "TypeError",
                    f"Fasal-ka saldhigga '{base.name}' laba jeer ayaa lagu sheegay.",
                )
            bases.append(base)
        bases_tuple = tuple(bases)
        klass = AkuuClass(
            name=node.name,
            bases=bases_tuple,
            is_exception=any(base.is_exception for base in bases_tuple),
        )
        try:
            klass.mro = compute_c3_mro(klass, bases_tuple)
        except ValueError as exc:
            self._runtime_error(
                "TypeError", f"MRO-ga fasal-ka '{node.name}' ma saxna: {exc}."
            )
        class_scope = self.scopes.get(id(node))
        if class_scope is None:  # pragma: no cover - analyzer guarantee
            self._runtime_error(
                "RuntimeError", f"Scope-ka fasal-ka '{node.name}' lama helin."
            )
        class_env = Env(parent=env, scope=class_scope, is_module=False)
        self._class_build_stack.append(klass)
        try:
            self._exec_block(node.body, class_env, class_scope)
        finally:
            self._class_build_stack.pop()
        klass.attrs = dict(class_env.values)
        self._store_name(node.name, klass, env, scope)

    # -- exceptions ------------------------------------------------------
    def _exception_instance_from_runtime(
        self, python_type: str, message: str, frames: tuple[RuntimeFrame, ...]
    ) -> AkuuInstance:
        klass = self._exception_classes.get(python_type)
        if klass is None or not klass.is_exception:
            klass = self._exception_classes["RuntimeError"]
        instance = AkuuInstance(klass, {"args": (message,)})
        instance._frames = frames
        return instance

    def _exception_matches(self, instance: AkuuInstance, handler_type: Any) -> bool:
        if isinstance(handler_type, tuple):
            return any(
                self._exception_matches(instance, item) for item in handler_type
            )
        if not isinstance(handler_type, AkuuClass) or not handler_type.is_exception:
            self._runtime_error(
                "TypeError",
                "Nooca xogta lama jaanqaadayo. 'except' wuxuu u baahan yahay fasal khalad (exception class) ama tuple oo fasaladaas ah.",
            )
        return any(owner is handler_type for owner in instance.klass.mro)

    def _dispatch_handlers(
        self,
        node: ast.Try,
        signal: _AkuuRaised,
        env: Env,
        scope: ScopeInfo,
    ) -> bool:
        instance = signal.instance
        for handler in node.handlers:
            if handler.type is None:
                matched = True
            else:
                handler_value = self._eval(handler.type, env, scope)
                matched = self._exception_matches(instance, handler_value)
            if not matched:
                continue
            self._exception_stack.append(signal)
            try:
                if handler.name:
                    self._store_name(handler.name, instance, env, scope)
                self._exec_block(handler.body, env, scope)
            finally:
                self._exception_stack.pop()
                if handler.name:
                    # Python removes the ``except ... as name`` target when the
                    # handler finishes, even if the handler raised or returned.
                    self._clear_handler_binding(handler.name, env, scope)
            return True
        return False

    def _clear_handler_binding(
        self, name: str, env: Env, scope: ScopeInfo
    ) -> None:
        """Remove an exception-handler variable after its handler finishes."""

        module_env = self.module_env
        if module_env is None:  # pragma: no cover - defensive
            return
        if scope.kind == "module" or name in scope.globals:
            module_env.values.pop(name, None)
            return
        if name in scope.nonlocals:
            try:
                target = self._find_nonlocal_env(env.parent, name)
            except AkuuRuntimeError:  # pragma: no cover - analyzer guarantee
                return
            target.values.pop(name, None)
            return
        env.values.pop(name, None)

    def _exec_try(self, node: ast.Try, env: Env, scope: ScopeInfo) -> None:
        pending_signal: _AkuuRaised | None = None
        pending_boundary: AkuuError | None = None

        def run_finally() -> None:
            if not node.finalbody:
                return
            if pending_signal is not None:
                self._exception_stack.append(pending_signal)
            try:
                try:
                    self._exec_block(node.finalbody, env, scope)
                except BaseException:
                    # Uncatchable boundary failures (security/limit errors)
                    # must never be replaced or swallowed by a finally block.
                    # Let the original boundary error continue to propagate.
                    if pending_boundary is None:
                        raise
            finally:
                if pending_signal is not None:
                    self._exception_stack.pop()

        try:
            try:
                try:
                    self._exec_block(node.body, env, scope)
                except _AkuuRaised as signal:
                    if not self._dispatch_handlers(node, signal, env, scope):
                        raise
                except (_ReturnSignal, _BreakSignal, _ContinueSignal):
                    raise
                except AkuuError as err:
                    # Security and execution-limit failures are deliberately
                    # not catchable by user code.  Static/validation failures
                    # are also outside the program's runtime exception model.
                    if isinstance(err, AkuuError) and (
                        not isinstance(err, AkuuRuntimeError)
                        or isinstance(err, (SecurityError, ExecutionLimitError))
                    ):
                        raise
                    instance = self._exception_instance_from_runtime(
                        err.python_type, err.message, err.frames
                    )
                    signal = _AkuuRaised(instance, err.frames)
                    if not self._dispatch_handlers(node, signal, env, scope):
                        raise signal
                except Exception as exc:
                    converted = self._convert_host_exception(exc)
                    instance = self._exception_instance_from_runtime(
                        converted.python_type, converted.message, converted.frames
                    )
                    signal = _AkuuRaised(instance, converted.frames)
                    if not self._dispatch_handlers(node, signal, env, scope):
                        raise signal from exc
                else:
                    self._exec_block(node.orelse, env, scope)
            except _AkuuRaised as propagating:
                pending_signal = propagating
                raise
            except (_ReturnSignal, _BreakSignal, _ContinueSignal):
                raise
            except AkuuError as err:
                if not isinstance(err, AkuuRuntimeError) or isinstance(
                    err, (SecurityError, ExecutionLimitError)
                ):
                    pending_boundary = err
                    raise
                instance = self._exception_instance_from_runtime(
                    err.python_type, err.message, err.frames
                )
                instance._frames = err.frames
                signal = _AkuuRaised(instance, err.frames)
                pending_signal = signal
                raise signal from err
            except Exception as exc:
                converted = self._convert_host_exception(exc)
                instance = self._exception_instance_from_runtime(
                    converted.python_type, converted.message, converted.frames
                )
                instance._frames = converted.frames
                signal = _AkuuRaised(instance, converted.frames)
                pending_signal = signal
                raise signal from exc
        finally:
            run_finally()

    def _exec_raise(self, node: ast.Raise, env: Env, scope: ScopeInfo) -> None:
        if node.exc is None:
            if not self._exception_stack:
                self._runtime_error(
                    "RuntimeError",
                    "Ma jiro khalad firfircoon (active exception) oo dib loo tuuro.",
                )
            active = self._exception_stack[-1]
            self._emit_trace("exception", detail=active.instance.klass.name)
            raise _AkuuRaised(
                active.instance,
                active.frames or self._snapshot(),
                cause=active.cause,
                cause_frames=active.cause_frames,
            )

        value = self._eval(node.exc, env, scope)
        cause_instance: AkuuInstance | None = None
        cause_frames: tuple[RuntimeFrame, ...] = ()
        if node.cause is not None:
            cause = self._eval(node.cause, env, scope)
            is_exception_cause = (
                cause is None
                or (isinstance(cause, AkuuClass) and cause.is_exception)
                or (isinstance(cause, AkuuInstance) and cause.klass.is_exception)
            )
            if not is_exception_cause:
                self._runtime_error(
                    "TypeError",
                    "'raise ... from ...' waxay u baahan tahay khalad (exception) ama None.",
                )
            if isinstance(cause, AkuuClass):
                cause_instance = self._instantiate_class(cause, [], {})
            elif isinstance(cause, AkuuInstance):
                cause_instance = cause
            if cause_instance is not None:
                cause_frames = tuple(getattr(cause_instance, "_frames", ()) or ())
        if isinstance(value, AkuuClass):
            if not value.is_exception:
                self._runtime_error(
                    "TypeError",
                    f"Fasal-ka '{value.name}' ma aha fasal khalad (exception class); lama tuuri karo.",
                )
            instance = self._instantiate_class(value, [], {})
        elif isinstance(value, AkuuInstance) and value.klass.is_exception:
            instance = value
        else:
            self._runtime_error(
                "TypeError",
                "Kaliya instance khalad (exception) ama fasal khalad ayaa la tuuri karaa.",
            )
        if node.cause is not None:
            # ``from None`` explicitly clears any previous cause; a real cause
            # is stored on the language exception instance so that a later
            # ``raise ... from caught`` can preserve a multi-link chain.
            instance._cause = cause_instance
        elif isinstance(value, AkuuInstance) and cause_instance is None:
            cause_instance = getattr(instance, "_cause", None)
            if cause_instance is not None:
                cause_frames = tuple(getattr(cause_instance, "_frames", ()) or ())
        self._emit_trace("exception", detail=instance.klass.name)
        frames = self._snapshot()
        instance._frames = frames
        raise _AkuuRaised(
            instance,
            frames,
            cause=cause_instance,
            cause_frames=cause_frames,
        )

    @staticmethod
    def _uncaught_message(instance: AkuuInstance) -> str:
        try:
            return _exception_message(instance) or instance.klass.name
        except Exception:
            # User-controlled exception attributes can be cyclic or deeply
            # nested.  Formatting must never leak a raw host error (such as
            # RecursionError) out of the interpreter boundary.
            return instance.klass.name

    def _chains_cause(self, instance: AkuuInstance) -> AkuuInstance | None:
        """Return the explicit cause of *instance*, or ``None`` when absent.

        Each exception instance stores at most one explicit cause link.
        Links are followed only when formatting an uncaught error, so this
        helper is not used on the hot path.  Cycles are detected by callers.
        """

        cause = getattr(instance, "_cause", None)
        return cause if isinstance(cause, AkuuInstance) else None

    def _uncaught_error_chain(
        self,
        instance: AkuuInstance,
        frames: tuple[RuntimeFrame, ...],
        *,
        seen: frozenset[int] = frozenset(),
        depth: int = 0,
    ) -> AkuuRuntimeError:
        seen = seen | {id(instance)}
        cause_error: AkuuRuntimeError | None = None
        cause = self._chains_cause(instance)
        if (
            cause is not None
            and depth + 1 < self._MAX_EXCEPTION_CAUSE_DEPTH
            and id(cause) not in seen
        ):
            cause_frames = tuple(getattr(cause, "_frames", ()) or ())
            cause_error = self._uncaught_error_chain(
                cause,
                cause_frames,
                seen=seen,
                depth=depth + 1,
            )
        return AkuuRuntimeError(
            self._uncaught_message(instance),
            python_type=instance.klass.name,
            frames=frames,
            cause=cause_error,
        )

    def _raise_uncaught(self, signal: _AkuuRaised) -> None:
        instance = signal.instance
        frames = signal.frames if signal.frames else self._snapshot()
        raise self._uncaught_error_chain(instance, frames)

    # -- local .ak modules ----------------------------------------------
    def _exec_import(self, node: ast.Import, env: Env, scope: ScopeInfo) -> None:
        for alias in node.names:
            name = alias.name
            parts = name.split(".")
            if (
                not name
                or any(part in ("", ".", "..") for part in parts)
                or any(not part.isidentifier() for part in parts)
            ):
                self._unsupported_runtime("module name aan sax ahayn", node)
            leaf = self._load_module(name, node)
            if alias.asname:
                self._store_name(alias.asname, leaf, env, scope)
            elif len(parts) > 1:
                top = self._package_namespaces.get(parts[0])
                if top is None:  # pragma: no cover - defensive
                    top = AkuuModule(name=parts[0])
                    self._package_namespaces[parts[0]] = top
                self._store_name(parts[0], top, env, scope)
            else:
                self._store_name(name, leaf, env, scope)

    def _module_candidates(self, name: str) -> list[Path]:
        parts = name.split(".")
        root = self._active_root.resolve()
        if not self._pseudo_filename(self.filename):
            try:
                importer_dir = Path(self.filename).resolve().parent
            except OSError:  # pragma: no cover - defensive
                importer_dir = root
        else:
            importer_dir = root
        # Only the approved root and importer directories inside it may be
        # searched.  If an API caller supplied a filename outside module_root,
        # never probe that outside directory: fall back to the approved root.
        if importer_dir == root or self._is_within(importer_dir, root):
            bases: list[Path] = [importer_dir]
            if importer_dir != root:
                bases.append(root)
        else:
            bases = [root]
        candidates: list[Path] = []
        seen: set[Path] = set()
        for base in bases:
            options = (
                base.joinpath(*parts[:-1], parts[-1] + ".ak"),
                base.joinpath(*parts, "__init__.ak"),
            )
            for candidate in options:
                try:
                    resolved = candidate.resolve()
                except OSError:  # pragma: no cover - defensive
                    resolved = candidate
                if not self._is_within(resolved, root):
                    self._runtime_error(
                        "SecurityError",
                        f"Path-ka module-ka '{name}' wuu ka baxayaa module root-ka la oggolaaday.",
                    )
                if resolved not in seen:
                    seen.add(resolved)
                    candidates.append(resolved)
        return candidates

    def _load_module(self, name: str, node: ast.AST) -> AkuuModule:
        # The reserved virtual stdlib namespace takes precedence over local
        # files and never falls back to path-based module loading.
        if name == "stdlib" or name.startswith("stdlib."):
            if name == "stdlib":
                self._runtime_error(
                    "ModuleNotFoundError",
                    "Module-ka 'stdlib' lama helin; soo geli leaf la oggolaaday sida stdlib.xisaab.",
                )
            cached = self._stdlib_modules.get(name)
            if cached is not None:
                self._register_package(name, cached)
                return cached
            namespace = build_stdlib_module(self, name)
            if namespace is None:
                self._runtime_error(
                    "ModuleNotFoundError",
                    f"Module-ka '{name}' lagama helin stdlib-ka la oggolaaday ee AkuuPy 0.6.0.",
                )
            assert namespace is not None
            self._stdlib_modules[name] = namespace
            self._register_package(name, namespace)
            return namespace

        chosen: Path | None = None
        for candidate in self._module_candidates(name):
            if candidate.is_file():
                chosen = candidate
                break
        if chosen is None:
            self._runtime_error(
                "ModuleNotFoundError",
                f"Module-ka '{name}' lama helin. Waa inuu noqdaa fayl .ak gudaha module root-ka la oggolaaday.",
            )
        assert chosen is not None

        existing = self._modules.get(chosen)
        if existing is not None:
            if existing.state == "loading":
                # Build the full import cycle.  The entry module is also a
                # loading record, but it lives in the cache without being on
                # the import stack, so include it explicitly when needed.
                index = next(
                    (
                        position
                        for position, item in enumerate(self._import_stack)
                        if item is existing
                    ),
                    None,
                )
                if index is None:
                    chain = [existing.name]
                    chain.extend(item.name for item in self._import_stack)
                else:
                    chain = [
                        item.name for item in self._import_stack[index:]
                    ]
                chain.append(name)
                self._runtime_error(
                    "ImportError",
                    "Wareegga (circular import) ayaa la ogaaday: "
                    + " -> ".join(chain)
                    + ".",
                )
            if existing.namespace is not None:
                self._register_package(name, existing.namespace)
                return existing.namespace

        try:
            source = chosen.read_bytes().decode("utf-8-sig")
        except Exception as exc:
            raise self._convert_host_exception(exc) from exc
        translation, tree = self._translate_and_parse(source, str(chosen))
        source_map = SourceMap(translation)
        validate_program(tree, source_map)
        scopes = analyze_scopes(tree, source_map)
        module_scope = scopes[id(tree)]
        module_env = Env(parent=None, scope=module_scope, is_module=True)
        namespace = AkuuModule(name=name, env=module_env, path=chosen)
        record = _ModuleRecord(
            name=name,
            path=chosen,
            filename=str(chosen),
            source=source,
            source_lines=tuple(source.splitlines()),
            translated_source=translation.translated,
            source_map=source_map,
            scopes=scopes,
            tree=tree,
            env=module_env,
            namespace=namespace,
            state="loading",
        )
        self._modules[chosen] = record
        self._env_records[id(module_env)] = record
        self._import_stack.append(record)
        try:
            self._exec_imported_record(record)
        except BaseException:
            if self._modules.get(chosen) is record:
                self._modules.pop(chosen, None)
            self._env_records.pop(id(module_env), None)
            record.state = "failed"
            raise
        finally:
            self._import_stack.pop()
        record.state = "loaded"
        self._register_package(name, namespace)
        return namespace

    def _register_package(self, name: str, namespace: AkuuModule) -> None:
        parts = name.split(".")
        if len(parts) <= 1:
            return
        top_name = parts[0]
        top = self._package_namespaces.get(top_name)
        if top is None:
            top = AkuuModule(name=top_name)
            self._package_namespaces[top_name] = top
        current = top
        for part in parts[1:-1]:
            child = current.children.get(part)
            if child is None:
                child = AkuuModule(name=part)
                current.children[part] = child
            current = child
        current.children[parts[-1]] = namespace

    def _exec_imported_record(self, record: _ModuleRecord) -> None:
        if len(self.frames) >= self.limits.max_recursion_depth:
            self._limit(
                f"Xadka recursion-ka ({self.limits.max_recursion_depth}) ayaa la gaaray."
            )
        saved_context = (
            self.filename,
            self.source_lines,
            self._source_map,
            self.scopes,
            self.module_env,
        )
        self.filename = record.filename
        self.source_lines = list(record.source_lines)
        self._source_map = record.source_map
        self.scopes = record.scopes
        self.module_env = record.env
        frame = _Frame(
            "<module>",
            1,
            filename=record.filename,
            source_lines=record.source_lines,
        )
        self.frames.append(frame)
        completed = False
        try:
            self._emit_trace("call", frame=frame)
            try:
                self._exec_block(
                    record.tree.body, record.env, record.scopes[id(record.tree)]
                )
            except (_ReturnSignal, _BreakSignal, _ContinueSignal):
                self._runtime_error(
                    "SyntaxError", "Bayaanka (statement) waa meel aan sax ahayn."
                )
            except AkuuError:
                raise
            except Exception as exc:
                raise self._convert_host_exception(exc) from exc
            completed = True
        finally:
            try:
                if completed:
                    self._emit_trace("return", frame=frame)
            finally:
                self.frames.pop()
                (
                    self.filename,
                    self.source_lines,
                    self._source_map,
                    self.scopes,
                    self.module_env,
                ) = saved_context

    def _exec_augassign(
        self, node: ast.AugAssign, env: Env, scope: ScopeInfo
    ) -> None:
        target = node.target
        if isinstance(target, ast.Name):
            old_value = self._load_name(target.id, env, scope)
            right = self._eval(node.value, env, scope)
            new_value = self._apply_binop(node.op, old_value, right)
            self._store_name(target.id, new_value, env, scope)
            return

        if isinstance(target, ast.Subscript):
            container = self._eval(target.value, env, scope)
            key = self._eval_subscript_key(target.slice, env, scope)
            old_value = container[key]
            right = self._eval(node.value, env, scope)
            new_value = self._apply_binop(node.op, old_value, right)
            self._store_subscript(container, key, new_value)
            return

        if isinstance(target, ast.Attribute):
            obj = self._eval(target.value, env, scope)
            if not isinstance(obj, (AkuuInstance, AkuuClass)):
                self._unsupported_runtime("attribute assignment/deletion", target)
            old_value = self._get_attribute(obj, target.attr)
            right = self._eval(node.value, env, scope)
            new_value = self._apply_binop(node.op, old_value, right)
            self._assign_attribute(obj, target.attr, new_value, target)
            return

        self._runtime_error("SyntaxError", "Bartilmaameedka 'augmented assignment' ma saxna.")

    # -- expressions -----------------------------------------------------
    def _eval(self, node: ast.expr, env: Env, scope: ScopeInfo) -> Any:
        self._set_frame_location(node, only_same_line=True)
        self._tick()

        if isinstance(node, ast.Constant):
            value = node.value
            if isinstance(value, int) and not isinstance(value, bool):
                self._check_int_size(value)
            return value

        if isinstance(node, ast.Name):
            return self._load_name(node.id, env, scope)

        if isinstance(node, ast.BinOp):
            left = self._eval(node.left, env, scope)
            right = self._eval(node.right, env, scope)
            return self._apply_binop(node.op, left, right)

        if isinstance(node, ast.UnaryOp):
            operand = self._eval(node.operand, env, scope)
            return self._apply_unary(node.op, operand)

        if isinstance(node, ast.BoolOp):
            return self._eval_boolop(node, env, scope)

        if isinstance(node, ast.Compare):
            return self._eval_compare(node, env, scope)

        if isinstance(node, ast.Call):
            return self._eval_call(node, env, scope)

        if isinstance(node, ast.IfExp):
            if self._truthy(self._eval(node.test, env, scope)):
                return self._eval(node.body, env, scope)
            return self._eval(node.orelse, env, scope)

        if isinstance(node, ast.Lambda):
            return self._eval_lambda(node, env, scope)

        if isinstance(node, ast.ListComp):
            return self._eval_comprehension(node, list, env, scope)
        if isinstance(node, ast.SetComp):
            return self._eval_comprehension(node, set, env, scope)
        if isinstance(node, ast.DictComp):
            return self._eval_comprehension(node, dict, env, scope)

        if isinstance(node, ast.List):
            return self._eval_sequence_literal(node.elts, list, env, scope)

        if isinstance(node, ast.Tuple):
            return self._eval_sequence_literal(node.elts, tuple, env, scope)

        if isinstance(node, ast.Set):
            return self._eval_sequence_literal(node.elts, set, env, scope)

        if isinstance(node, ast.Dict):
            return self._eval_dict(node, env, scope)

        if isinstance(node, ast.Subscript):
            container = self._eval(node.value, env, scope)
            key = self._eval_subscript_key(node.slice, env, scope)
            return container[key]

        if isinstance(node, ast.Attribute):
            obj = self._eval(node.value, env, scope)
            if node.attr.startswith("_") and not (
                isinstance(obj, AkuuSuper) and node.attr == "__init__"
            ):
                self._runtime_error(
                    "SecurityError",
                    "Helitaanka sifooyinka gaarka ah (private/dunder attributes) waa la mamnuucay.",
                )
            return self._get_attribute(obj, node.attr)

        if isinstance(node, ast.JoinedStr):
            pieces: list[str] = []
            for part in node.values:
                pieces.append(str(self._eval(part, env, scope)))
            return "".join(pieces)

        if isinstance(node, ast.FormattedValue):
            return self._eval_formatted_value(node, env, scope)

        if isinstance(node, ast.Starred):  # pragma: no cover - handled by parents
            return self._eval(node.value, env, scope)

        # Static validation should make this unreachable.
        self._runtime_error(  # pragma: no cover - defensive
            "UnsupportedFeatureError",
            f"Maanta lama taageero: {type(node).__name__}.",
        )
        raise AssertionError("unreachable")  # pragma: no cover

    def _eval_lambda(
        self, node: ast.Lambda, env: Env, scope: ScopeInfo
    ) -> LambdaFunction:
        comp_scope = self.scopes.get(id(node))
        if comp_scope is None:  # pragma: no cover - analyzer guarantee
            self._runtime_error("RuntimeError", "Scope-ka lambda-ga lama helin.")
        defaults = tuple(self._eval(default, env, scope) for default in node.args.defaults)
        kw_defaults = tuple(
            _MISSING if default is None else self._eval(default, env, scope)
            for default in node.args.kw_defaults
        )
        in_class_body = scope.kind == "class"
        owner_class = None
        closure = env
        if in_class_body:
            if self._class_build_stack:
                owner_class = self._class_build_stack[-1]
            closure = env.parent if env.parent is not None else env
        return LambdaFunction(
            name="<lambda>",
            node=node,
            scope=comp_scope,
            closure=closure,
            defaults=defaults,
            kw_defaults=kw_defaults,
            filename=self.filename,
            source_lines=tuple(self.source_lines),
            source_map=self._source_map,
            scopes=self.scopes,
            owner_class=owner_class,
        )

    def _eval_comprehension(
        self,
        node: ast.ListComp | ast.SetComp | ast.DictComp,
        ctor: Callable[[list[Any]], Any] | type[dict],
        env: Env,
        scope: ScopeInfo,
    ) -> Any:
        comp_scope = self.scopes.get(id(node))
        if comp_scope is None:  # pragma: no cover - analyzer guarantee
            self._runtime_error("RuntimeError", "Scope-ka fahamka lama helin.")
        closure_env = (
            env.parent
            if scope.kind == "class" and env.parent is not None
            else env
        )
        comp_env = Env(parent=closure_env, scope=comp_scope, is_module=False)
        limit = self.limits.max_sequence_length
        is_dict = isinstance(node, ast.DictComp)
        active_frame = self.frames[-1] if self.frames else None
        previous_precise = (
            active_frame.precise_lines if active_frame is not None else False
        )
        if active_frame is not None:
            # Comprehension internals and their element/filter expressions
            # may span multiple source lines.  Let diagnostics follow them
            # instead of freezing the frame on the statement that started the
            # comprehension, then restore the surrounding loop semantics.
            active_frame.precise_lines = True
        try:
            # The first iterable is evaluated in the enclosing scope.  Its
            # values are consumed lazily through the step-accounted helper.
            first_iterable = self._eval(node.generators[0].iter, env, scope)
            result: Any = {} if is_dict else ([] if ctor is list else set())

            def record(key_or_value: Any, value: Any = _MISSING) -> None:
                if is_dict:
                    if key_or_value in result:
                        result[key_or_value] = value
                        return
                    if len(result) >= limit:
                        self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
                    result[key_or_value] = value
                    return
                if ctor is list:
                    if len(result) >= limit:
                        self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
                    result.append(key_or_value)
                    return
                if key_or_value not in result and len(result) >= limit:
                    self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
                result.add(key_or_value)

            def run_generator(index: int, iterable: Any) -> None:
                generator = node.generators[index]
                for item in self._iter_values(iterable):
                    self._tick()
                    self._assign_target(generator.target, item, comp_env, comp_scope)
                    if any(
                        not self._truthy(self._eval(condition, comp_env, comp_scope))
                        for condition in generator.ifs
                    ):
                        continue
                    if index + 1 < len(node.generators):
                        next_iterable = self._eval(
                            node.generators[index + 1].iter, comp_env, comp_scope
                        )
                        run_generator(index + 1, next_iterable)
                        continue
                    if is_dict:
                        assert isinstance(node, ast.DictComp)
                        key = self._eval(node.key, comp_env, comp_scope)
                        value = self._eval(node.value, comp_env, comp_scope)
                        record(key, value)
                    else:
                        record(self._eval(node.elt, comp_env, comp_scope))

            run_generator(0, first_iterable)
            return result
        finally:
            if active_frame is not None:
                active_frame.precise_lines = previous_precise

    def _make_super(self, args: list[Any]) -> AkuuSuper:
        if len(args) == 0:
            if not self.frames or self.frames[-1].owner_class is None or self.frames[-1].instance is None:
                self._runtime_error(
                    "RuntimeError",
                    "'super()' oo aan dood la siin waa inuu ku jiraa hab fasal (method).",
                )
            frame = self.frames[-1]
            assert frame.owner_class is not None and frame.instance is not None
            return AkuuSuper(frame.instance, frame.owner_class)
        if len(args) == 2:
            klass, instance = args
            if not isinstance(klass, AkuuClass):
                self._runtime_error(
                    "TypeError",
                    "Doodda kowaad ee 'super(Class, self)' waa inay noqotaa fasal AkuuPy ah.",
                )
            if not isinstance(instance, AkuuInstance):
                self._runtime_error(
                    "TypeError",
                    "Doodda labaad ee 'super(Class, self)' waa inay noqotaa instance fasal AkuuPy ah.",
                )
            if not any(owner is klass for owner in instance.klass.mro):
                self._runtime_error(
                    "TypeError",
                    f"Fasal-ka '{klass.name}' maaha fasal saldhig ah (base class) ee instance-ka '{instance.klass.name}'.",
                )
            return AkuuSuper(instance, klass)
        self._runtime_error(
            "TypeError",
            "Tirada arguments-ka sax ma aha. super() waxay qaadataa 0 ama 2 dood.",
        )
        raise AssertionError("unreachable")  # pragma: no cover

    def _eval_boolop(self, node: ast.BoolOp, env: Env, scope: ScopeInfo) -> Any:
        result = self._eval(node.values[0], env, scope)
        if isinstance(node.op, ast.And):
            for value_node in node.values[1:]:
                if not self._truthy(result):
                    return result
                result = self._eval(value_node, env, scope)
            return result

        for value_node in node.values[1:]:
            if self._truthy(result):
                return result
            result = self._eval(value_node, env, scope)
        return result

    def _eval_compare(self, node: ast.Compare, env: Env, scope: ScopeInfo) -> bool:
        left = self._eval(node.left, env, scope)
        for op, comparator in zip(node.ops, node.comparators):
            right = self._eval(comparator, env, scope)
            if not _COMPARE_FUNCS[type(op)](left, right):
                return False
            left = right
        return True

    def _eval_call(self, node: ast.Call, env: Env, scope: ScopeInfo) -> Any:
        func = self._eval(node.func, env, scope)
        args: list[Any] = []
        limit = self.limits.max_sequence_length
        for arg_node in node.args:
            if isinstance(arg_node, ast.Starred):
                value = self._eval(arg_node.value, env, scope)
                args.extend(self._collect_iterable(value, limit=limit))
                if len(args) > limit:
                    self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
            else:
                args.append(self._eval(arg_node, env, scope))

        kwargs: dict[str, Any] = {}
        for keyword in node.keywords:
            if keyword.arg is None:
                mapping = self._eval(keyword.value, env, scope)
                if not isinstance(mapping, dict):
                    self._runtime_error(
                        "TypeError",
                        "Nooca xogta lama jaanqaadayo. ** unpacking wuxuu u baahan yahay dikshinar (dict).",
                    )
                for key, value in mapping.items():
                    if not isinstance(key, str):
                        self._runtime_error(
                            "TypeError",
                            "Nooca xogta lama jaanqaadayo. Magacyada keyword arguments waa inay xarfo (str) yihiin.",
                        )
                    if key in kwargs:
                        self._runtime_error(
                            "TypeError",
                            f"Tirada arguments-ka sax ma aha. Keyword argument '{key}' waxaa la bixiyay laba jeer.",
                        )
                    kwargs[key] = value
            else:
                if keyword.arg in kwargs:
                    self._runtime_error(
                        "TypeError",
                        f"Tirada arguments-ka sax ma aha. Keyword argument '{keyword.arg}' waxaa la bixiyay laba jeer.",
                    )
                kwargs[keyword.arg] = self._eval(keyword.value, env, scope)

        self._set_frame_location(node, only_same_line=True)
        return self._invoke(func, args, kwargs)

    def _eval_subscript_key(
        self, node: ast.expr, env: Env, scope: ScopeInfo
    ) -> Any:
        if isinstance(node, ast.Slice):
            lower = None if node.lower is None else self._eval(node.lower, env, scope)
            upper = None if node.upper is None else self._eval(node.upper, env, scope)
            step = None if node.step is None else self._eval(node.step, env, scope)
            return slice(lower, upper, step)
        return self._eval(node, env, scope)

    def _eval_sequence_literal(
        self,
        elements: list[ast.expr],
        ctor: Callable[[list[Any]], Any],
        env: Env,
        scope: ScopeInfo,
    ) -> Any:
        limit = self.limits.max_sequence_length
        items: list[Any] = []
        for element in elements:
            if isinstance(element, ast.Starred):
                remaining = max(0, limit - len(items))
                value = self._eval(element.value, env, scope)
                items.extend(self._collect_iterable(value, limit=remaining))
                if len(items) > limit:
                    self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
            else:
                items.append(self._eval(element, env, scope))
                if len(items) > limit:
                    self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        return ctor(items)

    def _eval_dict(self, node: ast.Dict, env: Env, scope: ScopeInfo) -> dict:
        limit = self.limits.max_sequence_length
        result: dict[Any, Any] = {}
        for key_node, value_node in zip(node.keys, node.values):
            if key_node is None:
                mapping = self._eval(value_node, env, scope)
                if not isinstance(mapping, dict):
                    self._runtime_error(
                        "TypeError",
                        "Nooca xogta lama jaanqaadayo. ** unpacking wuxuu u baahan yahay dikshinar (dict).",
                    )
                for key, value in mapping.items():
                    result[key] = value
            else:
                key = self._eval(key_node, env, scope)
                value = self._eval(value_node, env, scope)
                result[key] = value
            if len(result) > limit:
                self._limit(f"Xadka dhererka xogta ({limit}) ayaa la gaaray.")
        return result

    def _eval_formatted_value(
        self, node: ast.FormattedValue, env: Env, scope: ScopeInfo
    ) -> str:
        value = self._eval(node.value, env, scope)
        if node.conversion == ord("s"):
            value = str(value)
        elif node.conversion == ord("r"):
            value = repr(value)
        elif node.conversion == ord("a"):
            value = ascii(value)

        if node.format_spec is None:
            spec = ""
        else:
            spec = self._eval(node.format_spec, env, scope)
            if not isinstance(spec, str):
                spec = str(spec)
        self._guard_format_spec(spec)
        result = format(value, spec)
        if len(result) > self.limits.max_sequence_length:
            self._limit(
                f"Xadka dhererka xogta ({self.limits.max_sequence_length}) ayaa la gaaray."
            )
        return result


# ---------------------------------------------------------------------------
# Convenience module-level API
# ---------------------------------------------------------------------------


def run(
    source: str,
    filename: str = "<akuu>",
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    input_fn: Callable[[str], str] | None = None,
    limits: ExecutionLimits | None = None,
    module_root: str | Path | None = None,
    trace_hook: Callable[[TraceEvent], None] | None = None,
    stdlib_policy: StdlibPolicy | None = None,
) -> None:
    """Execute an AkuuPy source string using a fresh interpreter."""

    interpreter = Interpreter(
        stdin=stdin,
        stdout=stdout,
        input_fn=input_fn,
        limits=limits,
        module_root=module_root,
        trace_hook=trace_hook,
        stdlib_policy=stdlib_policy,
    )
    interpreter.execute(source, filename=filename)


def run_file(
    path: str | Path,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    input_fn: Callable[[str], str] | None = None,
    limits: ExecutionLimits | None = None,
    module_root: str | Path | None = None,
    trace_hook: Callable[[TraceEvent], None] | None = None,
    stdlib_policy: StdlibPolicy | None = None,
) -> None:
    """Execute an AkuuPy ``.ak`` file using a fresh interpreter."""

    interpreter = Interpreter(
        stdin=stdin,
        stdout=stdout,
        input_fn=input_fn,
        limits=limits,
        module_root=module_root,
        trace_hook=trace_hook,
        stdlib_policy=stdlib_policy,
    )
    interpreter.run_file(path)


__all__ = ["ExecutionLimits", "Interpreter", "run", "run_file"]
