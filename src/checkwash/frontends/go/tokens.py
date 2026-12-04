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
_PLATFORMS = frozenset("""
    aix android darwin dragonfly freebsd hurd illumos ios js linux nacl netbsd openbsd plan9 solaris wasip1
    windows zos 386 amd64 amd64p32 arm armbe arm64 arm64be loong64 mips mipsle mips64 mips64le
    mips64p32 mips64p32le ppc ppc64 ppc64le riscv riscv64 s390 s390x sparc sparc64 wasm
""".split())
_ESCAPE = re.compile(r'[abfnrtv"\\]|[0-7]{3}|x[\da-fA-F]{2}|u[\da-fA-F]{4}|U[\da-fA-F]{8}', re.ASCII)
_SIMPLE_ESCAPES = dict(zip('abfnrtv"\\', b'\a\b\f\n\r\t\v"\\', strict=True))


class ScanGap(ValueError):
    """An unread file or bounded shape; messages are fixed diagnostic reasons."""


def filename_requires_target(path: str) -> bool:
    stem = path.replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".go").removesuffix("_test")
    return "_" in stem and stem.rsplit("_", 1)[-1] in _PLATFORMS


def small_integer(source: str | None) -> int | None:
    """A signed Go integer literal exact even when compared with a float32."""
    if not source or len(source) > 64 or not re.fullmatch(r"[+-]?[0-9][0-9a-fA-FxXoObB_]*", source):
        return None
    digits = source.lstrip("+-")
    legacy_octal = digits.startswith("0") and digits[:2].lower() not in {"0b", "0o", "0x"}
    try:
        value = int(source, 8 if legacy_octal else 0)
    except ValueError:
        return None
    return value if abs(value) <= 2**24 else None


def string_value(word: str) -> str | None:
    """Decode a Go string token. Byte escapes can produce arbitrary bytes."""
    if word.startswith("`"):
        return word[1:-1].replace("\r", "")
    if not word.startswith('"'):
        return None
    content = word[1:-1]
    if "\\" not in content:
        return content
    data = bytearray()
    start = 0
    while (slash := content.find("\\", start)) >= 0:
        data.extend(content[start:slash].encode())
        match = _ESCAPE.match(content, slash + 1)
        if match is None:
            raise ScanGap("invalid Go string escape")
        escape = match.group()
        if escape in _SIMPLE_ESCAPES:
            data.append(_SIMPLE_ESCAPES[escape])
        elif escape[0] in ("u", "U"):
            point = int(escape[1:], 16)
            if point > 0x10FFFF or 0xD800 <= point <= 0xDFFF:
                raise ScanGap("invalid Go string escape")
            data.extend(chr(point).encode())
        else:
            byte = int(escape[1:], 16) if escape[0] == "x" else int(escape, 8)
            if byte > 255:
                raise ScanGap("invalid Go string escape")
            data.append(byte)
        start = match.end()
    data.extend(content[start:].encode())
    return data.decode("utf-8", errors="surrogateescape")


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
            elif kind == "literal" and word.startswith('"') and "\\" in word:
                string_value(word)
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
