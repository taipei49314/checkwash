"""Read one native Go boolean or comparison inside a direct test assertion."""

from __future__ import annotations

import re

from checkwash.frontends.go.tokens import KEYWORDS, Tokens, small_integer


_SWAP = {"==": "==", "!=": "!=", "<": ">", ">": "<", "<=": ">=", ">=": "<="}
_SCALAR = re.compile(r'-?\d+(?:\.\d+)?|true|false|nil|"[^"\\]*"')


def orient_comparison(relation: str, left: str, right: str) -> tuple[str, str, str]:
    left_literal = _SCALAR.fullmatch(left) or small_integer(left) is not None
    right_literal = _SCALAR.fullmatch(right) or small_integer(right) is not None
    if left_literal and not right_literal:
        return _SWAP[relation], right, left
    return relation, left, right


def boolean_condition(tokens: Tokens, start: int, end: int, *,
                      negated: bool = False) -> tuple[str, str, str, bool] | None:
    """Return the asserted relation, subject, operand and remaining negation.

    Negating an ordered comparison includes unordered floats. Retain that
    negation separately instead of substituting the opposite ordering.
    """
    words = tokens.words
    while start < end:
        if words[start] == "(" and tokens.close[start] == end - 1:
            start, end = start + 1, end - 1
            continue
        top = list(tokens.top(start, end))
        if any(words[i] in ("&&", "||", ":=", ",", ";") for i in top):
            return None
        comparisons = [i for i in top if words[i] in _SWAP]
        if comparisons:
            if len(comparisons) != 1 or comparisons[0] in (start, end - 1):
                return None
            operator = comparisons[0]
            left = tokens.source(start, operator)
            right = tokens.source(operator + 1, end)
            relation, left, right = orient_comparison(words[operator], left, right)
            if relation in ("==", "!="):
                equal = (relation == "==") != negated
                if right == "nil":
                    return ("nil" if equal else "notnil"), left, right, False
                return ("==" if equal else "!="), left, right, False
            return relation, left, right, negated
        if words[start] == "!":
            while start < end and words[start] == "!":
                start += 1
                negated = not negated
            continue
        if end == start + 1 and words[start].isidentifier() and words[start] not in KEYWORDS:
            return ("false" if negated else "true"), words[start], "", False
        return None
    return None
