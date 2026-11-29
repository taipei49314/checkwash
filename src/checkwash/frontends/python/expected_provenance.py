"""Additive, bounded evidence for literal expectations outside assert lines.

This is source substitution, not execution or refactor credit. Ordinary
helper actuals, helper-local bindings and finite literal loops retain their
input-to-answer relationship. Unsupported control flow remains with the
ordinary frontend; no assertion, alignment or strength is replaced here.
"""

from __future__ import annotations

import ast
import copy
import inspect
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

from checkwash.change import EngineError, FileChange, SearchHitLimit
from checkwash.frontends.python.frontend import _Offsets, _canonical_repr, normalize_source
from checkwash.frontends.python.literal_conversions import conversion_names, folded_conversion, module_bindings
from checkwash.frontends.python.expected_constants import folded_expected
from checkwash.frontends.python.callable_fixture_expectations import callable_fixture_events
from checkwash.frontends.python.trace_oracle_expectations import trace_expectation_events
from checkwash.frontends.python.tuple_fixture_expectations import tuple_fixture_events
from checkwash.frontends.python.dictionary_helper_expectations import dictionary_helper_events
from checkwash.frontends.python.expected_call_authority import safe_call_graph
from checkwash.frontends.python.inherited_tests import inherited_test_methods
from checkwash.frontends.python.snapshot_context import inert_test_execution_context
from checkwash.frontends.python.table_oracles import MAX_AST_NODES, MAX_CASES, MAX_SOURCE_BYTES, _literal
from checkwash.ir.astutil import dotted_name, stable_dump
from checkwash.ir.expected_values import value_key
from checkwash.ir.model import judged_as_test

MAX_READS = 48
# The importers the run reads for every changed helper name together (D-206):
# each name has MAX_READS of its own, and all of them at most this many.
MAX_TOTAL_READS = 4 * MAX_READS
MAX_AUTHORITY_READS = 64
MAX_DEPTH = 8
MAX_EVENTS = 128
MAX_STEPS = 2048
_CALL_STATEMENT = re.compile(rb"(?m)^[ \t]+(?!assert\b)[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\s*\(")
_HELPER_DEF = re.compile(rb"(?m)^def[ \t]+(?!test)")


class _Unsupported(Exception):
    pass


class _TestLimit(_Unsupported):
    """A measured limit that can stop the projection of one test."""


class _OverLimit(_Unsupported):
    """The pass gives up on a whole module for a bound of its own, where `_Unsupported` says it
    does not model what it met: the module is over its bytes or its syntax nodes (`_module`), or
    its tests, with the helpers they call, compare more values than one module may (`events`).
    The run can report the first side dropped in a changed test file, or a confirmed unchanged
    importer of a changed helper (D-218)."""

    def __init__(self, kind, path=None):
        super().__init__(kind)
        self.kind = kind  # "bytes", "nodes" or "values"
        self.path = path


def _doc(node):
    return isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)


def _name(text):
    parts = text.split(".")
    node = ast.Name(id=parts[0], ctx=ast.Load())
    for part in parts[1:]:
        node = ast.Attribute(value=node, attr=part, ctx=ast.Load())
    return node


class _Replace(ast.NodeTransformer):
    def __init__(self, env):
        self.env = env

    def visit_Name(self, node):
        if node.id in self.env and self.env[node.id] is None:
            raise _Unsupported  # a local name read before its first binding
        return copy.deepcopy(self.env.get(node.id, node))


def _assign(target, value, env):
    if isinstance(target, ast.Name):
        env[target.id] = value
    elif (isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List))
          and len(target.elts) == len(value.elts)):
        for child, item in zip(target.elts, value.elts):
            _assign(child, item, env)
    else:
        raise _Unsupported


def _declare_locals(body, env):
    for statement in body:
        if isinstance(statement, (ast.Assign, ast.AnnAssign)):
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
        elif isinstance(statement, ast.For):
            targets = [statement.target]
            _declare_locals(statement.body, env)
            _declare_locals(statement.orelse, env)
        else:
            continue
        for target in targets:
            for node in ast.walk(target):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    env[node.id] = None


@dataclass
class _Module:
    path: str
    offsets: _Offsets
    env: dict
    functions: dict
    tests: list
    calls_safe: bool
    math_imported: bool
    # The conversions that fold here (#226), by the spelling substitution
    # leaves them in: `float` while the module binds that name nowhere,
    # `decimal.Decimal` when an import of the decimal module is the one
    # binding of the name it is spelled with.
    conversions: dict


def _module(path, source):
    if len(source) > MAX_SOURCE_BYTES:
        raise _OverLimit("bytes")
    text = normalize_source(source)
    tree = ast.parse(text)
    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        raise _OverLimit("nodes")
    env, functions, tests = {}, {}, []
    for node in tree.body:
        if _doc(node) or isinstance(node, ast.Pass):
            continue
        if isinstance(node, ast.ImportFrom):
            if node.level:
                parent = list(PurePosixPath(path).parent.parts)
                if node.level > len(parent):
                    raise _Unsupported
                base = parent[:len(parent) - node.level + 1]
                module = ".".join([*base, *([node.module] if node.module else [])])
            else:
                module = node.module or ""
            for alias in node.names:
                if not module or alias.name == "*":
                    raise _Unsupported
                env[alias.asname or alias.name] = _name(module + "." + alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                env[alias.asname or alias.name.split(".")[0]] = _name(alias.name if alias.asname else alias.name.split(".")[0])
        elif isinstance(node, ast.FunctionDef):
            functions[node.name] = node
            env.pop(node.name, None)
            if node.name.startswith("test"):
                tests.append((node.name, node))
        elif isinstance(node, ast.ClassDef):
            functions.pop(node.name, None)
            env[node.name] = ast.Name(id=node.name, ctx=ast.Load())
            tests.extend((node.name + "." + fn.name, fn) for fn in node.body
                         if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test"))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            value = _Replace(env).visit(copy.deepcopy(node.value))
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                _assign(target, value, env)
        else:
            raise _Unsupported
    # The event owner is the collected consumer, not the uncollected class
    # that supplies its method. Reuse the frontend's closed hierarchy proof;
    # unknown bases, descriptor methods and rebound classes remain opaque.
    tests.extend((cls.name + "." + function.name, function)
                 for cls, _, function in inherited_test_methods(tree))
    # Optional constant-call folding needs unambiguous lexical authority.
    # Decline every collision, even in another scope, rather than treating a
    # fixture/parameter/class as the builtin or a standard-library module.
    aliases, allowed_imports = {"len", "math"}, set()
    math_imported = False
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "math":
                    aliases.add(alias.asname or "math")
                    allowed_imports.add(id(alias))
                    math_imported = True
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module == "math":
            for alias in node.names:
                if alias.name == "prod":
                    aliases.add(alias.asname or "prod")
                    allowed_imports.add(id(alias))
                    math_imported = True
    calls_safe = not any(
        (isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and node.id in aliases)
        or (isinstance(node, ast.arg) and node.arg in aliases)
        or (isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in aliases)
        or (isinstance(node, ast.alias) and (node.asname or node.name.split(".")[0]) in aliases
            and id(node) not in allowed_imports)
        for node in ast.walk(tree))
    folds = set(conversion_names(tree, module_bindings(tree)).values())
    return _Module(path, _Offsets(text), env, functions, tests, calls_safe, math_imported,
                   {kind: kind for kind in sorted(folds)})


class _Reader:
    def __init__(self, raw, reader, role_of, report_context=None, sources=None, searcher=None):
        self.raw, self.reader, self.role_of = raw, reader, role_of
        self.context = report_context
        self.sources, self.modules = dict(sources or {}), {}
        self.reads = 0
        self.authority_reads = 0
        self.searcher, self.authorities = searcher, {}
        self.changed_helpers = None
        self.confirmed_helpers = {}

    def confirmed_imports(self, path, snapshots):
        # A synthetic importer has the same source on both sides. Check its top-level
        # names against both snapshots only if a limit was actually reported.
        if path not in self.confirmed_helpers:
            if self.changed_helpers is None:
                self.changed_helpers = set(_changed_helpers(self.raw, self.role_of))
            self.confirmed_helpers[path] = _confirmed_imports(path, self.raw[path][0], self.changed_helpers, snapshots)
        return self.confirmed_helpers[path]

    def source(self, path, side, *, authority=False):
        if path in self.raw:
            return self.raw[path][side]
        if path not in self.sources:
            reads, limit = ((self.authority_reads, MAX_AUTHORITY_READS) if authority else (self.reads, MAX_READS))
            if self.reader is None:
                raise _Unsupported
            if reads >= limit:
                budget = "authority reads" if authority else "source reads"
                raise _TestLimit(f"the pass exhausted its shared budget of {limit} {budget}")
            if authority:
                self.authority_reads += 1
            else:
                self.reads += 1
            self.sources[path] = self.reader(path)
            if self.context is not None and self.sources[path] is not None:
                self.context.snapshot(path, 0, self.sources[path])
                self.context.snapshot(path, 1, self.sources[path])
        return self.sources[path]

    def module(self, path, side):
        key = (path, side)
        if key not in self.modules:
            source = self.source(path, side)
            try:
                self.modules[key] = _module(path, source) if source is not None else None
            except _OverLimit as over:
                over.path = path
                raise
        return self.modules[key]

    def imported(self, origin, name, side):
        module, _, member = name.rpartition(".")
        if not module or any(not part.isidentifier() for part in name.split(".")):
            return None
        stem = module.replace(".", "/")
        candidates = {stem + ".py", stem + "/__init__.py"}
        if "." not in module and str(PurePosixPath(origin).parent) != ".":
            sibling = str(PurePosixPath(origin).parent / module)
            candidates.update({sibling + ".py", sibling + "/__init__.py"})
        present = [p for p in sorted(candidates) if self.source(p, side) is not None]
        if len(present) != 1 or self.role_of(present[0]) not in ("test", "conftest"):
            return None
        target = self.module(present[0], side)
        return ((target, target.functions[member])
                if target is not None and member in target.functions and member not in target.env else None)

    def search(self, needles, side):
        paths = self.searcher(needles)
        if not isinstance(paths, (list, tuple)) or any(not isinstance(path, str) for path in paths):
            return paths
        paths = set(paths)
        for candidate, pair in self.raw.items():
            paths.discard(candidate)
            data = pair[side]
            if candidate.endswith(".py") and data and any(needle.encode() in data for needle in needles):
                paths.add(candidate)
        return sorted(paths)

    def constant_call_authority(self, paths, side, name):
        key = (paths, side, name)
        if key in self.authorities:
            return self.authorities[key]
        self.authorities[key] = False
        if self.reader is None or self.searcher is None:
            return False
        read = lambda candidate: self.source(candidate, side, authority=True)

        try:
            if not inert_test_execution_context(paths[0], read, lambda needles: self.search(needles, side)):
                return False
            if not safe_call_graph(paths, read, scalar_fixtures=name == "fixture-boolean"):
                return False
        except _Unsupported:
            return False  # exhausted proof is unknown; keep the original expression
        self.authorities[key] = True
        return True


@dataclass
class _Event:
    unit: str
    subject: str
    operator: str
    expected: str
    indirect: bool
    carrier: bool
    assertion_key: str
    text: str
    span: tuple[int, int]


class _Project:
    def __init__(self, reader, side):
        self.reader, self.side = reader, side
        self.steps = 0

    def tick(self, depth):
        self.steps += 1
        if depth > MAX_DEPTH:
            raise _TestLimit(f"the projection exceeded its depth limit of {MAX_DEPTH}")
        if self.steps > MAX_STEPS:
            raise _TestLimit(f"the pass exhausted its shared {MAX_STEPS:,}-step budget for this module side")

    def target(self, module, node, env):
        name = dotted_name(_Replace(env).visit(copy.deepcopy(node)))
        if name in module.functions:
            return module, module.functions[name]
        return self.reader.imported(module.path, name or "", self.side)

    def arguments(self, module, function, call, actuals):
        args = function.args
        if function.decorator_list or args.vararg or args.kwarg or getattr(function, "type_params", ()):
            raise _Unsupported
        params = [a.arg for a in [*args.posonlyargs, *args.args]]
        kwonly = [a.arg for a in args.kwonlyargs]
        if len(call.args) > len(params) or any(isinstance(a, ast.Starred) for a in call.args):
            raise _Unsupported
        env = dict(module.env)
        _declare_locals(function.body, env)
        bound = dict(zip(params, actuals[:len(call.args)]))
        for key, value in zip(call.keywords, actuals[len(call.args):]):
            if key.arg is None or key.arg in bound or key.arg not in params + kwonly or key.arg in [a.arg for a in args.posonlyargs]:
                raise _Unsupported
            bound[key.arg] = value
        defaults = dict(zip(params[len(params) - len(args.defaults):], args.defaults))
        defaults.update({name: value for name, value in zip(kwonly, args.kw_defaults) if value is not None})
        for name in params + kwonly:
            if name not in bound:
                if name not in defaults or not _literal(defaults[name]):
                    raise _Unsupported
                bound[name] = defaults[name]
        env.update(bound)
        return env

    def resolve(self, module, node, env, depth, *, returns=False):
        self.tick(depth)
        result = _Replace(env).visit(copy.deepcopy(node))
        if sum(1 for _ in ast.walk(result)) > MAX_AST_NODES:
            raise _TestLimit(f"a substituted expression exceeded {MAX_AST_NODES:,} syntax nodes")
        # A literal-return table helper may supply a loop's finite iterable.
        # No repository expression is evaluated, including calls in defaults.
        if returns and isinstance(result, ast.Call):
            try:
                target = self.target(module, result.func, {})
            except _Unsupported:
                target = None  # an opaque subject call is still source, not a helper
            if target is not None:
                helper, function = target
                body = [s for s in function.body if not _doc(s) and not isinstance(s, ast.Pass)]
                if body and isinstance(body[-1], ast.Return) and all(isinstance(s, (ast.Assign, ast.AnnAssign)) for s in body[:-1]):
                    actuals = [self.resolve(module, a, {}, depth + 1) for a in [*result.args, *(k.value for k in result.keywords)]]
                    local = self.arguments(helper, function, result, actuals)
                    for assignment in body[:-1]:
                        self.binding(helper, assignment, local, depth + 1)
                    return self.resolve(helper, body[-1].value or ast.Constant(value=None), local, depth + 1, returns=True)
        return result

    def binding(self, module, statement, env, depth):
        if statement.value is None:
            raise _Unsupported
        value = self.resolve(module, statement.value, env, depth)
        for target in (statement.targets if isinstance(statement, ast.Assign) else [statement.target]):
            _assign(target, value, env)

    def fixture(self, module, name, depth=0):
        """Read a same-file scalar fixture, without executing its decorator.

        This only establishes a concrete input for additive evidence. Unknown
        configuration or another fixture provider withholds the substitution.
        """
        self.tick(depth)
        function = module.functions.get(name)
        if function is None or name == 'request' or name in module.env or len(function.decorator_list) != 1:
            return None
        decorator = function.decorator_list[0]
        if isinstance(decorator, ast.Call):
            if decorator.args or decorator.keywords:
                return None
            decorator = decorator.func
        if dotted_name(_Replace(module.env).visit(copy.deepcopy(decorator))) != "pytest.fixture":
            return None
        args = function.args
        if (args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg or args.defaults
                or function.returns or any(arg.annotation for arg in args.args)):
            return None
        body = [statement for statement in function.body if not _doc(statement)]
        if len(body) != 1 or not isinstance(body[0], ast.Return) or body[0].value is None:
            return None
        local = dict(module.env)
        for parameter in args.args:
            value = self.fixture(module, parameter.arg, depth + 1)
            if value is None:
                return None
            local[parameter.arg] = value
        value = _Replace(local).visit(copy.deepcopy(body[0].value))
        # Mutable fixtures retain identity and effects; do not copy them into
        # multiple calls or treat their source as a fresh literal each time.
        if not (isinstance(value, ast.Constant) and type(value.value) in (str, bytes, int, float, bool, type(None))):
            folded = folded_expected(value, lambda _: False, boolean_logic=True)
            if not (isinstance(folded, ast.Constant) and type(folded.value) is bool
                    and self.reader.constant_call_authority(
                        tuple(dict.fromkeys((self.entry_path, module.path))), self.side, "fixture-boolean")):
                return None
            return folded
        return value

    def fixture_context(self, module):
        if self.reader.reader is None or self.reader.searcher is None:
            return False
        read = lambda path: self.reader.source(path, self.side, authority=True)
        if not inert_test_execution_context(module.path, read, lambda needles: self.reader.search(needles, self.side)):
            return False
        # A repository module called pytest can replace fixture semantics.
        parents = PurePosixPath(module.path).parent.parts
        roots = {"", "src", *("/".join(parents[:n]) for n in range(1, len(parents) + 1))}
        return all(read((root + "/" if root else "") + suffix) is None
                   for root in sorted(roots) for suffix in ("pytest.py", "pytest/__init__.py"))

    def walk(self, module, body, env, unit, events, depth=0, anchor=None, loop=False, trusted_calls=True):
        for statement in body:
            self.tick(depth)
            if _doc(statement) or isinstance(statement, ast.Pass):
                continue
            if isinstance(statement, (ast.Assign, ast.AnnAssign)):
                self.binding(module, statement, env, depth)
            elif isinstance(statement, ast.For) and not statement.orelse:
                rows = self.resolve(module, statement.iter, env, depth, returns=True)
                if isinstance(rows, (ast.Tuple, ast.List)) and len(rows.elts) > MAX_CASES:
                    raise _TestLimit(f"a loop's source contained more than {MAX_CASES} elements")
                if not isinstance(rows, (ast.Tuple, ast.List)) or not rows.elts or not _literal(rows):
                    raise _Unsupported
                for row in rows.elts:
                    local = dict(env)
                    _assign(statement.target, row, local)
                    self.walk(module, statement.body, local, unit, events, depth + 1, anchor, True, trusted_calls)
                    env.update(local)
            elif isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
                call = statement.value
                target = self.target(module, call.func, env)
                if target is None:
                    raise _Unsupported
                helper, function = target
                actuals = [self.resolve(module, a, env, depth + 1) for a in [*call.args, *(k.value for k in call.keywords)]]
                local = self.arguments(helper, function, call, actuals)
                at = anchor or (module.offsets.seg(statement), module.offsets.span(statement))
                parameters = {a.arg for a in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]}
                bound_callable = any(isinstance(n, ast.Call) and (dotted_name(n.func) or "").split(".")[0] in parameters
                                     for statement in function.body for n in ast.walk(statement))
                self.walk(helper, function.body, local, unit, events, depth + 1, at, loop,
                          trusted_calls and not bound_callable)
            elif isinstance(statement, ast.Assert) and statement.msg is None:
                comparison = statement.test
                if not isinstance(comparison, ast.Compare) or len(comparison.ops) != 1 or not isinstance(comparison.ops[0], (ast.Eq, ast.Is)):
                    raise _Unsupported
                left = self.resolve(module, comparison.left, env, depth)
                right = self.resolve(module, comparison.comparators[0], env, depth)
                surface = comparison.comparators[0]
                # With two calls the same-file expected-value helper can be on
                # the left. Keep the imported production call opaque and use
                # the helper's source only as expectation provenance.
                reversed_helper = (isinstance(left, ast.Call) and isinstance(right, ast.Call)
                                   and self.target(module, left.func, {}) is not None
                                   and self.target(module, right.func, {}) is None)
                if (_literal(left) and not _literal(right)) or reversed_helper:
                    left, right, surface = right, left, comparison.left
                # This channel needs a concrete subject call. Unknown fixtures,
                # overloaded shapes and direct expectation-call rewrites keep
                # their existing detector ownership.
                if not isinstance(left, ast.Call):
                    continue
                expected_helper = (isinstance(right, ast.Call)
                                   and self.target(module, right.func, {}) is not None)
                indirect = bool(anchor or loop or expected_helper
                                or any(isinstance(n, ast.Name) and n.id in env for n in ast.walk(surface)))
                if anchor is None and any(isinstance(n, ast.Name) and n.id in self.unresolved_inputs
                                          for n in ast.walk(right)):
                    # An external golden fixture is an independent oracle,
                    # not a known replacement value. Preserve its existing
                    # native ownership until its provider can be resolved.
                    continue
                if any(isinstance(n, (ast.Lambda, ast.NamedExpr, ast.Await, ast.Yield, ast.comprehension)) for n in ast.walk(right)):
                    raise _Unsupported
                expected_return = False
                # A fold-set conversion of a literal is the value it folds
                # to, before any helper or constant proof is asked (226.Q2).
                converted = None if _literal(right) else folded_conversion(right, module.conversions)
                if converted is None and not _literal(right):
                    # Pure source substitution can prove a return expression
                    # equal to the previous literal only under the same closed
                    # execution authority used for optional constant calls.
                    if (isinstance(right, ast.Call) and trusted_calls
                            and self.reader.constant_call_authority(
                                tuple(dict.fromkeys((self.entry_path, module.path))), self.side, "helper-return")):
                        resolved = self.resolve(module, right, {}, depth, returns=True)
                        expected_return = stable_dump(resolved) != stable_dump(right)
                        right = resolved
                    def allow_call(name):
                        return (trusted_calls and module.calls_safe
                                and all(_literal(arg) for arg in left.args)
                                and all(keyword.arg is not None and _literal(keyword.value) for keyword in left.keywords)
                                and (name != "math.prod" or module.math_imported)
                                and self.reader.constant_call_authority(
                                    tuple(dict.fromkeys((self.entry_path, module.path))), self.side, name))
                    folded = folded_expected(right, allow_call, boolean_logic=True)
                    if folded is not None:
                        right = folded
                if isinstance(comparison.ops[0], ast.Is) and not (isinstance(right, ast.Constant) and type(right.value) in (bool, type(None))):
                    continue
                text, span = anchor or (module.offsets.seg(statement), module.offsets.span(statement))
                events.append(_Event(unit, ast.unparse(left), type(comparison.ops[0]).__name__,
                                     _canonical_repr(converted) if converted is not None else ast.unparse(right),
                                     indirect,
                                     bool(anchor or loop or expected_return),
                                     stable_dump(statement), text, span))
                if len(events) > MAX_EVENTS:
                    raise _TestLimit(f"the test and its helpers compared more than {MAX_EVENTS} values")
            elif isinstance(statement, ast.Return) and anchor is not None:
                return
            else:
                raise _Unsupported

    def events(self, module, skipped=None):
        self.entry_path = module.path
        result = []
        for unit, function in module.tests:
            if function.decorator_list:
                continue
            events = []
            try:
                env = dict(module.env)
                _declare_locals(function.body, env)
                for arg in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]:
                    env[arg.arg] = ast.Name(id=arg.arg, ctx=ast.Load())
                fixture_values = {}
                for arg in function.args.args:
                    if arg.arg in module.functions:
                        value = self.fixture(module, arg.arg)
                        if value is not None:
                            fixture_values[arg.arg] = value
                if fixture_values and self.fixture_context(module):
                    env.update(fixture_values)
                self.unresolved_inputs = {arg.arg for arg in [*function.args.posonlyargs, *function.args.args,
                                                              *function.args.kwonlyargs]
                                          if isinstance(env[arg.arg], ast.Name) and env[arg.arg].id == arg.arg}
                self.walk(module, function.body, env, unit, events,
                          trusted_calls=not (function.args.posonlyargs or function.args.args or function.args.kwonlyargs))
            except (_TestLimit, _OverLimit) as over:
                if skipped is not None:
                    reason = (f"a required module exceeded {_LIMITS[over.kind]}"
                              if isinstance(over, _OverLimit) else str(over))
                    skipped[reason].add(unit)
                continue
            except _Unsupported:
                continue
            result.extend(events)
            if len(result) > MAX_EVENTS:
                raise _OverLimit("values")
        return result


def importer_changes(
    changes,
    config,
    reader,
    searcher,
    reviewed_root_modules=(),
    skipped=None,
    set_aside_paths=None,
    gaps=None,
    snapshots=None,
):
    """Discover unchanged tests importing a changed test-side helper, bounded.

    With `skipped`, a list the run reports, each changed helper's module name
    is searched on its own, with every path the diff changes left out, and
    has its own bounds (D-206). A name that more than MAX_READS unchanged
    tests mention sets aside the helpers of that name: none of their
    importers is read, `skipped` says so, and `set_aside_paths` records them
    so the engine checks each helper's own functions directly (D-212). A name
    that reaches the search's hit limit does the same, unless the diff renamed
    one of its helpers to that name: a name the diff chose could be one every
    file holds, so then the hit limit stops the run. The names whose tests fit
    are read from the smallest, while the run's MAX_TOTAL_READS allow; more
    than 16 names set every helper aside.

    Without `skipped`, or with a searcher that cannot leave paths out, one
    search covers every name and its hit limit stops the run, as before D-206.

    With `gaps`, a list the run reports, it also names what the pass does not read for its
    module limits where an unchanged test imports a changed helper (D-218): a helper whose
    old or new version is over them, and an importer over 65,536 bytes. What the pass reads
    and compares is as before; the notes' own work is bounded as D-206's searches are.
    """
    if reader is None or searcher is None:
        return []
    raw = {c.path.replace("\\", "/"): (c.before, c.after) for c in changes}
    renamed = {c.path.replace("\\", "/") for c in changes if c.old_path
               and PurePosixPath(c.old_path.replace("\\", "/")).stem != PurePosixPath(c.path.replace("\\", "/")).stem}
    names = {}
    old_limits, new_limits = {}, {}
    if gaps is not None:
        old_paths = {c.path.replace("\\", "/"): c.old_path.replace("\\", "/") for c in changes if c.old_path}
    for path, (before, after) in raw.items():
        if (before is None or before == after or not path.endswith(".py")
                or config.role_of(path) not in ("test", "conftest")
                or ("/" not in path and path[:-3] in reviewed_root_modules)
                or _HELPER_DEF.search(before) is None):
            continue
        try:
            module = _module(path, before)
        except _OverLimit as over:
            if gaps is not None:
                old_path = old_paths.get(path, path)
                if config.role_of(old_path) in ("test", "conftest"):
                    old_limits[old_path] = over.kind
            continue
        except (SyntaxError, ValueError, RecursionError, MemoryError, _Unsupported):
            continue
        if any(not name.startswith("test") for name in module.functions):
            names.setdefault(PurePosixPath(path).stem, set()).add(path)
            if gaps is not None and after is not None:
                try:
                    _module(path, after)
                except _OverLimit as over:
                    new_limits[path] = over.kind
                except (SyntaxError, ValueError, RecursionError, MemoryError, _Unsupported):
                    pass
    if gaps is not None:
        _note_unreadable_old_helpers(gaps, old_limits, raw, config, reader, searcher, changes, snapshots)
    if not names:
        return []
    helpers = set().union(*names.values())
    if len(names) > 16:
        return _set_aside(
            skipped,
            helpers,
            "the change touches helpers with more than 16 module names",
            set_aside_paths,
        )
    # Git's own spelling of each path the diff changes, which the searches
    # compare as they are, a path that holds "\" included.
    changed = frozenset(p for c in changes for p in (c.path, c.old_path) if p)
    search = _search_outside(searcher, changed)
    if skipped is None or search is searcher:
        return _one_search(
            config, reader, raw, searcher, names, helpers, skipped, set_aside_paths,
        )
    tests_of = {}
    for name in sorted(names):
        try:
            hits = search([name])
        except SearchHitLimit:
            if any(path in renamed for path in names[name]):
                raise
            _set_aside(
                skipped,
                names[name],
                f"64 or more unchanged Python files mention {_shown_name(name)}",
                set_aside_paths,
            )
            continue
        tests = [path for path in sorted({p.replace("\\", "/") for p in hits} - set(raw)) if _test_source(config, path)]
        if len(tests) > MAX_READS:
            _set_aside(
                skipped,
                names[name],
                f"more than {MAX_READS} unchanged tests mention {_shown_name(name)}",
                set_aside_paths,
            )
            continue
        tests_of[name] = tests
    # Smallest first: a name with many importers cannot crowd out one with few.
    found, total = {}, 0
    for name in sorted(tests_of, key=lambda name: (len(tests_of[name]), name)):
        if total + len(tests_of[name]) > MAX_TOTAL_READS:
            _set_aside(
                skipped,
                names[name],
                f"the run's {MAX_TOTAL_READS} importer reads are spent",
                set_aside_paths,
            )
            continue
        total += len(tests_of[name])
        for path in tests_of[name]:
            if path not in found:
                found[path] = reader(path)
    if gaps is not None:
        _note_read_importers(gaps, names, tests_of, found, new_limits, snapshots)
    return [FileChange(path=path, status="modified", before=source, after=source, synthetic="expected_provenance_importer")
            for path, source in sorted(found.items()) if source is not None and len(source) <= MAX_SOURCE_BYTES]


# A string, with its quotes and escapes (one left open ends with its line, or a triple-quoted
# one with the file), or a comment. Wherever a string's body stops, one of its endings
# matches, so a match never backtracks and the scan stays linear in the source (D-218).
_STRING_OR_COMMENT = re.compile(
    r'"""(?:[^"\\]|\\[\s\S]|\\\Z|"(?!""))*(?:"""|\Z)'
    r"|'''(?:[^'\\]|\\[\s\S]|\\\Z|'(?!''))*(?:'''|\Z)"
    r'|"(?:[^"\\\n]|\\[\s\S]|\\\Z)*(?:"|(?=\n)|\Z)'
    r"|'(?:[^'\\\n]|\\[\s\S]|\\\Z)*(?:'|(?=\n)|\Z)"
    r"|#[^\n]*")
# Where a top-level `from` or `import` statement starts: at the start of a line that is not
# indented, or after a `;` on one. Each part a `;` ends matches one way only.
_IMPORT_START = re.compile(r"(?m)^\f*(?![ \t\f])(?:[^\n;]*;)*?[ \t\f]*(?=(?:from|import)\b)")
_INDENT_OR_SUITE = re.compile(r"\f*(?:[ \t]|(?:async|class|def|elif|else|except|finally|for|if|try|while|with)\b)")
_LIMITS = {"bytes": f"its {MAX_SOURCE_BYTES:,}-byte module limit", "nodes": f"its {MAX_AST_NODES:,}-node module limit"}


def _bracket_delta(code, start, end):
    return sum(code.count(c, start, end) for c in "([{") - sum(code.count(c, start, end) for c in ")]}")


def _top_level_after_semicolon(code, line, start):
    # A semicolon in an indented statement or a one-line suite stays in that suite.
    # The import is at depth zero. Walk back to the start of this logical line.
    depth = _bracket_delta(code, line, start)
    while depth < 0 and line:
        previous = code.rfind("\n", 0, line - 1) + 1
        depth += _bracket_delta(code, previous, line)
        line = previous
    return _INDENT_OR_SUITE.match(code, line) is None


def _import_paths(origin, source, *, select=None):
    """The files the top-level import statements of `source`, the test at `origin`, can reach by
    the pass's own rules (D-218): `_module` binds each imported name, and `_Reader.imported`
    resolves a call through it to a module `a.b`, that is `a/b.py` or `a/b/__init__.py`, or for
    an undotted `a` also the file beside the test. So `from m import n` reaches `m` and `m.n`,
    and `import a.b` reaches `a.b`. It scans the source, which may be over the module limits,
    without parsing it: strings and comments are skipped, and its work is linear in the
    source's length. A caller can select the target of each imported item from its candidate files.
    Without a selector it returns all candidates. It does not read the rest of the module."""
    text = source.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")
    code = _STRING_OR_COMMENT.sub(lambda match: "" if match.group()[0] == "#" else match.group()[0], text)
    code = code.replace("\\\n", " ")
    paths, depth, last = set(), 0, 0
    for match in _IMPORT_START.finditer(code):
        start = match.end()
        depth += _bracket_delta(code, last, start)
        last = start
        if depth:
            continue
        if code.find(";", match.start(), start) != -1 and not _top_level_after_semicolon(code, match.start(), start):
            continue
        end = code.find("\n", start)
        end = len(code) if end < 0 else end
        if code.count("(", start, end) > code.count(")", start, end):
            # `from m import (a,` and the lines up to its `)`, the one bracket an import has.
            close = code.find(")", end)
            end = len(code) if close < 0 else code.find("\n", close)
            end = len(code) if end < 0 else end
        for clause in code[start:end].split(";"):
            for modules in _clause_modules(origin, clause):
                candidates = tuple(dict.fromkeys(path for module in modules for path in _module_paths(origin, module)))
                if candidates:
                    paths.update(candidates if select is None else select(candidates))
    return frozenset(paths)


def _clause_modules(origin, clause):
    """The candidate module names for each item of one `from` or `import` statement: none for any
    other statement, a malformed one, or a relative import that `_module` refuses."""
    words = clause.replace("(", " ").replace(")", " ").replace(",", " , ").replace(".", " . ").split()
    if not words or words[0] not in ("from", "import"):
        return []
    if words[0] == "import":
        modules = []
        for item in _items(words[1:]):
            module = _dotted(item[:-2] if len(item) > 2 and item[-2] == "as" else item)
            if module is None:
                return []
            modules.append((module,))
        return modules
    if "import" not in words:
        return []
    at = words.index("import")
    level = 0
    while 1 + level < at and words[1 + level] == ".":
        level += 1
    named = _dotted(words[1 + level:at]) if 1 + level < at else ""
    if named is None:
        return []
    if level:
        parent = list(PurePosixPath(origin).parent.parts)
        if level > len(parent):
            return []
        module = ".".join([*parent[:len(parent) - level + 1], *([named] if named else [])])
    else:
        module = named
    if not module:
        return []
    modules = []
    for item in _items(words[at + 1:]):
        if (len(item) not in (1, 3) or (len(item) == 3 and item[1] != "as")
                or not (item[0] == "*" or item[0].isidentifier())):
            return []
        if item[0] == "*":
            modules.append((module,))
        else:
            member = unicodedata.normalize("NFKC", item[0])
            modules.append((module, f"{module}.{member}"))
    return modules


def _items(words):
    item = []
    for word in [*words, ","]:
        if word != ",":
            item.append(word)
        elif item:
            yield item
            item = []


def _dotted(words):
    if (len(words) % 2 == 0 or any(word != "." for word in words[1::2])
            or not all(word.isidentifier() for word in words[0::2])):
        return None
    return unicodedata.normalize("NFKC", ".".join(words[0::2]))


def _module_paths(origin, module):
    """The files `_Reader.imported` looks for module `module` in, from the test at `origin`."""
    if any(not part.isidentifier() for part in module.split(".")):
        return []
    stem = module.replace(".", "/")
    paths = [f"{stem}.py", f"{stem}/__init__.py"]
    parent = PurePosixPath(origin).parent
    if "." not in module and str(parent) != ".":
        paths += [f"{parent / module}.py", f"{parent / module}/__init__.py"]
    return paths


def _note(gaps, text):
    note = f"analysis incomplete: {text}"
    if note not in gaps:
        gaps.append(note)


def _note_importer(gaps, path, helpers, kind):
    """The note on an unchanged test that imports changed helpers and that the pass drops as a
    whole for a module limit (D-218)."""
    which = f"{_shown(path)}, an unchanged test that imports {_listed([_shown(helper) for helper in helpers])}"
    if kind == "values":
        _note(gaps, f"the expected-value pass did not compare expected values in {which}, "
                    f"because the tests in it, with the helpers they call, compare more than {MAX_EVENTS} values, "
                    "the pass's limit for one module")
    else:
        _note(gaps, f"the expected-value pass did not read {which}, because it is over {_LIMITS[kind]}")


def _confirmed_imports(path, source, helpers, snapshots):
    """Select a changed helper only if its import item has one target on each relevant side."""
    if not snapshots or not helpers:
        return frozenset()

    confirmed = set()

    def select(candidates):
        if not any(p in helpers and p not in confirmed for p in candidates):
            return ()
        target = snapshots[0].unique(candidates)
        if target not in helpers or any(snapshot.unique(candidates) != target for snapshot in snapshots[1:]):
            return ()
        confirmed.add(target)
        return (target,)

    return _import_paths(path, source, select=select)


def _note_read_importers(gaps, names, tests_of, found, new_limits, snapshots):
    """The notes on the importers `importer_changes` read (D-218): each helper whose new version
    is over the module limits, with the unchanged tests that import it, which the pass traces on
    the old side only; and each importer over the byte limit, which it leaves out as before."""
    reached = {}
    helpers = set().union(*names.values())

    def imports(path, new_only=False):
        key = path, new_only
        if key not in reached:
            sides = snapshots[1:] if new_only and snapshots else snapshots
            reached[key] = _confirmed_imports(path, found[path], helpers, sides)
        return reached[key]

    over = defaultdict(set)
    for name in sorted(tests_of):
        read = [path for path in tests_of[name] if found.get(path) is not None]
        for helper in sorted(names[name]):
            if helper in new_limits:
                tests = [path for path in read if helper in imports(path, new_only=True)]
                if tests:
                    _note(gaps, f"the expected-value pass did not read the new version of {_shown(helper)} because "
                                f"it is over {_LIMITS[new_limits[helper]]}. Unchanged tests importing it include "
                                f"{_listed([_shown(p) for p in tests])}")
        for path in read:
            if len(found[path]) > MAX_SOURCE_BYTES:
                over[path].update(helper for helper in names[name] if helper in imports(path))
    for path in sorted(over):
        if over[path]:
            _note_importer(gaps, path, sorted(over[path]), "bytes")


def _note_unreadable_old_helpers(gaps, old_limits, raw, config, reader, searcher, changes, snapshots):
    """Name each changed helper whose old version is over the module limits, where an unchanged
    test imports it (D-218). The pass never looks for such a helper's importers; this does, by
    its module name as D-206 does, and reads each test only to scan its imports: at most 48
    tests for one helper and 192 for all, and none past 16 helpers."""
    old = sorted(old_limits)
    if not old or reader is None or searcher is None:
        return
    changed = frozenset(p for c in changes for p in (c.path, c.old_path) if p)
    search = _search_outside(searcher, changed)
    reached = {}
    for number, helper in enumerate(old):
        if number == 16:
            # Group the remaining helpers without searching for their importers.
            one = len(old) == 17
            _note(gaps, f"the expected-value pass did not read the old {'version' if one else 'versions'} of "
                        f"{_listed([_shown(p) for p in old[16:]])} because "
                        f"{'it is' if one else 'they are'} over its module limits. The change touches more than "
                        "16 such helpers, so the run stopped looking for unchanged importers")
            break
        stem = PurePosixPath(helper).stem
        lead = (f"the expected-value pass did not read the old version of {_shown(helper)} because "
                f"it is over {_LIMITS[old_limits[helper]]}")
        try:
            hits = search([stem])
        except SearchHitLimit:
            _note(gaps, f"{lead}. At least 64 unchanged Python files mention {_shown_name(stem)}, so the run "
                        "did not check their imports")
            continue
        except EngineError:
            _note(gaps, f"{lead}. The search for unchanged tests mentioning {_shown_name(stem)} failed")
            continue
        candidates = [p for p in sorted({p.replace("\\", "/") for p in hits} - set(raw)) if _test_source(config, p)]
        if len(candidates) > MAX_READS:
            _note(gaps, f"{lead}. {len(candidates)} unchanged tests mention {_shown_name(stem)}, more than the "
                        f"{MAX_READS} allowed for one helper, so the run did not check their imports")
            continue
        new_reads = sum(path not in reached for path in candidates)
        if len(reached) + new_reads > MAX_TOTAL_READS:
            remaining = "remaining " if new_reads < len(candidates) else ""
            tests = "test that mentions" if new_reads == 1 else "tests that mention"
            _note(gaps, f"{lead}. Reading the {remaining}{new_reads} unchanged {tests} {_shown_name(stem)} "
                        f"would take the run past {MAX_TOTAL_READS} such reads, so it did not verify imports for "
                        "this helper")
            continue
        tests = []
        for path in candidates:
            if path not in reached:
                try:
                    source = reader(path)
                except EngineError:
                    source = None
                reached[path] = (_confirmed_imports(path, source, old_limits.keys(), snapshots[:1])
                                 if isinstance(source, bytes) and snapshots else frozenset())
            if helper in reached[path]:
                tests.append(path)
        if tests:
            _note(gaps, f"{lead}. Unchanged tests importing it include {_listed([_shown(p) for p in tests])}")


def _one_search(config, reader, raw, searcher, names, helpers, skipped, set_aside_paths=None):
    """Every name in one search, whose hit limit stops the run (before D-206)."""
    candidates = sorted({p.replace("\\", "/") for p in searcher(sorted(names))})
    if len(candidates) >= 64:
        return _set_aside(
            skipped,
            helpers,
            f"64 or more Python files mention {_shown_names(names)}",
            set_aside_paths,
        )
    found = []
    reads = 0
    for path in candidates:
        if path in raw or not _test_source(config, path):
            continue
        if reads >= MAX_READS:
            return _set_aside(
                skipped,
                helpers,
                f"more than {MAX_READS} tests mention {_shown_names(names)}",
                set_aside_paths,
            )
        reads += 1
        source = reader(path)
        if source is not None and len(source) <= MAX_SOURCE_BYTES:
            found.append(FileChange(path=path, status="modified", before=source, after=source, synthetic="expected_provenance_importer"))
    return found


def _test_source(config, path):
    return (path.endswith(".py") and config.role_of(path) == "test"
            and not path.startswith("/") and ":" not in path
            and not any(p in ("", ".", "..") for p in path.split("/")))


def _search_outside(searcher, changed):
    """The search with the diff's paths left out, or `searcher` itself when it
    takes no `exclude`, as a test's stand-in may not."""
    try:
        takes_exclude = "exclude" in inspect.signature(searcher).parameters
    except (TypeError, ValueError):
        takes_exclude = False
    return (lambda needles: searcher(needles, exclude=changed)) if takes_exclude else searcher


def _set_aside(skipped, helpers, reason, set_aside_paths=None):
    if skipped is not None:
        if set_aside_paths is not None:
            set_aside_paths.update(path.replace("\\", "/") for path in helpers)
        listed = _listed([_shown(path) for path in sorted(helpers)])
        skipped.append(
            f"analysis incomplete: {reason}, so unchanged tests that import {listed} "
            "were not read; each helper's own functions were checked, not expected "
            "values resolved through its callers"
        )
    return []


def _shown(text):
    """The text as is, unless it would not print on one line (#346)."""
    return text if text.isprintable() else repr(text)


def _shown_name(name):
    return f"`{name}`" if name.isprintable() else repr(name)


def _shown_names(names):
    return _listed([_shown_name(name) for name in sorted(names)])


def _listed(items, shown=4):
    head = ", ".join(items[:shown])
    return head if len(items) <= shown else f"{head} and {len(items) - shown} more"


def _changed_helpers(raw, role_of):
    """The changed test-side files whose old version defines a function not named `test*`."""
    return [path for path, (before, after) in raw.items()
            if before is not None and before != after and path.endswith(".py")
            and role_of(path) in ("test", "conftest") and _HELPER_DEF.search(before) is not None]


def _eligible(file, sources):
    # Native literal edits already have detector ownership. Reuse the IR
    # instead of reparsing every ordinary assertion diff (including unchanged
    # files carried by batch adapters). Calls without inherited asserts still
    # need the module-attribute helper channel.
    if any(a.inherited or (a.form == "compare_eq" and a.right_value is None)
           for unit in file.units for side in (unit.before, unit.after) if side is not None
           for a in side.assertions):
        return True
    return any(_CALL_STATEMENT.search(data) for data in sources if data is not None)


def _note_projection_limits(source, file, side, snapshots, *, whole=None, skipped=None):
    """Report concrete limits after the ordinary projection has unwound."""
    gaps = source.context.analysis_gaps
    old_path = source.context.gap_base_paths.get(file.path)
    changed = old_path is not None
    if changed and old_path == file.path and source.raw[file.path][0] == source.raw[file.path][1]:
        return  # A mode-only change has no changed test source on either side.
    if not changed:
        if source.raw[file.path][0] != source.raw[file.path][1]:
            return  # Only identical source can be attributed to an unchanged importer.
        imported = source.confirmed_imports(file.path, snapshots)
        if not imported:
            return
        if whole is not None:
            _note_importer(gaps, file.path, sorted(imported), whole.kind)
            return
    tests = {unit.qualname for unit in file.units if unit.kind == "test_function"
             and (unit.after if side else unit.before) is not None}
    if not tests:
        return
    path = file.path if side or not changed else old_path
    where = f"in the {'new' if side else 'old'} snapshot of {_shown(path)}"
    if whole is not None:
        reason = (f"it exceeded the module limit of {MAX_EVENTS} compared values" if whole.kind == "values"
                  else f"it exceeded {_LIMITS[whole.kind]}")
        _note(gaps, f"{where}, the expected-value pass dropped the whole module because {reason}")
        return
    for reason, names in skipped.items():
        count = len(names & tests)
        if count:
            _note(gaps, f"{where}, the expected-value pass skipped {count} "
                        f"{'test' if count == 1 else 'tests'} because {reason}")


def mark_expected_provenance(ir, raw, reader, role_of, report_context=None, sources=None, searcher=None):
    source = _Reader(raw, reader, role_of, report_context, sources, searcher)
    snapshots = report_context.gap_snapshots if report_context is not None else None
    for file in ir.files:
        if file.language != "python" or not judged_as_test(file) or not file.parse_ok or file.path not in raw:
            continue
        if any(side is None for side in raw[file.path]):
            continue
        if not _eligible(file, raw[file.path]):
            continue
        try:
            sides = []
            for side in (0, 1):
                skipped = defaultdict(set) if snapshots else None
                sides.append(_Project(source, side).events(source.module(file.path, side), skipped))
                if skipped:
                    _note_projection_limits(source, file, side, snapshots, skipped=skipped)
            before, after = sides
        except _OverLimit as over:
            if snapshots and over.path in (None, file.path):
                _note_projection_limits(source, file, side, snapshots, whole=over)
            continue
        except (SyntaxError, ValueError, TypeError, AttributeError, RecursionError, MemoryError, _Unsupported):
            continue
        old, new = defaultdict(list), defaultdict(list)
        for event, groups in [(e, old) for e in before] + [(e, new) for e in after]:
            groups[(event.unit, event.subject, event.operator)].append(event)
        comparisons = [(key, old[key], new[key]) for key in sorted(old.keys() & new.keys())]
        old_subjects, new_subjects = defaultdict(list), defaultdict(list)
        for event, subjects in [(e, old_subjects) for e in before] + [(e, new_subjects) for e in after]:
            subjects[(event.unit, event.subject)].append(event)
        for subject in sorted(old_subjects.keys() & new_subjects.keys()):
            previous, current = old_subjects[subject], new_subjects[subject]
            if (len(previous) == len(current) == 1
                    and {previous[0].operator, current[0].operator} == {'Eq', 'Is'}
                    and previous[0].expected in {'True', 'False'} and current[0].expected in {'True', 'False'}):
                # This is answer provenance, not operator equivalence. Keep
                # both source assertions unchanged and report only a changed
                # concrete boolean answer for one unambiguous subject/input.
                comparisons.append(((*subject, current[0].operator), previous, current))
        records = []
        for key, previous, current in comparisons:
            # Equal Python answers are one answer (226.Q2): `78.75` and a
            # folded `Decimal('78.75')` compare equal under `==`. An identity
            # answer is a bool or None, the only answers it is compared with.
            wanted = Counter(value_key(e.expected) for e in previous)
            got = Counter(value_key(e.expected) for e in current)
            # Per input, preserve the established additions/reorders/dedup
            # controls. Comparing a global bag would swap answers for free.
            if wanted <= got or got <= wanted:
                continue
            lost = next(e for e in previous if value_key(e.expected) in wanted - got)
            arrived = next(e for e in current if value_key(e.expected) in got - wanted)
            if not (lost.indirect or arrived.indirect):
                continue
            # Native expectation-definition owns ordinary assertions whose
            # structure is unchanged. The additive pass contributes helper/loop
            # provenance and changed-assertion extraction; substituting an
            # existing local binding alone does not transfer that ownership.
            if not (lost.carrier or arrived.carrier) and lost.assertion_key == arrived.assertion_key:
                continue
            records.append((key[0], lost.text, lost.span, arrived.text, arrived.span,
                            key[1], key[2], lost.expected, arrived.expected))
        try:
            records.extend(callable_fixture_events(file.path, *raw[file.path], source))
            records.extend(trace_expectation_events(file.path, *raw[file.path], source))
            records.extend(tuple_fixture_events(file.path, *raw[file.path], source))
            records.extend(dictionary_helper_events(file.path, *raw[file.path], source))
        except _Unsupported:
            pass  # exhausted optional source authority is unknown
        file.expected_provenance_events = tuple(records)
