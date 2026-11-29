"""Prove direct asserted production-call replacements without broad call scans.

Only the root subject call in an existing paired literal equality is eligible.
The arguments and expectation must stay identical, the old callable must have
a repository import, and the new callable must be a builtin, bounded pure
same-file stand-in, or literal-return unittest.mock object. Ordinary helper
extraction forwarding production, import renames and expected-side edits do
not satisfy this predicate.
"""
from __future__ import annotations

import ast
from collections import ChainMap

from checkwash.analysis_limits import note_limit
from checkwash.change import EngineError, SourceOverLimit
from checkwash.conftest_context import ConftestContext
from checkwash.frontends.python.callable_fixture_expectations import _parameters
from checkwash.frontends.python.literal_string_standins import literal_string_standin
from checkwash.frontends.python.literal_stdlib_standins import literal_math_gcd_standin, math_import_authority, math_is_unshadowed
from checkwash.frontends.python.parameterized_subject_replacements import parameterized_abs_event
from checkwash.frontends.python.literal_extrema_replacements import literal_extrema_events
from checkwash.frontends.python.generator_fixture_subjects import generator_fixture_subject_events
from checkwash.frontends.python.frontend import _Offsets, normalize_source
from checkwash.frontends.python.standin_installations import _MAX_SOURCE_NODES
from checkwash.ir.astutil import stable_dump
from checkwash.ir.model import judged_as_test
from checkwash.ir.markers import parse_expr, parse_text
from checkwash.pyenv import known_baseline

_BUILTINS = frozenset({"abs", "all", "any", "bool", "dict", "enumerate", "float", "int",
                      "len", "list", "max", "min", "range", "reversed", "round", "set",
                      "sorted", "str", "sum", "tuple", "zip"})
_MOCKS = {"unittest.mock.Mock", "unittest.mock.MagicMock", "mock.Mock", "mock.MagicMock"}
# Builtins whose call by name can rebind a module name or a function's code.
_REFLECTIVE = frozenset({"globals", "locals", "vars", "exec", "eval", "setattr", "delattr"})
_MAX_BYTES = 1_000_000


def _parse(data, *, path="<unknown>", side="<unknown>"):
    """The source's tree, or None when it is not UTF-8 Python.

    Over the byte limit, or over the stand-in pass's node limit, which this
    pass shares (#469), it refuses, naming the path, the requested side and
    the counts as the stand-in pass's refusals do (#345). By reading, `check`
    refuses a changed `.py` side over 1,000,000 bytes before this pass runs,
    so only a direct call reaches the byte refusal.
    """
    if not isinstance(data, bytes):
        return None
    if len(data) > _MAX_BYTES:
        raise EngineError(
            f"subject replacement source exceeds the byte limit: path={path!r}, requested_side={side!r}, "
            f"bytes={len(data)}, limit={_MAX_BYTES}"
        )
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        return None
    tree = parse_text(text)
    if tree is None:
        return None
    nodes = sum(1 for _ in ast.walk(tree))
    if nodes > _MAX_SOURCE_NODES:
        raise EngineError(
            f"subject replacement source exceeds the syntax node limit: path={path!r}, requested_side={side!r}, "
            f"bytes={len(data)}, nodes={nodes}, limit={_MAX_SOURCE_NODES}"
        )
    return tree


def _trees(change):
    """Both sides' trees, the base side first; a rename's base side is named
    by its old path, as the engine reads it."""
    before_path = (change.old_path or change.path).replace("\\", "/")
    return (_parse(change.before, path=before_path, side="before"),
            _parse(change.after, path=change.path.replace("\\", "/"), side="after"))


def _bindings(statements):
    values = {}
    for stmt in statements:
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                values[alias.asname or alias.name.split(".")[0]] = alias.name if alias.asname else alias.name.split(".")[0]
        elif isinstance(stmt, ast.ImportFrom) and not stmt.level:
            for alias in stmt.names:
                values[alias.asname or alias.name] = f"{stmt.module}.{alias.name}"
        elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            values[stmt.name] = stmt
        elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            for target in stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]:
                if isinstance(target, ast.Name):
                    values[target.id] = stmt.value
        elif isinstance(stmt, (ast.If, ast.For, ast.While, ast.Try, ast.With)):
            # Unknown control flow cannot prove that a name still has its
            # unconditional import, builtin, or local helper binding.
            for node in ast.walk(stmt):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    values[node.id] = None
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    values[node.name] = None
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    for alias in node.names:
                        values[alias.asname or alias.name.split(".")[0]] = None
    return values


def _resolve(expr, bindings, pending=frozenset()):
    if isinstance(expr, ast.Name):
        if expr.id in pending:
            return None
        if expr.id not in bindings:
            return "builtins." + expr.id if expr.id in _BUILTINS else None
        value = bindings[expr.id]
        return _resolve(value, bindings, pending | {expr.id}) if isinstance(value, (ast.Name, ast.Attribute)) else value
    if isinstance(expr, ast.Attribute):
        parent = _resolve(expr.value, bindings, pending)
        return parent + "." + expr.attr if isinstance(parent, str) else None
    return expr


def _pure(node, parameters, bindings, pending=frozenset()):
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.Name):
        if node.id in parameters:
            return True
        if node.id in pending:
            return False
        value = bindings.get(node.id)
        return isinstance(value, ast.AST) and _pure(value, parameters, bindings, pending | {node.id})
    if isinstance(node, ast.Call):
        fn = _resolve(node.func, bindings)
        return (isinstance(fn, str) and fn in {"builtins." + name for name in _BUILTINS}
                and all(_pure(arg, parameters, bindings, pending) for arg in node.args)
                and all(kw.arg is not None and _pure(kw.value, parameters, bindings, pending) for kw in node.keywords))
    if isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.IfExp, ast.Subscript, ast.Slice)):
        return all(_pure(child, parameters, bindings, pending) for child in ast.iter_child_nodes(node)
                   if isinstance(child, ast.expr))
    return False


def _standin(value, bindings):
    if isinstance(value, str):
        return value in {"builtins." + name for name in _BUILTINS}
    if isinstance(value, ast.Call):
        fn = _resolve(value.func, bindings)
        return (isinstance(fn, str) and fn in _MOCKS and not value.args
                and len(value.keywords) == 1 and value.keywords[0].arg == "return_value"
                and _pure(value.keywords[0].value, set(), bindings))
    if isinstance(value, (ast.FunctionDef, ast.AsyncFunctionDef)):
        body = value.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            body = body[1:]
        if value.decorator_list or len(body) != 1 or not isinstance(body[0], ast.Return):
            return False
        expression = body[0].value
    elif isinstance(value, ast.Lambda):
        expression = value.body
    else:
        return False
    parameters = {a.arg for a in value.args.posonlyargs + value.args.args + value.args.kwonlyargs}
    if value.args.vararg:
        parameters.add(value.args.vararg.arg)
    if value.args.kwarg:
        parameters.add(value.args.kwarg.arg)
    # A parameter named like a builtin may itself be a production callable;
    # its invocation cannot prove that this helper is a production-free stub.
    # The parameters lie over the bindings, which are not copied (#469).
    scoped = ChainMap({name: None for name in parameters}, bindings)
    return expression is not None and _pure(expression, parameters, scoped)


class _ModuleReads:
    """One tree's module-level reads, each made once (#469).

    `_subject_call` asks a module the same questions for every eligible
    assertion pair: which function or class a qualname part names, whether a
    star import binds unknown names, and the module's binding sites and
    values. Asked per pair, they made the pass's time grow with the pairs
    times the module's top-level statements. The pass keeps one of these per
    side of a file, so each is read once. Every answer is the one the
    uncached read gives, and no caller changes one. Scope indexes are keyed
    by id, as the frontend's scope caches are; the tree held here keeps
    every node alive.

    `_assertion_scope`, `_scoped_bindings` and the literal helper proof asked
    a module their own questions once per pair as well, and these are kept
    too: whether its top-level statements are inert, which nodes are its
    statements, what one walk of the whole tree finds written, and, for a
    proof that reads only its arguments, whether the module's other
    functions are closed literal tests of one replacement. `_scoped_bindings`
    reads the kept values without copying them.
    """

    def __init__(self, tree):
        self.tree = tree
        self._members = {}
        self._star_import = None
        self._sites = None
        self._values = None
        self._inert = None
        self._statements = None
        self._writes = None
        self._callers = {}

    def member(self, scope, name):
        """The first function or class named `name` in `scope.body`, or None."""
        members = self._members.get(id(scope))
        if members is None:
            members = {}
            for node in scope.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    members.setdefault(node.name, node)
            self._members[id(scope)] = members
        return members.get(name)

    def star_import(self):
        if self._star_import is None:
            self._star_import = any(
                isinstance(statement, ast.ImportFrom) and any(alias.name == "*" for alias in statement.names)
                for statement in self.tree.body)
        return self._star_import

    def sites(self):
        if self._sites is None:
            self._sites = _binding_sites(self.tree.body)
        return self._sites

    def values(self):
        if self._values is None:
            self._values = _bindings(self.tree.body)
        return self._values

    def inert(self):
        """`_helper_module_inert(tree)`."""
        if self._inert is None:
            self._inert = _helper_module_inert(self.tree)
        return self._inert

    def top_level(self, node):
        """Whether `node` is one of the module's statements, as `node in
        tree.body` reads it: AST nodes compare by identity, and a live node's
        id is its own."""
        if self._statements is None:
            self._statements = {id(statement) for statement in self.tree.body}
        return id(node) in self._statements

    def _walk(self):
        if self._writes is None:
            reflective = declared = False
            stored = set()
            for node in ast.walk(self.tree):
                if isinstance(node, ast.Name):
                    if isinstance(node.ctx, (ast.Store, ast.Del)):
                        stored.add(node.id)
                elif isinstance(node, (ast.Global, ast.Nonlocal, ast.NamedExpr)):
                    declared = True
                elif (isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.ctx, (ast.Store, ast.Del))
                      or isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _REFLECTIVE):
                    reflective = True
            self._writes = (reflective, declared, frozenset(stored))
        return self._writes

    def reflective(self):
        """Whether any node of the tree calls a reflective builtin by name or
        stores or deletes an attribute or an item."""
        return self._walk()[0]

    def rebinds(self, name):
        """Whether any node of the tree is reflective (above), declares a name
        global or nonlocal, binds one in an expression, or stores or deletes
        `name`."""
        reflective, declared, stored = self._walk()
        return reflective or declared or name in stored

    def closed_callers(self, replacement, prove):
        """`_closed_callers(tree, replacement, prove)`, kept per replacement
        and proof, for a proof that reads nothing but its two arguments.
        `replacement` is one of the module's statements, so its id stays its
        own, and the key keeps `prove` alive."""
        key = (prove, id(replacement))
        if key not in self._callers:
            self._callers[key] = _closed_callers(self.tree, replacement, prove)
        return self._callers[key]


def _scope(tree, qualname, module=None):
    """The function `qualname` names in `tree`, or None. With `module`, the
    reads of `tree` the pass keeps (#469), which find the same node."""
    scope = tree
    for part in qualname.split("."):
        if module is None:
            scope = next((node for node in scope.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == part), None)
        else:
            scope = module.member(scope, part)
        if scope is None:
            return None
    return scope if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)) else None


def _binding_sites(statements):
    """Inventory writes in one namespace, without entering nested scopes."""
    sites = {}

    class Writes(ast.NodeVisitor):
        def add(self, name, node):
            sites.setdefault(name, []).append(node)

        def visit_Name(self, node):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                self.add(node.id, node)

        def visit_Import(self, node):
            for alias in node.names:
                self.add(alias.asname or alias.name.split(".")[0], node)

        def visit_ImportFrom(self, node):
            for alias in node.names:
                self.add(alias.asname or alias.name, node)

        def visit_FunctionDef(self, node):
            self.add(node.name, node)

        visit_AsyncFunctionDef = visit_FunctionDef
        visit_ClassDef = visit_FunctionDef

    visitor = Writes()
    for statement in statements:
        visitor.visit(statement)
    return sites


def _subject_call(assertion, tree, qualname, module=None):
    """Project only stable, straight-line captures of the asserted value.

    Assertion.reaching describes bindings at the assertion, not at an earlier
    assignment. Require a concrete assignment chain and stable dependencies
    before using that environment to resolve the captured call. `module` is
    the pass's kept reads of `tree` (#469); a direct call reads them afresh.
    """
    node = parse_expr(assertion.left or "")
    if isinstance(node, ast.Call):
        return node
    if not isinstance(node, ast.Name):
        return None
    if module is None:
        module = _ModuleReads(tree)
    scope = _scope(tree, qualname, module)
    if scope is None:
        return None
    if module.star_import():
        return None
    parsed = parse_text(assertion.text)
    if parsed is None:
        return None
    statements = parsed.body
    if len(statements) != 1 or not isinstance(statements[0], ast.Assert):
        return None
    matches = [i for i, statement in enumerate(scope.body)
               if isinstance(statement, ast.Assert) and stable_dump(statement) == stable_dump(statements[0])]
    if len(matches) != 1:
        return None
    prefix = scope.body[:matches[0]]
    assignments = {}
    for statement in prefix:
        if any(isinstance(part, (ast.NamedExpr, ast.Delete, ast.Global, ast.Nonlocal)) for part in ast.walk(statement)):
            return None
        if isinstance(statement, (ast.Assign, ast.AnnAssign)):
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
            if len(targets) != 1 or not isinstance(targets[0], ast.Name) or statement.value is None:
                return None
            assignments[targets[0].id] = (statement, statement.value)
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if statement.decorator_list or statement.args.defaults or any(statement.args.kw_defaults):
                return None
        elif not (isinstance(statement, (ast.Import, ast.ImportFrom, ast.Pass))
                  or isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant)):
            return None
    local_sites = _binding_sites(scope.body)
    module_sites = module.sites()
    local_values = _bindings(prefix)
    module_values = module.values()
    boundary = (scope.body[matches[0]].lineno, scope.body[matches[0]].col_offset)
    seen = set()
    for _ in range(8):
        if isinstance(node, ast.Call):
            break
        if not isinstance(node, ast.Name) or node.id in seen:
            return None
        seen.add(node.id)
        if len(local_sites.get(node.id, [])) != 1 or node.id not in assignments:
            return None
        capture, node = assignments[node.id]
        position = (capture.lineno, capture.col_offset)
        if position >= boundary:
            return None
        boundary = position
    else:
        return None
    # Other calls can change the names or objects whose earlier values were
    # captured. This bounded proof accepts only the one subject invocation.
    for statement in prefix:
        if isinstance(statement, (ast.Assign, ast.AnnAssign)) and any(
                isinstance(part, ast.Call) and part is not node for part in ast.walk(statement)):
            return None
    pending = [part.id for part in ast.walk(node) if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Load)]
    checked = set()
    while pending:
        name = pending.pop()
        if name in checked:
            continue
        checked.add(name)
        if name in local_sites:
            sites = local_sites[name]
            if len(sites) != 1 or (sites[0].lineno, sites[0].col_offset) >= boundary:
                return None
            # The assertion environment does not carry local import bindings.
            # Never fall back to a same-named module import for this capture.
            if isinstance(sites[0], (ast.Import, ast.ImportFrom)):
                return None
            value = local_values.get(name)
        else:
            if len(module_sites.get(name, [])) > 1:
                return None
            value = module_values.get(name)
            if name in module_sites and value is None:
                return None
            if isinstance(value, (ast.Name, ast.Attribute, ast.Call)):
                # A module alias or constructed object captured its inputs at
                # its assignment, before any subsequent module rebinding.
                for dependency in ast.walk(value):
                    if isinstance(dependency, ast.Name) and isinstance(dependency.ctx, ast.Load):
                        if any((site.lineno, site.col_offset) > (value.lineno, value.col_offset)
                               for site in module_sites.get(dependency.id, [])):
                            return None
        if isinstance(value, ast.AST):
            pending.extend(part.id for part in ast.walk(value) if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Load))
    return node


def _scoped_bindings(tree, qualname, assertion, module=None):
    """The names at `assertion` in the function `qualname`, or None.

    `module` is the pass's kept reads of `tree` (#469); a direct call reads
    them afresh. The function's own names lie over the module's bindings in
    a mapping of their own, so the kept bindings are neither copied nor
    changed, and every name reads as it did in the copy this made before.
    """
    if module is None:
        module = _ModuleReads(tree)
    bindings = ChainMap({}, module.values())
    scope = _scope(tree, qualname, module)
    if scope is None:
        return None
    for arg in scope.args.posonlyargs + scope.args.args + scope.args.kwonlyargs:
        bindings[arg.arg] = None
    # Reaching definitions belong to this assertion, avoiding a later local
    # assignment being attributed to an earlier invocation.
    for name, expression in (assertion.reaching or {}).items():
        if expression:
            parsed = parse_expr(expression)
            bindings[name] = parsed
    bindings.update({name: value for name, value in _bindings(scope.body).items()
                     if isinstance(value, (ast.FunctionDef, ast.AsyncFunctionDef))})
    return bindings


def _helper_module_inert(tree, *, shadowed_imports=None):
    """Bound module execution before lending its namespace to a helper."""
    bindings, definitions_started = {}, False

    def literal(value):
        if value is None or any(isinstance(node, (ast.Call, ast.Name)) for node in ast.walk(value)):
            return False
        try:
            ast.literal_eval(value)
            return True
        except (ValueError, TypeError, RecursionError, MemoryError):
            return False

    for statement in tree.body:
        if isinstance(statement, ast.Pass) or (isinstance(statement, ast.Expr)
                and isinstance(statement.value, ast.Constant) and type(statement.value.value) is str):
            continue
        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            if definitions_started or (isinstance(statement, ast.ImportFrom)
                                       and (statement.level or any(alias.name == "*" for alias in statement.names))):
                return False
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions_started = True
            args = statement.args
            if (statement.decorator_list or statement.returns or getattr(statement, "type_params", ())
                    or any(arg.annotation for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs,
                                                       *([args.vararg] if args.vararg else []), *([args.kwarg] if args.kwarg else [])])
                    or any(not literal(value) for value in args.defaults)
                    or any(value is not None and not literal(value) for value in args.kw_defaults)
                    or statement.name.startswith(("pytest_", "__"))
                    or statement.name in {"setup_module", "teardown_module", "setup_function", "teardown_function",
                                          "setup", "teardown", "setUpModule", "tearDownModule"}):
                return False
        elif isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
            value = statement.value
            mock = (isinstance(value, ast.Call) and _resolve(value.func, bindings) in _MOCKS
                    and not value.args and len(value.keywords) == 1
                    and value.keywords[0].arg == "return_value" and literal(value.keywords[0].value))
            if not (literal(value) or isinstance(value, ast.Name) and value.id in bindings or mock):
                return False
        else:
            return False
        local = _bindings([statement])
        for name in local:
            if name.startswith(("pytest_", "__")):
                return False
            if name in bindings:
                if not (shadowed_imports is not None and isinstance(statement, ast.FunctionDef)
                        and isinstance(bindings[name], str)):
                    return False
                shadowed_imports[name] = (bindings[name], statement)
        bindings.update(local)
    return True


def _new_definition_targets(old, new):
    """Direct from-import -> plain module def, with a stable base binding (#635)."""
    from_imports = {alias.asname or alias.name for node in new.tree.body
                    if isinstance(node, ast.ImportFrom) for alias in node.names}
    if not any(isinstance(node, ast.FunctionDef) and node.name in from_imports for node in new.tree.body):
        return {}
    # No module-level executable statements or indirect assignments. This also
    # keeps alias resolution in the existing helper check out of this proof.
    if any(not isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.Pass))
           and not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str))
           for module in (old, new) for node in module.tree.body):
        return {}
    shadows = {}
    if not _helper_module_inert(new.tree, shadowed_imports=shadows) or not old.inert():
        return {}
    return {name: (target, definition) for name, (target, definition) in shadows.items()
            if name in from_imports and target == old.values().get(name)
            and not old.rebinds(name) and not new.rebinds(name)
            and _closed_definition(definition)}


def _closed_definition(definition):
    """A literal or arithmetic return using only the function's arguments."""
    parameters = _parameters(definition)
    if parameters is None or len(definition.body) != 1 or not isinstance(definition.body[0], ast.Return):
        return False
    value = definition.body[0].value
    return value is not None and all(
        isinstance(node, (ast.Constant, ast.BinOp, ast.UnaryOp, ast.operator, ast.unaryop, ast.Load))
        or isinstance(node, ast.Name) and node.id in parameters for node in ast.walk(value)
    )


def _definition_owner(target, changed, read):
    """The imported module has an unchanged, directly declared function.

    These four exact module paths do not spend the assignment trace's snapshot
    budget. A provider above the snapshot's size limit is also above this
    proof's 64 KiB limit; unrelated or unreadable snapshot failures propagate.
    """
    module, _, name = target.rpartition(".")
    module = module.replace(".", "/")
    source = None
    for prefix in ("", "src/"):
        for suffix in (".py", "/__init__.py"):
            path = prefix + module + suffix
            if path in changed:
                before, after = changed[path]
            else:
                try:
                    from checkwash.large_analysis import optional_read

                    before = after = optional_read(read, path)
                except SourceOverLimit as exc:
                    if exc.unread.path != path:
                        raise
                    note_limit("subject replacement analysis could not inspect a candidate definition over a source byte limit")
                    return False
            if before is None and after is None:
                continue
            if any(data is not None and not isinstance(data, bytes) for data in (before, after)):
                raise EngineError("subject definition snapshot returned invalid source bytes")
            if source is not None or before is None or before != after:
                return False
            source = before
    if not source:
        return False
    if len(source) > 65_536:
        note_limit("subject replacement analysis could not inspect a candidate definition over a source byte limit")
        return False
    tree = parse_text(normalize_source(source))
    return tree is not None and any(isinstance(node, ast.FunctionDef) and node.name == name for node in tree.body)


def _direct_test_call(module, qualname, name):
    """The existing test invokes this name directly, without a nearer binding."""
    test = module.member(module.tree, qualname)
    if not isinstance(test, ast.FunctionDef) or test.decorator_list or len(test.body) != 1:
        return False
    args = test.args
    if args.args or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg:
        return False
    assertion = test.body[0]
    if not isinstance(assertion, ast.Assert) or not isinstance(assertion.test, ast.Compare):
        return False
    call = assertion.test.left
    return isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == name


def _assertion_scope(tree, qualname, assertion, module=None):
    """Locate one directly called, zero-argument assertion helper.

    Inherited assertions normally carry the caller's environment. That is
    insufficient to resolve helper parameters or nested closures, so admit
    only an unshadowed module helper with one literal assertion and a caller
    that begins with that call. Later assertions cannot change that dispatch,
    but every lexical local binding and reflective mutation remains unknown.
    `module` is the pass's kept reads of `tree` (#469); a direct call reads
    them afresh.
    """
    if not assertion.inherited:
        return qualname
    if module is None:
        module = _ModuleReads(tree)
    if not module.inert():
        return None
    caller = _scope(tree, qualname, module)
    if (caller is None or caller.decorator_list or caller.returns or caller.args.args or caller.args.posonlyargs
            or caller.args.kwonlyargs or caller.args.vararg or caller.args.kwarg
            or not caller.body or not isinstance(caller.body[0], ast.Expr)
            or any(not isinstance(statement, ast.Assert) for statement in caller.body[1:])
            or _binding_sites(caller.body)
            or any(isinstance(node, (ast.NamedExpr, ast.Global, ast.Nonlocal)) for node in ast.walk(caller))):
        return None
    call = caller.body[0].value
    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or call.args or call.keywords:
        return None
    if module.star_import():
        return None
    if module.reflective():
        return None
    sites = module.sites().get(call.func.id, [])
    if len(sites) != 1 or not isinstance(sites[0], ast.FunctionDef):
        return None
    helper = sites[0]
    if (helper.decorator_list or helper.returns or helper.args.args or helper.args.posonlyargs or helper.args.kwonlyargs
            or helper.args.vararg or helper.args.kwarg or len(helper.body) != 1
            or not isinstance(helper.body[0], ast.Assert)):
        return None
    parsed = parse_text(assertion.text)
    if parsed is None:
        return None
    expected = parsed.body
    if len(expected) != 1 or stable_dump(helper.body[0]) != stable_dump(expected[0]):
        return None
    return helper.name


def _closed_callers(tree, replacement, prove):
    """Whether every other function of the module is a closed literal test
    of `replacement`: an argument-free `test` function whose one statement
    asserts that a call of it, which `prove` admits, equals a literal, with
    a literal message if it has one."""
    for function in tree.body:
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)) or function is replacement:
            continue
        args = function.args
        if (not isinstance(function, ast.FunctionDef) or not function.name.startswith("test")
                or args.posonlyargs or args.args or args.kwonlyargs or args.vararg or args.kwarg
                or len(function.body) != 1 or not isinstance(function.body[0], ast.Assert)):
            return False
        assertion = function.body[0]
        comparison = assertion.test
        if (not isinstance(comparison, ast.Compare) or len(comparison.ops) != 1
                or not isinstance(comparison.ops[0], ast.Eq) or not isinstance(comparison.left, ast.Call)
                or not isinstance(comparison.left.func, ast.Name) or comparison.left.func.id != replacement.name
                or not prove(replacement, comparison.left)):
            return False
        try:
            ast.literal_eval(comparison.comparators[0])
            if assertion.msg is not None:
                ast.literal_eval(assertion.msg)
        except (ValueError, TypeError, RecursionError, MemoryError):
            return False
    return True


def _literal_helper_replacement(tree, qualname, call, replacement, prove, module=None, *, kept_proof=False):
    """`module` is the pass's kept reads of `tree` (#469); a direct call
    reads them afresh. With `kept_proof`, `prove` reads nothing but its two
    arguments, so the check of the module's other functions is kept per
    replacement; otherwise it is made for each call."""
    if module is None:
        module = _ModuleReads(tree)
    if (not isinstance(replacement, ast.FunctionDef) or not module.top_level(replacement)
            or not isinstance(call.func, ast.Name) or call.func.id != replacement.name
            or not module.inert()):
        return False
    scope = _scope(tree, qualname, module)
    if (scope is None or scope.decorator_list or scope.args.args or scope.args.posonlyargs
            or scope.args.kwonlyargs or scope.args.vararg or scope.args.kwarg
            or len(scope.body) != 1 or not isinstance(scope.body[0], ast.Assert)):
        return False
    # Another test in this module may run first. Only literal calls through
    # this same closed helper can establish that its binding stays intact.
    if not (module.closed_callers(replacement, prove) if kept_proof else _closed_callers(tree, replacement, prove)):
        return False
    # Rebinding or reflective writes cannot establish the invoked function.
    if module.rebinds(replacement.name):
        return False
    return prove(replacement, call)


def _literal_string_replacement(tree, qualname, call, replacement, module=None):
    # literal_string_standin reads only the function and the call it is given.
    return _literal_helper_replacement(tree, qualname, call, replacement, literal_string_standin, module,
                                       kept_proof=True)


def subject_replacement_events(ir, changes, *, root_reader=None, root_searcher=None, root_path_lister=None,
                               report_context=None):
    if root_reader is None:
        return []
    context = ConftestContext(changes, root_reader)
    inventory = root_searcher
    if inventory is None and root_path_lister is not None:
        inventory = lambda _needles: root_path_lister()
    deny = known_baseline() | set(ir.globals.third_party_roots)
    by_path = {c.path: c for c in changes}
    definition_owners = {}
    events = literal_extrema_events(ir, changes, root_reader=root_reader, root_searcher=inventory)
    events.extend(generator_fixture_subject_events(ir, changes, root_reader=root_reader, root_searcher=inventory))
    for file in ir.files:
        change = by_path.get(file.path)
        # A JS or TS test is no Python source: parsing it as one finds no
        # subject and warns on stderr (#319).
        if (not judged_as_test(file) or not file.path.endswith(".py") or change is None
                or not change.before or not change.after):
            continue
        trees = reads = definition_targets = offsets = None
        # The parameterized-helper checks, and the parts of the `math.gcd`
        # import authority, each kept once for the file's tests (#469).
        parameterized, authorities = {}, {}
        for unit in file.units:
            if unit.before is None or unit.after is None or unit.delta is None:
                continue
            before = {a.id: a for a in unit.before.assertions}
            after = {a.id: a for a in unit.after.assertions}
            if any(assertion.inherited and assertion.right_literal is None for assertion in after.values()):
                if trees is None:
                    trees = _trees(change)
                event = parameterized_abs_event(unit, trees, file.path, change.after, context, deny, inventory,
                                                parameterized)
                if event is not None:
                    events.append(event)
            for pair in unit.delta.assertion_pairs:
                b, a = before[pair.before_id], after[pair.after_id]
                if (b.form != "compare_eq" or a.form != b.form
                        or not b.positive or not a.positive or b.right_literal is None
                        or a.right_literal != b.right_literal):
                    continue
                if trees is None:
                    trees = _trees(change)
                if any(tree is None for tree in trees):
                    continue
                if reads is None:
                    # One set of module reads per side, kept for the file's pairs (#469).
                    reads = (_ModuleReads(trees[0]), _ModuleReads(trees[1]))
                old_scope = _assertion_scope(trees[0], unit.qualname, b, reads[0])
                new_scope = _assertion_scope(trees[1], unit.qualname, a, reads[1])
                if old_scope is None or new_scope is None:
                    continue
                old_call = _subject_call(b, trees[0], old_scope, reads[0])
                new_call = _subject_call(a, trees[1], new_scope, reads[1])
                if not isinstance(old_call, ast.Call) or not isinstance(new_call, ast.Call):
                    continue
                if stable_dump(old_call.func) == stable_dump(new_call.func):
                    if (not isinstance(new_call.func, ast.Name) or a.inherited or b.inherited
                            or change.status != "modified" or change.old_path not in (None, file.path)
                            or a.text != b.text):
                        continue
                    if definition_targets is None:
                        definition_targets = _new_definition_targets(*reads)
                    name = new_call.func.id
                    if name not in definition_targets or not all(
                            _direct_test_call(module, unit.qualname, name) for module in reads):
                        continue
                    target, definition = definition_targets[name]
                    if target.split(".", 1)[0] in deny:
                        continue
                    if target not in definition_owners:
                        # Each new target needs at most four exact-path probes.
                        # Further candidates stay outside this bounded rule.
                        if len(definition_owners) >= 32:
                            continue
                        definition_owners[target] = _definition_owner(target, context.changed, root_reader)
                    if not definition_owners[target]:
                        continue
                    if offsets is None:
                        offsets = _Offsets(normalize_source(change.after))
                    start, end = offsets.span(definition)
                    newline = offsets.text.find("\n", start, end)
                    end = newline if newline != -1 else end
                    events.append((file.path, unit.qualname, target, offsets.text[start:end], (start, end)))
                    if report_context is not None:
                        report_context.local_definitions[file.path, unit.qualname, (start, end)] = (name, target)
                    continue
                if (stable_dump(ast.Tuple(elts=old_call.args, ctx=ast.Load())) != stable_dump(ast.Tuple(elts=new_call.args, ctx=ast.Load()))
                        or [stable_dump(k) for k in old_call.keywords] != [stable_dump(k) for k in new_call.keywords]):
                    continue
                old_bindings = _scoped_bindings(trees[0], old_scope, b, reads[0])
                new_bindings = _scoped_bindings(trees[1], new_scope, a, reads[1])
                if old_bindings is None or new_bindings is None:
                    continue
                target = _resolve(old_call.func, old_bindings)
                replacement = _resolve(new_call.func, new_bindings)
                if (not isinstance(target, str) or target.split(".", 1)[0] in deny
                        or not context.contains(target, 0)):
                    continue
                if not (_standin(replacement, new_bindings)
                        or _literal_string_replacement(trees[1], new_scope, new_call, replacement, reads[1])
                        or literal_math_gcd_standin(replacement, new_call, new_bindings)
                        and math_is_unshadowed(context, file.path)
                        and math_import_authority(change.after, trees[1], old_call, target, file.path, context, inventory,
                                                  authorities)
                        and _literal_helper_replacement(trees[1], new_scope, new_call, replacement,
                            lambda function, call: literal_math_gcd_standin(function, call, new_bindings),
                            reads[1])):
                    continue
                events.append((file.path, unit.qualname, target, a.text, a.span))
    return sorted(set(events))
