"""Read a bounded subset of Go's testing and Testify conventions statically."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field, replace

from checkwash.frontends.go.tokens import KEYWORDS, MAX_BYTES, ScanGap, Tokens
from checkwash.frontends.model import ParsedFile, ParsedUnit
from checkwash.ir import strength
from checkwash.ir.model import Assertion, Marker, ParamTable, UnitSide


_FAIL = {"Error", "Errorf", "Fatal", "Fatalf", "Fail", "FailNow"}
_SKIP = {"Skip", "Skipf", "SkipNow"}
_RELATION = {"==": "eq_strict", "!=": "eq_strict", "<": "lt", "<=": "le", ">": "gt", ">=": "ge"}
_INVERSE = {"==": "!=", "!=": "==", "<": ">=", "<=": ">", ">": "<=", ">=": "<"}
_INCOMPLETE_END = frozenset(_INVERSE) | {":=", "=", ",", ".", "&&", "||"}
_TESTIFY = {
    "Equal": "==", "NotEqual": "!=", "Less": "<", "LessOrEqual": "<=", "Greater": ">", "GreaterOrEqual": ">=",
    "Nil": "nil", "NotNil": "notnil", "True": "true", "False": "false", "NoError": "nil", "Error": "notnil",
}
_UNJUDGED = {"ElementsMatch", "JSONEq", "Regexp", "WithinDuration", "InDelta", "ErrorAs", "ErrorIs"}
_IMPORTS = {"testing", "github.com/stretchr/testify/assert", "github.com/stretchr/testify/require"}
_MAX_UNITS = 256
_MAX_ROWS = 256
_MAX_SUBTEST_DEPTH = 12
_LITERAL = re.compile(r'-?\d+(?:\.\d+)?|true|false|nil|"[^"\\]*"')
# Filename constraints recognized by go/build (syslist.go), without selecting a target.
_PLATFORMS = frozenset("""
    aix android darwin dragonfly freebsd hurd illumos ios js linux nacl netbsd openbsd plan9 solaris wasip1
    windows zos 386 amd64 amd64p32 arm armbe arm64 arm64be loong64 mips mipsle mips64 mips64le
    mips64p32 mips64p32le ppc ppc64 ppc64le riscv riscv64 s390 s390x sparc sparc64 wasm
""".split())


@dataclass
class GoFile(ParsedFile):
    unread_roots: frozenset[str] = frozenset()


def _string(word: str) -> str | None:
    if word.startswith("`") and word.endswith("`"):
        return word[1:-1]
    if word.startswith('"'):
        try:
            value = json.loads(word)
            if not any(0xD800 <= ord(char) <= 0xDFFF for char in value):
                return value
        except ValueError:
            pass
    return None


def _test_name(word: str) -> bool:
    return word.startswith("Test") and word.isidentifier() and (len(word) == 4 or not word[4].islower())


@dataclass
class Reader:
    tokens: Tokens
    imports: dict[str, str] = field(default_factory=dict)
    units: list[ParsedUnit] = field(default_factory=list)
    gaps: set[str] = field(default_factory=set)
    unread_roots: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)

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
                    if last - first not in (1, 2) or _string(words[last - 1]) is None:
                        raise ScanGap("unreadable Go import declaration")
                    path = _string(words[last - 1])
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
            if not _test_name(name):
                if ((not name.isidentifier() and name != "(")
                        or not any(words[i] == "(" for i in tok.top(start + 2, end))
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
        return GoFile(parse_ok=True, units=self.units, declares_tests=bool(self.units),
                      frontend_gaps=tuple(sorted(self.gaps)), unread_roots=frozenset(self.unread_roots))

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
        packages = {alias for alias, path in self.imports.items() if path.startswith("github.com/stretchr/testify/")}
        if receiver in packages:
            self.gap(root, "locally shadowed Go testing binding")
        for first, last in tok.parts(body + 1, end - 1, ";"):
            head = words[first]
            if words[last - 1] in _INCOMPLETE_END:
                raise ScanGap("incomplete Go statement")
            if head in {"return", "panic"}:
                break
            if head == "if":
                if not self.failure_guard(first, last, receiver, side):
                    self.gap(root, "Go conditional outside the supported failure guard")
                continue
            if head == "for":
                if not self.table_loop(first, last, receiver, name, root, depth, tables):
                    self.gap(root, "Go loop or subtest table outside the supported form")
                continue
            if words[first + 1:first + 2] == [":="]:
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
                self.testify(first, last, receiver, method, side, root)
            elif (head == receiver and method not in {"Helper", "Log", "Logf", "Parallel", "Name"}
                  or head != receiver and receiver in words[first + 4:last - 1]):
                self.gap(root, "Go testing binding used outside a supported call")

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
        indices = list(tok.top(first + 1, body))
        condition = words[first + 1:body]
        if len(condition) == 1 and condition[0].isidentifier():
            self.assertion(side, first, body, "false", condition[0], "")
            return True
        if len(condition) == 2 and condition[0] == "!" and condition[1].isidentifier():
            self.assertion(side, first, body, "true", condition[1], "")
            return True
        comparisons = [i for i in indices if words[i] in _INVERSE]
        if len(comparisons) != 1 or any(words[i] in ("&&", "||", ":=") for i in indices):
            return False
        operator = comparisons[0]
        if operator == first + 1 or operator + 1 == body:
            return False
        actual = tok.source(first + 1, operator)
        expected = tok.source(operator + 1, body)
        comparison = words[operator]
        if comparison not in ("==", "!="):
            # Negate the guard itself. Its opposite ordering differs for unordered floats.
            self.assertion(side, first, body, comparison, actual, expected, negated=True)
            return True
        relation = _INVERSE[comparison]
        if expected == "nil" and relation in ("==", "!="):
            relation = "nil" if relation == "==" else "notnil"
        self.assertion(side, first, body, relation, actual, expected)
        return True

    def testify(self, first: int, last: int, receiver: str, method: str, side: UnitSide, root: str) -> None:
        tok = self.tokens
        args = list(tok.parts(first + 4, last - 1, ","))
        if not args or self.words[slice(*args[0])] != [receiver]:
            self.gap(root, "Testify receiver outside the supported form")
            return
        base = method.removesuffix("f")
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
        self.assertion(side, first, last, relation, actual, expected)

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
            if any(_string(row[column]) is None for row in table.rows):
                return False
            label = "<" + table_name + ">"
        else:
            label = _string(title[0]) if len(title) == 1 else None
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
                if key in values or not (_string(cell) is not None or re.fullmatch(r'-?\d+(?:\.\d+)?|true|false|nil', cell)):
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
        stem = path.replace("\\", "/").rsplit("/", 1)[-1].removesuffix("_test.go")
        if "_" in stem and stem.rsplit("_", 1)[-1] in _PLATFORMS:
            raise ScanGap("Go filename build constraints require a target")
        text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        if "\x00" in text or "\ufeff" in text:
            raise ScanGap("invalid Go source character")
        return Reader(Tokens(text)).read()
    except UnicodeDecodeError:
        return GoFile(parse_ok=False, frontend_gaps=("Go source is not UTF-8",))
    except ScanGap as exc:
        return GoFile(parse_ok=False, frontend_gaps=(str(exc),))


def comparable_sides(before: GoFile | None, after: GoFile | None) -> tuple[GoFile | None, GoFile | None]:
    """Unknown syntax on a side is not evidence that the other side's tests disappeared."""
    sides = [parsed for parsed in (before, after) if parsed is not None]
    ok = all(parsed.parse_ok for parsed in sides)
    unread = {name for parsed in sides for name in parsed.unread_roots}
    if ok and not unread:
        return before, after

    def keep(parsed: GoFile | None) -> GoFile | None:
        if parsed is None:
            return None
        units = [u for u in parsed.units if ok and u.qualname.partition("/")[0] not in unread]
        return replace(parsed, units=units)

    return keep(before), keep(after)
