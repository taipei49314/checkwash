"""Prove integer sign and numeric absolute-tolerance changes for a bounded Go test."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from checkwash.frontends.go import binary64
from checkwash.frontends.go.tokens import Tokens, small_integer
from checkwash.ir import strength
from checkwash.ir.model import Assertion


_SIGN_GAP = "Go integer assertion requires a supported operand type and comparable checks"
GREATER_GAP = "Go Greater requires a float64 operand and comparable lower bounds"
METHOD_GAPS = {
    "Positive": _SIGN_GAP, "NotZero": _SIGN_GAP,
    "InDelta": "Go InDelta requires a supported numeric operand type and comparable tolerances",
}
METHODS = frozenset(METHOD_GAPS)
SIGNED = {"int": 32, "int8": 8, "int16": 16, "int32": 32, "int64": 64, "rune": 32}
UNSIGNED = {"uint": 32, "uint8": 8, "uint16": 16, "uint32": 32, "uint64": 64, "byte": 8}
WIDTHS = {**SIGNED, **UNSIGNED}
# A leading zero implies octal only for an integer literal, never for a float.
_DECIMAL = re.compile(r"0|[1-9][0-9]*|" + binary64.DECIMAL_FLOAT)


def _radius(source: str) -> int | None:
    """Floor of a small nonnegative Go literal after conversion to binary64."""
    if len(source) > 64 or not _DECIMAL.fullmatch(source):
        return None
    try:
        value = Decimal(source)
    except InvalidOperation:
        return None
    if value > 2**24:
        return None
    if value < Decimal("0.5"):
        return 0
    lower = int(value)
    # The input just below the next integer rounds up if it is at most
    # half a binary64 step away. In this range the integer wins every tie.
    half_step = Fraction(1, 1 << (54 - lower.bit_length()))
    return lower + int(lower + 1 - Fraction(value) <= half_step)


@dataclass(frozen=True)
class _Check:
    assertion: Assertion
    kind: str
    center: int = 0
    radius: int = 0
    epsilon: str = ""
    lower_bound: int = 0


@dataclass
class IntegerTest:
    local: str
    factory: str
    checks: list[_Check]


def _sign(assertion: Assertion, local: str) -> str | None:
    if assertion.left != local or small_integer(assertion.operand_source) != 0:
        return None
    return {
        ("gt", True): "positive", ("le", False): "positive",
        ("eq_strict", False): "nonzero",
        ("ge", True): "nonnegative", ("lt", False): "nonnegative",
    }.get((assertion.predicate, assertion.positive))


def _read_check(tok: Tokens, start: int, end: int, a: Assertion,
                local: str, receiver: str, packages: set[str]) -> _Check | None:
    words = tok.words
    if words[start] == "if":
        # The parser already read this failure guard. Its message is
        # evaluated upon failure, so admit only a plain literal message.
        body = next((i for i in tok.top(start, end) if words[i] == "{"), None)
        if body is None:
            return None
        statement = next(tok.parts(body + 1, tok.close[body], ";"), None)
        if statement is None or (close := tok.close.get(statement[0] + 3)) is None:
            return None
        args = tok.parts(statement[0] + 4, close, ",")
        if all(b == i + 1 and words[i].startswith(('"', "`")) for i, b in args):
            kind = _sign(a, local)
            return _Check(a, kind) if kind else None
        return None
    if words[start] not in packages or words[start + 1:start + 2] != ["."]:
        return None
    method = words[start + 2].removesuffix("f")
    parts = [tok.source(i, j) for i, j in tok.parts(start + 4, end - 1, ",")]
    n = 4 if method == "InDelta" else 2 if method in METHODS else 3
    if (len(parts) < n + int(words[start + 2].endswith("f")) or parts[0] != receiver or
            not all(re.fullmatch(r'"(?:[^"\\]|\\.)*"|`[^`]*`', arg, re.DOTALL) for arg in parts[n:])):
        return None
    if method in {"Positive", "NotZero"} and parts[1] == local:
        return _Check(a, "positive" if method == "Positive" else "nonzero")
    if method == "InDelta":
        expected, actual, epsilon = parts[1:4]
        if expected == local:
            actual, expected = expected, actual
        center, radius = small_integer(expected), _radius(epsilon)
        if actual == local and center is not None and radius is not None:
            return _Check(a, "delta", center, radius, epsilon)
    if method == "Greater" and parts[1] == local:
        bound = binary64.lower_bound(parts[2])
        if bound is not None:
            return _Check(a, "float-greater", lower_bound=bound)
    # Testify ordering requires the two operands to have the same dynamic
    # type. A bare zero passed as interface{} has type int.
    if method in {"Greater", "Less", "GreaterOrEqual", "LessOrEqual", "NotEqual"}:
        kind = _sign(a, local)
        if kind:
            return _Check(a, "int-" + kind)
    return None


def read_test(tok: Tokens, body: int, end: int, assertions: list[Assertion],
              receiver: str, packages: set[str]) -> IntegerTest | None:
    """One direct initialization followed solely by comparisons on its value."""
    rows = tok.parts(body + 1, end - 1, ";")
    first, last = next(rows, (0, 0))
    words = tok.words[first:last]
    if (not assertions or len(words) != 5 or words[1] != ":=" or words[3:] != ["(", ")"]
            or not words[2].isidentifier() or words[2] == receiver):
        return None
    checks = []
    remaining = list(rows)
    if len(remaining) != len(assertions):
        return None
    for row, a in zip(remaining, assertions, strict=True):
        if tok.spans[row[0]][0] != a.span[0]:
            return None
        check = _read_check(tok, *row, a, words[0], receiver, packages)
        if check is None:
            return None
        checks.append(check)
    return IntegerTest(words[0], words[2], checks)


def _unmatched(left: list[_Check], right: list[_Check]) -> list[_Check]:
    """Pair identical comparisons as a multiset, including repeated copies."""
    available = Counter(c.assertion.text for c in right)
    missing = []
    for check in left:
        text = check.assertion.text
        if available[text]:
            available[text] -= 1
        else:
            missing.append(check)
    return missing


def _interval(test: IntegerTest, typ: str) -> tuple[int, int] | None:
    if typ == "float64":
        return binary64.accepted_interval(test.checks[0].center, [Decimal(check.epsilon) for check in test.checks])
    # int and uint are at least 32 bits. The small center and radius keep
    # all relevant values within that range and exact as binary64 values.
    bits = WIDTHS[typ]
    low = 0 if typ in UNSIGNED else -(1 << (bits - 1))
    high = (1 << (bits if typ in UNSIGNED else bits - 1)) - 1
    for check in test.checks:
        low = max(low, check.center - check.radius)
        high = min(high, check.center + check.radius)
    return low, high


def compare(old: IntegerTest, new: IntegerTest, typ: str | None):
    """Supply pair-specific evidence only when the whole test can be compared."""
    if (old.local, old.factory) != (new.local, new.factory) or (typ not in WIDTHS and typ != "float64"):
        return None
    all_checks = old.checks + new.checks
    if any(c.kind.startswith("int-") for c in all_checks) and typ != "int":
        return None
    left = _unmatched(old.checks, new.checks)
    right = _unmatched(new.checks, old.checks)
    has_float_bound = any(c.kind == "float-greater" for c in all_checks)
    if not left and not right and typ != "float64" and not has_float_bound:
        return (), ()
    if len(left) != len(right) or len(left) > 1:
        return None
    if has_float_bound:
        if typ != "float64" or not all(c.kind == "float-greater" for c in all_checks):
            return None
        # At the maximum lower bound the strict test fails. Lowering that
        # maximum admits the old bound itself, even for adjacent floats.
        if left and max(c.lower_bound for c in new.checks) < max(c.lower_bound for c in old.checks):
            widened = replace(right[0].assertion, go_lower_bound_widened_from=left[0].assertion.operand_source)
            return (), (widened,)
        return (), ()
    if typ == "float64" or any(c.kind == "delta" for c in all_checks):
        if not all(c.kind == "delta" and c.center == old.checks[0].center for c in all_checks):
            return None
        before, after = _interval(old, typ), _interval(new, typ)
        if before is None or after is None:
            return None
        if not left:
            return (), ()
        # A larger written epsilon need not admit another representable input.
        old_low, old_high = before
        new_low, new_high = after
        wider = new_low <= new_high and (old_low > old_high or new_low < old_low or new_high > old_high)

        def approximate(check):
            return replace(check.assertion, left=old.local, form="approx", strength=strength.APPROX,
                           right_literal=str(check.center), operand_source=str(check.center),
                           epsilon=check.epsilon if wider else None, epsilon_kind="delta" if wider else None)
        return (approximate(left[0]),), (approximate(right[0]),)

    # The modeled sign checks all accept positive values. Zero is refused
    # by both Positive and NotZero. A surviving nonnegative guard or
    # Positive call prevents a negative witness for this edit.
    b, a = left[0], right[0]
    if "nonnegative" in {b.kind.removeprefix("int-"), a.kind.removeprefix("int-")}:
        return None

    def sign(test, check):
        positive_only = typ in UNSIGNED or any(c.kind.removeprefix("int-") != "nonzero" for c in test.checks)
        return replace(check.assertion, left=test.local, form="compare_ord" if positive_only else "truthy",
                       strength=strength.BOUND if positive_only else strength.TRUTHY, positive=True,
                       predicate="go_int_positive" if positive_only else "go_int_nonzero",
                       right_literal=None, operand_source=None)
    return (sign(old, b),), (sign(new, a),)
