"""Go source tokens and delimiter pairs, without executing or loading a package."""

from __future__ import annotations

import re


MAX_BYTES = 262_144
MAX_TOKENS = 32_768
MAX_DEPTH = 96

_TOKEN = re.compile(
    r'(?P<space>\s+)|(?P<comment>//[^\n]*|/\*[\s\S]*?\*/)|(?P<bad>/\*)|'
    r'(?P<literal>"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|`[^`]*`)|'
    r'(?P<quote>["\'`])|(?P<name>[^\W\d]\w*)|(?P<number>\d[\w.]*)|'
    r'(?P<operator>:=|==|!=|<=|>=|&&|\|\||\+\+|--|<-|\.\.\.|.)'
)
_CLOSE = {"(": ")", "[": "]", "{": "}"}
_BUILD_COMMENT = re.compile(r"//(?:go:build(?:\s|$)|\s*\+build(?:\s|$))")
_NO_SEMI = frozenset(
    "case chan const default defer else for func go goto if import interface map package range select struct switch type var".split()
)
KEYWORDS = _NO_SEMI | {"break", "continue", "fallthrough", "return"}


class ScanGap(ValueError):
    """An unread file or bounded shape; messages are fixed diagnostic reasons."""


class Tokens:
    def __init__(self, text: str) -> None:
        self.text = text
        self.words: list[str] = []
        self.spans: list[tuple[int, int]] = []
        self.close: dict[int, int] = {}
        self.build_constrained = False
        stack: list[int] = []
        insert_semi = False
        for match in _TOKEN.finditer(text):
            word = match.group()
            kind = match.lastgroup
            if kind in {"space", "comment"}:
                if not self.words and kind == "comment" and _BUILD_COMMENT.match(word):
                    self.build_constrained = True
                if "\n" not in word or not insert_semi:
                    continue
                word = ";"
            elif kind in {"bad", "quote"}:
                raise ScanGap("unclosed Go comment or literal")
            index = len(self.words)
            if index >= MAX_TOKENS:
                raise ScanGap("Go token limit reached")
            if word in _CLOSE:
                if len(stack) >= MAX_DEPTH:
                    raise ScanGap("Go delimiter nesting limit reached")
                stack.append(index)
            elif word in (")", "]", "}"):
                if not stack or _CLOSE[self.words[stack[-1]]] != word:
                    raise ScanGap("unbalanced Go delimiters")
                self.close[stack.pop()] = index
            self.words.append(word)
            self.spans.append(match.span())
            insert_semi = (kind in {"name", "literal", "number"} and word not in _NO_SEMI
                           or word in (")", "]", "}", "++", "--"))
        if stack:
            raise ScanGap("unbalanced Go delimiters")

    def top(self, start: int, end: int):
        """Indices at this level; skip the interior of matched groups."""
        while start < end:
            yield start
            start = self.close.get(start, start) + 1

    def parts(self, start: int, end: int, separator: str):
        first = start
        for i in self.top(start, end):
            if self.words[i] == separator:
                if i > first:
                    yield first, i
                first = i + 1
        if first < end:
            yield first, end

    def span(self, start: int, end: int) -> tuple[int, int]:
        return self.spans[start][0], self.spans[end - 1][1]

    def source(self, start: int, end: int) -> str:
        a, b = self.span(start, end)
        return self.text[a:b]
