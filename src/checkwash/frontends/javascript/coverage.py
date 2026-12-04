"""Bounded assertion candidates that the JS frontend did not represent.

This is reporting evidence, not a tampering detector or proof of complete
JavaScript coverage. Candidate names are deliberately independent of the
frontend's supported-method tables, so an omitted API can remain visible.
The frontend records a candidate it recognizes with no strength (#196
190.5): its removal is reported, but a rewrite is not judged, so it stays
visible here with a reason that says so.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from checkwash.frontends.javascript.bindings import Bindings, NAME
from checkwash.frontends.javascript.frontend import (
    _call_arguments,
    _code_positions,
    _conditional_arm,
    follows_new,
    named_contexts,
    should_sites,
)
from checkwash.frontends.model import ParsedFile, normalize_source

_NAME = NAME


@dataclass(frozen=True)
class CoverageGap:
    path: str
    side: str
    line: int
    column: int
    callee: str
    reason: str

    def message(self) -> str:
        return (
            f"analysis incomplete: {self.side} {self.path}:{self.line}:{self.column}: "
            f"{self.callee}: {self.reason}"
        )


def _previous(masked: str, start: int) -> int:
    position = start - 1
    while position >= 0 and masked[position].isspace():
        position -= 1
    return position


def _declaration(text: str, masked: str, code: bytearray, start: int, opening: int) -> bool:
    previous = _previous(masked, start)
    if previous >= 0 and masked[previous] == "*":
        previous = _previous(masked, previous)
    if re.search(r"\bfunction$", masked[:previous + 1]):
        return True
    call = _call_arguments(text, code, opening, len(text))
    if call is None:
        return False
    following = call[1]
    while following < len(text) and masked[following].isspace():
        following += 1
    if following >= len(text):
        return False
    if masked[following] == ":" and not _conditional_arm(text, code, start):
        return True
    return masked[following] == "{" and "\n" not in text[call[1]:following]


def _reason(family: str, unjudged: bool) -> str:
    if unjudged:
        return (f"{family} assertion candidate is recorded with no strength: its predicate "
                "is not represented in the assertion scan, so a rewrite is not judged")
    return f"{family} assertion candidate is not represented in the assertion scan"


def javascript_coverage_gaps(
    data: bytes, parsed: ParsedFile, path: str, side: str,
) -> list[CoverageGap]:
    text = normalize_source(data)
    code = _code_positions(text)
    bindings = Bindings(text, code, _code_positions(text, keep_strings=True))
    callbacks = named_contexts(text, code, bindings)
    masked = bindings.masked
    represented = {a.span[0] for unit in parsed.units for a in unit.side.assertions
                   if a.strength is not None}
    # An assertion no statement reaches is read, not missed (#429 Q1); one
    # with no strength keeps its reason.
    represented.update(start for start, _end in parsed.unreachable_assertion_spans)
    unjudged = {a.span[0] for unit in parsed.units for a in unit.side.assertions
                if a.strength is None}
    unjudged.update(start for start, _end in parsed.unreachable_unjudged_assertion_spans)
    candidates: dict[int, tuple[str, str]] = {}

    calls = re.compile(
        r"(?<![\w$.#])" + _NAME +
        r"(?:\s*(?:\?\.|\.)\s*" + _NAME + r"|\s*\[[^]\n]*\])*"
        r"\s*(?:\?\.)?\s*\("
    )
    for match in calls.finditer(masked):
        start = match.start()
        previous = _previous(masked, start)
        if previous >= 0 and masked[previous] in ".#":
            continue
        if follows_new(masked, previous):
            continue
        callee = text[start:match.end() - 1].strip()
        family = bindings.candidate(callee, start)
        if family is None and callbacks:
            scope = bindings.scope(start)
            while scope is not None and family is None:
                for view in callbacks.get(scope, ()):
                    family = view.candidate(callee, start)
                    if family is not None:
                        break
                scope = bindings.scopes[scope].parent
        if family is None:
            continue
        if "." not in callee and "[" not in callee:
            if _declaration(text, masked, code, start, match.end() - 1):
                continue
        # Inventory candidate calls independently of supported matcher names.
        # Unknown matchers and async chains stay visible through imported aliases.
        if family == "expect" or callee == "expect":
            callee += "(...)"
            call = _call_arguments(text, code, match.end() - 1, len(text))
            if call is not None:
                chain = re.match(r"(?:\s*\.\s*" + _NAME + r")+", masked[call[1]:])
                if chain:
                    callee += re.sub(r"\s+", "", chain.group())
        candidates[start] = (callee, _reason(family, start in unjudged))

    # chai's should interface (#215): a `.should` chain read off a value,
    # whose root is the subject rather than an assertion binding.
    for start, subject, getter_end in should_sites(text, code, bindings):
        if start in candidates:
            continue
        chain = re.match(r"(?:\s*(?:\?\.|\.)\s*" + _NAME + r")+", masked[getter_end:])
        # Whitespace goes, but a space between two words stays: `new Date(0)`.
        compact = re.sub(r"\s+", " ", re.sub(r"(?<![\w$])\s+|\s+(?![\w$])", "", subject))
        callee = compact + ".should" + re.sub(r"\s+", "", chain.group() if chain else "")
        candidates[start] = (callee, _reason("chai", start in unjudged))

    return [
        CoverageGap(
            path=path,
            side=side,
            line=text.count("\n", 0, start) + 1,
            column=start - text.rfind("\n", 0, start),
            callee=re.sub(r"\s+", " ", callee)[:160],
            reason=reason,
        )
        for start, (callee, reason) in sorted(candidates.items())
        if start not in represented
    ]
