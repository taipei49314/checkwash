"""Read a bounded subset of Go's testing and Testify conventions statically."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from checkwash.frontends.go import integers
from checkwash.frontends.go.conditions import boolean_condition, orient_comparison
from checkwash.frontends.go.tokens import KEYWORDS, MAX_BYTES, ScanGap, Tokens, filename_requires_target, small_integer, string_value
from checkwash.frontends.model import ParsedFile, ParsedUnit
from checkwash.ir import strength
from checkwash.ir.model import Assertion, Marker, ParamTable, UnitSide


_FAIL = {"Error", "Errorf", "Fatal", "Fatalf", "Fail", "FailNow"}
_SKIP = {"Skip", "Skipf", "SkipNow"}
_RELATION = {"==": "eq_strict", "!=": "eq_strict", "<": "lt", "<=": "le", ">": "gt", ">=": "ge"}
_INCOMPLETE_END = frozenset(_RELATION) | {":=", "=", ",", ".", "&&", "||"}
_TESTIFY = {
    "Equal": "==", "NotEqual": "!=", "Less": "<", "LessOrEqual": "<=", "Greater": ">", "GreaterOrEqual": ">=",
    "Nil": "nil", "NotNil": "notnil", "True": "true", "False": "false", "NoError": "nil", "Error": "notnil",
}
_UNJUDGED = {"ElementsMatch", "JSONEq", "Regexp", "WithinDuration", "ErrorAs", "ErrorIs"}
_IMPORTS = {"testing", "github.com/stretchr/testify/assert", "github.com/stretchr/testify/require"}
_MAX_UNITS = 256
_MAX_ROWS = 256
_MAX_SUBTEST_DEPTH = 12
_LITERAL = re.compile(r'-?\d+(?:\.\d+)?|true|false|nil|"[^"\\]*"')

# Per unit and operand pair, count the semantics that produced the ordinary IR.
_Comparison = tuple[str, str, tuple[str, ...], str]
_Operands = tuple[str, str, tuple[str, ...]]


@dataclass
class _TypedComparison:
    assertion: Assertion
    semantics: str
    factories: tuple[str, ...]
    statement: int | None


@dataclass
class _ReturnBindings:
    """Simple, unshadowed package calls bound by local short declarations."""

    locals: set[str] = field(default_factory=set)
    factories: dict[str, str] = field(default_factory=dict)

    def statement(self, words: list[str]) -> None:
        name = words[0]
        if len(words) == 5 and words[1] == ":=" and words[3:] == ["(", ")"]:
            factory = words[2]
            self.factories.pop(name, None)
            if factory.isidentifier() and factory not in self.locals:
                self.factories[name] = factory
            self.locals.add(name)
        elif name in {"var", "const", "type"} or ":=" in words or "=" in words:
            # Unmodelled bindings may shadow a package function or the builtin nil.
            for word in words:
                if word.isidentifier():
                    self.locals.add(word)
                    self.factories.pop(word, None)


_TYPE_GAP = "Go and Testify comparison semantics depend on operand types"
_BOOL_GAP = "Go true or false binding in a boolean rewrite requires package context"
_BOOL_NAMES = {"true", "false"}


def _literal_type(source: str) -> str | None:
    if re.fullmatch(r'-?[0-9]+', source):
        return "int"
    if re.fullmatch(r'-?[0-9]+\.[0-9]+', source):
        return "float64"
    if source.startswith('"') and _LITERAL.fullmatch(source):
        return "string"
    return None


@dataclass
class GoFile(ParsedFile):
    integer_tests: dict[str, integers.IntegerTest] = field(default_factory=dict)
    integer_methods: dict[str, set[str]] = field(default_factory=dict)
    # Direct Greater units; True if a threshold needs more than the existing
    # small-integer comparison (or is dynamic and its type is unknown).
    greater_bounds: dict[str, bool] = field(default_factory=dict)
    unread_roots: frozenset[str] = frozenset()
    comparisons: Counter[_Comparison] = field(default_factory=Counter)
    typed_comparisons: dict[_Operands, list[_TypedComparison] | None] = field(default_factory=dict)
    bool_assertions: dict[tuple[str, str], list[tuple[Assertion, bytes]]] = field(default_factory=dict)
    other_bool_uses: frozenset[str] = frozenset()


def _go_identifier(word: str) -> bool:
    return (bool(word) and (word[0] == "_" or word[0].isalpha())
            and all(c == "_" or c.isalpha() or c.isdecimal() for c in word[1:]))


def _test_name(word: str) -> bool:
    # cmd/go tests the first rune after Test with unicode.IsLower (category Ll).
    # Go 1.27's src/unicode/tables.go (Unicode 17.0.0) moved U+0295 from Ll to
    # Lo. Python 3.11–3.13 still classify this letter using the earlier tables.
    return word.startswith("Test") and (
        len(word) == 4 or word[4] == "\u0295" or unicodedata.category(word[4]) != "Ll"
    )


@dataclass
class Reader:
    tokens: Tokens
    integer_tests: dict[str, integers.IntegerTest] = field(default_factory=dict)
    integer_methods: dict[str, set[str]] = field(default_factory=dict)
    greater_bounds: dict[str, bool] = field(default_factory=dict)
    imports: dict[str, str] = field(default_factory=dict)
    units: list[ParsedUnit] = field(default_factory=list)
    gaps: set[str] = field(default_factory=set)
    unread_roots: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)
    comparisons: Counter[_Comparison] = field(default_factory=Counter)
    typed_comparisons: dict[_Operands, list[_TypedComparison] | None] = field(default_factory=dict)
    bool_assertions: dict[tuple[str, str], list[tuple[Assertion, bytes]]] = field(default_factory=dict)

    @property
    def words(self) -> list[str]:
        return self.tokens.words

    def gap(self, root: str, reason: str) -> None:
        self.gaps.add(reason)
        self.unread_roots.add(root)

    def read(self) -> GoFile:
        words, tok = self.words, self.tokens
        statements = tok.parts(0, len(words), ";")
        header = next(statements, None)
        if (header != (0, 2) or words[0] != "package" or not words[1].isidentifier()
                or words[1] == "_" or words[1] in KEYWORDS):
            raise ScanGap("missing or unreadable Go package declaration")
        if tok.build_constrained:
            raise ScanGap("Go build constraints require a target")
        for start, end in statements:
            if words[start] == "import":
                rows = [(start + 1, end)]
                if words[start + 1:start + 2] == ["("]:
                    if tok.close[start + 1] != end - 1:
                        raise ScanGap("unreadable Go import declaration")
                    rows = tok.parts(start + 2, tok.close[start + 1], ";")
                for first, last in rows:
                    path = string_value(words[last - 1])
                    if last - first not in (1, 2) or path is None:
                        raise ScanGap("unreadable Go import declaration")
                    if path not in _IMPORTS:
                        continue
                    name = words[first] if last - first == 2 else path.rsplit("/", 1)[-1]
                    if name == ".":
                        raise ScanGap("dot-imported Go testing APIs")
                    elif name != "_":
                        if name in self.imports:
                            raise ScanGap("ambiguous Go import binding")
                        self.imports[name] = path
                continue
            if words[start] in {"const", "var", "type"}:
                if (end - start < 2
                        or (words[start + 1] != "(" and (end - start < 3 or not words[start + 1].isidentifier()))
                        or words[end - 1] in {"=", ",", "."}):
                    raise ScanGap("unreadable Go declaration")
                continue
            if words[start] != "func" or end - start < 4:
                raise ScanGap("unreadable Go top-level declaration")
            name = words[start + 1]
            if name != "(" and not _go_identifier(name):
                raise ScanGap("unreadable Go function declaration")
            if not _test_name(name):
                if (not any(words[i] == "(" for i in tok.top(start + 2, end))
                        or words[end - 1] in {"=", ",", "."}):
                    raise ScanGap("unreadable Go function declaration")
                if name.startswith(("Benchmark", "Fuzz", "Example")):
                    self.gaps.add("Go benchmark, fuzz or example outside the unit-test frontend")
                continue
            if words[start + 2] != "(":
                self.gap(name, "Go test signature outside the supported form")
                continue
            parameter = self.parameter(start + 2)
            body = tok.close[start + 2] + 1
            if parameter is None:
                self.gap(name, "Go test signature outside the supported form")
                continue
            if words[body:body + 1] != ["{"] or tok.close[body] != end - 1:
                self.gap(name, "Go test body outside the supported form")
                continue
            self.unit(name, name, parameter, start, body, 0)
        # If the same spelling also occurs outside these assertions, it could
        # be a declaration or binding in this very file. Do not fold it.
        uses = Counter(w for w in words if w in _BOOL_NAMES)
        for group in self.bool_assertions.values():
            uses.subtract(a.right_literal for a, _ in group if a.right_literal in _BOOL_NAMES)
        return GoFile(parse_ok=True, units=self.units, declares_tests=bool(self.units),
                      integer_tests=self.integer_tests, integer_methods=self.integer_methods, greater_bounds=self.greater_bounds,
                      frontend_gaps=tuple(sorted(self.gaps)), unread_roots=frozenset(self.unread_roots),
                      comparisons=self.comparisons, typed_comparisons=self.typed_comparisons,
                      bool_assertions=self.bool_assertions,
                      other_bool_uses=frozenset(name for name, count in uses.items() if count > 0))

    def parameter(self, opening: int) -> str | None:
        fields = self.words[opening + 1:self.tokens.close[opening]]
        if fields[-1:] == [","]:
            fields.pop()
        if len(fields) not in (4, 5) or fields[-4] != "*" or fields[-2:] != [".", "T"]:
            return None
        if self.imports.get(fields[-3]) != "testing":
            return None
        return fields[0] if len(fields) == 5 else ""

    def unit(self, name: str, root: str, receiver: str, start: int, body: int, depth: int,
             table: ParamTable | None = None) -> None:
        if len(self.units) >= _MAX_UNITS or depth > _MAX_SUBTEST_DEPTH:
            raise ScanGap("Go test unit or subtest depth limit reached")
        tok, words = self.tokens, self.words
        end = tok.close[body] + 1
        if name in self.names:
            self.gap(root, "duplicate Go test or subtest name")
            return
        self.names.add(name)
        span = tok.span(start, end)
        side = UnitSide(span=span, body_hash=hashlib.sha256(tok.source(body, end).encode()).hexdigest())
        if table is not None:
            side.param_rows = (table,)
            side.param_cases = len(table.rows)
        self.units.append(ParsedUnit(name, span, side))
        tables: dict[str, ParamTable] = {}
        scalar_types: dict[str, str] = {}
        # A subtest may close over locals that shadow package functions.
        bindings = _ReturnBindings({receiver}) if depth == 0 else None
        packages = {alias for alias, path in self.imports.items() if path.startswith("github.com/stretchr/testify/")}
        if receiver in packages:
            self.gap(root, "locally shadowed Go testing binding")
        prefix = hashlib.sha256()
        for statement, (first, last) in enumerate(tok.parts(body + 1, end - 1, ";")):
            # A rename of the assertion API must not hide a different value
            # assigned to the same local bool. Hash each prior statement once.
            preceding = prefix.digest()
            prefix.update(tok.source(first, last).encode())
            prefix.update(b"\0")
            head = words[first]
            if bindings is not None:
                bindings.statement(words[first:last])
            if words[last - 1] in _INCOMPLETE_END:
                raise ScanGap("incomplete Go statement")
            if head in {"return", "panic"}:
                break
            if head == "if":
                if not self.failure_guard(first, last, receiver, side):
                    self.gap(root, "Go conditional outside the supported failure guard")
                else:
                    self.record_comparison(name, side.assertions[-1], "native", scalar_types, preceding, bindings, statement)
                continue
            if head == "for":
                if not self.table_loop(first, last, receiver, name, root, depth, tables):
                    self.gap(root, "Go loop or subtest table outside the supported form")
                continue
            if words[first + 1:first + 2] == [":="]:
                literal_type = _literal_type(tok.source(first + 2, last))
                if literal_type:
                    scalar_types[head] = literal_type
                elif (condition := boolean_condition(tok, first + 2, last)) and condition[0] in {
                        "==", "!=", "<", "<=", ">", ">=", "nil", "notnil"}:
                    # A comparison result assigned with := defaults to Go bool.
                    scalar_types[head] = "bool"
                tables.pop(head, None)
                if words[first + 2:first + 6] == ["[", "]", "struct", "{"]:
                    declared = self.table(first + 5, last)
                    if declared is not None:
                        tables[head] = declared
                if head in packages or head == receiver:
                    self.gap(root, "locally shadowed Go testing binding")
                elif any(w in packages or w == receiver for w in words[first + 2:last]):
                    self.gap(root, "Go testing binding used outside a direct call")
                continue
            if words[first + 1:first + 2] == ["="] and head in tables:
                tables.pop(head)
            if (head in {"var", "const", "type"} or any(words[i] in {":=", "="} for i in tok.top(first, last))):
                if any(w in packages or w == receiver for w in words[first:last]):
                    self.gap(root, "locally shadowed Go testing binding")
            if head in {"switch", "select", "go", "defer", "{", "goto"}:
                self.gap(root, "Go control flow or deferred call outside the supported form")
            if first + 3 >= last or words[first + 1] != "." or words[first + 3] != "(" or tok.close[first + 3] != last - 1:
                if any(w in packages or w == receiver for w in words[first:last]):
                    self.gap(root, "Go testing binding used outside a direct call")
                continue
            method = words[first + 2]
            if head == receiver and method in _SKIP:
                side.markers.append(Marker("test.skip", tok.source(first, last), tok.span(first, last)))
                break
            if head == receiver and method == "Run":
                if not self.subtest(first, last, name, root, depth):
                    self.gap(root, "Go subtest name or callback outside the supported form")
            elif head in packages:
                count = len(side.assertions)
                self.testify(first, last, receiver, method, side, root, name)
                if len(side.assertions) > count:
                    # A computed Testify message argument can mutate an operand before the next check.
                    simple_args = all(b == a + 1 for a, b in tok.parts(first + 4, last - 1, ","))
                    self.record_comparison(name, side.assertions[-1], method.removesuffix("f"),
                                           scalar_types, preceding, bindings, statement if simple_args else None)
            elif (head == receiver and method not in {"Helper", "Log", "Logf", "Parallel", "Name"}
                  or head != receiver and receiver in words[first + 4:last - 1]):
                self.gap(root, "Go testing binding used outside a supported call")

        if depth == 0 and root not in self.unread_roots:
            numeric = integers.read_test(tok, body, end, side.assertions, receiver, packages)
            if numeric is not None:
                self.integer_tests[name] = numeric

    def record_comparison(self, unit: str, assertion: Assertion, method: str, scalar_types: dict[str, str],
                          preceding: bytes, bindings: _ReturnBindings | None, statement: int | None) -> None:
        actual, expected = assertion.left, assertion.operand_source
        if not actual:
            return
        if (scalar_types.get(actual) == "bool" and
                (assertion.form == "truthy" or assertion.form == "compare_eq" and expected in _BOOL_NAMES)):
            self.bool_assertions.setdefault((unit, actual), []).append((assertion, preceding))
        native = method in {"native", "True", "False"}
        if assertion.form == "non_null" or assertion.form == "compare_eq" and expected == "nil":
            family, operands = "nil", (actual,)
            if method in {"Nil", "NotNil"}:
                semantics = "reflect-nil"
            elif native:
                semantics = "native-nil"
            else:
                semantics = "interface-nil"
        elif assertion.form in {"compare_eq", "compare_ord"} and expected:
            family, operands = assertion.form, tuple(sorted((actual, expected)))
            left_type = scalar_types.get(actual) or _literal_type(actual)
            right_type = scalar_types.get(expected) or _literal_type(expected)
            if left_type and left_type == right_type:
                semantics = "matching-scalars"
            else:
                semantics = "native" if native else "testify"
        else:
            return
        self.comparisons[unit, family, operands, semantics] += 1
        if family not in {"nil", "compare_eq"}:
            return
        key = (unit, family, operands)
        if (bindings is None or "nil" in bindings.locals
                or not all(operand in bindings.factories for operand in operands)):
            self.typed_comparisons[key] = None
            return
        facts = self.typed_comparisons.setdefault(key, [])
        if facts is not None:
            factories = tuple(bindings.factories[operand] for operand in operands)
            facts.append(_TypedComparison(assertion, semantics, factories, statement))

    def assertion(self, side: UnitSide, start: int, end: int, relation: str, actual: str, expected: str,
                  *, negated: bool = False) -> None:
        tok = self.tokens
        form, level, predicate, positive = "unknown", None, None, True
        if relation in ("==", "!="):
            form, level, predicate, positive = "compare_eq", strength.EXACT_VALUE, "eq_strict", relation == "=="
        elif relation in _RELATION:
            form, level, predicate = "compare_ord", strength.BOUND, _RELATION[relation]
        elif relation in ("nil", "notnil"):
            form, level, predicate, positive = "non_null", strength.NON_NULL, "is_null", relation == "nil"
        elif relation in ("true", "false"):
            form, level, predicate, positive = "truthy", strength.TRUTHY, "truthy", relation == "true"
        literal = expected if _LITERAL.fullmatch(expected) else None
        trivial = bool(_LITERAL.fullmatch(actual) and (not expected or literal is not None))
        side.assertions.append(Assertion(f"a{len(side.assertions)}", form, level, tok.source(start, end),
                                         tok.span(start, end), left=actual, right_literal=literal,
                                         operand_source=expected or None, predicate=predicate,
                                         positive=positive != negated, trivial=trivial))

    def failure_guard(self, first: int, last: int, receiver: str, side: UnitSide) -> bool:
        tok, words = self.tokens, self.words
        body = next((i for i in tok.top(first + 1, last) if words[i] == "{"), None)
        if body is None or tok.close[body] != last - 1:
            return False
        statements = list(tok.parts(body + 1, last - 1, ";"))
        if len(statements) != 1:
            return False
        a, b = statements[0]
        if b - a < 5 or words[a:a + 2] != [receiver, "."] or words[a + 2] not in _FAIL:
            return False
        if words[a + 3] != "(" or tok.close[a + 3] != b - 1:
            return False
        condition = boolean_condition(tok, first + 1, body, negated=True)
        if condition is None:
            return False
        relation, actual, expected, negated = condition
        self.assertion(side, first, body, relation, actual, expected, negated=negated)
        return True

    def testify(self, first: int, last: int, receiver: str, method: str, side: UnitSide, root: str, unit: str) -> None:
        tok = self.tokens
        args = list(tok.parts(first + 4, last - 1, ","))
        if not args or self.words[slice(*args[0])] != [receiver]:
            self.gap(root, "Testify receiver outside the supported form")
            return
        base = method.removesuffix("f")
        if base in integers.METHOD_GAPS:
            self.integer_methods.setdefault(unit, set()).add(base)
            self.gaps.add(integers.METHOD_GAPS[base])
            self.assertion(side, first, last, "unknown", "", "")
            return
        relation = _TESTIFY.get(base)
        if relation is None:
            self.gaps.add("Testify method outside the strength inventory")
            if base in _UNJUDGED:
                self.assertion(side, first, last, "unknown", "", "")
            else:
                self.unread_roots.add(root)
            return
        binary = relation in _RELATION
        if len(args) < (3 if binary else 2) + int(method.endswith("f")):
            self.gap(root, "Testify argument list outside the supported form")
            return
        # Equality APIs spell (expected, actual); ordering APIs spell (left, right).
        operand = 2 if relation in ("==", "!=") else 1
        actual = tok.source(*args[operand])
        expected = tok.source(*args[3 - operand]) if binary else ""
        negated = False
        if relation in ("true", "false"):
            start, end = args[operand]
            condition = boolean_condition(tok, start, end, negated=relation == "false")
            if condition is not None:
                relation, actual, expected, negated = condition
            elif any(word in _RELATION or word in {"!", "&&", "||"} for word in self.words[start:end]):
                self.gaps.add("Testify boolean expression outside the supported comparison")
                self.assertion(side, first, last, "unknown", "", "")
                return
        elif relation in ("<", "<=", ">", ">="):
            relation, actual, expected = orient_comparison(relation, actual, expected)
            if base == "Greater" and relation == ">":
                start, end = args[2]
                string_literal = end == start + 1 and expected.startswith(('"', "`"))
                needs_type = small_integer(expected) is None and not string_literal
                self.greater_bounds[unit] = self.greater_bounds.get(unit, False) or needs_type
        self.assertion(side, first, last, relation, actual, expected, negated=negated)

    def subtest(self, start: int, end: int, name: str, root: str, depth: int,
                table: ParamTable | None = None, binding: str = "", table_name: str = "") -> bool:
        tok, words = self.tokens, self.words
        args = list(tok.parts(start + 4, end - 1, ","))
        if len(args) != 2:
            return False
        title = words[slice(*args[0])]
        if table is not None:
            if len(title) != 3 or title[:2] != [binding, "."] or title[2] not in table.names:
                return False
            column = table.names.index(title[2])
            if any(string_value(row[column]) is None for row in table.rows):
                return False
            label = "<" + table_name + ">"
        else:
            label = string_value(title[0]) if len(title) == 1 else None
            if not label or not label.isascii() or "/" in label:
                return False
            # testing rewrites ASCII whitespace to underscores in subtest names.
            label = re.sub(r"[ \t\n\r\v\f]", "_", label)
            if not label.isprintable():
                return False
        f, until = args[1]
        if words[f:f + 2] != ["func", "("]:
            return False
        receiver = self.parameter(f + 1)
        body = tok.close[f + 1] + 1
        if receiver is None or words[body:body + 1] != ["{"] or tok.close[body] != until - 1:
            return False
        self.unit(f"{name}/{label}", root, receiver, f, body, depth + 1, table)
        return True

    def table(self, fields: int, end: int) -> ParamTable | None:
        tok, words = self.tokens, self.words
        body = tok.close[fields] + 1
        if words[body:body + 1] != ["{"] or tok.close[body] != end - 1:
            return None
        names = []
        for a, b in tok.parts(fields + 1, body - 1, ";"):
            if b - a < 2 or not words[b - 1].isidentifier():
                return None
            for first, last in tok.parts(a, b - 1, ","):
                if last != first + 1 or not words[first].isidentifier():
                    return None
                names.append(words[first])
        if not names or len(set(names)) != len(names):
            return None
        rows = []
        for a, b in tok.parts(body + 1, end - 1, ","):
            if len(rows) >= _MAX_ROWS:
                raise ScanGap("Go literal table row limit reached")
            if words[a] != "{" or tok.close[a] != b - 1:
                return None
            cells = list(tok.parts(a + 1, b - 1, ","))
            keyed = bool(cells and words[cells[0][0] + 1] == ":")
            values = {}
            for i, (first, last) in enumerate(cells):
                if keyed:
                    if last - first < 3 or words[first + 1] != ":" or words[first] not in names:
                        return None
                    key, first = words[first], first + 2
                elif i < len(names):
                    key = names[i]
                else:
                    return None
                cell = tok.source(first, last)
                string_cell = last == first + 1 and string_value(words[first]) is not None
                if key in values or not (string_cell or re.fullmatch(r'-?\d+(?:\.\d+)?|true|false|nil', cell)):
                    return None
                values[key] = cell
            if len(values) != len(names):
                return None
            rows.append(tuple(values[n] for n in names))
        return ParamTable(tuple(names), tuple(rows), (False,) * len(rows))

    def table_loop(self, first: int, last: int, receiver: str, name: str, root: str, depth: int,
                   tables: dict[str, ParamTable]) -> bool:
        words, tok = self.words, self.tokens
        if (last - first < 10 or words[first:first + 3] != ["for", "_", ","]
                or words[first + 4:first + 6] != [":=", "range"] or words[first + 7] != "{"):
            return False
        binding, table_name, body = words[first + 3], words[first + 6], first + 7
        if binding == receiver or binding in self.imports or table_name not in tables or tok.close[body] != last - 1:
            return False
        statements = list(tok.parts(body + 1, last - 1, ";"))
        if len(statements) != 1:
            return False
        a, b = statements[0]
        return (words[a:a + 4] == [receiver, ".", "Run", "("] and tok.close[a + 3] == b - 1
                and self.subtest(a, b, name, root, depth, tables[table_name], binding, table_name))


def parse_go(data: bytes, path: str = "") -> GoFile:
    try:
        if len(data) > MAX_BYTES:
            raise ScanGap("Go source byte limit reached")
        if filename_requires_target(path):
            raise ScanGap("Go filename build constraints require a target")
        text = data.decode("utf-8-sig").replace("\r\n", "\n")
        if "\x00" in text or "\ufeff" in text:
            raise ScanGap("invalid Go source character")
        return Reader(Tokens(text)).read()
    except UnicodeDecodeError:
        return GoFile(parse_ok=False, frontend_gaps=("Go source is not UTF-8",))
    except ScanGap as exc:
        return GoFile(parse_ok=False, frontend_gaps=(str(exc),))


def _replace_assertions(parsed: GoFile, by_span: dict[tuple[int, int], Assertion]) -> GoFile:
    if not by_span:
        return parsed
    units = []
    for unit in parsed.units:
        assertions = unit.side.assertions
        if any(a.span in by_span for a in assertions):
            assertions = [by_span.get(a.span, a) for a in assertions]
            unit = replace(unit, side=replace(unit.side, assertions=assertions))
        units.append(unit)
    return replace(parsed, units=units)


def _boolean_rewrites(before: GoFile, after: GoFile) -> tuple[GoFile, GoFile]:
    old_by_span: dict[tuple[int, int], Assertion] = {}
    new_by_span: dict[tuple[int, int], Assertion] = {}
    gap = False
    for key in before.bool_assertions.keys() & after.bool_assertions.keys():
        old, new = before.bool_assertions[key], after.bool_assertions[key]
        if len(old) != 1 or len(new) != 1:
            continue
        (a, old_prefix), (b, new_prefix) = old[0], new[0]
        if a.form == b.form:
            continue
        direct, comparison, by_span = a, b, new_by_span
        if comparison.form == "truthy":
            direct, comparison, by_span = b, a, old_by_span
        keyword = comparison.right_literal
        gap = True
        if old_prefix != new_prefix or keyword in before.other_bool_uses or keyword in after.other_bool_uses:
            continue
        positive = comparison.positive == (keyword == "true")
        if direct.positive == positive:
            by_span[comparison.span] = replace(comparison, form="truthy", strength=strength.TRUTHY,
                                               predicate="truthy", positive=positive, operand_source=None,
                                               right_literal=None, right_value=None)
    if not gap:
        return before, after

    def fold(parsed: GoFile, by_span: dict[tuple[int, int], Assertion]) -> GoFile:
        return replace(_replace_assertions(parsed, by_span), frontend_gaps=tuple(sorted({*parsed.frontend_gaps, _BOOL_GAP})))

    return fold(before, old_by_span), fold(after, new_by_span)


def _consecutive(facts: list[_TypedComparison]) -> bool:
    start = facts[0].statement
    return start is not None and all(fact.statement == start + i for i, fact in enumerate(facts))


def _typed_rewrites(before: GoFile, after: GoFile, changes: set[_Operands],
                    return_types: Callable[[], dict[str, str]] | None) -> tuple[GoFile, GoFile]:
    old_assertions, new_assertions = {}, {}
    signatures = None
    unresolved = False
    for key in sorted(changes):
        old, new = before.typed_comparisons.get(key), after.typed_comparisons.get(key)
        if not old or not new or return_types is None:
            unresolved = True
            continue
        facts = old + new
        factories = old[0].factories
        repeated = len(old) > 1 or len(new) > 1
        positive = old[0].assertion.positive
        if (any(fact.factories != factories for fact in facts)
                or repeated and (not _consecutive(old) or not _consecutive(new)
                                 or any(fact.assertion.positive != positive for fact in facts))):
            unresolved = True
            continue
        if signatures is None:
            signatures = return_types()
        types = tuple(signatures.get(name) for name in factories)
        _, family, operands = key
        if (family == "nil" and types == ("error",)
                and all(fact.assertion.form == "non_null" for fact in facts)):
            predicates = {"native-nil": "go_nil_interface", "interface-nil": "go_nil_interface",
                          "reflect-nil": "go_nil_value"}
            strict = "go_nil_interface" if positive else "go_nil_value"
        elif (family == "compare_eq" and len(set(operands)) == 2 and types[0] and types[0].startswith("*")
              and types[0] == types[1] and {fact.semantics for fact in facts} == {"native", "testify"}):
            predicates = {"native": "go_pointer_identity", "testify": "go_pointee_equal"}
            strict = "go_pointer_identity" if positive else "go_pointee_equal"
        else:
            unresolved = True
            continue
        # Consecutive checks on the same values enforce their intersection.
        # If the strict predicate survives, changing redundant copies does
        # not widen that intersection. Count/removal evidence stays intact.
        if repeated and (any(predicates[f.semantics] == strict for f in old)
                         == any(predicates[f.semantics] == strict for f in new)):
            continue
        for group, by_span in ((old, old_assertions), (new, new_assertions)):
            for fact in group:
                a = fact.assertion
                if family == "compare_eq":
                    # Both comparisons are symmetric. Use the same subject even
                    # when the rewritten API spells the operands in reverse order.
                    a = replace(a, left=operands[0], operand_source=operands[1])
                by_span[a.span] = replace(a, predicate=predicates[fact.semantics])

    before = _replace_assertions(before, old_assertions)
    after = _replace_assertions(after, new_assertions)
    if unresolved:
        before = replace(before, frontend_gaps=tuple(sorted({*before.frontend_gaps, _TYPE_GAP})))
        after = replace(after, frontend_gaps=tuple(sorted({*after.frontend_gaps, _TYPE_GAP})))
    return before, after


def comparable_sides(before: GoFile | None, after: GoFile | None, *,
                     return_types: Callable[[], dict[str, str]] | None = None) -> tuple[GoFile | None, GoFile | None]:
    """Unknown syntax on a side is not evidence that the other side's tests disappeared."""
    sides = [parsed for parsed in (before, after) if parsed is not None]
    ok = all(parsed.parse_ok for parsed in sides)
    unread = {name for parsed in sides for name in parsed.unread_roots}
    greater = {name for parsed in sides for name, needs_type in parsed.greater_bounds.items() if needs_type}
    resolved: set[str] = set()
    if ok and before is not None and after is not None:
        before, after = _boolean_rewrites(before, after)
        removed = {key[:3] for key in before.comparisons - after.comparisons}
        added = {key[:3] for key in after.comparisons - before.comparisons}
        if changes := removed & added:
            before, after = _typed_rewrites(before, after, changes, return_types)
        # Keep rewrites between different comparison APIs on their existing
        # predicate path. This proof only compares two direct Greater groups.
        greater &= before.greater_bounds.keys() & after.greater_bounds.keys()
        numeric = before.integer_methods.keys() | after.integer_methods.keys() | greater
        if numeric and return_types is not None:
            signatures = None
            old_by_span, new_by_span = {}, {}
            for name in sorted(numeric - unread):
                old, new = before.integer_tests.get(name), after.integer_tests.get(name)
                if old is None or new is None:
                    continue
                if signatures is None:
                    signatures = return_types()
                proof = integers.compare(old, new, signatures.get(old.factory))
                if proof is not None:
                    resolved.add(name)
                    a, b = proof
                    old_by_span.update((fact.span, fact) for fact in a)
                    new_by_span.update((fact.span, fact) for fact in b)
            before = _replace_assertions(before, old_by_span)
            after = _replace_assertions(after, new_by_span)
    for parsed in sides:
        # Without type evidence, preserve the former unread-root behavior
        # for Positive/NotZero. InDelta still records an unranked assertion.
        unread.update(unit.partition("/")[0] for unit, methods in parsed.integer_methods.items()
                      if unit not in resolved and methods & {"Positive", "NotZero"})
    if ok and not unread and not resolved and not greater:
        return before, after

    def keep(parsed: GoFile | None) -> GoFile | None:
        if parsed is None:
            return None
        units = [u for u in parsed.units if ok and u.qualname.partition("/")[0] not in unread]
        pending = {integers.METHOD_GAPS[method] for unit, methods in parsed.integer_methods.items()
                   if unit not in resolved for method in methods}
        gaps = tuple(gap for gap in parsed.frontend_gaps if gap not in integers.METHOD_GAPS.values() or gap in pending)
        if greater - resolved:
            gaps = tuple(sorted({*gaps, integers.GREATER_GAP}))
        return replace(parsed, units=units, frontend_gaps=gaps)

    return keep(before), keep(after)
