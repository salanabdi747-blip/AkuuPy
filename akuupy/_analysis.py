"""Static analysis for AkuuPy: source mapping, validation, and scopes.

The interpreter parses translated code with :func:`ast.parse`, then runs the
two passes in this module before any user code executes:

* :class:`_Validator` rejects syntax-tree features outside the supported
  AkuuPy subset and blocks private/dunder attribute access.
* :class:`_ScopeAnalyzer` computes Python-style lexical bindings (locals,
  globals, nonlocals, and free variables) for every function, including
  methods defined in classes.

Extra internal modules (names starting with ``_``) keep the public architecture
listed in the README intact while avoiding one monolithic interpreter file.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from .errors import AkuuSyntaxError, SecurityError, UnsupportedFeatureError
from .translator import TranslationResult


# ---------------------------------------------------------------------------
# Source mapping (translated positions -> original AkuuPy positions)
# ---------------------------------------------------------------------------


def _byte_to_char_column(line: str, byte_offset: int) -> int:
    """Convert an AST UTF-8 byte column offset to a character column."""

    if byte_offset <= 0:
        return 0
    prefix = line.encode("utf-8")[:byte_offset]
    return len(prefix.decode("utf-8", errors="ignore"))


class SourceMap:
    """Map translated line/column positions back to the original source."""

    def __init__(self, result: TranslationResult) -> None:
        self.original = result.original
        self.filename = result.filename
        self.original_lines = self.original.splitlines()
        self.translated_lines = result.translated.splitlines()
        self.replacements = result.replacements

    def original_line(self, lineno: int | None) -> str | None:
        if lineno is None or lineno < 1 or lineno > len(self.original_lines):
            return None
        return self.original_lines[lineno - 1]

    def translated_line(self, lineno: int | None) -> str | None:
        if lineno is None or lineno < 1 or lineno > len(self.translated_lines):
            return None
        return self.translated_lines[lineno - 1]

    def map_column(self, lineno: int, translated_column: int) -> int:
        """Map a character column in translated line *lineno* to the original."""

        translated_column = max(0, translated_column)
        delta = 0
        for replacement in self.replacements:
            if replacement.lineno != lineno:
                continue
            original_length = replacement.end_column - replacement.column
            translated_length = len(replacement.python)
            translated_start = replacement.column + delta
            translated_end = translated_start + translated_length

            if translated_column < translated_start:
                return max(0, translated_column - delta)
            if translated_column < translated_end:
                offset = translated_column - translated_start
                return replacement.column + min(offset, max(original_length - 1, 0))
            if translated_column == translated_end:
                # The first column after the translated keyword corresponds to
                # the first column after the original keyword.
                return replacement.end_column
            # delta = cumulative (translated length - original length)
            delta += translated_length - original_length
        return max(0, translated_column - delta)

    def location_for_ast(self, node: ast.AST) -> dict:
        """Build ``AkuuError`` keyword arguments for an AST node."""

        lineno = getattr(node, "lineno", None)
        if lineno is None:
            return {"filename": self.filename}
        original_line = self.original_line(lineno)
        column = None
        if original_line is not None:
            translated_line = self.translated_line(lineno) or ""
            byte_column = getattr(node, "col_offset", 0) or 0
            translated_column = _byte_to_char_column(translated_line, byte_column)
            column = self.map_column(lineno, translated_column)
        return {
            "filename": self.filename,
            "lineno": lineno,
            "column": column,
            "source_line": original_line,
        }


# ---------------------------------------------------------------------------
# Feature validation
# ---------------------------------------------------------------------------


_BIN_OPS = (
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.LShift,
    ast.RShift,
    ast.BitOr,
    ast.BitXor,
    ast.BitAnd,
)
_UNARY_OPS = (ast.UAdd, ast.USub, ast.Not, ast.Invert)
_BOOL_OPS = (ast.And, ast.Or)
_COMPARE_OPS = (
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.Is,
    ast.IsNot,
    ast.In,
    ast.NotIn,
)

_ALLOWED_NODE_TYPES = frozenset(
    {
        ast.Module,
        ast.Expr,
        ast.Constant,
        ast.Name,
        ast.Load,
        ast.Store,
        ast.Del,
        ast.Assign,
        ast.AugAssign,
        ast.If,
        ast.While,
        ast.For,
        ast.Break,
        ast.Continue,
        ast.Pass,
        ast.FunctionDef,
        ast.ClassDef,
        ast.arguments,
        ast.arg,
        ast.Return,
        ast.Global,
        ast.Nonlocal,
        ast.Delete,
        ast.Assert,
        ast.Try,
        ast.ExceptHandler,
        ast.Raise,
        ast.Import,
        ast.alias,
        ast.BoolOp,
        *_BOOL_OPS,
        ast.UnaryOp,
        *_UNARY_OPS,
        ast.BinOp,
        *_BIN_OPS,
        ast.Compare,
        *_COMPARE_OPS,
        ast.Call,
        ast.keyword,
        ast.IfExp,
        ast.List,
        ast.Tuple,
        ast.Set,
        ast.Dict,
        ast.Subscript,
        ast.Slice,
        ast.Attribute,
        ast.JoinedStr,
        ast.FormattedValue,
        ast.Starred,
    }
)

_FEATURE_LABELS = {
    ast.Lambda: "lambda",
    ast.ImportFrom: "import",
    ast.ListComp: "list comprehension",
    ast.SetComp: "set comprehension",
    ast.DictComp: "dict comprehension",
    ast.GeneratorExp: "generator expression",
    ast.TryStar: "try/except*",
    ast.With: "with",
    ast.AsyncWith: "async with",
    ast.AsyncFunctionDef: "async function",
    ast.AsyncFor: "async for",
    ast.Await: "await",
    ast.Yield: "yield",
    ast.YieldFrom: "yield from",
    ast.AnnAssign: "annotated assignment",
    ast.Match: "match/case",
    ast.NamedExpr: "walrus operator (:=)",
    ast.MatMult: "operator @",
    ast.TypeAlias: "type alias",
}


class _Validator(ast.NodeVisitor):
    """Reject unsupported features and unsafe attribute operations."""

    def __init__(self, source_map: SourceMap) -> None:
        self.source_map = source_map
        self.function_depth = 0
        self.loop_depth = 0
        self.class_depth = 0

    # -- helpers ---------------------------------------------------------
    def _unsupported(self, node: ast.AST, feature: str | None = None) -> None:
        label = feature if feature is not None else _FEATURE_LABELS.get(
            type(node), type(node).__name__
        )
        raise UnsupportedFeatureError(
            label, **self.source_map.location_for_ast(node)
        )

    def _syntax(self, node: ast.AST, message: str) -> None:
        raise AkuuSyntaxError(message, **self.source_map.location_for_ast(node))

    def visit(self, node: ast.AST):  # type: ignore[override]
        if type(node) not in _ALLOWED_NODE_TYPES:
            self._unsupported(node)
        return super().visit(node)

    # -- literals / expressions -----------------------------------------
    def visit_Constant(self, node: ast.Constant) -> None:
        value = node.value
        if value is None or isinstance(value, (bool, int, float, str)):
            return
        self._unsupported(node, f"literal nooca {type(value).__name__}")

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if type(node.op) not in _BIN_OPS:
            self._unsupported(node, _FEATURE_LABELS.get(type(node.op), type(node.op).__name__))
        self.generic_visit(node)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> None:
        if type(node.op) not in _UNARY_OPS:
            self._unsupported(node, type(node.op).__name__)
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        if type(node.op) not in _BOOL_OPS:
            self._unsupported(node, type(node.op).__name__)
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        for op in node.ops:
            if type(op) not in _COMPARE_OPS:
                self._unsupported(node, type(op).__name__)
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr.startswith("_"):
            # ``super().__init__(...)`` is the one controlled dunder access
            # needed for cooperative constructors.  Every other private or
            # dunder attribute read/write/delete is refused before execution.
            super_init = (
                node.attr == "__init__"
                and isinstance(node.ctx, ast.Load)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and node.value.func.id == "super"
            )
            if not super_init:
                raise SecurityError(
                    "Helitaanka sifooyinka gaarka ah (private/dunder attributes) waa la mamnuucay.",
                    **self.source_map.location_for_ast(node),
                )
        # Public instance/class attribute assignment and deletion are checked
        # at runtime: only controlled AkuuPy instances/classes/modules accept
        # it, while built-in values keep the 0.1/0.2 rejection.
        self.visit(node.value)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        if node.decorator_list:
            raise UnsupportedFeatureError(
                "decorators",
                **self.source_map.location_for_ast(node.decorator_list[0]),
            )
        if getattr(node, "type_params", ()):
            self._unsupported(node, "type parameters")
        if any(isinstance(base, ast.Starred) for base in node.bases):
            self._unsupported(node, "starred class bases")
        if node.keywords:
            raise UnsupportedFeatureError(
                "class keyword arguments",
                **self.source_map.location_for_ast(node.keywords[0].value),
            )
        for base in node.bases:
            self.visit(base)
        outer_function = self.function_depth
        outer_loop = self.loop_depth
        self.function_depth = 0
        self.loop_depth = 0
        self.class_depth += 1
        try:
            for statement in node.body:
                self.visit(statement)
        finally:
            self.class_depth -= 1
            self.function_depth = outer_function
            self.loop_depth = outer_loop

    def visit_Import(self, node: ast.Import) -> None:
        # ``soo_geli xisaab`` (and ordinary ``import``) is a safe local import:
        # the interpreter resolves only ``.ak`` files inside the configured
        # module root and never invokes Python's import machinery.  The loader
        # validates the module names and paths again at runtime.
        if not node.names:
            self._syntax(node, "Bayaanka 'import' waa inuu leeyahay magac module.")
        for alias in node.names:
            name = alias.name
            if (
                not name
                or any(part in ("", ".", "..") for part in name.split("."))
                or any(not part.isidentifier() for part in name.split("."))
            ):
                self._unsupported(node, "module name aan sax ahayn")
        return

    def visit_Try(self, node: ast.Try) -> None:
        if len(node.body) == 0:
            self._syntax(node, "'try' waa inuu leeyahay bayaanno.")
        self.generic_visit(node)

    def visit_Raise(self, node: ast.Raise) -> None:
        if node.exc is not None:
            self.visit(node.exc)
        if node.cause is not None:
            self.visit(node.cause)

    # -- statements / control flow --------------------------------------
    def _validate_target(self, target: ast.AST, allow_star: bool = False) -> None:
        if isinstance(target, ast.Starred):
            if not allow_star:
                self._syntax(
                    target,
                    "Xiddigga (*) waa inuu ku jiraa liis ama tuple oo la kala furayo.",
                )
            self._validate_target(target.value, allow_star=False)
        elif isinstance(target, (ast.Tuple, ast.List)):
            stars = [elt for elt in target.elts if isinstance(elt, ast.Starred)]
            if len(stars) > 1:
                self._syntax(target, "Hal xiddig (*) oo keliya ayaa lagu oggolaan karaa isku mar.")
            for elt in target.elts:
                self._validate_target(elt, allow_star=True)
        elif isinstance(target, (ast.Name, ast.Attribute, ast.Subscript)):
            return
        else:
            self._syntax(target, "Bartilmaameedka qiimeynta (assignment target) ma saxna.")

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            self._validate_target(target)
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self._validate_target(node.target)
        self.visit(node.iter)
        self.visit(node.target)
        self.loop_depth += 1
        try:
            for statement in node.body:
                self.visit(statement)
        finally:
            self.loop_depth -= 1
        for statement in node.orelse:
            self.visit(statement)

    def visit_While(self, node: ast.While) -> None:
        self.visit(node.test)
        self.loop_depth += 1
        try:
            for statement in node.body:
                self.visit(statement)
        finally:
            self.loop_depth -= 1
        for statement in node.orelse:
            self.visit(statement)

    def visit_Break(self, node: ast.Break) -> None:
        if self.loop_depth == 0:
            self._syntax(node, "'break' waa inuu ku jiraa wareeg (loop).")

    def visit_Continue(self, node: ast.Continue) -> None:
        if self.loop_depth == 0:
            self._syntax(node, "'continue' waa inuu ku jiraa wareeg (loop).")

    def visit_Return(self, node: ast.Return) -> None:
        if self.function_depth == 0:
            self._syntax(node, "'return' waa inuu ku jiraa shaqo (function).")
        if node.value is not None:
            self.visit(node.value)

    def visit_Nonlocal(self, node: ast.Nonlocal) -> None:
        if self.function_depth == 0:
            self._syntax(node, "'nonlocal' waa inuu ku jiraa shaqo gudaha shaqo kale.")

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        if node.decorator_list:
            raise UnsupportedFeatureError(
                "decorators",
                **self.source_map.location_for_ast(node.decorator_list[0]),
            )
        if node.returns is not None:
            self._unsupported(node, "return type annotations")
        if getattr(node, "type_comment", None):
            self._unsupported(node, "type comments")
        if getattr(node, "type_params", ()):
            self._unsupported(node, "type parameters")

        args = node.args
        all_args = [*args.posonlyargs, *args.args, *args.kwonlyargs]
        if args.vararg is not None:
            all_args.append(args.vararg)
        if args.kwarg is not None:
            all_args.append(args.kwarg)
        for argument in all_args:
            if argument.annotation is not None:
                self._unsupported(argument, "type annotations")

        # Default values are evaluated in the enclosing scope.
        for default in args.defaults:
            self.visit(default)
        for default in args.kw_defaults:
            if default is not None:
                self.visit(default)

        outer_loop = self.loop_depth
        self.function_depth += 1
        self.loop_depth = 0
        try:
            for statement in node.body:
                self.visit(statement)
        finally:
            self.function_depth -= 1
            self.loop_depth = outer_loop

    def visit_Delete(self, node: ast.Delete) -> None:
        def check(target: ast.AST) -> None:
            if isinstance(target, ast.Starred):
                self._syntax(target, "Xiddigga (*) laguma isticmaali karo 'del'.")
            elif isinstance(target, (ast.Tuple, ast.List)):
                for element in target.elts:
                    check(element)
            elif isinstance(target, (ast.Name, ast.Attribute, ast.Subscript)):
                self.visit(target)
            else:
                self._syntax(target, "Bartilmaameedka 'del' ma saxna.")

        for target in node.targets:
            check(target)


def validate_program(tree: ast.AST, source_map: SourceMap) -> None:
    """Validate *tree* against the supported AkuuPy subset."""

    _Validator(source_map).visit(tree)


# ---------------------------------------------------------------------------
# Lexical scope analysis
# ---------------------------------------------------------------------------


@dataclass
class ScopeInfo:
    """Resolved lexical scope for the module, a class body, or one function."""

    node: ast.AST
    name: str
    kind: str  # "module", "class", or "function"
    parent: "ScopeInfo | None"
    locals: set[str] = field(default_factory=set)
    globals: set[str] = field(default_factory=set)
    nonlocals: set[str] = field(default_factory=set)
    refs: set[str] = field(default_factory=set)
    frees: set[str] = field(default_factory=set)
    children: list["ScopeInfo"] = field(default_factory=list)


class _LocalCollector(ast.NodeVisitor):
    """Collect names bound in one scope, without entering nested bodies."""

    def __init__(self) -> None:
        self.assigned: set[str] = set()
        self.globals: set[str] = set()
        self.nonlocals: set[str] = set()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.assigned.add(node.name)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.assigned.add(node.name)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            bound = alias.asname if alias.asname is not None else alias.name.split(".")[0]
            self.assigned.add(bound)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.name:
            self.assigned.add(node.name)
        if node.type is not None:
            self.visit(node.type)
        for statement in node.body:
            self.visit(statement)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.assigned.add(node.id)

    def visit_Global(self, node: ast.Global) -> None:
        self.globals.update(node.names)

    def visit_Nonlocal(self, node: ast.Nonlocal) -> None:
        self.nonlocals.update(node.names)


class _RefCollector(ast.NodeVisitor):
    """Collect free-name candidates referenced by one scope."""

    def __init__(self) -> None:
        self.refs: set[str] = set()

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load):
            self.refs.add(node.id)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        # ``x += 1`` reads x as well as writing it.
        if isinstance(node.target, ast.Name):
            self.refs.add(node.target.id)
        else:
            self.visit(node.target)
        self.visit(node.value)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # Defaults run in this scope; the body belongs to the child scope.
        for default in node.args.defaults:
            self.visit(default)
        for default in node.args.kw_defaults:
            if default is not None:
                self.visit(default)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        # Class bases and class-body expressions are evaluated by the
        # enclosing execution scope; method bodies are separate functions.
        for base in node.bases:
            self.visit(base)
        for statement in node.body:
            self.visit(statement)


class _DirectDefCollector(ast.NodeVisitor):
    """Find function/class definitions directly owned by a scope."""

    def __init__(self) -> None:
        self.functions: list[ast.FunctionDef] = []
        self.classes: list[ast.ClassDef] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.functions.append(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.classes.append(node)


class _ScopeAnalyzer:
    def __init__(self, source_map: SourceMap) -> None:
        self.source_map = source_map
        self.scopes: dict[int, ScopeInfo] = {}

    def analyze(self, module: ast.Module) -> dict[int, ScopeInfo]:
        module_scope = ScopeInfo(
            node=module, name="<module>", kind="module", parent=None
        )
        self.scopes[id(module)] = module_scope
        self._build_children(module_scope)
        self._finish(module_scope)
        return self.scopes

    def _syntax(self, node: ast.AST, message: str) -> None:
        raise AkuuSyntaxError(message, **self.source_map.location_for_ast(node))

    @staticmethod
    def _direct_defs(
        body: list[ast.stmt],
    ) -> tuple[list[ast.FunctionDef], list[ast.ClassDef]]:
        finder = _DirectDefCollector()
        for statement in body:
            finder.visit(statement)
        return finder.functions, finder.classes

    def _build_children(self, scope: ScopeInfo) -> None:
        functions, classes = self._direct_defs(scope.node.body)  # type: ignore[attr-defined]
        for function in functions:
            self._build_function_scope(function, scope)
        for klass in classes:
            self._build_class_scope(klass, scope)

    def _build_class_scope(self, klass: ast.ClassDef, outer_scope: ScopeInfo) -> None:
        local_collector = _LocalCollector()
        for statement in klass.body:
            local_collector.visit(statement)

        global_names = set(local_collector.globals)
        nonlocal_names = set(local_collector.nonlocals)
        for name in sorted(global_names & nonlocal_names):
            self._syntax(
                klass,
                f"Magac '{name}' laguma wada isticmaali karo 'global' iyo 'nonlocal'.",
            )

        class_scope = ScopeInfo(
            node=klass,
            name=klass.name,
            kind="class",
            parent=outer_scope,
            locals=local_collector.assigned - global_names - nonlocal_names,
            globals=global_names,
            nonlocals=nonlocal_names,
        )
        outer_scope.children.append(class_scope)
        self.scopes[id(klass)] = class_scope

        # Python methods do not close over the class namespace.  Method scopes
        # are therefore children of the lexical scope that encloses the class,
        # while the class scope itself is used only to execute the class body.
        functions, classes = self._direct_defs(klass.body)
        for method in functions:
            self._build_function_scope(method, outer_scope)
        for nested in classes:
            self._build_class_scope(nested, outer_scope)

    def _build_function_scope(
        self, function: ast.FunctionDef, parent_scope: ScopeInfo
    ) -> None:
        local_collector = _LocalCollector()
        for statement in function.body:
            local_collector.visit(statement)

        args = function.args
        all_args = [*args.posonlyargs, *args.args, *args.kwonlyargs]
        if args.vararg is not None:
            all_args.append(args.vararg)
        if args.kwarg is not None:
            all_args.append(args.kwarg)
        param_names = [argument.arg for argument in all_args]

        seen: set[str] = set()
        for param in param_names:
            if param in seen:
                self._syntax(
                    function,
                    f"Doodda '{param}' laba jeer ayaa lagu qeexay shaqada '{function.name}'.",
                )
            seen.add(param)

        global_names = set(local_collector.globals)
        nonlocal_names = set(local_collector.nonlocals)

        for param in param_names:
            if param in global_names:
                self._syntax(
                    function,
                    f"Doodda '{param}' laguma wada isticmaali karo 'global'.",
                )
            if param in nonlocal_names:
                self._syntax(
                    function,
                    f"Doodda '{param}' laguma wada isticmaali karo 'nonlocal'.",
                )
        for name in sorted(global_names & nonlocal_names):
            self._syntax(
                function,
                f"Magac '{name}' laguma wada isticmaali karo 'global' iyo 'nonlocal'.",
            )

        local_names = (
            set(param_names) | local_collector.assigned
        ) - global_names - nonlocal_names

        child = ScopeInfo(
            node=function,
            name=function.name,
            kind="function",
            parent=parent_scope,
            locals=local_names,
            globals=global_names,
            nonlocals=nonlocal_names,
        )
        parent_scope.children.append(child)
        self.scopes[id(function)] = child
        self._build_children(child)

    def _has_enclosing_local(self, scope: ScopeInfo, name: str) -> bool:
        ancestor = scope.parent
        while ancestor is not None and ancestor.kind == "function":
            if name in ancestor.locals:
                return True
            ancestor = ancestor.parent
        return False

    def _finish(self, scope: ScopeInfo) -> None:
        ref_collector = _RefCollector()
        for statement in scope.node.body:  # type: ignore[attr-defined]
            ref_collector.visit(statement)
        scope.refs = ref_collector.refs

        for name in sorted(scope.nonlocals):
            if not self._has_enclosing_local(scope, name):
                self._syntax(
                    scope.node,
                    f"'nonlocal {name}' waa inuu jiraa doorsoome maxalli ah oo ku jira shaqo kale.",
                )
            scope.frees.add(name)

        for name in scope.refs:
            if name in scope.locals or name in scope.globals or name in scope.nonlocals:
                continue
            if self._has_enclosing_local(scope, name):
                scope.frees.add(name)

        for child in scope.children:
            self._finish(child)


def analyze_scopes(tree: ast.Module, source_map: SourceMap) -> dict[int, ScopeInfo]:
    """Return a mapping ``id(node) -> ScopeInfo`` for module, classes, functions."""

    return _ScopeAnalyzer(source_map).analyze(tree)


__all__ = [
    "ScopeInfo",
    "SourceMap",
    "analyze_scopes",
    "validate_program",
]
